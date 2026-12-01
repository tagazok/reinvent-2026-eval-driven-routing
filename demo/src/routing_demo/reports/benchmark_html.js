/* Inlined by benchmark_html.py into docs/benchmark/index.html. The page does not load this file. */
const MINUS = "\u2212";
const PT_OPTIONS = [
  { value: "goldL50", label: "Gold L50" },
  { value: "goldL80", label: "Gold L80 = L86" },
  { value: "judgeL50", label: "Judge L50" },
  { value: "judgeL86", label: "Judge L86" },
];
const L50 = Number(DATA.lambdas.L50).toFixed(1);
const L80 = Number(DATA.lambdas.L80).toFixed(2);
const PT_LONG = {
  goldL50: "v3 gold L50 (\u03bb = " + L50 + ")",
  goldL80: "v3 gold L80 = L86 (\u03bb = " + L80 + ")",
  judgeL50: "v3 judge-only L50 (\u03bb = " + L50 + ")",
  judgeL86: "v3 judge-only L86 (\u03bb = \u221e)",
};
let pt = "goldL50";

function sg(x, d = 1) {
  const s = Math.abs(x).toFixed(d);
  if (Number(s) === 0) return (0).toFixed(d);
  return (x > 0 ? "+" : MINUS) + s;
}
function num(x, d = 1) {
  const s = Math.abs(x).toFixed(d);
  if (Number(s) === 0) return (0).toFixed(d);
  return (x < 0 ? MINUS : "") + s;
}
function pct(x, d = 1) { return sg(x, d) + "%"; }
function ciPp(lo, hi) { return "[" + sg(lo) + ", " + sg(hi) + "]"; }
function ciPct(lo, hi) { return "[" + pct(lo) + ", " + pct(hi) + "]"; }
function usd(x) { return x < 0.1 ? "$" + x.toFixed(4) : "$" + x.toFixed(2); }
function sec(x) { return (x < 10 ? x.toFixed(2) : x.toFixed(1)) + " s"; }
function savedPer1000(base, routed, n) {
  const v = (base - routed) / n * 1000;
  return (v >= 0 ? "+" : MINUS) + "$" + Math.abs(v).toFixed(2);
}
function exchange(dpp, dcost) {
  const a = Number(dpp.toFixed(1));
  const c = Number(dcost.toFixed(1));
  return a < 0 && c < 0 ? ((-c) / (-a)).toFixed(1) + "% / pp" : "n/a";
}
function mixStr(m) { return m[0] + " / " + m[1] + " / " + m[2]; }
function esc(s) {
  return String(s).replace(/[&<>]/g, (c) => (c === "&" ? "&amp;" : c === "<" ? "&lt;" : "&gt;"));
}
function P(d) { return d.points[pt]; }

function ticks(min, max, count = 5) {
  const span = max - min || 1;
  const raw = span / count;
  const mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const norm = raw / mag;
  const step = (norm < 1.5 ? 1 : norm < 3 ? 2 : norm < 7 ? 5 : 10) * mag;
  const out = [];
  for (let t = Math.ceil(min / step) * step; t <= max + 1e-9; t += step) out.push(Math.round(t / step) * step);
  return out;
}

function table(cols, rows, align) {
  const th = cols.map((c, i) => `<th class="${align[i]}">${esc(c)}</th>`).join("");
  const tb = rows.map((r) => "<tr>" + r.map((cell, i) => {
    const text = cell && typeof cell === "object" ? esc(cell.text) : esc(cell);
    const extra = cell && typeof cell === "object" && cell.cls ? " " + cell.cls : "";
    return `<td class="${align[i]}${extra}">${text}</td>`;
  }).join("") + "</tr>").join("");
  return `<div class="table-wrap"><table><thead><tr>${th}</tr></thead><tbody>${tb}</tbody></table></div>`;
}

function ciBars(rows, axis, unit) {
  const W = 560, padL = 104, padR = 64, padT = 6, padB = 38, rowH = 28;
  const H = padT + rows.length * rowH + padB;
  const plotW = W - padL - padR;
  let lo = Math.min(0, ...rows.map((r) => r.lo));
  let hi = Math.max(0, ...rows.map((r) => r.hi));
  const pad = (hi - lo || 1) * 0.05;
  lo -= pad; hi += pad;
  const X = (v) => padL + ((v - lo) / (hi - lo)) * plotW;
  let svg = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(axis)}">`;
  ticks(lo, hi).forEach((t) => {
    svg += `<line x1="${X(t)}" x2="${X(t)}" y1="${padT}" y2="${H - padB}" stroke="var(--line)"/>`;
    svg += `<text x="${X(t)}" y="${H - padB + 14}" text-anchor="middle" fill="var(--faint)" font-size="12">${num(t, 0)}</text>`;
  });
  svg += `<line x1="${X(0)}" x2="${X(0)}" y1="${padT}" y2="${H - padB}" stroke="var(--line-strong)"/>`;
  rows.forEach((r, i) => {
    const y = padT + i * rowH + rowH / 2;
    const x0 = Math.min(X(0), X(r.v));
    svg += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" fill="var(--text)" font-size="12">${esc(r.label)}</text>`;
    svg += `<rect x="${x0}" y="${y - 6}" width="${Math.max(Math.abs(X(r.v) - X(0)), 1)}" height="12" fill="var(--gold)"/>`;
    svg += `<line x1="${X(r.lo)}" x2="${X(r.hi)}" y1="${y}" y2="${y}" stroke="var(--muted)" stroke-width="1.5"/>`;
    svg += `<line x1="${X(r.lo)}" x2="${X(r.lo)}" y1="${y - 5}" y2="${y + 5}" stroke="var(--muted)" stroke-width="1.5"/>`;
    svg += `<line x1="${X(r.hi)}" x2="${X(r.hi)}" y1="${y - 5}" y2="${y + 5}" stroke="var(--muted)" stroke-width="1.5"/>`;
    svg += `<text x="${padL + plotW + 8}" y="${y + 4}" fill="var(--text)" font-size="12">${sg(r.v) + unit}</text>`;
  });
  svg += `<text x="${padL + plotW / 2}" y="${H - 4}" text-anchor="middle" fill="var(--faint)" font-size="11">${esc(axis)}</text></svg>`;
  return svg;
}

function diffScatter(rows, xLabel, yLabel) {
  const W = 560, H = 380, padL = 56, padR = 24, padT = 14, padB = 50;
  const plotW = W - padL - padR, plotH = H - padT - padB;
  let x0 = Math.min(0, ...rows.map((r) => r.xLo));
  let x1 = Math.max(0, ...rows.map((r) => r.xHi));
  let y0 = Math.min(0, ...rows.map((r) => r.yLo));
  let y1 = Math.max(0, ...rows.map((r) => r.yHi));
  const px = (x1 - x0 || 1) * 0.06, py = (y1 - y0 || 1) * 0.08;
  x0 -= px; x1 += px; y0 -= py; y1 += py;
  const X = (v) => padL + ((v - x0) / (x1 - x0)) * plotW;
  const Y = (v) => padT + ((y1 - v) / (y1 - y0)) * plotH;
  let svg = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(yLabel + " vs " + xLabel)}">`;
  svg += `<rect x="${X(x0)}" y="${Y(0)}" width="${Math.max(X(0) - X(x0), 0)}" height="${Math.max(Y(y0) - Y(0), 0)}" fill="var(--shade)"/>`;
  ticks(x0, x1).forEach((t) => {
    svg += `<line x1="${X(t)}" x2="${X(t)}" y1="${padT}" y2="${padT + plotH}" stroke="var(--line)"/>`;
    svg += `<text x="${X(t)}" y="${padT + plotH + 14}" text-anchor="middle" fill="var(--faint)" font-size="12">${num(t, 0)}</text>`;
  });
  ticks(y0, y1).forEach((t) => {
    svg += `<line x1="${padL}" x2="${padL + plotW}" y1="${Y(t)}" y2="${Y(t)}" stroke="var(--line)"/>`;
    svg += `<text x="${padL - 6}" y="${Y(t) + 4}" text-anchor="end" fill="var(--faint)" font-size="12">${num(t, 0)}</text>`;
  });
  svg += `<line x1="${X(0)}" x2="${X(0)}" y1="${padT}" y2="${padT + plotH}" stroke="var(--line-strong)"/>`;
  svg += `<line x1="${padL}" x2="${padL + plotW}" y1="${Y(0)}" y2="${Y(0)}" stroke="var(--line-strong)"/>`;
  rows.forEach((r) => {
    svg += `<line x1="${X(r.xLo)}" x2="${X(r.xHi)}" y1="${Y(r.y)}" y2="${Y(r.y)}" stroke="var(--gold)" stroke-opacity="0.5"/>`;
    svg += `<line x1="${X(r.x)}" x2="${X(r.x)}" y1="${Y(r.yLo)}" y2="${Y(r.yHi)}" stroke="var(--gold)" stroke-opacity="0.5"/>`;
    svg += `<circle cx="${X(r.x)}" cy="${Y(r.y)}" r="4.5" fill="var(--gold)"/>`;
    svg += `<text x="${X(r.x) + 7}" y="${Y(r.y) - 6}" fill="var(--text)" font-size="12">${esc(r.label)}</text>`;
  });
  svg += `<text x="${padL + plotW / 2}" y="${H - 6}" text-anchor="middle" fill="var(--faint)" font-size="11">${esc(xLabel)}</text>`;
  svg += `<text x="14" y="${padT + plotH / 2}" text-anchor="middle" transform="rotate(-90 14 ${padT + plotH / 2})" fill="var(--faint)" font-size="11">${esc(yLabel)}</text></svg>`;
  return svg;
}

function journey() {
  const W = 720, H = 420, padL = 56, padR = 28, padT = 16, padB = 52;
  const plotW = W - padL - padR, plotH = H - padT - padB;
  const xMax = 75, yMax = 9;
  const X = (v) => padL + (v / xMax) * plotW;
  const Y = (v) => padT + (v / yMax) * plotH;
  const byKey = Object.fromEntries(DATA.agg.map((a) => [a.key, a]));
  const series = [
    { color: "var(--gold)", dash: false, line: true, pts: [
      { key: "gold.L80", l: "L80 = L86" }, { key: "gold.L70", l: "L70" },
      { key: "gold.L60", l: "L60" }, { key: "gold.L50", l: "L50" },
    ]},
    { color: "var(--judge)", dash: true, line: true, pts: [
      { key: "judge.L86", l: "J86" }, { key: "judge.L80", l: "J80" },
      { key: "judge.L70", l: "J70", end: true }, { key: "judge.L60", l: "J60", end: true },
      { key: "judge.L50", l: "J50" },
    ]},
    { color: "var(--v12)", dash: false, line: false, pts: [
      { key: "v1", l: "v1" }, { key: "v2", l: "v2" },
    ]},
    { color: "var(--ref)", dash: false, line: false, pts: [
      { key: "sonnet", l: "Always-Sonnet", end: true },
    ]},
  ];
  let svg = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Points below Opus vs cost saved, v1, v2 and v3">`;
  [0, 10, 20, 30, 40, 50, 60, 70].forEach((t) => {
    svg += `<line x1="${X(t)}" x2="${X(t)}" y1="${padT}" y2="${padT + plotH}" stroke="var(--line)"/>`;
    svg += `<text x="${X(t)}" y="${padT + plotH + 14}" text-anchor="middle" fill="var(--faint)" font-size="12">${t}%</text>`;
  });
  [0, 1, 2, 3, 4, 5, 6, 7, 8, 9].forEach((t) => {
    svg += `<line x1="${padL}" x2="${padL + plotW}" y1="${Y(t)}" y2="${Y(t)}" stroke="var(--line)"/>`;
    svg += `<text x="${padL - 6}" y="${Y(t) + 4}" text-anchor="end" fill="var(--faint)" font-size="12">${t}</text>`;
  });
  series.forEach((s) => {
    const xy = s.pts.map((p) => {
      const a = byKey[p.key];
      return { ...p, x: Number(a.oSaved.toFixed(1)), y: Number(a.oUp.toFixed(1)) };
    });
    if (s.line) {
      const dash = s.dash ? ' stroke-dasharray="6 4"' : "";
      svg += `<polyline points="${xy.map((p) => X(p.x) + "," + Y(p.y)).join(" ")}" fill="none" stroke="${s.color}" stroke-width="2"${dash}/>`;
    }
    xy.forEach((p) => {
      svg += `<circle cx="${X(p.x)}" cy="${Y(p.y)}" r="5" fill="${s.color}"/>`;
      svg += `<text x="${X(p.x) + (p.end ? -9 : 9)}" y="${Y(p.y) - 7}" text-anchor="${p.end ? "end" : "start"}" fill="var(--text)" font-size="12">${esc(p.l)}</text>`;
    });
  });
  svg += `<text x="${padL + plotW / 2}" y="${H - 6}" text-anchor="middle" fill="var(--faint)" font-size="11">cost saved vs always-Opus (held-out answer cost, all nine datasets)</text>`;
  svg += `<text x="14" y="${padT + plotH / 2}" text-anchor="middle" transform="rotate(-90 14 ${padT + plotH / 2})" fill="var(--faint)" font-size="11">points below always-Opus (mean of nine)</text></svg>`;
  return svg;
}

function columnSeries() {
  const labels = DATA.datasets.map((d) => d.name);
  const routed = PT_LONG[pt];
  const series = [
    { name: "Luna", color: "var(--luna)", values: DATA.datasets.map((d) => d.arms.luna.pr * 100) },
    { name: "Sonnet", color: "var(--sonnet)", values: DATA.datasets.map((d) => d.arms.sonnet.pr * 100) },
    { name: "Opus", color: "var(--opus)", values: DATA.datasets.map((d) => d.arms.opus.pr * 100) },
    { name: routed, color: pt.startsWith("judge") ? "var(--judge)" : "var(--gold)", values: DATA.datasets.map((d) => P(d).pr * 100) },
  ];
  const W = 760, H = 360, padL = 40, padR = 12, padT = 16, padB = 92;
  const plotW = W - padL - padR, plotH = H - padT - padB;
  const ceiling = 100;
  const Y = (v) => padT + (1 - v / ceiling) * plotH;
  const group = plotW / labels.length;
  const barW = Math.min(14, (group - 8) / series.length);
  let svg = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Pass rates">`;
  [0, 20, 40, 60, 80, 100].forEach((t) => {
    svg += `<line x1="${padL}" x2="${padL + plotW}" y1="${Y(t)}" y2="${Y(t)}" stroke="var(--line)"/>`;
    svg += `<text x="${padL - 6}" y="${Y(t) + 4}" text-anchor="end" fill="var(--faint)" font-size="11">${t}</text>`;
  });
  labels.forEach((label, i) => {
    const gx = padL + i * group + 6;
    series.forEach((s, k) => {
      const v = s.values[i];
      const x = gx + k * barW;
      svg += `<rect x="${x}" y="${Y(v)}" width="${barW - 1}" height="${Math.max(Y(0) - Y(v), 0)}" fill="${s.color}"/>`;
    });
    const lx = gx + (series.length * barW) / 2;
    svg += `<text x="${lx}" y="${padT + plotH + 12}" text-anchor="end" fill="var(--text)" font-size="11" transform="rotate(-45 ${lx} ${padT + plotH + 12})">${esc(label)}</text>`;
  });
  svg += "</svg>";
  const legend = series.map((s) => `<span><i class="swatch" style="background:${s.color}"></i>${esc(s.name)}</span>`).join("");
  return svg + `<div class="legend">${legend}</div>`;
}

function stacked(bars) {
  const colors = ["var(--luna)", "var(--sonnet)", "var(--opus)"];
  const names = ["Luna", "Sonnet", "Opus"];
  const max = Math.max(...bars.map((b) => b.values.reduce((s, v) => s + v, 0)));
  let html = `<div class="legend">${names.map((n, i) => `<span><i class="swatch" style="background:${colors[i]}"></i>${n}</span>`).join("")}</div>`;
  html += `<svg class="chart" viewBox="0 0 720 ${bars.length * 28 + 8}" role="img" aria-label="Routing split">`;
  bars.forEach((b, i) => {
    const y = 8 + i * 28;
    let x = 132;
    const total = b.values.reduce((s, v) => s + v, 0) || 1;
    const width = 420 * (b.values.reduce((s, v) => s + v, 0) / max);
    b.values.forEach((v, k) => {
      const w = width * (v / total);
      if (w > 0) html += `<rect x="${x}" y="${y}" width="${w}" height="16" fill="${colors[k]}"/>`;
      x += w;
    });
    html += `<text x="124" y="${y + 12}" text-anchor="end" fill="var(--text)" font-size="12">${esc(b.label)}</text>`;
    html += `<text x="${132 + width + 8}" y="${y + 12}" fill="var(--muted)" font-size="12">${esc(b.display)}</text>`;
  });
  html += "</svg>";
  return html;
}

function diffRows(b) {
  return DATA.datasets.map((d) => {
    const q = P(d)[b];
    const base = b === "o" ? d.arms.opus.usd : d.arms.sonnet.usd;
    return [d.name, String(d.n), mixStr(P(d).mix), sg(q[0]), ciPp(q[1], q[2]), pct(q[3]), ciPct(q[4], q[5]), savedPer1000(base, P(d).usd, d.n), exchange(q[0], q[3])];
  });
}
const DIFF_COLS = ["Dataset", "n", "Mix L / S / O", "Acc. \u0394pp", "95% CI", "Cost \u0394%", "95% CI", "USD saved / 1,000 answers", "% cost saved per pp given up"];
const ENDS = ["start", "end", "end", "end", "end", "end", "end", "end", "end"];

function accRows(b) { return DATA.datasets.map((d) => ({ label: d.name, v: P(d)[b][0], lo: P(d)[b][1], hi: P(d)[b][2] })); }
function costRows(b) { return DATA.datasets.map((d) => ({ label: d.name, v: P(d)[b][3], lo: P(d)[b][4], hi: P(d)[b][5] })); }
function latRows(b) { return DATA.datasets.map((d) => ({ label: d.name, v: P(d)[b][6], lo: P(d)[b][7], hi: P(d)[b][8] })); }
function scRows(b) {
  return DATA.datasets.map((d) => {
    const q = P(d)[b];
    return { label: d.name, x: q[3], xLo: q[4], xHi: q[5], y: q[0], yLo: q[1], yHi: q[2] };
  });
}

function accTable() {
  const rows = DATA.datasets.map((d) => {
    const p = P(d);
    const wilson = p.pr * 100;
    const band = (wilson).toFixed(1) + "% (" + (p.w[0] * 100).toFixed(1) + "\u2013" + (p.w[1] * 100).toFixed(1) + ")";
    return [d.name, String(d.n), band, (d.arms.luna.pr * 100).toFixed(1) + "%", (d.arms.sonnet.pr * 100).toFixed(1) + "%", (d.arms.opus.pr * 100).toFixed(1) + "%", sg(p.s[0]), ciPp(p.s[1], p.s[2]), sg(p.o[0]), ciPp(p.o[1], p.o[2])];
  });
  return table(["Dataset", "n", "Routed (Wilson 95%)", "Luna", "Sonnet", "Opus", "\u0394pp vs Sonnet", "95% CI", "\u0394pp vs Opus", "95% CI"], rows, ["start", "end", "end", "end", "end", "end", "end", "end", "end", "end"]);
}
function costTable() {
  const rows = DATA.datasets.map((d) => {
    const p = P(d);
    return [d.name, String(d.n), usd(p.usd), usd(d.arms.luna.usd), usd(d.arms.sonnet.usd), usd(d.arms.opus.usd), pct(p.s[3]), pct(p.o[3]), savedPer1000(d.arms.opus.usd, p.usd, d.n)];
  });
  return table(["Dataset", "n", "Routed $", "Luna $", "Sonnet $", "Opus $", "\u0394% vs Sonnet", "\u0394% vs Opus", "USD saved / 1,000 vs Opus"], rows, ["start", "end", "end", "end", "end", "end", "end", "end", "end"]);
}
function latTable() {
  const rows = DATA.datasets.map((d) => {
    const p = P(d);
    return [d.name, sec(p.p50), sec(d.arms.sonnet.p50), sec(d.arms.opus.p50), sec(p.p95), sec(d.arms.sonnet.p95), sec(d.arms.opus.p95), pct(p.s[9]), pct(p.o[9])];
  });
  return table(["Dataset", "Routed p50", "Sonnet p50", "Opus p50", "Routed p95", "Sonnet p95", "Opus p95", "p95 \u0394% vs Sonnet", "p95 \u0394% vs Opus"], rows, ["start", "end", "end", "end", "end", "end", "end", "end", "end"]);
}
function routeTable() {
  const rows = DATA.datasets.map((d) => {
    const m = P(d).mix;
    return [d.name, String(d.n), String(m[0]), String(m[1]), String(m[2]), (100 * m[2] / d.n).toFixed(1) + "%"];
  });
  return table(["Dataset", "n", "To Luna", "To Sonnet", "To Opus", "Share to Opus"], rows, ["start", "end", "end", "end", "end", "end"]);
}

function mount(id, html) { document.getElementById(id).innerHTML = html; }

function render() {
  document.querySelectorAll("[data-pt]").forEach((b) => {
    b.setAttribute("aria-pressed", b.dataset.pt === pt ? "true" : "false");
  });
  document.querySelectorAll(".pt-long").forEach((el) => { el.textContent = PT_LONG[pt]; });
  mount("scatter-s", diffScatter(scRows("s"), "cost \u0394% vs Sonnet (negative = saved)", "accuracy \u0394pp vs Sonnet"));
  mount("scatter-o", diffScatter(scRows("o"), "cost \u0394% vs Opus (negative = saved)", "accuracy \u0394pp vs Opus"));
  mount("diff-s", table(DIFF_COLS, diffRows("s"), ENDS));
  mount("diff-o", table(DIFF_COLS, diffRows("o"), ENDS));
  mount("ci-acc-s", ciBars(accRows("s"), "accuracy \u0394pp vs Sonnet", ""));
  mount("ci-acc-o", ciBars(accRows("o"), "accuracy \u0394pp vs Opus", ""));
  mount("acc-table", accTable());
  mount("ci-cost-s", ciBars(costRows("s"), "cost \u0394% vs Sonnet", "%"));
  mount("ci-cost-o", ciBars(costRows("o"), "cost \u0394% vs Opus", "%"));
  mount("cost-table", costTable());
  mount("ci-lat-s", ciBars(latRows("s"), "median latency \u0394% vs Sonnet", "%"));
  mount("ci-lat-o", ciBars(latRows("o"), "median latency \u0394% vs Opus", "%"));
  mount("lat-table", latTable());
  mount("pass-chart", columnSeries());
  mount("route-chart", stacked(DATA.datasets.map((d) => ({ label: d.name, values: P(d).mix, display: mixStr(P(d).mix) }))));
  mount("route-table", routeTable());
}

function initialPoint() {
  const q = new URLSearchParams(location.search).get("point");
  const hash = (location.hash.match(/point=([A-Za-z0-9]+)/) || [])[1];
  const v = q || hash;
  return PT_OPTIONS.some((o) => o.value === v) ? v : "goldL50";
}

function setPoint(value) {
  if (!PT_OPTIONS.some((o) => o.value === value)) return;
  pt = value;
  render();
}

document.addEventListener("click", (event) => {
  const button = event.target.closest("[data-pt]");
  if (!button) return;
  setPoint(button.dataset.pt);
});
document.getElementById("theme").addEventListener("click", () => {
  const dark = document.documentElement.dataset.theme === "dark"
    || (!document.documentElement.dataset.theme && matchMedia("(prefers-color-scheme: dark)").matches);
  const next = dark ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("com322-theme", next); } catch (err) { /* file pages may block storage */ }
  document.getElementById("theme").textContent = next === "dark" ? "Light" : "Dark";
});
mount("journey", journey());
mount("agg-chart", stacked(DATA.mixTotals.map((m) => ({ label: m.label, values: m.values, display: mixStr(m.values) }))));
pt = initialPoint();
render();
const themeNow = document.documentElement.dataset.theme;
if (themeNow === "dark" || (!themeNow && matchMedia("(prefers-color-scheme: dark)").matches)) {
  document.getElementById("theme").textContent = "Light";
}
