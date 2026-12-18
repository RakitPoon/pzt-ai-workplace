// Optional end-to-end test. Requires Node.js, Playwright and Chrome or Edge.
// Reads only the shipped HTML (including its embedded 202611 data). Network access stays off.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");

const root = path.join(__dirname, "..");
const htmlPath = path.join(root, "output/LCB_NB_Field_Data_Monitor_202611.html");
const htmlText = fs.readFileSync(htmlPath, "utf8");
const dataStart = htmlText.indexOf("const DATA = ") + "const DATA = ".length;
const lfEnd = htmlText.indexOf(";\n", dataStart);
const crlfEnd = htmlText.indexOf(";\r\n", dataStart);
const dataEnd = lfEnd >= 0 && (crlfEnd < 0 || lfEnd < crlfEnd) ? lfEnd : crlfEnd;
const input = JSON.parse(htmlText.slice(dataStart, dataEnd));
const report = pathToFileURL(htmlPath).href;
const channel = process.env.DASHBOARD_BROWSER || "chrome";

const visibleTechs = ["LCD", "LTPS", "a-Si", "Oxide", "IJP OLED"];
const lcdTechs = ["LTPS", "a-Si", "Oxide"];
const businessNames = {CONSUMER: "Consumer", COMMERCIAL: "Commercial", SMB: "SMB"};

function expectedModelRows(key) {
  const [tech, metric, seg, geo] = key.split("|");
  const rows = input.drilldown[metric.toLowerCase() + "_pn"].filter(row =>
    row.metric === metric && row.segment === seg && row.geo2 === geo && row.csot_model &&
    (tech === "LCD" ? lcdTechs.includes(row.tech) : row.tech === tech)
  );
  const groups = new Map();
  for (const row of rows) {
    const id = [row.csot_model, row.top_model].join("|");
    const group = groups.get(id) || {csot_model: row.csot_model, top_model: row.top_model, claim: 0, denom: 0};
    group.claim += row.claim;
    group.denom += row.denom;
    groups.set(id, group);
  }
  return [...groups.values()].map(group => ({
    ...group,
    dppm: group.denom > 0 ? group.claim / group.denom * 1e6 : null,
  })).sort((a, b) => b.claim - a.claim || (b.dppm ?? -1) - (a.dppm ?? -1) ||
    a.csot_model.localeCompare(b.csot_model, "en") || a.top_model.localeCompare(b.top_model, "en"));
}

function csvCell(value) {
  if (value == null) return "";
  if (typeof value === "number") return String(value);
  let text = String(value);
  if (/^\s*[=+\-@\t\r\n]/.test(text)) text = "'" + text;
  return '"' + text.replace(/"/g, '""') + '"';
}

function expectedHeader(metric) {
  return ["报告月", "面板技术", "指标", "业务单元", "区域", "fix月", "华星型号", "整机机型",
    metric === "IFIR" ? "volume" : "MM", "失效数", "DPPM"].map(csvCell).join(",");
}

function expectedLine(key, row) {
  const [tech, metric, seg, geo] = key.split("|");
  return [input.meta.report_month, tech, metric, businessNames[seg], geo,
    input.meta.fixed_months[`${metric}_${geo}`.toLowerCase()],
    row.csot_model, row.top_model, row.denom, row.claim, row.dppm].map(csvCell).join(",");
}

async function verify(browser) {
  const page = await browser.newPage({offline: true, acceptDownloads: true, viewport: {width: 1366, height: 768}});
  page.setDefaultTimeout(12000);
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("console", msg => { if (msg.type() === "error") errors.push(msg.text()); });
  page.on("request", request => {
    if (/^https?:/i.test(request.url())) errors.push(request.url());
  });
  const el = selector => page.locator(selector);
  const click = selector => el(selector).click();
  const nRows = id => el(`#${id} tbody tr:not(:has(.empty))`).count();
  const text = selector => el(selector).innerText();
  let downloads = 0;

  async function getCsv(selector) {
    // Space real downloads so Chromium does not throttle bursts of automated clicks.
    if (downloads) await page.waitForTimeout(channel === "msedge" ? 1150 : 125);
    const [file] = await Promise.all([page.waitForEvent("download"), click(selector)]);
    assert.match(file.suggestedFilename(), /^LCB_NB_202611_[\w.-]+\.csv$/);
    const bytes = fs.readFileSync(await file.path());
    assert.equal(bytes.subarray(0, 3).toString("hex"), "efbbbf");
    const csv = bytes.subarray(3).toString("utf8");
    assert.ok(csv.endsWith("\r\n"));
    assert.doesNotMatch(csv, /\b(?:NaN|Infinity|undefined|null)\b/);
    downloads++;
    const [header, ...lines] = csv.trimEnd().split("\r\n");
    return {name: file.suggestedFilename(), header, lines};
  }

  await page.goto(report);
  await page.evaluate(() => document.fonts.ready);
  assert.ok(await page.evaluate(() => Array.from(document.fonts).some(f => f.family === "IBM Plex Sans" && f.status === "loaded")));
  assert.equal(await page.title(), "CSOT × Lenovo NB · 市场数据 2026-11");
  assert.equal(await text(".wordmark span"), "市场数据");
  const staticHtml = await page.content();
  for (const term of ["定稿", "索赔", "出货量", "外场质量月报"]) assert.ok(!staticHtml.includes(term), term);
  assert.ok(staticHtml.includes("fix") && staticHtml.includes("失效") && staticHtml.includes("volume"));
  await el("#chart-mix-ifir").scrollIntoViewIfNeeded();
  await page.waitForTimeout(100);
  await el("#chart-mix-ifir .hover-slot").nth(5).hover({force: true});
  await page.waitForTimeout(100);
  assert.ok(await el("#tooltip").isVisible());
  const tipText = await text("#tooltip");
  assert.match(tipText, /失效 [\d,]+/);
  assert.match(tipText, /volume [\d,]+/);
  assert.equal(await el("#tooltip .tip-claim").count(), 2);
  assert.equal(await el("#tooltip .tip-volume").count(), 2);
  const claimColor = await el("#tooltip .tip-claim").first().evaluate(node => getComputedStyle(node).color);
  const volumeColor = await el("#tooltip .tip-volume").first().evaluate(node => getComputedStyle(node).color);
  assert.notEqual(claimColor, volumeColor);
  await page.mouse.move(0, 0);
  assert.equal(await nRows("alerts"), 5);
  assert.ok(await el("#failBanner").evaluate(panel => panel.getBoundingClientRect().bottom <= innerHeight));
  assert.match(await text("#alertSummary"), /RA.*2026-09.*DPPM/);
  assert.deepEqual(await el("#kpiRow .kpi-value").evaluateAll(nodes => nodes.map(n => n.textContent)),
    ["427.16DPPM", "161.53DPPM", "6/ 6", "5/ 6"]);
  const deltas = () => el("#alerts .num-bad").evaluateAll(nodes => nodes.map(n => Number(n.innerText)));
  const expectedDeltas = Object.entries(input.series)
    .filter(([k, s]) => k.split("|").length === 4 && s.kpi.status === "FAIL")
    .map(([, s]) => Number((s.kpi.fixed_dppm - s.target).toFixed(2))).sort((a, b) => b - a);
  assert.deepEqual(await deltas(), expectedDeltas);
  await click("#sortDelta");
  assert.deepEqual(await deltas(), expectedDeltas.reverse());
  await click("#alerts tr:first-child .jump");
  assert.equal(await text("#trendDetailTitle"), "a-Si · RA · SMB ROW");
  assert.equal(await el(".chart-card.selected").getAttribute("data-key"), "a-Si|RA|SMB|ROW");
  assert.ok((await text("#trendDetailSub")).includes("fix月"));
  assert.equal(await nRows("trendDetailModels"), expectedModelRows("a-Si|RA|SMB|ROW").length);
  assert.ok((await text("#detailModelsMonth")).includes("2026-09"));
  await click("#toGrid");
  assert.ok(await el("#trendGrid").evaluate(grid => grid.getBoundingClientRect().bottom <= innerHeight + 1));

  // Check all six charts and the current-month CSOT model failure exports.
  for (const metric of ["IFIR", "RA"]) {
    await click(`#trendMetricSwitch [data-metric="${metric}"]`);
    for (const tech of visibleTechs) {
      await click(`#trendTechSwitch [data-tech="${tech}"]`);
      const keys = await el(".chart-card").evaluateAll(cards => cards.map(c => c.dataset.key));
      assert.equal(new Set(keys).size, 6);
      const expectedByKey = new Map(keys.map(key => [key, expectedModelRows(key)]));
      const expectedBulk = keys.flatMap(key => expectedByKey.get(key).map(row => expectedLine(key, row)));
      if (expectedBulk.length) {
        assert.ok(!(await el("#exportAllTrends").isDisabled()));
        const bulk = await getCsv("#exportAllTrends");
        assert.equal(bulk.header, expectedHeader(metric));
        assert.deepEqual(bulk.lines, expectedBulk);
      } else {
        assert.ok(await el("#exportAllTrends").isDisabled());
      }
      for (const key of keys) {
        assert.ok(key.startsWith(`${tech}|${metric}|`));
        const rows = expectedByKey.get(key);
        if (!rows.length) {
          assert.ok(await el(`.chart-card[data-key="${key}"] .card-csv`).isDisabled());
          continue;
        }
        const one = await getCsv(`.chart-card[data-key="${key}"] .card-csv`);
        assert.equal(one.header, expectedHeader(metric));
        assert.deepEqual(one.lines, rows.map(row => expectedLine(key, row)));
      }
      assert.equal(await el(".chart-card.selected").getAttribute("data-key"), `${tech}|${metric}|SMB|ROW`);
    }
  }

  await click('#trendTechSwitch [data-tech="LCD"]');
  await click('#trendMetricSwitch [data-metric="IFIR"]');
  await click(".chart-card:first-child .detail-action");
  const ifirDetailKey = "LCD|IFIR|CONSUMER|PRC";
  assert.ok((await text("#trendDetailModels thead")).includes("volume"));
  assert.equal(await nRows("trendDetailModels"), expectedModelRows(ifirDetailKey).length);
  const detail = await getCsv("#exportDetailModels");
  assert.equal(detail.header, expectedHeader("IFIR"));
  assert.deepEqual(detail.lines, expectedModelRows(ifirDetailKey).map(row => expectedLine(ifirDetailKey, row)));
  await click("#toGrid");

  await click('#trendTechSwitch [data-tech="IJP OLED"]');
  assert.doesNotMatch(await text("#trendLegend"), /目标|超标/);
  await click(".chart-card:first-child .detail-action");
  assert.match(await text("#trendDetailSub"), /无数据/);
  assert.equal(await nRows("trendDetailModels"), 0);
  assert.ok(await el("#exportDetailModels").isDisabled());
  assert.ok(await el("#exportAllTrends").isDisabled());
  await click('#trendMetricSwitch [data-metric="RA"]');
  assert.match(await text("#trendDetailSub"), /未设目标/);
  const ijpKey = "IJP OLED|RA|CONSUMER|PRC";
  const ijpRows = expectedModelRows(ijpKey);
  assert.equal(ijpRows.length, 1);
  assert.equal(await nRows("trendDetailModels"), ijpRows.length);
  assert.ok((await text("#trendDetailModels tbody")).includes("MNG001DZ1-1"));
  assert.ok(!(await el("#exportDetailModels").isDisabled()));
  assert.ok(!(await el("#exportAllTrends").isDisabled()));
  const ijpDetail = await getCsv("#exportDetailModels");
  assert.equal(ijpDetail.header, expectedHeader("RA"));
  assert.deepEqual(ijpDetail.lines, ijpRows.map(row => expectedLine(ijpKey, row)));
  await click("#toGrid");

  assert.equal(await el("#modelTech").locator('option[value="OLED"]').count(), 0);
  assert.equal(await el("#modelTech").locator('option[value="IJP OLED"]').count(), 1);
  const search = query => el("#modelSearch").fill(query);
  await search(" mng007da6 ");
  assert.equal(await nRows("modelTable"), 9);
  await click("#modelTable tr:first-child .model-code");
  assert.equal(await nRows("modelTable"), 1);
  assert.match(await text("#modelSummary"), /— DPPM/);
  assert.ok((await getCsv("#exportModels")).lines[0].endsWith(",12,0,"));
  await search("mng007da62");
  assert.equal(await nRows("modelTable"), 8);
  assert.equal(await el("#modelSummary strong").count(), 3);
  await click('#modelMetricSwitch [data-metric="IFIR"]');
  assert.equal(await el("#modelSummary strong").count(), 2);
  await el("#modelSeg").selectOption("SMB");
  await el("#modelGeo").selectOption("ROW");
  const filtered = await getCsv("#exportModels");
  assert.equal(filtered.lines.length, 1);
  assert.ok(filtered.lines[0].endsWith(",0,465,0"));
  await click("#resetModels");
  assert.equal(await nRows("modelTable"), 419);
  await search("WPE009Z21-1");
  assert.equal(await nRows("modelTable"), 0);
  assert.ok(await el("#exportModels").isDisabled());
  await search("sd10q67046");
  assert.equal(await nRows("modelTable"), 2);
  assert.match(await text("#modelTitle"), /MNE007JA1-1/);
  await click("#modelTable tr:first-child .jump");
  assert.equal(await text("#trendDetailTitle"), "LTPS · RA · Commercial ROW");
  await click("#toGrid");
  await click('[data-view="models"]');
  assert.equal(await el("#modelSearch").inputValue(), "sd10q67046");
  await search("<unmatched>");
  assert.equal(await nRows("modelTable"), 0);
  assert.ok(await el("#exportModels").isDisabled());
  await click('[data-tab="pareto"]');
  assert.equal((await getCsv("#btnExportCsv")).lines.length, input.drilldown.ra_pn.length);
  await el("#fSearch").fill("MNE007JA1-1");
  assert.equal(await nRows("paretoTableWrap"), 2);
  await click('[data-tab="plantgeo"]');
  assert.equal(await nRows("table-plant"), input.plant_geo.ra_plant.length);
  await click('#pgMetricSwitch [data-metric="IFIR"]');
  assert.equal(await nRows("table-region"), input.plant_geo.ifir_region.length);
  await click('[data-tab="overview"]');
  await click("#definitions");
  assert.ok(await el("#guide").isVisible());
  await page.keyboard.press("Escape");
  await click("#alerts tr:first-child .model-code");
  assert.equal(await el("#modelSearch").inputValue(), "MNG007QS1-1");

  for (const width of [1440, 1024, 768, 390, 320]) {
    await page.setViewportSize({width, height: 844});
    for (const tab of ["overview", "trends", "pareto", "plantgeo"]) {
      await click(`[data-tab="${tab}"]`);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width, `${tab} @ ${width}`);
      if (tab === "overview") {
        assert.ok(await el("#alerts").evaluate(node => node.scrollWidth === node.clientWidth));
        assert.ok(await el("#alerts .jump").evaluateAll(buttons => buttons.every(b => {
          const rect = b.getBoundingClientRect();
          return rect.left >= 0 && rect.right <= b.closest("#alerts").getBoundingClientRect().right;
        })));
        if (width === 768 || width === 1024) {
          for (const row of await el("#alerts tbody tr").all()) {
            const key = await row.getAttribute("data-key");
            const top = input.drilldown.top_offenders[key][0];
            await row.locator(".actual").click();
            const detail = await text("#alertDetail");
            assert.ok(detail.includes(top.pn) && detail.includes(top.model), key);
            assert.ok(detail.endsWith(String(top.claim)), key);
          }
        } else {
          assert.ok(await el("#alertDetail").isHidden());
          assert.ok(await el("#alerts tbody tr:first-child .pn").isVisible());
        }
        if (width < 768) {
          await click("#sortMobile");
          assert.deepEqual(await deltas(), expectedDeltas.reverse());
        }
      }
      if (tab === "trends") {
        await click('[data-view="slices"]');
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width);
      }
    }
  }
  assert.deepEqual(errors, []);
  console.log(`PASS ${channel}: ${downloads} offline CSV downloads, model detail, alerts, models, 4 pages and 5 sizes`);
}

(async () => {
  const browser = await chromium.launch({channel, headless: true});
  try {
    await verify(browser);
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
