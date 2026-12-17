const seriesColors = {
  lastVol: "#e0e0e0", thisVol: "#a6c8ff", lastRate: "#6f6f6f", thisRate: "#0f62fe",
  target: "#393939", over: "#da1e28", claim: "#0f62fe", share: "#262626",
};

function legend(items) {
  return items.map(([key, type, text]) =>
    `<span><i class="${type}" style="--series:${seriesColors[key]}"></i>${text}</span>`
  ).join("");
}

function trendLegend(unit, plots) {
  const items = [
    ["lastVol", "", `Y25 ${unit}`], ["thisVol", "", `Y26 ${unit}`],
    ["lastRate", "line", "Y25 DPPM"], ["thisRate", "line", "Y26 DPPM"],
  ];
  const targeted = plots.filter(s => Number.isFinite(s.target));
  if (targeted.length) items.push(["target", "dash", "目标"]);
  if (targeted.some(s => s.y26.dppm.some(v => Number.isFinite(v) && v > s.target))) {
    items.push(["over", "point", "超标"]);
  }
  return legend(items);
}

function hideTip() {
  $("tooltip").hidden = true;
}

function showTip(event, html) {
  const tip = $("tooltip");
  tip.innerHTML = html;
  tip.hidden = false;
  const gap = 14;
  let x = event.clientX + gap;
  let y = event.clientY + gap;
  if (x + tip.offsetWidth + 8 > innerWidth) x = event.clientX - tip.offsetWidth - gap;
  if (y + tip.offsetHeight + 8 > innerHeight) y = event.clientY - tip.offsetHeight - gap;
  tip.style.left = Math.max(x, 8) + "px";
  tip.style.top = Math.max(y, 8) + "px";
}

function bindTips(container, makeTip) {
  container.querySelectorAll("[data-idx]").forEach(hit => {
    hit.addEventListener("pointermove", e => showTip(e, makeTip(Number(hit.dataset.idx))));
    hit.addEventListener("pointerleave", hideTip);
  });
}

function plotWidth(container) {
  const style = getComputedStyle(container);
  return Math.max(308, container.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight));
}

function svgStart(width, height, title) {
  return `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(title)}">`;
}

function axisTop(values, ticks = 4) {
  const step = Math.max(1, ...values.filter(Number.isFinite)) * 1.12 / ticks;
  const magnitude = 10 ** Math.floor(Math.log10(step));
  const nice = [1, 1.25, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find(v => v * magnitude >= step);
  return Math.max(ticks, Math.ceil(nice * magnitude) * ticks);
}

function shortNumber(n) {
  if (n >= 1e6) return Number((n / 1e6).toFixed(2)) + "M";
  if (n >= 1000) return Number((n / 1000).toFixed(1)) + "K";
  return fmtInt(n);
}

// Preserve the last and peak values first when the chart is too narrow for every label.
function rateLabels(points) {
  const chosen = [];
  const last = points.at(-1);
  points.sort((a, b) => Number(b === last) - Number(a === last) || b.value - a.value);
  for (const p of points) {
    const overlaps = chosen.some(q => Math.abs(p.x - q.x) < (p.text.length + q.text.length) * 3.7 + 3
      && Math.abs(p.y - q.y) < 15);
    if (!overlaps) chosen.push(p);
  }
  return chosen.map(p => `<text class="value-label${p.over ? " over" : ""}" text-anchor="middle" x="${p.x}" y="${p.y}">${p.text}</text>`).join("");
}

function renderComboChart(container, series, title, compact = false) {
  const {y25, y26, metric, months, target} = series;
  const height = compact ? (matchMedia("(min-width: 1120px) and (max-height: 800px)").matches ? 156 : 176) : 234;
  const vol = [...y25.vol, ...y26.vol];
  const rates = [...y25.dppm, ...y26.dppm];
  if (!vol.some(v => v > 0) && !rates.some(Number.isFinite)) {
    container.innerHTML = `<div class="empty" style="height:${height}px">暂无月度数据</div>`;
    return;
  }
  const width = plotWidth(container);
  const maxD = axisTop([...rates, target]), maxV = axisTop(vol);
  const margin = max => 8 + Math.max(4, ...[1, 2, 3, 4].map(i => shortNumber(max * i / 4).length)) * 7;
  const l = margin(maxD), r = width - margin(maxV), top = 27, bottom = height - 26;
  const slot = (r - l) / months.length, barW = Math.min(18, slot * .32);
  const x = i => l + (i + .5) * slot;
  const y = (v, base) => bottom - (bottom - top) * v / base;
  const c = seriesColors;
  let svg = svgStart(width, height, title + " 月度趋势");
  svg += `<text x="${l}" y="13">DPPM</text><text x="${r}" y="13" text-anchor="end">${volumeUnit(metric)}</text>`;
  for (let tick = 0; tick <= 4; tick++) {
    const yy = y(tick, 4);
    svg += `<line x1="${l}" x2="${r}" y1="${yy}" y2="${yy}" class="tick"/>
      <text x="${l - 6}" y="${yy + 4}" text-anchor="end">${shortNumber(maxD * tick / 4)}</text>
      <text x="${r + 6}" y="${yy + 4}">${shortNumber(maxV * tick / 4)}</text>`;
  }
  months.forEach((month, i) => {
    for (const [v, offset, color] of [[y25.vol[i], -barW - .75, c.lastVol], [y26.vol[i], .75, c.thisVol]]) {
      if (!(v > 0)) continue;
      const yy = y(v, maxV);
      svg += `<rect x="${x(i) + offset}" y="${yy}" width="${barW}" height="${bottom - yy}" fill="${color}"/>`;
    }
    const label = slot < 27 ? monthNumber(month) : month;
    svg += `<text text-anchor="middle" x="${x(i)}" y="${bottom + 17}">${esc(label)}</text>`;
  });
  if (Number.isFinite(target)) {
    const yy = y(target, maxD);
    svg += `<line x1="${l}" y1="${yy}" x2="${r}" y2="${yy}" stroke="${c.target}" stroke-dasharray="5 4" stroke-width="1.3"/>`;
  }
  const labels = [];
  for (const [values, color, isCurrent] of [[y25.dppm, c.lastRate, false], [y26.dppm, c.thisRate, true]]) {
    let path = "", dots = "";
    values.forEach((v, i) => {
      if (!Number.isFinite(v)) return;
      const cx = x(i), cy = y(v, maxD);
      path += `${Number.isFinite(values[i - 1]) ? "L" : "M"}${cx} ${cy} `;
      const over = isCurrent && Number.isFinite(target) && v > target;
      dots += `<circle cx="${cx}" cy="${cy}" r="${isCurrent ? 3.7 : 2.4}" fill="${over ? c.over : color}" stroke="white" stroke-width="1"/>`;
      if (isCurrent) labels.push({x: cx, y: cy - 8, text: String(Math.round(v)), value: v, over});
    });
    if (path) svg += `<path d="${path}" fill="none" stroke="${color}" stroke-linejoin="round" stroke-width="${isCurrent ? 2.4 : 1.6}"/>${dots}`;
  }
  svg += rateLabels(labels);
  months.forEach((_, i) => {
    svg += `<rect class="hover-slot" data-idx="${i}" x="${l + slot * i}" y="${top}" width="${slot}" height="${bottom - top}" fill="transparent"/>`;
  });
  container.innerHTML = svg + "</svg>";
  bindTips(container, i => {
    const details = [["Y26", y26], ["Y25", y25]].map(([year, d]) =>
      `${year}　${fmtRate(d.dppm[i])} DPPM · <span class="tip-claim">失效 ${fmtInt(d.claim[i])}</span> · <span class="tip-volume">${volumeUnit(metric)} ${fmtInt(d.vol[i])}</span>`
    );
    return `<strong>${esc(title)} · ${esc(months[i])}</strong>${details.join("<br>")}<br>目标　${fmtInt(target)} DPPM`;
  });
}

function renderParetoChart(container, rows) {
  const top = rows.filter(r => r.claim > 0).slice(0, 15);
  if (!top.length) {
    container.innerHTML = '<div class="empty">当前筛选条件下没有失效记录</div>';
    return;
  }
  const total = rows.reduce((sum, r) => sum + r.claim, 0);
  const width = Math.max(plotWidth(container), 760, top.length * 74 + 110);
  container.style.setProperty("--plot-width", width + "px");
  const height = 292, base = 211, left = 48, right = width - 52, h = base - 16;
  const slot = (right - left) / top.length, bar = Math.min(44, slot * .6);
  const maxC = axisTop(top.map(r => r.claim));
  const c = seriesColors;
  let svg = svgStart(width, height, "失效数与累计占比");
  for (let i = 0; i <= 4; i++) {
    const y = base - i * h / 4;
    svg += `<line class="tick" x1="${left}" x2="${right}" y1="${y}" y2="${y}"/>
      <text x="${left - 8}" y="${y + 4}" text-anchor="end">${maxC * i / 4}</text>
      <text x="${right + 8}" y="${y + 4}">${i * 25}%</text>`;
  }
  let sum = 0, points = "", markers = "", hits = "";
  const cumulative = [];
  top.forEach((row, i) => {
    sum += row.claim;
    cumulative.push(sum / total);
    const x = left + slot * (i + .5), bh = row.claim / maxC * h, y = base - sum / total * h;
    const color = row.exceeds_target ? c.over : c.claim;
    let labelY = base - bh - 6;
    if (Math.abs(labelY - y) < 18) labelY = Math.max(11, y - 10);
    svg += `<rect x="${x - bar / 2}" y="${base - bh}" width="${bar}" height="${bh}" fill="${color}"/>
      <text x="${x}" y="${labelY}" class="value-label${row.exceeds_target ? " over" : ""}" text-anchor="middle">${fmtInt(row.claim)}</text>
      <text transform="translate(${x - 2} ${base + 16}) rotate(-30)" text-anchor="end">${esc(row.pn)}</text>`;
    points += `${x},${y} `;
    markers += `<circle cx="${x}" cy="${y}" r="4" fill="${c.share}" stroke="white" stroke-width="1.5"/>`;
    hits += `<rect data-idx="${i}" class="hover-slot" x="${x - slot / 2}" y="8" width="${slot}" height="${base}" fill="transparent"/>`;
  });
  container.innerHTML = svg + `<polyline fill="none" stroke="${c.share}" stroke-width="2.4" points="${points}"/>${markers}${hits}</svg>`;
  bindTips(container, i => {
    const r = top[i];
    return `<strong>${esc(r.pn)} · ${esc(r.tech)} · ${business[r.segment]} ${r.geo2}</strong>
      ${esc(r.part_desc)}<br>整机型号　${esc(r.top_model)}<br>失效　${fmtInt(r.claim)}　累计占比　${(cumulative[i] * 100).toFixed(1)}%
      <br>${volumeUnit(r.metric)}　${fmtInt(r.denom)}　DPPM　${fmtRate(r.dppm)}　目标　${fmtInt(r.target)}`;
  });
}

function renderHBarChart(container, items, title, limit) {
  const rows = items.filter(r => r.claim > 0 || r.denom > 0).slice(0, limit);
  if (!rows.length) {
    container.innerHTML = '<div class="empty">暂无数据</div>';
    return;
  }
  const max = Math.max(1, ...rows.map(r => r.claim)), width = plotWidth(container);
  const left = 90, right = width - 116, spacing = 28;
  let svg = svgStart(width, rows.length * spacing, title);
  rows.forEach((r, i) => {
    const y = i * spacing + 14, w = r.claim / max * (right - left);
    svg += `<text x="${left - 8}" y="${y + 4}" text-anchor="end">${esc(dimName(r.name))}</text>
      <rect x="${left}" y="${y - 6}" width="${right - left}" height="12" fill="#f4f4f4"/>
      <rect x="${left}" y="${y - 6}" width="${w}" height="12" fill="${seriesColors.claim}"/>
      <text x="${width - 70}" y="${y + 4}" text-anchor="end" class="value-label">${fmtInt(r.claim)}</text>
      <text x="${width - 2}" y="${y + 4}" text-anchor="end">${fmtRate(r.dppm)}</text>`;
  });
  container.innerHTML = svg + "</svg>";
}
