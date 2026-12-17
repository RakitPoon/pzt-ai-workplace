// Optional end-to-end test. Requires Node.js, Playwright and Chrome or Edge.
// Reads only the shipped HTML and the 202611 snapshot. Network access stays off.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium} = require("playwright");

const root = path.join(__dirname, "..");
const input = JSON.parse(fs.readFileSync(path.join(root, "data/processed/field_data_202611.json"), "utf8"));
const report = pathToFileURL(path.join(root, "output/LCB_NB_Field_Data_Monitor_202611.html")).href;
const channel = process.env.DASHBOARD_BROWSER || "chrome";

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
  assert.equal(await nRows("alerts"), 7);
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
  await click("#toGrid");
  assert.ok(await el("#trendGrid").evaluate(grid => grid.getBoundingClientRect().bottom <= innerHeight + 1));

  // Check all six charts and twelve month positions, including a fiscal year and empty cells.
  for (const metric of ["IFIR", "RA"]) {
    await click(`#trendMetricSwitch [data-metric="${metric}"]`);
    for (const tech of ["LCD", "a-Si", "LTPS", "Oxide", "OLED", "IJP OLED"]) {
      await click(`#trendTechSwitch [data-tech="${tech}"]`);
      const keys = await el(".chart-card").evaluateAll(cards => cards.map(c => c.dataset.key));
      assert.equal(new Set(keys).size, 6);
      const bulk = await getCsv("#exportAllTrends");
      assert.equal(bulk.lines.length, 72);
      assert.ok(bulk.header.includes(metric === "RA" ? "Y26 MM" : "Y26 出货量"));
      for (const [index, key] of keys.entries()) {
        const [, , seg, geo] = key.split("|");
        const month = input.meta.fixed_months[`${metric}_${geo}`.toLowerCase()];
        const series = input.series[key];
        const {months, y24, y25, y26, target} = series;
        assert.ok(key.startsWith(`${tech}|${metric}|`));
        const one = await getCsv(`.chart-card[data-key="${key}"] .card-csv`);
        assert.equal(one.header, bulk.header);
        assert.deepEqual(one.lines, bulk.lines.slice(index * 12, index * 12 + 12));
        for (const [i, line] of one.lines.entries()) {
          const cols = line.replaceAll('"', "").split(",");
          assert.deepEqual(cols.slice(0, 7).map(s => s.toUpperCase()),
            ["202611", tech, metric, seg, geo, month, months[i]].map(s => s.toUpperCase()));
          assert.deepEqual(cols.slice(7).map(s => s === "" ? null : Number(s)), [
            y24.dppm[i], y25.vol[i], y25.claim[i], y25.dppm[i], y26.vol[i], y26.claim[i], y26.dppm[i], target,
          ]);
        }
      }
      assert.equal(await el(".chart-card.selected").getAttribute("data-key"), `${tech}|${metric}|SMB|ROW`);
    }
  }

  await click('#trendTechSwitch [data-tech="IJP OLED"]');
  assert.doesNotMatch(await text("#trendLegend"), /目标|超标/);
  await click(".chart-card:first-child .detail-action");
  assert.match(await text("#trendDetailSub"), /未设目标/);
  assert.ok(await el("#exportOffenders").isDisabled());
  await click("#toGrid");
  await click('#trendTechSwitch [data-tech="LCD"]');
  const current = await getCsv(".chart-card:first-child .card-csv");
  assert.deepEqual(await getCsv("#exportMonths"), current);
  const top = await getCsv("#exportOffenders");
  const offenders = input.drilldown.top_offenders["LCD|RA|CONSUMER|PRC"];
  assert.equal(top.lines.length, offenders.length);
  offenders.forEach((r, i) => {
    assert.ok(top.lines[i].includes(r.pn) && top.lines[i].includes(r.model));
    assert.ok(top.lines[i].endsWith([r.claim, r.denom, r.dppm].join(",")));
  });
  await click("#toGrid");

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
  assert.equal(await nRows("modelTable"), 423);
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
  console.log(`PASS ${channel}: ${downloads} offline CSV downloads, 72 slices, alerts, models, 4 pages and 5 sizes`);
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
