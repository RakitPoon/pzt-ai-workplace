const $ = id => document.getElementById(id);
const {meta, series, drilldown: drill} = DATA;
const business = {CONSUMER: "Consumer", COMMERCIAL: "Commercial", SMB: "SMB"};
const lcd = ["LTPS", "a-Si", "Oxide"];
const metrics = ["IFIR", "RA"];
const regions = ["PRC", "ROW"];
const sectors = regions.flatMap(geo => Object.keys(business).map(seg => [seg, geo]));
const techs = Array.from($("trendTechSwitch").children, b => b.dataset.tech);
const monthNumber = name => ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"].indexOf(name) + 1;
const fixedMonth = (metric, geo = "MIX") => meta.fixed_months[`${metric}_${geo}`.toLowerCase()];
const volumeUnit = metric => metric === "IFIR" ? "volume" : "MM";
const fmtInt = n => Number.isFinite(n) ? n.toLocaleString("en-US") : "—";
const fmtRate = n => Number.isFinite(n) ? n.toFixed(2) : "—";
const dimName = s => !s || s === "nan" || s === "UNK" ? "—" : s;
const esc = value => String(value ?? "").replace(/[&<>"']/g, ch =>
  ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"})[ch]);
const icon = name => `<svg class="icon" aria-hidden="true"><use href="#i-${name}"/></svg>`;
const statusMap = {
  PASS: ["good", "达标"], FAIL: ["bad", "超标"], NO_DATA: ["", "无数据"], NO_TARGET: ["", "未设目标"],
};
const keyLabel = key => {
  const [tech, metric, seg, geo] = key.split("|");
  return `${tech} · ${metric} · ${business[seg]} ${geo}`;
};
const labelDates = metric => {
  const prc = fixedMonth(metric, "PRC"), row = fixedMonth(metric, "ROW");
  return prc === row ? prc : `PRC ${prc}  /  ROW ${row}`;
};
const modelButton = code => code
  ? `<button class="model-code" title="查看该华星机种" data-model="${esc(code)}">${esc(code)}</button>` : "—";
const keyFor = row => [row.tech, row.metric, row.segment, row.geo2].join("|");
const jump = key => `<button class="jump" aria-label="查看 ${esc(keyLabel(key))} 分区趋势" title="查看分区趋势">${icon("arrow")}</button>`;
const statusTag = status => {
  const [tone, label] = statusMap[status] || statusMap.NO_DATA;
  return `<span class="tag ${tone}">${label}</span>`;
};

function changeText(value) {
  if (!Number.isFinite(value)) return "—";
  if (value === 0) return "持平";
  const pct = (Math.abs(value) * 100).toFixed(1);
  return `<span class="${value > 0 ? "num-good" : "num-bad"}">${value > 0 ? "↓" : "↑"} ${pct}%</span>`;
}

function table(title, headers, rows, empty = "暂无数据", cls = "") {
  const head = headers.map(label =>
    `<th scope="col" class="${label.startsWith(":") ? "left" : ""}">${label.startsWith(":") ? label.slice(1) : label}</th>`
  ).join("");
  return `<table class="${cls}" aria-label="${esc(title)}"><thead><tr>${head}</tr></thead><tbody>${rows.join("") ||
    `<tr><td class="empty" colspan="${headers.length}">${esc(empty)}</td></tr>`}</tbody></table>`;
}

// Preserve numbers and empty cells. Quoted text remains safe to open in spreadsheets.
function csvCell(value) {
  if (value == null) return "";
  if (typeof value === "number") return String(value);
  let text = String(value);
  if (/^\s*[=+\-@\t\r\n]/.test(text)) text = "'" + text;
  return '"' + text.replace(/"/g, '""') + '"';
}

function downloadCsv(name, headers, rows) {
  if (!rows.length) return;
  const text = [headers, ...rows].map(row => row.map(csvCell).join(",")).join("\r\n") + "\r\n";
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob(["\uFEFF", text], {type: "text/csv;charset=utf-8"}));
  link.download = `LCB_NB_${meta.report_month}_${name.replace(/[^\w.-]+/g, "_")}.csv`;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

// Overview
function mixCard(metric) {
  const {kpi, target} = series[`MIX|${metric}`];
  return `<article class="kpi">
    <div class="kpi-top">LCD ${metric} · MIX${statusTag(kpi.status)}</div>
    <div class="kpi-value">${fmtRate(kpi.fixed_dppm)}<span>DPPM</span></div>
    <div class="kpi-foot"><span>目标 <b>${fmtInt(target)}</b></span><span>年度累计 <b>${fmtRate(kpi.ytd_dppm)}</b></span></div>
  </article>`;
}

function passCard(metric) {
  const pass = geo => sectors.filter(([seg, g]) => (!geo || geo === g) &&
    series[`LCD|${metric}|${seg}|${g}`].kpi.status === "PASS").length;
  const total = pass();
  return `<article class="kpi">
    <div class="kpi-top">LCD ${metric} 分区达标<small>${Number((total / 6 * 100).toFixed(1))}%</small></div>
    <div class="kpi-value">${total}<span class="fraction">/ 6</span></div>
    <div class="kpi-foot">${regions.map(g => `<span>${g} <b>${pass(g)} / 3</b></span>`).join("")}</div>
  </article>`;
}

const alerts = Object.entries(series)
  .filter(([key, s]) => key.split("|").length === 4 && s.kpi.status === "FAIL")
  .map(([key, s]) => ({key, ...s, delta: s.kpi.fixed_dppm - s.target}));
let descending = true;

// Medium screens keep a single detail strip so the seven alert rows stay comparable.
function previewAlert(row) {
  if (!row || row.classList.contains("preview")) return;
  $("alerts").querySelector(".preview")?.classList.remove("preview");
  row.classList.add("preview");
  const top = drill.top_offenders[row.dataset.key][0];
  $("alertDetail").innerHTML = `<b>${esc(top?.csot_model || "—")}</b><span>料号　${esc(top?.pn || "—")}</span>
    <span>主要影响机型　${esc(top?.model || "—")}</span><span>机型失效数　${fmtInt(top?.claim)}</span>`;
}

function sortAlerts(event) {
  descending = !descending;
  renderAlerts();
  $(event.currentTarget.id).focus({preventScroll: true});
}

function renderAlerts() {
  const count = alerts.length;
  $("alertCount").textContent = `${count} 项`;
  $("alertCount").className = "tag " + (count ? "bad" : "good");
  $("alertDetail").hidden = $("sortMobile").hidden = !count;
  if (!count) {
    $("alerts").innerHTML = '<div class="empty">本期没有超标分区</div>';
    return;
  }
  const periods = new Set(alerts.map(a => fixedMonth(a.metric, a.key.split("|")[3])));
  const samePeriod = periods.size === 1;
  const kinds = new Set(alerts.map(a => a.metric));
  const sameMetric = kinds.size === 1;
  $("alertSummary").textContent = [sameMetric && alerts[0].metric,
    samePeriod && `fix月 ${[...periods][0]}`, "DPPM"].filter(Boolean).join("　·　");
  const max = Math.max(...alerts.map(a => a.delta));
  alerts.sort((a, b) => descending ? b.delta - a.delta : a.delta - b.delta);
  const rows = alerts.map(({key, metric, kpi, target, delta}) => {
    const [tech, , seg, geo] = key.split("|");
    const top = drill.top_offenders[key][0];
    return `<tr data-key="${key}">
      <td class="scope">${sameMetric ? "" : `<b>${metric}</b>　`}${tech}
        ${samePeriod ? "" : `<small>${esc(fixedMonth(metric, geo))}</small>`}</td>
      <td class="area left">${business[seg]}<span class="region">${geo}</span></td>
      <td class="actual" data-label="实绩">${fmtRate(kpi.fixed_dppm)}</td>
      <td class="target" data-label="目标">${fmtInt(target)}</td>
      <td class="delta" data-label="超出目标"><div class="excess"><span class="num-bad">+${fmtRate(delta)}</span>
        <span class="track" aria-hidden="true"><i style="width:${100 * delta / max}%"></i></span></div></td>
      <td class="code left" data-label="华星机种">${modelButton(top?.csot_model)}</td>
      <td class="pn left" data-label="料号">${esc(top?.pn || "—")}</td>
      <td class="model left" data-label="主要影响机型">${esc(top?.model || "—")}</td>
      <td class="count" data-label="机型失效数">${fmtInt(top?.claim)}</td>
      <td class="go">${jump(key)}</td></tr>`;
  });
  const sort = `<button id="sortDelta" aria-label="按超出目标的差值排序">超出目标${icon("down")}</button>`;
  $("alerts").innerHTML = table("当月超标预警",
    [sameMetric ? "技术" : "指标 / 技术", ":业务分区", "实绩", "目标", sort, ":华星机种", ":料号 PN", ":主要影响机型", "机型失效数", "趋势"],
    rows, "", "alert-table");
  const button = $("sortDelta");
  button.closest("th").setAttribute("aria-sort", descending ? "descending" : "ascending");
  for (const control of [button, $("sortMobile")]) {
    control.querySelector("svg").classList.toggle("up", !descending);
    control.setAttribute("aria-label", `按超出目标的差值${descending ? "升" : "降"}序排列`);
    control.onclick = sortAlerts;
  }
  previewAlert($("alerts").querySelector("tbody tr"));
}

for (const event of ["pointerover", "focusin"]) {
  $("alerts").addEventListener(event, e => {
    if ($("alertDetail").offsetHeight) previewAlert(e.target.closest("tr[data-key]"));
  });
}

function renderMatrix(tech) {
  const rows = sectors.flatMap(([seg, geo]) => metrics.map(metric => {
    const key = `${tech}|${metric}|${seg}|${geo}`;
    const {kpi, target} = series[key], top = drill.top_offenders[key][0];
    return `<tr data-key="${key}">
      <td><b>${business[seg]}</b>　${geo}</td><td class="left">${metric}</td>
      <td>${esc(fixedMonth(metric, geo))}</td><td>${fmtInt(target)}</td>
      <td class="${kpi.status === "FAIL" ? "num-bad" : ""}">${fmtRate(kpi.fixed_dppm)}</td>
      <td>${fmtInt(kpi.fixed_claim)}</td><td>${fmtInt(kpi.fixed_vol)}</td>
      <td>${fmtRate(kpi.ytd_dppm)}</td><td>${changeText(kpi.yty_pct)}</td>
      <td>${statusTag(kpi.status)}</td>
      <td class="left">${esc(top?.model || "—")}${top ? `<small>${esc(top.pn)} · ${fmtInt(top.claim)} 例</small>` : ""}</td>
      <td>${jump(key)}</td></tr>`;
  }));
  $("matrixTableWrap").innerHTML = table("分区达标明细",
    ["业务分区", ":指标", "fix月", "目标", "实绩 DPPM", "失效数", "volume / MM", "累计 DPPM", "累计同比", "状态", ":主要影响机型", ""], rows);
}

function renderMixCharts() {
  for (const metric of metrics) {
    const s = series[`MIX|${metric}`];
    renderComboChart($("chart-mix-" + metric.toLowerCase()), s, "MIX LCD " + metric);
    const badge = $(metric === "IFIR" ? "mixIfirBadge" : "mixRaBadge");
    badge.innerHTML = `<span class="note">累计同比　${changeText(s.kpi.yty_pct)}</span>`;
  }
}

function renderOverview() {
  $("fixedDates").innerHTML = metrics.map(m => {
    const date = fixedMonth(m, "MIX");
    const dates = fixedMonth(m, "PRC") === fixedMonth(m, "ROW") ? date
      : regions.map(g => `${g}${date === fixedMonth(m, g) ? "、MIX" : ""} ${fixedMonth(m, g)}`).join(" / ");
    return `<span><b>${m} fix</b>${esc(dates)}</span>`;
  }).join("");
  $("kpiRow").innerHTML = metrics.map(mixCard).join("") + metrics.map(passCard).join("");
  $("mixLegend").innerHTML = trendLegend("volume / MM", metrics.map(m => series[`MIX|${m}`]));
  renderAlerts();
  renderMixCharts();
  renderMatrix("LCD");
}

// Trends. The selection always includes all four dimensions.
let selectedKey = "LCD|IFIR|CONSUMER|PRC";
const contextHeaders = ["报告月", "面板技术", "指标", "业务单元", "区域", "fix月"];
const contextValues = key => {
  const [tech, metric, seg, geo] = key.split("|");
  return [meta.report_month, tech, metric, business[seg], geo, fixedMonth(metric, geo)];
};

function trendKeys() {
  const [tech, metric] = selectedKey.split("|");
  return sectors.map(([seg, geo]) => `${tech}|${metric}|${seg}|${geo}`);
}

function modelFailureRows(key) {
  const [tech, metric, seg, geo] = key.split("|");
  const rows = drill[metric.toLowerCase() + "_pn"].filter(row =>
    row.metric === metric && row.segment === seg && row.geo2 === geo && row.csot_model &&
    (tech === "LCD" ? lcd.includes(row.tech) : row.tech === tech)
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

function modelFailureHeaders(metric) {
  return ["华星型号", "整机机型", volumeUnit(metric), "失效数", "DPPM"];
}

function exportModelFailures(keys) {
  const [tech, metric] = keys[0].split("|");
  const name = keys.length === 1 ? `${keys[0]}_Models` : `${tech}_${metric}_All_Models`;
  const rows = keys.flatMap(key => modelFailureRows(key).map(row =>
    [...contextValues(key), row.csot_model, row.top_model, row.denom, row.claim, row.dppm]));
  downloadCsv(name, [...contextHeaders, ...modelFailureHeaders(metric)], rows);
}

function renderTrendDetail() {
  const key = selectedKey;
  const {metric, kpi, target} = series[key];
  const date = fixedMonth(metric, key.split("|")[3]);
  $("trendDetailTitle").textContent = keyLabel(key);
  $("trendDetailSub").innerHTML = `<span>fix月<b>${esc(date)}</b></span>
    <span>目标<b>${fmtInt(target)}</b></span><span>实绩<b>${fmtRate(kpi.fixed_dppm)}</b></span>
    <span>年度累计<b>${fmtRate(kpi.ytd_dppm)}</b></span><span>上年同期<b>${fmtRate(kpi.y25_same_dppm)}</b></span>
    <span>累计同比　${changeText(kpi.yty_pct)}</span>${statusTag(kpi.status)}`;
  const rows = modelFailureRows(key);
  $("detailModelsMonth").textContent = `${date}${rows.length ? ` · ${rows.length} 款` : ""}`;
  $("exportDetailModels").disabled = !rows.length;
  $("trendDetailModels").innerHTML = table("当月华星机种失效",
    modelFailureHeaders(metric).map((label, i) => i < 2 ? ":" + label : label),
    rows.map(row => `<tr>
      <td class="left">${modelButton(row.csot_model)}</td>
      <td class="left">${esc(row.top_model || "—")}</td>
      <td>${fmtInt(row.denom)}</td>
      <td class="claim">${fmtInt(row.claim)}</td>
      <td><b>${fmtRate(row.dppm)}</b></td></tr>`),
    "该分区当月没有华星机种失效记录");
}

function selectCard(key, scroll = true) {
  selectedKey = key;
  for (const card of $("trendGrid").children) {
    card.classList.toggle("selected", card.dataset.key === key);
    card.querySelector(".detail-action").setAttribute("aria-pressed", card.dataset.key === key);
  }
  renderTrendDetail();
  if (scroll) {
    hideTip();
    $("trendDetailCard").focus({preventScroll: true});
    $("trendDetailCard").scrollIntoView({block: "start"});
  }
}

function drawTrendCharts() {
  for (const card of $("trendGrid").children) {
    const key = card.dataset.key;
    renderComboChart(card.querySelector(".chart"), series[key], keyLabel(key), true);
  }
}

function renderTrends() {
  const [tech, metric] = selectedKey.split("|");
  markSwitch("trendTechSwitch", "tech", tech);
  markSwitch("trendMetricSwitch", "metric", metric);
  $("trendScope").textContent = `${tech} · ${metric} 月度趋势`;
  const keys = trendKeys();
  $("exportAllTrends").disabled = !keys.some(key => modelFailureRows(key).length);
  $("trendLegend").innerHTML = trendLegend(volumeUnit(metric), keys.map(key => series[key]));
  $("trendGrid").innerHTML = keys.map(key => {
    const [, , seg, geo] = key.split("|");
    const {kpi} = series[key];
    const hasModels = modelFailureRows(key).length > 0;
    return `<article class="panel chart-card" data-key="${key}">
      <div class="panel-head"><h3>${business[seg]} · ${geo}</h3>${statusTag(kpi.status)}</div>
      <p>fix <b>${fmtRate(kpi.fixed_dppm)}</b>　累计 <b>${fmtRate(kpi.ytd_dppm)}</b>　同比 ${changeText(kpi.yty_pct)}</p>
      <div class="chart"></div>
      <div class="chart-foot">
        <button class="btn quiet detail-action" aria-label="查看 ${keyLabel(key)} 明细">${esc(fixedMonth(metric, geo))} 明细${icon("right")}</button>
        <button class="btn card-csv" aria-label="导出 ${keyLabel(key)} CSV" ${hasModels ? "" : "disabled"}>${icon("download")}CSV</button>
      </div>
    </article>`;
  }).join("");
  drawTrendCharts();
  selectCard(selectedKey, false);
}

function changeDimension(index, value) {
  const parts = selectedKey.split("|");
  parts[index] = value;
  selectedKey = parts.join("|");
  renderTrends();
}

$("trendGrid").onclick = e => {
  const card = e.target.closest(".chart-card");
  if (!card) return;
  if (e.target.closest(".card-csv")) exportModelFailures([card.dataset.key]);
  else selectCard(card.dataset.key);
};
$("exportAllTrends").onclick = () => exportModelFailures(trendKeys());
$("exportDetailModels").onclick = () => exportModelFailures([selectedKey]);
$("toGrid").onclick = () => {
  $("trendGrid").querySelector(".selected .detail-action").focus({preventScroll: true});
  $("tab-trends").scrollIntoView({block: "start"});
};

// Model lookup uses all mapped panel rows. A Lenovo MODEL is not a CSOT code.
let modelMetric = "ALL";
let modelQuery = "";
let exactCode = false;
let modelRows = [];
const allPanels = [...drill.ifir_pn, ...drill.ra_pn].filter(row => row.csot_model);
const normalizeCode = str => str.normalize("NFKC").toUpperCase().replace(/[\s‐‑–—-]/g, "");

function matchesScope(row, prefix) {
  const tech = $(prefix + "Tech").value;
  const seg = $(prefix + "Seg").value;
  const geo = $(prefix + "Geo").value;
  return (tech === "ALL" || (tech === "LCD" ? lcd.includes(row.tech) : row.tech === tech))
    && (seg === "ALL" || row.segment === seg) && (geo === "ALL" || row.geo2 === geo);
}

function modelSummary(rows) {
  // Never combine different fixed months or the two metric denominators.
  const totals = new Map();
  for (const row of rows) {
    const month = fixedMonth(row.metric, row.geo2);
    const key = [row.metric, month].join("|");
    if (!totals.has(key)) totals.set(key, {month, metric: row.metric, areas: new Set(), claim: 0, denom: 0});
    const group = totals.get(key);
    group.areas.add(row.geo2);
    group.claim += row.claim;
    group.denom += row.denom;
  }
  return [...totals.values()].sort((a, b) =>
    a.metric.localeCompare(b.metric, "en") || b.month.localeCompare(a.month, "en")
  ).map(({metric, month, areas, claim, denom}) => `<div>
    <div class="note"><b>${metric} · ${regions.filter(g => areas.has(g)).join(" + ")}</b>${esc(month)}</div>
    <strong>${fmtRate(denom > 0 ? claim / denom * 1e6 : null)} <small>DPPM</small></strong>
    <div class="note"><span>失效数　${fmtInt(claim)}</span><span>${volumeUnit(metric)}　${fmtInt(denom)}</span></div>
  </div>`).join("");
}

function renderModels() {
  const q = normalizeCode(modelQuery);
  modelRows = allPanels.filter(row =>
    (modelMetric === "ALL" || row.metric === modelMetric) && matchesScope(row, "model") &&
    (exactCode ? row.csot_model === modelQuery :
      !q || [row.csot_model, row.pn].some(v => normalizeCode(v).includes(q)))
  ).sort((a, b) => a.csot_model.localeCompare(b.csot_model, "en") ||
    a.metric.localeCompare(b.metric, "en") || b.claim - a.claim || b.denom - a.denom);
  const count = new Set(modelRows.map(r => r.csot_model)).size;
  $("modelCount").textContent = `${exactCode ? "精确匹配 · " : ""}${count} 款机种 · ${modelRows.length} 条记录`;
  $("modelTitle").textContent = count === 1 ? `华星机种 · ${modelRows[0].csot_model}` : "华星机种明细";
  $("modelSummary").hidden = count !== 1;
  $("modelSummary").innerHTML = count === 1 ? modelSummary(modelRows) : "";
  $("exportModels").disabled = !modelRows.length;
  const unit = modelMetric === "ALL" ? "volume / MM" : volumeUnit(modelMetric);
  const rows = modelRows.map(r => `<tr data-key="${keyFor(r)}">
    <td class="code">${modelButton(r.csot_model)}</td>
    <td class="pn left">${esc(r.pn)}</td><td class="tech left">${esc(r.tech)}</td>
    <td class="metric left"><b>${r.metric}</b></td><td class="month">${esc(fixedMonth(r.metric, r.geo2))}</td>
    <td class="area left">${business[r.segment]}　${r.geo2}</td><td class="model left">${esc(r.top_model)}</td>
    <td class="claim" data-label="失效数">${fmtInt(r.claim)}</td>
    <td class="volume" data-label="${volumeUnit(r.metric)}">${fmtInt(r.denom)}</td>
    <td class="rate" data-label="DPPM"><b>${fmtRate(r.dppm)}</b></td><td class="go">${jump(keyFor(r))}</td></tr>`);
  $("modelTable").innerHTML = table("华星机种明细",
    ["华星机种", ":料号 PN", ":技术", ":指标", "fix月", ":业务分区", ":主要整机型号", "失效数", unit, "DPPM", ""],
    rows, "未找到匹配的华星机种，请调整关键词或重置筛选");
  $("modelTable").scrollTop = 0;
}

function showTrendView(view) {
  const models = view === "models";
  markSwitch("trendView", "view", view);
  $("sliceView").hidden = models;
  $("modelView").hidden = !models;
  if (models) {
    if ($("modelSearch").value !== modelQuery) $("modelSearch").value = modelQuery;
    renderModels();
  } else {
    $("modelSearch").value = "";
    renderTrends();
  }
}

$("modelSearch").oninput = e => {
  modelQuery = e.target.value;
  exactCode = false;
  showTrendView("models");
};
function clearModelFilters() {
  modelQuery = "";
  exactCode = false;
  modelMetric = "ALL";
  markSwitch("modelMetricSwitch", "metric", modelMetric);
  for (const name of ["modelTech", "modelSeg", "modelGeo"]) $(name).value = "ALL";
}
$("resetModels").onclick = () => {
  clearModelFilters();
  showTrendView("models");
  $("modelSearch").focus();
};
$("exportModels").onclick = () => {
  const unit = modelMetric === "ALL" ? "volume / MM" : volumeUnit(modelMetric);
  const code = modelRows[0]?.csot_model;
  const oneCode = modelRows.every(r => r.csot_model === code);
  downloadCsv(`CSOT_${modelMetric}_${oneCode ? code : "Models"}`,
    [...contextHeaders, "华星机种", "料号 PN", "主要整机型号", "失效数", unit, "DPPM"],
    modelRows.map(r => [...contextValues(keyFor(r)), r.csot_model, r.pn, r.top_model, r.claim, r.denom, r.dppm]));
};

// Pareto and location breakdowns
let paretoMetric = "RA", paretoRows = [], plantMetric = "RA";

function renderPareto() {
  const only = $("fOnlyFail").value;
  const query = $("fSearch").value.trim().toUpperCase();
  paretoRows = drill[paretoMetric.toLowerCase() + "_pn"].filter(r => {
    if (!matchesScope(r, "f")) return false;
    if (only === "CLAIM" && !(r.claim > 0)) return false;
    if (only === "FAIL" && !r.exceeds_target) return false;
    return !query || [r.pn, r.csot_model, r.part_desc, r.top_model, r.top_series, r.top_plant]
      .some(value => String(value).toUpperCase().includes(query));
  });
  $("btnExportCsv").disabled = !paretoRows.length;
  const unit = volumeUnit(paretoMetric);
  const dates = new Set(paretoRows.map(r => fixedMonth(r.metric, r.geo2)));
  const claims = paretoRows.reduce((sum, r) => sum + r.claim, 0);
  const denom = paretoRows.reduce((sum, r) => sum + r.denom, 0);
  const summary = [`${paretoRows.length} 条记录`];
  if (dates.size === 1) {
    summary.push(...dates, `失效 ${fmtInt(claims)}`, `${unit} ${fmtInt(denom)}`,
      `DPPM ${fmtRate(denom ? claims / denom * 1e6 : null)}`);
  } else if (dates.size > 1) {
    summary.push(labelDates(paretoMetric));
  }
  $("paretoTableCount").textContent = summary.join("　·　");
  $("paretoLegend").innerHTML = legend([
    ["claim", "", "失效数"], ["over", "", "超标料号失效数"], ["share", "line", "累计占比"],
  ]);
  renderParetoChart($("chart-pareto"), paretoRows);
  $("paretoTableWrap").innerHTML = table("料号明细",
    ["料号 / 华星机种", ":技术", ":业务分区", ":主要整机型号", ":工厂", "失效数", unit, "DPPM", "目标", "超额失效"],
    paretoRows.map(r => `<tr>
      <td title="${esc(r.part_desc)}"><b>${esc(r.pn)}</b><small>${esc(r.csot_model || "—")}</small></td>
      <td class="left">${esc(r.tech)}</td><td class="left">${business[r.segment]} · ${r.geo2}</td>
      <td class="left">${esc(r.top_model)}</td><td class="left">${esc(dimName(r.top_plant))}</td>
      <td>${fmtInt(r.claim)}</td><td>${fmtInt(r.denom)}</td>
      <td class="${r.exceeds_target ? "num-bad" : ""}"><b>${fmtRate(r.dppm)}</b></td>
      <td>${fmtInt(r.target)}</td><td>${r.overclaim > 0 ? fmtRate(r.overclaim) : "—"}</td></tr>`),
    "没有符合当前筛选条件的料号");
  $("paretoTableWrap").scrollTop = 0;
}

$("btnExportCsv").onclick = () => downloadCsv(paretoMetric + "_Pareto",
  ["Metric","Tech","Segment","GEO2","PN","Part_Desc","Top_Model","Top_Series","Top_Plant",
   "Claim","Denom","DPPM","Target","Overclaim","CSOT_Model","Fixed_Month"],
  paretoRows.map(r => [r.metric, r.tech, r.segment, r.geo2, r.pn, r.part_desc, r.top_model, r.top_series,
    r.top_plant, r.claim, r.denom, r.dppm, r.target, r.overclaim, r.csot_model, fixedMonth(r.metric, r.geo2)]));

function renderPlantGeo() {
  const dim = name => DATA.plant_geo[plantMetric.toLowerCase() + "_" + name];
  const dimTable = (rows, title) => table(title,
    [title, "失效数", volumeUnit(plantMetric), "DPPM", "料号数"],
    rows.map(r => `<tr><td><b>${esc(dimName(r.name))}</b></td><td>${fmtInt(r.claim)}</td>
      <td>${fmtInt(r.denom)}</td><td>${fmtRate(r.dppm)}</td><td>${fmtInt(r.pns)}</td></tr>`));
  $("plantScope").innerHTML = `<span><b>LCD · ${plantMetric}</b>${esc(labelDates(plantMetric))}</span>`;
  renderHBarChart($("chart-plant"), dim("plant"), "工厂失效数与 DPPM", 12);
  renderHBarChart($("chart-geo"), dim("geo"), "大区失效数与 DPPM", 10);
  $("table-plant").innerHTML = dimTable(dim("plant"), "工厂");
  $("table-region").innerHTML = dimTable(dim("region"), "细分区域");
}

// Navigation and controls
let page = "overview";
function markSwitch(id, field, value) {
  for (const button of $(id).children) {
    button.setAttribute("aria-pressed", button.dataset[field] === value);
  }
}

function wireSwitch(id, field, onChange, initial) {
  if (initial) markSwitch(id, field, initial);
  $(id).onclick = event => {
    const button = event.target.closest("button");
    if (!button) return;
    const value = button.dataset[field];
    markSwitch(id, field, value);
    onChange(value);
  };
}

function redrawCharts() {
  if (page === "overview") renderMixCharts();
  if (page === "trends" && !$("sliceView").hidden) drawTrendCharts();
  if (page === "pareto") renderParetoChart($("chart-pareto"), paretoRows);
  if (page === "plantgeo") renderPlantGeo();
}

function navigate(name, key) {
  page = name;
  hideTip();
  for (const btn of $("navTabs").children) {
    const active = btn.dataset.tab === page;
    $("tab-" + btn.dataset.tab).hidden = !active;
    if (active) btn.setAttribute("aria-current", "page");
    else btn.removeAttribute("aria-current");
  }
  window.scrollTo(0, 0);
  if (page === "trends") {
    if (key) selectedKey = key;
    showTrendView(!key && !$("modelView").hidden ? "models" : "slices");
    if (key) selectCard(key);
  } else if (page === "pareto") {
    renderPareto();
  } else {
    redrawCharts();
  }
}

$("navTabs").onclick = e => {
  const button = e.target.closest("button");
  if (button) navigate(button.dataset.tab);
};
document.querySelector("main").addEventListener("click", e => {
  const model = e.target.closest("[data-model]");
  if (model) {
    if (!model.closest("#modelTable")) clearModelFilters();
    modelQuery = model.dataset.model;
    exactCode = true;
    $("modelView").hidden = false;
    navigate("trends");
    $("modelSearch").focus();
    return;
  }
  const row = e.target.closest("tr[data-key]");
  if (row?.closest("#alerts") && $("alertDetail").offsetHeight && !e.target.closest(".jump")) {
    previewAlert(row);
    return;
  }
  if (row && (e.target.closest(".jump") || !window.getSelection().toString())) navigate("trends", row.dataset.key);
});
wireSwitch("matrixTechSwitch", "tech", renderMatrix);
wireSwitch("trendView", "view", showTrendView);
wireSwitch("trendTechSwitch", "tech", value => changeDimension(0, value));
wireSwitch("trendMetricSwitch", "metric", value => changeDimension(1, value));
wireSwitch("modelMetricSwitch", "metric", value => { modelMetric = value; renderModels(); });
wireSwitch("paretoMetricSwitch", "metric", value => { paretoMetric = value; renderPareto(); }, paretoMetric);
wireSwitch("pgMetricSwitch", "metric", value => { plantMetric = value; renderPlantGeo(); }, plantMetric);
for (const id of ["modelTech", "modelSeg", "modelGeo"]) $(id).onchange = renderModels;
for (const id of ["fTech", "fSeg", "fGeo", "fOnlyFail"]) $(id).onchange = renderPareto;
$("fSearch").oninput = renderPareto;
$("definitions").onclick = () => $("guide").showModal();
$("closeGuide").onclick = () => $("guide").close();
$("guide").onclick = e => {
  if (e.target === $("guide")) $("guide").close();
};
let frame;
window.addEventListener("resize", () => {
  cancelAnimationFrame(frame);
  frame = requestAnimationFrame(redrawCharts);
});
window.addEventListener("scroll", hideTip, {passive: true, capture: true});
$("reportMonth").textContent = `${meta.report_month.slice(0, 4)} 年 ${Number(meta.report_month.slice(4))} 月`;
renderOverview();
document.fonts.ready.then(redrawCharts);
