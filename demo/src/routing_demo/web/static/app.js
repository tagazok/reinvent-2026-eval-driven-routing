"use strict";
const ARMS = ["luna", "sonnet", "opus"];
const NAME = { luna: "GPT-6 Luna", sonnet: "Claude Sonnet 5.5", opus: "Claude Opus 5.5" };
const SHORT = { luna: "Luna", sonnet: "Sonnet", opus: "Opus" };
const ROLE = { luna: "Small and cheap. No extended reasoning.", sonnet: "Mid tier. Medium reasoning effort.", opus: "Strongest tested. Medium reasoning effort." };
const COLOR = { luna: "var(--luna)", sonnet: "var(--sonnet)", opus: "var(--opus)", routed: "var(--routed)" };
const POINTS = ["L50", "L60", "L70", "L80", "L86"];

const TOKEN = (document.querySelector("meta[name=demo-token]") || {}).content || "";
const VCOLOR = { static: "var(--c-static)", v1: "var(--c-v1)", v2: "var(--c-v2)", v3: "var(--routed)" };
const RTS = ["static", "v1", "v2", "v3", "v4"];
const S = { mode: "recorded", deciderPref: "live", keepId: null, live: null, liveRes: {}, ov: null, vers: [], cmp: {}, curve: {}, tab: "router", router: "v3", source: "gold", point: "L50", ds: "banking77", cmpds: "pooled", data: null, seq: [], k: 0, timer: null, filter: "all" };
const ver = (id) => S.vers.find((v) => v.id === id) || { id, label: id, what: "", how: "", scope: "", artefacts: [], available: true };
const isV3 = () => S.router === "v3";
const usedAns = (it) => it.routed_run || it.answers[it.chosen];  // v1: the answer from the recorded routed run
function cur() {
  if (isV3()) { const c = S.cmp[S.source].versions.v3.points[S.point]; return { rows: c.rows, pooled: c.pooled, lambda: c.lambda }; }
  const v = S.cmp[S.source].versions[S.router]; return { rows: v.rows, pooled: v.pooled, lambda: null };
}

const $ = (id) => document.getElementById(id);
function h(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === "class") e.className = v; else if (k === "style") e.style.cssText = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v);
  }
  for (const c of kids.flat()) if (c != null) e.append(c.nodeType ? c : document.createTextNode(String(c)));
  return e;
}
const pct = (x, d = 1) => (100 * x).toFixed(d) + "%";
const usd = (x) => (x >= 0.995 ? "$" + x.toFixed(2) : x >= 0.01 ? "$" + x.toFixed(3) : "$" + x.toFixed(5));
const ms = (x) => (x >= 1000 ? (x / 1000).toFixed(2) + " s" : Math.round(x) + " ms");
const sgn = (x, d = 1) => (x > 0 ? "+" : x < 0 ? "−" : "") + Math.abs(x).toFixed(d);
const lamText = (l) => (l == null ? "∞" : "$" + (+l).toFixed(2));
async function post(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json", "X-Demo-Token": TOKEN }, body: JSON.stringify(body || {}) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}
async function api(path) {
  const r = await fetch(path);
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || r.statusText);
  return r.json();
}

/* ---------------------------------------------------------------- boot */
function readHash() {
  const p = new URLSearchParams(location.hash.replace(/^#/, ""));
  const ok = (k, allowed) => (p.has(k) && allowed.includes(p.get(k)) ? p.get(k) : null);
  const dsIds = S.ov.datasets.map((d) => d.id);
  S.tab = ok("tab", ["router", "compare"]) || "router";
  S.router = ok("router", RTS.filter((r) => ver(r).available)) || "v3";
  S.source = ok("source", ["gold", "judge"]) || "gold";
  S.point = ok("point", POINTS) || "L50";
  S.ds = ok("ds", dsIds) || "banking77";
  S.cmpds = ok("cmpds", ["pooled", ...dsIds]) || "pooled";
  if (!S.hashRead) {  // startup choices from the launcher (routing-demo web): the page opens configured, everything stays changeable
    S.hashRead = true;
    S.mode = ok("mode", ["recorded", "live"]) || "recorded";
    S.deciderPref = ok("decider", ["recorded", "live"]) || "live";
  }
}
function writeHash() {
  const p = new URLSearchParams({ tab: S.tab, router: S.router });
  if (isV3() || S.tab === "compare") p.set("source", S.source);
  if (isV3()) p.set("point", S.point);
  p.set("ds", S.ds);
  if (S.tab === "compare") p.set("cmpds", S.cmpds);
  history.replaceState(null, "", "#" + p.toString());
}
async function boot() {
  try {
    [S.ov, S.vers] = await Promise.all([api("/api/overview"), api("/api/versions").then((x) => x.versions)]);
    for (const s of ["gold", "judge"]) { S.cmp[s] = await api("/api/compare?source=" + s); S.curve[s] = S.cmp[s].versions.v3.points; }
  } catch (e) {
    $("badges").replaceChildren(h("span", { class: "badge" }, "Could not load data: " + e.message));
    return;
  }
  const ov = S.ov;
  readHash();
  $("badges").replaceChildren(
    h("span", { class: "badge" }, h("b", {}, ov.n_items.toLocaleString()), " held-out requests, 9 datasets"),
    h("span", { class: "badge" }, "Routers ", h("b", {}, "static · v1 · v2 · v3"), " · each frozen before its held-out read"),
    h("span", { class: "badge" }, "v1, v2, v3 ", h("b", {}, "checked against committed result files"), " at startup; static is computed"),
  );
  renderModels(); renderTicks(); wireControls(); fillDatasetSelect(); wireLive(); wireCustom(); wireTabs(); renderVersionSeg(); wireCompare();
  syncSegs(); applyVersion(); setTab(S.tab, false);
  for (const x of $("modeseg").children) x.setAttribute("aria-pressed", x.dataset.v === S.mode);
  await refreshLive(); await loadItems();
  window.addEventListener("hashchange", async () => { readHash(); syncSegs(); applyVersion(); setTab(S.tab, false); await loadItems(); });
}

function renderModels() {
  const p = S.ov.pooled_arms;
  $("modelcards").replaceChildren(...ARMS.map((a) => h("div", { class: "card model" },
    h("h3", {}, h("span", { class: "dot", style: "background:" + COLOR[a] }), NAME[a]),
    h("div", { class: "role" }, ROLE[a]),
    h("div", { class: "kv" }, h("span", {}, "Accuracy"), h("b", {}, pct(p[a].accuracy))),
    h("div", { class: "kv" }, h("span", {}, "Answer cost, all requests"), h("b", {}, usd(p[a].usd))),
    h("div", { class: "kv" }, h("span", {}, "Median latency (mean of 9)"), h("b", {}, ms(p[a].p50_ms_mean))),
    h("div", { class: "kv" }, h("span", {}, "Cost as share of Opus"), h("b", {}, pct(p[a].usd / p.opus.usd, 1))),
  )));
}

function renderTicks() {
  const lam = S.ov.lambdas;
  $("ticks").replaceChildren(...POINTS.map((p, i) => h("span", { "data-i": i }, p)));
}

function wireControls() {
  $("srcseg").addEventListener("click", async (e) => {
    const b = e.target.closest("button"); if (!b) return;
    S.source = b.dataset.v; syncSegs(); writeHash();
    renderDial(); await loadItems();
  });
  $("dialrange").addEventListener("input", async (e) => {
    S.point = POINTS[+e.target.value]; writeHash(); renderDial(); await loadItems();
  });
  $("dssel").addEventListener("change", async (e) => { S.ds = e.target.value; writeHash(); await loadItems(); });
  $("filt").addEventListener("change", (e) => { S.filter = e.target.value; rebuildSeq(); });
  $("next").addEventListener("click", () => step(1));
  $("prev").addEventListener("click", () => step(-1));
  $("play").addEventListener("click", togglePlay);
  $("speed").addEventListener("change", () => { if (S.timer) { stop(); start(); } });
}
function syncSegs() {
  for (const id of ["srcseg", "cmpsrc"]) for (const x of $(id).children) x.setAttribute("aria-pressed", x.dataset.v === S.source);
  $("dssel").value = S.ds; $("cmpds").value = S.cmpds; $("dialrange").value = POINTS.indexOf(S.point);
  for (const x of $("verseg").children) x.setAttribute("aria-pressed", x.dataset.v === S.router);
}
function fillDatasetSelect() {
  $("dssel").replaceChildren(...S.ov.datasets.map((d) => h("option", { value: d.id }, d.label + " (" + d.n + ")")));
  $("dssel").value = S.ds;
  $("cmpds").replaceChildren(h("option", { value: "pooled" }, "Pooled (mean of nine datasets, 2,697 requests)"), ...S.ov.datasets.map((d) => h("option", { value: d.id }, d.label + " (" + d.n + ")")));
  $("cmpds").value = S.cmpds;
}

/* ---------------------------------------------------------------- tabs and version selector */
function wireTabs() {
  const tabs = [$("tab-router"), $("tab-compare")];
  for (const t of tabs) {
    t.addEventListener("click", () => setTab(t.id === "tab-compare" ? "compare" : "router", true));
    t.addEventListener("keydown", (e) => {
      if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
      e.preventDefault();
      const i = e.key === "Home" ? 0 : e.key === "End" ? 1 : (tabs.indexOf(t) + (e.key === "ArrowRight" ? 1 : -1) + 2) % 2;
      tabs[i].focus(); setTab(i ? "compare" : "router", true);
    });
  }
  for (const a of $("sections").querySelectorAll("a[data-go]")) a.addEventListener("click", (e) => { e.preventDefault(); $(a.dataset.go).scrollIntoView(); });
}
function setTab(t, write = true) {
  S.tab = t; stop();
  const c = t === "compare";
  $("tab-router").setAttribute("aria-selected", String(!c)); $("tab-compare").setAttribute("aria-selected", String(c));
  $("tab-router").tabIndex = c ? -1 : 0; $("tab-compare").tabIndex = c ? 0 : -1;
  $("panel-router").classList.toggle("hide", c); $("panel-compare").classList.toggle("hide", !c);
  $("sections").classList.toggle("hide", c);
  if (c) renderCompare();
  if (write) writeHash();
}
function renderVersionSeg() {
  $("verseg").replaceChildren(...RTS.map((id) => {
    const v = ver(id), b = h("button", { type: "button", "data-v": id, "aria-pressed": String(id === S.router), title: v.available ? v.what : v.reason },
      h("span", { class: "sw", style: "--c:" + (VCOLOR[id] || "var(--muted)") }), v.label);
    if (!v.available) { b.disabled = true; b.setAttribute("aria-disabled", "true"); }
    return b;
  }));
  $("verseg").addEventListener("click", async (e) => {
    const b = e.target.closest("button"); if (!b || b.disabled) return;
    await setRouter(b.dataset.v);
  });
  const un = S.vers.filter((v) => !v.available);
  $("vernote").textContent = un.length ? un.map((v) => `${v.label} is not selectable: ${v.reason}`).join(" ") : "";
}
async function setRouter(id) {
  if (id === S.router || !ver(id).available) return;
  S.router = id; syncSegs(); writeHash(); applyVersion(); await loadItems();
}
function applyVersion() {
  const v = ver(S.router);
  const kv = (k, x) => (x ? [h("dt", {}, k), h("dd", {}, x)] : []);
  const chk = v.verified ? h("span", { class: "badge-ok" }, "checked against committed files") : h("span", { class: "badge-calc" }, "computed from cached answers");
  $("vercard").replaceChildren(h("h3", {}, v.label, " ", chk), h("p", {}, v.what), h("p", {}, v.how),
    h("dl", {}, ...kv("Scope", v.scope), ...kv("Frozen artefacts", (v.artefacts || []).join("; ")), ...kv("Check", v.verification),
      ...kv("Parameters", isV3() ? "Tuning source (gold labels or LLM judge) and dial position L50 to L86." : "None: one frozen operating point.")));
  $("verstatus").replaceChildren(...(v.status || []).flatMap((x) => [h("dt", {}, x.title), h("dd", {}, x.text)]));
  $("dialctl").classList.toggle("hide", !isV3());
  $("dialtitle").textContent = isV3() ? "Turn the dial" : "The operating point";
  $("diallede").textContent = isV3() ? "Each position is a frozen routing rule. Moving right spends more to stay closer to Opus. Pick a position and compare the routed result with the baselines."
    : `${v.label} has one frozen operating point, so there is no dial and no gold-or-judge choice. These are its pooled results against the always-on baselines.`;
  $("dstitle").textContent = isV3() ? "Same dial, nine datasets" : `${v.label}, nine datasets`;
  $("routedleg").textContent = isV3() ? "Routed (the five dial positions)" : `${v.label} (one operating point)`;
  $("routedleg").style.setProperty("--c", VCOLOR[S.router]);
  fillCustomCats(); renderDial();
}

/* ---------------------------------------------------------------- dial */
function lamExplain(p, lam) {
  if (lam == null) return "λ = ∞. Cost no longer counts against a model: for each category the rule picks whichever model gained most accuracy on the dev set, and the cheaper one on ties.";
  return `λ = ${lamText(lam)}. A model is worth its extra cost only if it buys one accuracy point for no more than ${lamText(lam)} per 1,000 answers. Lower λ is stricter about cost.`;
}
function staticNote() {
  const pol = S.cmp[S.source].versions.static.policy;
  return "Static picks one fixed model per dataset: " + S.ov.datasets.map((d) => `${d.label} ${SHORT[pol[d.id]]}`).join(", ") + ". Rule: " + S.cmp[S.source].versions.static.rule + ".";
}
function renderDial() {
  const c = cur(), P = c.pooled, ov = S.ov.pooled_arms, v = ver(S.router);
  const i = POINTS.indexOf(S.point);
  $("dialrange").value = i;
  for (const t of $("ticks").children) t.classList.toggle("on", +t.dataset.i === i);
  if (isV3()) {
    const cv = S.curve[S.source];
    const same = i > 0 && JSON.stringify(cv[POINTS[i - 1]].pooled.mix) === JSON.stringify(P.mix) && cv[POINTS[i - 1]].pooled.usd === P.usd;
    $("dialnote").textContent = lamExplain(S.point, c.lambda) + (same ? " This is the same policy as " + POINTS[i - 1] + ": nothing more is worth buying." : "");
  } else {
    $("dialnote").textContent = S.router === "static" ? staticNote()
      : "Per predicted category, a frozen policy sends the request to Luna or to Opus, from the dev pass counts of both. A category outside the policy goes to Opus." + (S.router === "v1" ? " The held-out answers are those of the recorded v1 routed run." : "");
  }
  $("judgewarn").classList.toggle("hide", !(isV3() && S.source === "judge"));
  const tag = isV3() ? S.point : v.label;

  const dOpus = P.points_below_opus, cOpus = P.cost_saved_vs_opus_pct;
  $("stats").replaceChildren(
    stat("Routed accuracy", pct(P.accuracy), `Opus ${pct(ov.opus.accuracy)} · Sonnet ${pct(ov.sonnet.accuracy)}`),
    stat("Routed answer cost", usd(P.usd), `Opus ${usd(ov.opus.usd)} · Sonnet ${usd(ov.sonnet.usd)}`),
    stat("Against always-Opus", (dOpus > 0 ? "−" : "+") + Math.abs(dOpus).toFixed(1) + " pts", cOpus >= 0 ? cOpus.toFixed(1) + "% cheaper" : Math.abs(cOpus).toFixed(1) + "% more expensive"),
    stat("Against always-Sonnet", sgn(P.points_vs_sonnet) + " pts", P.cost_vs_sonnet_pct >= 0 ? P.cost_vs_sonnet_pct.toFixed(1) + "% more expensive" : Math.abs(P.cost_vs_sonnet_pct).toFixed(1) + "% cheaper"),
    h("div", { class: "stat" }, h("div", { class: "k" }, "Where requests went"), mixBar(P.mix, "height:14px;margin:10px 0 6px"),
      h("div", { class: "s" }, `Luna ${P.mix.luna} · Sonnet ${P.mix.sonnet} · Opus ${P.mix.opus}`)),
  );
  const up = P.points_vs_sonnet, cs = P.cost_vs_sonnet_pct;
  $("sentence").textContent =
    `${isV3() ? "At " + tag : tag} the router gives up ${Math.abs(dOpus).toFixed(1)} accuracy point${Math.abs(dOpus) === 1 ? "" : "s"} against always-Opus and removes ${cOpus.toFixed(1)}% of its answer bill. ` +
    (cs > 0
      ? `Compared with always-Sonnet it is ${sgn(up)} points at ${cs.toFixed(0)}% higher cost, so it only pays off if those points matter to you.`
      : `Compared with always-Sonnet it is ${sgn(up)} points at ${Math.abs(cs).toFixed(0)}% lower cost.`);
  renderChart(); renderTable();
}
function stat(k, v, s) { return h("div", { class: "stat" }, h("div", { class: "k" }, k), h("div", { class: "v" }, v), h("div", { class: "s" }, s)); }
function mixBar(mix, style) {
  const t = mix.luna + mix.sonnet + mix.opus || 1;
  return h("div", { class: "mixbar", style: style || "" }, ...ARMS.map((a) => h("i", { style: `width:${100 * mix[a] / t}%;background:${COLOR[a]}`, title: `${SHORT[a]} ${mix[a]}` })));
}

function renderChart() {
  const svg = $("chart"), W = 760, H = 380, m = { l: 56, r: 20, t: 16, b: 46 };
  const ov = S.ov.pooled_arms, cv = S.curve[S.source];
  const pts = isV3() ? POINTS.map((p) => ({ p, x: cv[p].pooled.usd, y: 100 * cv[p].pooled.accuracy }))
    : [{ p: ver(S.router).label, x: cur().pooled.usd, y: 100 * cur().pooled.accuracy }];
  const col = VCOLOR[S.router];
  const xs = [...ARMS.map((a) => ov[a].usd), ...pts.map((q) => q.x)], ys = [...ARMS.map((a) => 100 * ov[a].accuracy), ...pts.map((q) => q.y)];
  const xmax = Math.ceil(Math.max(...xs) / 5) * 5, ymin = Math.floor(Math.min(...ys) / 5) * 5 - 0, ymax = Math.ceil(Math.max(...ys) / 5) * 5;
  const X = (v) => m.l + (v / xmax) * (W - m.l - m.r), Y = (v) => H - m.b - ((v - ymin) / (ymax - ymin)) * (H - m.t - m.b);
  const n = (t, a, txt) => { const e = document.createElementNS("http://www.w3.org/2000/svg", t); for (const [k, v] of Object.entries(a)) e.setAttribute(k, v); if (txt != null) e.textContent = txt; return e; };
  svg.replaceChildren();
  for (let v = ymin; v <= ymax; v += 5) { svg.append(n("line", { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v), class: "axis" }), n("text", { x: m.l - 8, y: Y(v) + 4, "text-anchor": "end" }, v + "%")); }
  for (let v = 0; v <= xmax; v += 5) svg.append(n("text", { x: X(v), y: H - m.b + 18, "text-anchor": "middle" }, "$" + v));
  svg.append(n("text", { x: (W + m.l) / 2, y: H - 6, "text-anchor": "middle" }, "Answer cost for all 2,697 requests (USD)"),
    n("text", { x: 14, y: (H - m.b) / 2, "text-anchor": "middle", transform: `rotate(-90 14 ${(H - m.b) / 2})` }, "Mean accuracy over 9 datasets"));
  svg.append(n("polyline", { points: pts.map((q) => X(q.x) + "," + Y(q.y)).join(" "), fill: "none", stroke: col, "stroke-width": 2, "stroke-dasharray": "5 4", opacity: .7 }));
  for (const a of ARMS) {
    const x = X(ov[a].usd), y = Y(100 * ov[a].accuracy);
    svg.append(n("circle", { cx: x, cy: y, r: 7, fill: COLOR[a] }, null), n("text", { x: x + 11, y: y + 4, class: "pt-lbl" }, SHORT[a]));
    svg.lastChild.previousSibling.append(n("title", {}, `${NAME[a]}: ${pct(ov[a].accuracy)} at ${usd(ov[a].usd)}`));
  }
  for (const q of pts) {
    const sel = !isV3() || q.p === S.point, c = n("circle", { cx: X(q.x), cy: Y(q.y), r: sel ? 9 : 5.5, fill: sel ? col : "var(--panel)", stroke: col, "stroke-width": 2.5, style: isV3() ? "cursor:pointer" : "" });
    c.append(n("title", {}, `${q.p}: ${q.y.toFixed(1)}% at ${usd(q.x)}`));
    if (isV3()) c.addEventListener("click", async () => { S.point = q.p; writeHash(); renderDial(); await loadItems(); });
    svg.append(c, n("text", { x: X(q.x), y: Y(q.y) - (sel ? 14 : 10), "text-anchor": "middle", class: sel ? "pt-lbl" : "" }, q.p));
  }
}

/* ---------------------------------------------------------------- per dataset */
function renderTable() {
  const rows = cur().rows, tb = $("dstable").tBodies[0];
  const poor = Object.fromEntries(S.ov.datasets.map((d) => [d.id, d.judge_poor]));
  const trs = rows.map((r) => {
    const sv = r.cost_saved_pct_vs_opus, tag = isV3() && S.source === "judge" && poor[r.dataset] ? h("span", { class: "tag", title: "Judge agreement with gold labels is rated POOR on this dataset" }, "judge POOR") : null;
    const tr = h("tr", { class: r.dataset === S.ds ? "sel" : "" },
      h("td", {}, r.label, tag), h("td", {}, r.n),
      h("td", {}, pct(r.accuracy), h("span", { class: "ci" }, pct(r.wilson95[0]) + " – " + pct(r.wilson95[1]))),
      h("td", {}, pct(r.arms.opus.accuracy)), h("td", {}, pct(r.arms.sonnet.accuracy)), h("td", {}, pct(r.arms.luna.accuracy)),
      h("td", { class: sv > 0 ? "pos" : sv < 0 ? "neg" : "" }, sv > 0 ? sv.toFixed(1) + "% saved" : sv < 0 ? Math.abs(sv).toFixed(1) + "% more" : "same"),
      h("td", {}, mixBar(r.mix), h("span", { class: "ci" }, `${r.mix.luna} / ${r.mix.sonnet} / ${r.mix.opus}`)));
    tr.addEventListener("click", async () => { S.ds = r.dataset; $("dssel").value = r.dataset; writeHash(); renderTable(); await loadItems(); $("replay").scrollIntoView(); });
    return tr;
  });
  const P = cur().pooled, ov = S.ov.pooled_arms;
  trs.push(h("tr", { class: "tot" }, h("td", {}, "All nine (mean)"), h("td", {}, S.ov.n_items),
    h("td", {}, pct(P.accuracy)), h("td", {}, pct(ov.opus.accuracy)), h("td", {}, pct(ov.sonnet.accuracy)), h("td", {}, pct(ov.luna.accuracy)),
    h("td", {}, P.cost_saved_vs_opus_pct.toFixed(1) + "% saved"), h("td", {}, mixBar(P.mix))));
  tb.replaceChildren(...trs);
}

/* ---------------------------------------------------------------- replay */
const curQuery = () => `/api/items?ds=${S.ds}&router=${S.router}` + (isV3() ? `&source=${S.source}&point=${S.point}` : "");
async function loadItems() {
  stop();
  $("reqcard").replaceChildren(h("div", { class: "small" }, "Loading requests…"));
  const q = curQuery();
  let data;
  try { data = await api(q); }
  catch (e) { $("reqcard").replaceChildren(h("div", { class: "small" }, "Could not load: " + e.message)); return; }
  if (q !== curQuery()) return;  // a newer selection replaced this request
  S.data = data;
  renderTable(); rebuildSeq();
}
function matches(it, f) {
  const c = usedAns(it), o = it.answers.opus;
  switch (f) {
    case "luna": case "sonnet": case "opus": return it.chosen === f;
    case "saved": return it.chosen !== "opus" && c.pass && c.usd < o.usd;
    case "miss": return !c.pass && o.pass;
    case "wrong": return !c.pass;
    default: return true;
  }
}
function rebuildSeq() {
  S.seq = S.data.items.filter((it) => matches(it, S.filter)); S.k = 0;
  if (S.keepId) { S.k = Math.max(0, S.seq.findIndex((it) => it.id === S.keepId)); S.keepId = null; }  // a version or parameter change keeps the same request
  renderItem();
}
function step(d) { if (!S.seq.length) return; S.k = Math.max(0, Math.min(S.seq.length - 1, S.k + d)); renderItem(); if (S.k === S.seq.length - 1) stop(); }
function start() { if (!S.seq.length) return; if (S.k >= S.seq.length - 1) S.k = 0, renderItem(); $("play").textContent = "❚❚ Pause"; S.timer = setInterval(() => step(1), +$("speed").value); }
function stop() { if (S.timer) clearInterval(S.timer); S.timer = null; $("play").textContent = "▶ Play"; }
function togglePlay() { S.timer ? stop() : start(); }

function chip(a) { return h("span", { class: "chip " + a }, SHORT[a]); }
function verdict(p) { return h("span", { class: "chip " + (p ? "pass" : "fail") }, p ? "correct" : "wrong"); }

const TIER = { always_small: "Luna", always_large: "Opus" };
function step1(it) {
  if (S.router === "static") return h("div", { class: "step" }, h("div", { class: "num" }, "1"), h("div", {},
    h("h4", {}, "No classification"),
    h("p", { class: "why" }, "Static routing does not read the request. Every request of this dataset goes to the same model.")));
  return h("div", { class: "step" }, h("div", { class: "num" }, "1"), h("div", {},
    h("h4", {}, "Classify the request"),
    h("p", { class: "why" }, "A small classifier assigns the request to one of the categories the rule was built on. The router never reads the model's answer." + (S.router === "v1" ? " The label is the one recorded in the v1 routed run." : "")),
    h("span", { class: "chip" }, it.category), h("span", { class: "small" }, "  confidence " + (it.confidence == null ? "n/a" : it.confidence.toFixed(2))),
    it.confidence != null ? h("span", { class: "confbar" }, h("i", { style: `width:${100 * it.confidence}%` })) : null));
}
function evidenceLine(pi) {
  if (!pi) return "";
  return ` Dev evidence: Luna passed ${pi.dev_luna_pass} of ${pi.dev_n}, Opus passed ${pi.dev_opus_pass} of ${pi.dev_n}.`;
}
function step2(it, d) {
  const title = isV3() ? "Look up the frozen rule for this category" : S.router === "static" ? "Use the fixed model for this dataset" : "Look up the frozen policy for this category";
  let why2, extra = null;
  if (S.router === "static") {
    const vi = d.version_info, r = vi.dev_pass_rate;
    why2 = `Fixed model for this dataset, no category. Rule: ${vi.rule}. For reference, the dev pass rates on ${vi.n_dev} requests were Luna ${pct(r.luna)}, Sonnet ${pct(r.sonnet)}, Opus ${pct(r.opus)}.`;
  } else if (!isV3()) {
    const pi = it.policy_info;
    if (it.why === "unknown_category") why2 = "This category is not in the frozen policy, so the request goes to the strongest model (Opus).";
    else why2 = `Policy for this category: ${pi.policy} (${TIER[pi.policy] || pi.policy}). ${pi.reason ? "Reason recorded when it was frozen: " + pi.reason + "." : ""}${evidenceLine(pi)}`;
  } else if (it.why === "unknown_category") why2 = "This category is not in the frozen policy, so the request goes to the strongest model.";
  else if (it.why === "thin_category") why2 = `Fewer than 5 dev requests fell in this category, so the rule uses the dataset-level choice (${SHORT[d.dataset_level_choice]}).`;
  else why2 = d.lambda == null
    ? "Score = accuracy points gained over Luna on the dev set. Cost is not counted at λ = ∞. Ties go to the cheaper model."
    : `Score = accuracy points gained over Luna on the dev set, minus extra cost converted to points at λ = ${lamText(d.lambda)} per 1,000 answers per point. The highest score wins; ties go to the cheaper model.`;
  const sc = it.scores;
  if (sc) extra = h("div", { class: "scores" }, ...ARMS.map((a) => h("div", { class: it.chosen === a && it.why === "rule" ? "win" : "" }, SHORT[a], h("b", {}, sgn(sc[a], 2)), a === "luna" ? "baseline" : "score")));
  return h("div", { class: "step" }, h("div", { class: "num" }, "2"), h("div", {},
    h("h4", {}, title),
    h("p", { class: "why" }, why2 + (isV3() && it.category_dev_n != null ? ` (${it.category_dev_n} dev requests in this category.)` : "")),
    extra, h("div", { style: "margin-top:8px" }, "Chosen: ", chip(it.chosen))));
}
function renderItem() {
  const d = S.data;
  if (!d || d.router !== S.router) return;  // data for another version is still loading
  const fr = S.ov.datasets.find((x) => x.id === S.ds);
  const rl = d.router_label;
  $("setting").textContent = isV3()
    ? `${d.label} · ${rl} · ${S.source === "gold" ? "gold-tuned" : "judge-tuned"} rule at ${S.point} (λ = ${lamText(d.lambda)}) · router hash ${fr.router_sha256.slice(0, 12)}… · change the setting in section 3`
    : `${d.label} · ${rl} · one frozen operating point · config hash ${(d.version_info.sha256 || "").slice(0, 12)}…`;
  if (!S.seq.length) {
    $("reqcard").replaceChildren(h("div", { class: "small" }, "No requests match this filter at this setting."));
    $("pipe").replaceChildren(); $("tally").replaceChildren(); return;
  }
  const it = S.seq[S.k], c = usedAns(it), o = it.answers.opus;
  $("reqcard").replaceChildren(
    h("div", { class: "small" }, `Request ${S.k + 1} of ${S.seq.length}${S.filter !== "all" ? " (filtered)" : ""} · ${it.id} · ${it.subset}`),
    h("pre", { class: "txt" }, it.prompt),
    h("div", { class: "small", style: "margin-top:8px" }, "Reference answer (scoring: " + (it.metric || "n/a") + "): ", h("code", {}, it.reference || "(scored by a program, no single reference)")));

  const s1 = step1(it), s2 = step2(it, d);
  const s3 = h("div", { class: "step" }, h("div", { class: "num" }, "3"), h("div", {},
    h("h4", {}, S.router === "v1" ? "Use the answer from the recorded v1 routed run (" + NAME[it.chosen] + ")" : "Use the recorded answer from " + NAME[it.chosen]),
    h("p", { class: "why" }, `Cost ${usd(c.usd)} · latency ${ms(c.ms)}` + (S.router === "v1" ? ". This answer was given when the v1 router ran; it can differ from the cached always-" + SHORT[it.chosen] + " answer." : "")),
    h("pre", { class: "txt" }, c.text + (c.cut ? "\n[answer shortened for display]" : "")),
    h("div", { class: "verdict" }, "Scored against the reference: ", verdict(c.pass)),
    liveBlock(it)));

  const dc = 100 * (c.usd - o.usd) / o.usd;
  let line;
  if (it.chosen === "opus") line = "The router sent this one to Opus, so there is no difference from the always-Opus baseline.";
  else if (c.pass && o.pass) line = `Both were correct. Routing saved ${usd(o.usd - c.usd)} on this request (${Math.abs(dc).toFixed(0)}% less).`;
  else if (!c.pass && o.pass) line = `The cheaper model was wrong and Opus was right. This is the price of the saving: ${usd(o.usd - c.usd)} saved, one point of accuracy lost.`;
  else if (c.pass && !o.pass) line = "The cheaper model was right and Opus was wrong on this one. That happens, and it is part of why routing can match Opus.";
  else line = "Both were wrong on this request.";
  const s4 = h("div", { class: "step" }, h("div", { class: "num" }, "4"), h("div", {},
    h("h4", {}, "Compare with always-Opus"),
    h("p", { class: "why" }, line),
    h("div", {}, "Opus: ", verdict(o.pass), ` ${usd(o.usd)} · ${ms(o.ms)}`),
    h("details", {}, h("summary", {}, "Show all three models' cached answers"),
      h("div", { class: "three" }, ...ARMS.map((a) => { const x = it.answers[a]; return h("div", { class: "card" }, chip(a), " ", verdict(x.pass), h("div", { class: "small" }, `${usd(x.usd)} · ${ms(x.ms)}`), h("pre", { class: "txt" }, x.text)); })))));
  $("pipe").replaceChildren(s1, s2, s3, s4);
  renderTally();
}

function renderTally() {
  const shown = S.seq.slice(0, S.k + 1), n = shown.length;
  let rp = 0, op = 0, ru = 0, ou = 0; const mix = { luna: 0, sonnet: 0, opus: 0 };
  for (const it of shown) { const c = usedAns(it), o = it.answers.opus; rp += c.pass; op += o.pass; ru += c.usd; ou += o.usd; mix[it.chosen]++; }
  const full = S.filter === "all" && n === S.data.n;
  const row = cur().rows.find((r) => r.dataset === S.ds);
  const ok = full && Math.abs(rp / n - row.accuracy) < 1e-9 && Math.abs(ru - row.routed_usd) < 1e-9 * Math.max(1, ru);
  const save = ou ? 100 * (ou - ru) / ou : 0;
  $("tally").replaceChildren(
    stat(`Routed accuracy, first ${n}`, pct(rp / n), `Always-Opus ${pct(op / n)}`),
    stat("Answer cost so far", usd(ru), `Always-Opus ${usd(ou)} · ${save >= 0 ? save.toFixed(0) + "% saved" : Math.abs(save).toFixed(0) + "% more"}`),
    h("div", { class: "stat" }, h("div", { class: "k" }, "Where they went"), mixBar(mix, "height:14px;margin:10px 0 6px"), h("div", { class: "s" }, `Luna ${mix.luna} · Sonnet ${mix.sonnet} · Opus ${mix.opus}`)),
    full ? h("div", { class: "callout ok" }, ok ? "✓ All " + n + " requests shown. These totals match the dataset table above exactly." : "All requests shown, but the totals differ from the table. Please report this.") : h("div", { class: "small" }, "Totals cover the requests shown so far. Early totals are noisy: a handful of requests says little."));
}

/* ---------------------------------------------------------------- live mode (paid) */
const money = (x) => "$" + (+x).toFixed(x >= 1 ? 2 : 4);
async function refreshLive() { try { S.live = await api("/api/live/status"); } catch (e) { S.live = { available: false, reason: e.message, armed: false }; } renderPill(); renderLivePanel(); }
function renderPill() {
  const p = $("modepill"), L = S.live || {};
  p.className = "pill" + (S.mode === "live" ? (L.armed ? " armed" : " live") : "");
  p.textContent = S.mode !== "live" ? "RECORDED · $0" : L.armed ? `LIVE · ${money(L.spent)} of ${money(L.cap)} used` : "LIVE · not armed";
  $("modehelp").textContent = S.mode !== "live"
    ? "Replaying answers that Luna, Sonnet and Opus already gave. No AWS account needed and nothing is sent anywhere."
    : "Live calls go to Amazon Bedrock and are billed to your AWS account. Nothing is called until you arm live mode below, and never during autoplay.";
}
function wireLive() {
  $("modeseg").addEventListener("click", async (e) => {
    const b = e.target.closest("button"); if (!b) return;
    const to = b.dataset.v; if (to === S.mode) return;
    S.mode = to;
    for (const x of $("modeseg").children) x.setAttribute("aria-pressed", x === b);
    if (to === "recorded" && S.live && S.live.armed) { try { S.live = await post("/api/live/disarm"); } catch (err) { /* status is refreshed below */ } }
    await refreshLive(); if (S.seq && S.seq.length) renderItem(); updateCustomButtons();
  });
}
function renderLivePanel() {
  const el = $("livepanel"), L = S.live || {};
  el.classList.toggle("hide", S.mode !== "live");
  if (S.mode !== "live") return;
  if (!L.available) { el.replaceChildren(h("h3", {}, "Live mode is not available"), h("p", { class: "small" }, L.reason || "Unknown reason.")); return; }
  const kids = [h("h3", {}, "Live mode: real calls to Amazon Bedrock"),
    h("p", { class: "small" }, "Each live request uses the same model, request shape and system prompt as the recorded runs, and is billed to the AWS profile below. Real cost comes from the token usage in each response and is appended to the repo's spend ledger. Autoplay never makes calls; only the buttons labelled “live” do."),
    h("div", { class: "kv" }, h("span", {}, "AWS credentials · region"), h("b", {}, `${L.profile === "default-chain" ? "default credential chain" : L.profile} · ${L.region}`)),
    h("div", { class: "kv" }, h("span", {}, "Repo ledger"), h("b", {}, `${money(L.ledger_spent)} spent of ${money(L.ledger_budget)} budget`)),
    h("div", { class: "kv" }, h("span", {}, "Local Decider (for your own requests)"), h("b", {}, L.decider ? "running" : "not running"))];
  if (L.armed) {
    kids.push(h("div", { class: "callout warn" }, `Armed. This session has used ${money(L.spent)} of its ${money(L.cap)} cap over ${L.calls} call${L.calls === 1 ? "" : "s"}. A request that could push past the cap is refused before it is sent.`),
      h("button", { class: "btn danger", onclick: async () => { S.live = await post("/api/live/disarm"); renderPill(); renderLivePanel(); renderItem(); updateCustomButtons(); } }, "Disarm live mode"));
  } else {
    const cap = h("input", { type: "number", min: "0.01", max: String(L.max_cap), step: "0.05", value: "0.50", id: "capin" });
    const ok = h("input", { type: "checkbox", id: "okbox" });
    const msg = h("div", { class: "small", id: "livemsg", style: "margin-top:8px" });
    const say = (t, bad) => { msg.textContent = t; msg.className = bad ? "err" : "small"; };
    const prof = h("input", { type: "text", id: "profsel", list: "proflist", placeholder: "empty = default credential chain", value: L.profile === "default-chain" ? "" : L.profile, autocomplete: "off", spellcheck: "false" });
    const profs = h("datalist", { id: "proflist" }, ...(L.profiles || []).map((p) => h("option", { value: p })));
    const applyProfile = async () => { try { S.live = await post("/api/live/profile", { profile: prof.value }); renderPill(); renderLivePanel(); } catch (e) { say(e.message, true); } };
    prof.addEventListener("change", applyProfile);
    kids.push(h("div", { class: "row" },
      h("div", {}, h("label", { class: "lbl", for: "profsel" }, "AWS profile name"), prof, profs),
      h("div", {}, h("label", { class: "lbl", for: "capin" }, "Session spend cap (USD)"), cap),
      h("button", { class: "btn", onclick: async () => { try { const r = await post("/api/live/check"); say(`Signed in: account ending ${r.account_suffix}, profile ${r.profile}, region ${r.region}.`); } catch (e) { say(e.message, true); } } }, "Check AWS login (free)"),
      h("label", { class: "small", style: "max-width:420px" }, ok, " I understand that live requests call Amazon Bedrock and cost real money, up to this cap."),
      h("button", { class: "btn live", onclick: async () => { try { S.live = await post("/api/live/arm", { cap: parseFloat(cap.value), confirm: ok.checked }); renderPill(); renderLivePanel(); renderItem(); updateCustomButtons(); } catch (e) { say(e.message, true); } } }, "Arm live mode")), msg);
  }
  el.replaceChildren(...kids);
}

const ARM_ORDER = ["opus", "sonnet", "luna"];
function policyArms() {
  const d = S.data || {}, set = new Set(Object.values(d.policy || {}));
  if (d.dataset_level_choice) set.add(d.dataset_level_choice);
  return ARM_ORDER.filter((a) => set.has(a)).map((a) => SHORT[a]).join("-");
}
/* "v3 / L80 / live Decider / Opus-Sonnet-Luna": the configuration a result was produced with */
function cfgLine(r) {
  const param = r.router === "v3" ? r.point : r.router === "static" ? "fixed model" : "frozen tier map";
  const dec = r.router === "static" ? "no classification" : r.live_decider ? "live Decider" : r.how === "decider" ? "live Decider" : r.how === "manual" ? "category by hand" : "recorded label";
  return h("div", { class: "small", id: "cfgline", style: "margin:4px 0" }, h("b", {}, "Configuration: "), [r.router, param, dec, policyArms()].filter(Boolean).join(" / "));
}
function liveSelectors(it) {
  const ver_ = h("select", { id: "livever", "aria-label": "Router version" }, ...RTS.map((id) => { const v = ver(id); const o = h("option", { value: id }, v.label + (v.available ? "" : " (not available)")); if (!v.available) { o.disabled = true; o.title = v.reason; } return o; }));
  ver_.value = S.router;
  const par = h("select", { id: "livepoint", "aria-label": "Version parameter" });
  if (isV3()) { par.replaceChildren(...POINTS.map((p) => h("option", { value: p }, p + (S.cmp[S.source] ? ` (λ ${lamText(S.cmp[S.source].versions.v3.points[p].lambda)})` : "")))); par.value = S.point; }
  else { par.replaceChildren(h("option", { value: "" }, S.router === "static" ? "fixed model (not selectable)" : "frozen tier map (not selectable)")); par.disabled = true; }
  ver_.addEventListener("change", async () => { S.keepId = it.id; await setRouter(ver_.value); });
  par.addEventListener("change", async () => { S.keepId = it.id; S.point = par.value; writeHash(); syncSegs(); renderDial(); await loadItems(); });
  return h("div", { class: "small", id: "liveselectors", style: "display:flex;gap:12px;flex-wrap:wrap;align-items:center;margin-bottom:4px" },
    h("label", {}, "Version ", ver_), h("label", {}, isV3() ? "Dial position " : "Mapping ", par));
}
function decisionPanel(r) {
  const rec = r.recorded, lv = r.live_decider;
  if (!rec || !lv) return null;
  const conf = (x) => (x == null ? "n/a" : x.toFixed(2));
  const rows = [["Category", rec.category, lv.category], ["Confidence", conf(rec.confidence), conf(lv.confidence)],
    ["Decider latency", "n/a (recorded)", ms(lv.latency_ms)], ["Routes to", NAME[rec.chosen], NAME[lv.chosen]]];
  return h("div", { class: "liveres", id: "decpanel" }, h("h5", {}, "Routing label: recorded vs live Decider"),
    h("table", { class: "cmp" }, h("thead", {}, h("tr", {}, h("th", {}, ""), h("th", {}, "Recorded"), h("th", {}, "Live Decider"))),
      h("tbody", {}, rows.map((x) => h("tr", {}, h("td", {}, x[0]), h("td", {}, x[1]), h("td", {}, x[2]))))),
    lv.agree ? h("div", { class: "small", id: "decverdict" }, "The labels agree" + (lv.same_model ? "." : ", but the model differs."))
      : h("div", { class: "callout warn", id: "decverdict" }, `The labels disagree. The live run used the live label (${lv.category}, routed to ${NAME[lv.chosen]}). The recorded numbers elsewhere on this page use the recorded label (${rec.category}, ${NAME[rec.chosen]}).`));
}
function liveBlock(it) {
  const L = S.live || {};
  if (S.mode !== "live") return h("div", { class: "small", style: "margin-top:8px" }, "This is the recorded answer. Switch Data source to Live (top of the page) to run the same request on Bedrock.");
  if (!L.armed) return h("div", { class: "small", style: "margin-top:8px" }, "Live mode is selected but not armed. Arm it in the panel at the top of the page.");
  const keyBase = `${S.router}|${S.ds}|${S.source}|${S.point}|${it.id}`;
  const out = h("div", {}), prev = h("div", {}), cmp = h("input", { type: "checkbox" });
  const canDec = S.router !== "static" && !!L.decider;
  const dec = h("input", { type: "checkbox", id: "livedec" });
  if (canDec) dec.checked = S.deciderPref !== "recorded"; else dec.disabled = true;
  const selRow = liveSelectors(it);
  const decWhy = S.router === "static" ? "Static routing has no classification." : !L.decider ? "Decider not running: start it with `routing-demo decider start`." : "";
  const decLabel = h("label", { class: "small", id: "livedeclabel", style: "display:block;margin:6px 0" }, dec, " Classify with the local Decider (live)", decWhy ? h("span", { class: "err" }, "  " + decWhy) : h("span", {}, "  Off: use the recorded label."));
  const key = () => keyBase + (dec.checked ? "|d" : "");
  const btn = h("button", { class: "btn live", disabled: "" }, "Run this request live");
  const note = h("span", { class: "small" }, " estimating worst-case cost…");
  const body = (extra) => ({ mode: "item", router: S.router, ds: S.ds, ...(isV3() ? { source: S.source, point: S.point } : {}), id: it.id, compare_opus: cmp.checked, live_decider: dec.checked, ...extra });
  const refresh = async () => {
    btn.setAttribute("disabled", ""); prev.replaceChildren();
    try {
      const r = await post("/api/live/route", body());
      const arms = r.chosen === "opus" || !cmp.checked ? [r.chosen] : [r.chosen, "opus"];
      const worst = arms.reduce((t, a) => t + (r.worst_usd ? r.worst_usd[a] : 0), 0);
      btn.textContent = `Run this request live (up to ${money(worst)})`; btn.removeAttribute("disabled");
      note.className = "small";
      note.textContent = ` Routes to ${SHORT[r.chosen]}. Typical cost is near the recorded ${money(usedAns(it).usd)}; the worst case assumes a maximum-length answer.`;
      const pnl = decisionPanel(r); prev.replaceChildren(cfgLine(r), ...(pnl ? [pnl] : []));
    } catch (e) { note.textContent = " " + e.message; note.className = "err"; }
  };
  const show = () => { if (S.liveRes[key()]) showLive(out, S.liveRes[key()], it); else out.replaceChildren(); };
  cmp.addEventListener("change", refresh);
  dec.addEventListener("change", () => { S.deciderPref = dec.checked ? "live" : "recorded"; show(); refresh(); });
  btn.addEventListener("click", async () => {
    btn.setAttribute("disabled", ""); btn.textContent = "Calling Bedrock…";
    try { const r = await post("/api/live/run", body()); S.liveRes[key()] = r; S.live = { ...S.live, ...r.session, armed: true }; renderPill(); renderLivePanel(); showLive(out, r, it); }
    catch (e) { out.replaceChildren(h("div", { class: "err" }, e.message)); }
    btn.textContent = "Run again"; btn.removeAttribute("disabled");
  });
  show();
  refresh();
  return h("div", { style: "margin-top:10px" }, selRow, decLabel, btn, " ", it.chosen === "opus" ? null : h("label", { class: "small" }, cmp, " also run Opus live"), note, prev, out);
}
function showLive(box, r, it) {
  const pnl = decisionPanel(r);
  box.replaceChildren(cfgLine(r), ...(pnl ? [pnl] : []), ...r.results.map((x) => {
    if (x.error) return h("div", { class: "liveres" }, h("h5", {}, "Live · " + NAME[x.arm]), h("div", { class: "err" }, x.error));
    const base = x.arm === it.chosen ? usedAns(it) : it.answers[x.arm];
    const v = x.scored ? verdict(x.pass) : h("span", { class: "small" }, x.score_note || "not scored");
    return h("div", { class: "liveres" }, h("h5", {}, "Live result · ", chip(x.arm), " ", x.scored ? verdict(x.pass) : null),
      h("table", { class: "cmp" }, h("thead", {}, h("tr", {}, h("th", {}, ""), h("th", {}, "Recorded"), h("th", {}, "Live"))),
        h("tbody", {}, h("tr", {}, h("td", {}, "Correct"), h("td", {}, verdict(base.pass)), h("td", {}, v)),
          h("tr", {}, h("td", {}, "Cost"), h("td", {}, usd(base.usd)), h("td", {}, usd(x.usd))),
          h("tr", {}, h("td", {}, "Latency"), h("td", {}, ms(base.ms)), h("td", {}, ms(x.ms))),
          h("tr", {}, h("td", {}, "Tokens in / out"), h("td", {}, "n/a"), h("td", {}, `${x.in} / ${x.out}`)))),
      h("pre", { class: "txt" }, x.text + (x.cut ? "\n[answer shortened for display]" : "")),
      x.stop && x.stop !== "end_turn" ? h("div", { class: "err" }, "Stop reason: " + x.stop + " (the answer may be cut off)") : null);
  }), h("div", { class: "small", style: "margin-top:6px" }, `Session: ${money(r.session.spent)} of ${money(r.session.cap)} used over ${r.session.calls} call${r.session.calls === 1 ? "" : "s"}.`));
}

/* ---------------------------------------------------------------- your own request */
function fillCustomCats() {
  const cds = $("cds"); if (!cds || !S.ov) return;
  const cats = S.ov.version_categories[S.router][cds.value] || [];
  const none = S.router === "static";
  $("ccat").replaceChildren(h("option", { value: "" }, none ? "Not used: static does not classify" : "Let the Decider choose (local, free)"), ...cats.map((c) => h("option", { value: c }, c)));
  $("ccat").disabled = none;
  $("cout").replaceChildren();
}
function wireCustom() {
  $("cds").replaceChildren(...S.ov.datasets.map((d) => h("option", { value: d.id }, d.label)));
  $("cds").value = S.ds;
  fillCustomCats(); $("cds").addEventListener("change", () => { fillCustomCats(); updateCustomButtons(); });
  $("croute").addEventListener("click", () => customCall("/api/live/route"));
  $("crun").addEventListener("click", () => customCall("/api/live/run"));
  $("ctext").addEventListener("input", updateCustomButtons);
  updateCustomButtons();
}
function updateCustomButtons() {
  const L = S.live || {}, has = $("ctext").value.trim().length > 0;
  $("croute").disabled = !has;
  $("crun").disabled = !(has && S.mode === "live" && L.armed);
  $("cnote").textContent = S.mode !== "live" ? "Running needs Live mode." : !L.armed ? "Arm live mode at the top of the page to run." : "";
}
async function customCall(path) {
  const out = $("cout"); out.replaceChildren(h("div", { class: "small" }, path.endsWith("run") ? "Calling Bedrock…" : "Routing…"));
  const body = { mode: "custom", router: S.router, ds: $("cds").value, ...(isV3() ? { source: S.source, point: S.point } : {}), prompt: $("ctext").value, category: $("ccat").value, compare_opus: $("ccmp").checked };
  try {
    const r = await post(path, body);
    if (r.need_category) { out.replaceChildren(h("div", { class: "callout warn" }, r.reason + " Choose a category in the list above and try again.")); return; }
    out.replaceChildren(...customView(r, path.endsWith("run")));
    if (r.session) { S.live = { ...S.live, ...r.session, armed: true }; renderPill(); renderLivePanel(); }
  } catch (e) { out.replaceChildren(h("div", { class: "err" }, e.message)); }
}
function customView(r, ran) {
  const how = { decider: "classified by the local Decider", manual: "category chosen by you", static: "static routing does not classify" }[r.how];
  const pi = r.policy_info;
  let why;
  if (r.router === "static") why = `Fixed model for this dataset, chosen on ${pi.n_dev} dev requests.`;
  else if (r.router !== "v3") why = r.why === "unknown_category" ? "Category not in the frozen policy, so Opus."
    : `Policy ${pi.policy} (${TIER[pi.policy] || pi.policy}).${evidenceLine(pi)}`;
  else why = r.why === "unknown_category" ? "Category not in the frozen policy, so the strongest model." : r.why === "thin_category" ? "Fewer than 5 dev requests in this category: dataset-level choice." : "Highest rule score.";
  const t2 = r.router === "v3" ? "Frozen rule at " + S.point + (r.lambda == null ? " (λ = ∞)" : ` (λ = ${lamText(r.lambda)})`) : `Frozen ${r.router_label} ${r.router === "static" ? "choice" : "policy"}`;
  const cards = [h("div", { class: "step" }, h("div", { class: "num" }, "1"), h("div", {}, h("h4", {}, "Category"), h("p", { class: "why" }, how + (r.confidence != null ? `, confidence ${r.confidence.toFixed(2)}` : "") + "."), r.category ? h("span", { class: "chip" }, r.category) : null)),
    h("div", { class: "step" }, h("div", { class: "num" }, "2"), h("div", {}, h("h4", {}, t2), h("p", { class: "why" }, why),
      r.scores ? h("div", { class: "scores" }, ...ARMS.map((a) => h("div", { class: r.chosen === a && r.why === "rule" ? "win" : "" }, SHORT[a], h("b", {}, sgn(r.scores[a], 2)), a === "luna" ? "baseline" : "score"))) : null,
      h("div", { style: "margin-top:8px" }, "Chosen: ", chip(r.chosen), r.worst_usd ? h("span", { class: "small" }, `   worst-case cost ${money(r.worst_usd[r.chosen])}${r.chosen !== "opus" ? ` (Opus ${money(r.worst_usd.opus)})` : ""}`) : null)))];
  if (ran) {
    const box = h("div", {});
    box.replaceChildren(...r.results.map((x) => x.error ? h("div", { class: "liveres" }, h("h5", {}, "Live · " + NAME[x.arm]), h("div", { class: "err" }, x.error)) :
      h("div", { class: "liveres" }, h("h5", {}, "Live result · ", chip(x.arm)), h("div", { class: "small" }, `Cost ${usd(x.usd)} · latency ${ms(x.ms)} · tokens ${x.in} in / ${x.out} out · not scored (no reference answer)`), h("pre", { class: "txt" }, x.text + (x.cut ? "\n[answer shortened for display]" : "")))),
      h("div", { class: "small" }, `Session: ${money(r.session.spent)} of ${money(r.session.cap)} used.`));
    cards.push(h("div", { class: "step" }, h("div", { class: "num" }, "3"), h("div", {}, h("h4", {}, "Live answer"), box)));
  }
  return cards;
}

/* ---------------------------------------------------------------- compare tab */
const SHAPE = { fixed: "circle", static: "diamond", v1: "triangle", v2: "square", v3: "ring" };
function cmpEntries() {
  const C = S.cmp[S.source], ds = S.cmpds, out = [];
  const pick = (rows) => rows.find((r) => r.dataset === ds);
  const add = (e) => out.push(e);
  for (const a of ARMS) {
    const f = C.fixed[a], r = ds === "pooled" ? null : pick(f.rows);
    const n = ds === "pooled" ? S.ov.n_items : r.n;
    add({ key: "always-" + a, group: "fixed", color: COLOR[a], label: "Always " + SHORT[a], acc: ds === "pooled" ? f.pooled.accuracy : r.accuracy, usd: ds === "pooled" ? f.pooled.usd : r.usd,
      mix: { luna: 0, sonnet: 0, opus: 0, [a]: n }, ci: r && r.wilson95, tag: "committed", version: null });
  }
  for (const v of ["static", "v1", "v2"]) {
    const e = C.versions[v], r = ds === "pooled" ? null : pick(e.rows), P = e.pooled;
    add({ key: v, group: v, color: VCOLOR[v], label: ver(v).label, acc: r ? r.accuracy : P.accuracy, usd: r ? r.routed_usd : P.usd, mix: r ? r.mix : P.mix, ci: r && r.wilson95, tag: e.verified ? "verified" : "computed", version: v });
  }
  for (const p of POINTS) {
    const c = C.versions.v3.points[p], r = ds === "pooled" ? null : pick(c.rows), P = c.pooled;
    add({ key: "v3-" + p, group: "v3", color: VCOLOR.v3, label: "v3 · " + p, acc: r ? r.accuracy : P.accuracy, usd: r ? r.routed_usd : P.usd, mix: r ? r.mix : P.mix, ci: r && r.wilson95, tag: "verified", version: "v3", point: p });
  }
  return out;
}
function niceStep(range, target = 5) {
  const raw = range / target, mag = Math.pow(10, Math.floor(Math.log10(raw)));
  for (const m of [1, 2, 5, 10]) if (raw <= m * mag) return m * mag;
  return 10 * mag;
}
function jump(e) {
  if (!e.version) return;
  S.router = e.version; if (e.point) S.point = e.point;
  syncSegs(); applyVersion(); setTab("router", true); loadItems(); window.scrollTo(0, 0);
}
function renderCompare() {
  if (!S.ov) return;
  const E = cmpEntries(), opus = E.find((e) => e.key === "always-opus"), pooled = S.cmpds === "pooled";
  const dsLabel = pooled ? "" : S.ov.datasets.find((d) => d.id === S.cmpds).label;
  $("cmpwarn").classList.toggle("hide", S.source !== "judge");
  syncSegs();
  // chart
  const svg = $("cmpchart"), W = 760, H = 400, m = { l: 58, r: 24, t: 16, b: 50 };
  const xs = E.map((e) => e.usd), ys = E.map((e) => 100 * e.acc);
  const ystep = niceStep(Math.max(...ys) - Math.min(...ys) || 1), ymin = Math.floor(Math.min(...ys) / ystep) * ystep - (Math.min(...ys) % ystep === 0 ? ystep : 0), ymax = Math.min(100, Math.ceil(Math.max(...ys) / ystep) * ystep + (Math.max(...ys) % ystep === 0 ? ystep : 0));
  const xstep = niceStep(Math.max(...xs)), xmax = Math.ceil(Math.max(...xs) * 1.04 / xstep) * xstep;
  const X = (v) => m.l + (v / xmax) * (W - m.l - m.r), Y = (v) => H - m.b - ((v - ymin) / (ymax - ymin)) * (H - m.t - m.b);
  const NS = "http://www.w3.org/2000/svg";
  const n = (t, a, txt) => { const e = document.createElementNS(NS, t); for (const [k, v] of Object.entries(a)) e.setAttribute(k, v); if (txt != null) e.textContent = txt; return e; };
  svg.replaceChildren();
  for (let v = ymin; v <= ymax + 1e-9; v += ystep) svg.append(n("line", { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v), class: "axis" }), n("text", { x: m.l - 8, y: Y(v) + 4, "text-anchor": "end" }, +v.toFixed(2) + "%"));
  const fmtX = (v) => "$" + (+v.toFixed(2));
  for (let v = 0; v <= xmax + 1e-9; v += xstep) svg.append(n("text", { x: X(v), y: H - m.b + 18, "text-anchor": "middle" }, fmtX(v)));
  const xl = pooled ? `Pooled answer cost for all ${S.ov.n_items.toLocaleString()} requests (USD, sum over nine datasets)` : `Answer cost for the ${E[0].mix.luna + E[0].mix.sonnet + E[0].mix.opus} ${dsLabel} requests (USD)`;
  const yl = pooled ? "Pooled accuracy (mean of 9 datasets)" : `Accuracy on ${dsLabel}`;
  svg.append(n("text", { x: (W + m.l) / 2, y: H - 8, "text-anchor": "middle" }, xl), n("text", { x: 14, y: (H - m.b) / 2, "text-anchor": "middle", transform: `rotate(-90 14 ${(H - m.b) / 2})` }, yl));
  const v3 = E.filter((e) => e.group === "v3");
  svg.append(n("polyline", { points: v3.map((e) => X(e.usd) + "," + Y(100 * e.acc)).join(" "), fill: "none", stroke: VCOLOR.v3, "stroke-width": 2, "stroke-dasharray": "5 4", opacity: .7 }));
  const tip = $("cmptip");
  const showTip = (e, cx, cy) => {
    const mix = e.mix, ci = e.ci ? ` (95% ${pct(e.ci[0])} to ${pct(e.ci[1])})` : "";
    const dOp = 100 * (e.acc - opus.acc), cheap = 100 * (opus.usd - e.usd) / opus.usd;
    tip.replaceChildren(h("b", {}, e.label), `Accuracy ${pct(e.acc)}${ci}`, h("br"), `Cost ${usd(e.usd)} · ${cheap >= 0 ? cheap.toFixed(1) + "% cheaper" : Math.abs(cheap).toFixed(1) + "% dearer"} than Opus`, h("br"),
      `${sgn(dOp)} pts vs Opus · mix ${mix.luna}/${mix.sonnet}/${mix.opus}`, h("br"), e.tag);
    tip.classList.remove("hide");
    tip.style.left = Math.min(Math.max(cx / W * 100, 14), 66) + "%"; tip.style.top = Math.max(cy / H * 100 - 24, 0) + "%";
  };
  const hideTip = () => tip.classList.add("hide");
  const shape = (e, x, y, sel) => {
    const base = { class: "shape", fill: e.color, stroke: "var(--panel)", "stroke-width": 2 };
    switch (SHAPE[e.group]) {
      case "diamond": return n("path", { ...base, d: `M${x} ${y - 9}L${x + 9} ${y}L${x} ${y + 9}L${x - 9} ${y}Z` });
      case "triangle": return n("path", { ...base, d: `M${x} ${y - 9}L${x + 9} ${y + 7}L${x - 9} ${y + 7}Z` });
      case "square": return n("rect", { ...base, x: x - 7, y: y - 7, width: 14, height: 14 });
      case "ring": return n("circle", { class: "shape", cx: x, cy: y, r: 5.5, fill: "var(--panel)", stroke: e.color, "stroke-width": 2.5 });
      default: return n("circle", { ...base, cx: x, cy: y, r: 7 });
    }
  };
  for (const e of E) {
    const x = X(e.usd), y = Y(100 * e.acc), clickable = !!e.version;
    const g = n("g", { class: "mk", tabindex: "0", role: clickable ? "button" : "img", "aria-label": `${e.label}: accuracy ${pct(e.acc)}, cost ${usd(e.usd)}${clickable ? ". Opens it on the Router tab." : ""}` });
    if (!clickable) g.style.cursor = "default";
    g.append(shape(e, x, y));
    g.addEventListener("mouseenter", () => showTip(e, x, y)); g.addEventListener("focus", () => showTip(e, x, y));
    g.addEventListener("mouseleave", hideTip); g.addEventListener("blur", hideTip);
    if (clickable) { g.addEventListener("click", () => jump(e)); g.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); jump(e); } }); }
    svg.append(g);
    if (e.group !== "v3" || e.point === "L50" || e.point === "L86") svg.append(n("text", { x: x + (e.group === "v3" ? 0 : 12), y: y + (e.group === "v3" ? -12 : 4), "text-anchor": e.group === "v3" ? "middle" : "start", class: "pt-lbl" }, e.group === "v3" ? e.point : e.label.replace("Always ", "")));
  }
  $("cmpchart").setAttribute("aria-label", `Accuracy versus answer cost, ${pooled ? "pooled over nine datasets" : dsLabel}, for every router version`);
  // legend: clickable for versions
  const legend = [["Always Luna", COLOR.luna, null], ["Always Sonnet", COLOR.sonnet, null], ["Always Opus", COLOR.opus, null], ["Static", VCOLOR.static, "static"], ["v1", VCOLOR.v1, "v1"], ["v2", VCOLOR.v2, "v2"], ["v3 (L50 to L86)", VCOLOR.v3, "v3"]];
  $("cmplegend").replaceChildren(...legend.map(([t, c, v]) => v ? h("button", { type: "button", style: "--c:" + c, onclick: () => jump({ version: v }) }, t) : h("span", { style: "--c:" + c }, t)));
  const same = E.find((e) => e.key === "static");
  const coincide = same.usd === opus.usd && same.acc === opus.acc ? " Static is the same point as Always Opus here, so the two markers overlap." : "";
  $("cmpaxes").textContent = (pooled ? "X: pooled answer cost in USD for all 2,697 requests (sum of nine datasets). Y: pooled accuracy, the unweighted mean of the nine datasets. Up and to the left is better. Diamond: static, triangle: v1, square: v2, rings joined by a dashed line: v3 dial positions."
    : `X: answer cost in USD for this dataset's requests. Y: accuracy on ${dsLabel}. One dataset has about 300 requests, so differences of a point or two are within noise (intervals are in the table).`) + coincide;
  // table
  const rowsHtml = E.map((e) => {
    const dOp = 100 * (e.acc - opus.acc), cheap = 100 * (opus.usd - e.usd) / opus.usd, clickable = !!e.version;
    const badge = e.tag === "verified" ? h("span", { class: "badge-ok", title: "Checked against the committed held-out result file at startup" }, "verified") : e.tag === "computed" ? h("span", { class: "badge-calc", title: "No committed result file: computed from cached answers" }, "computed") : h("span", { class: "badge-ok", title: "Read from the committed result file" }, "committed");
    const tr = h("tr", { class: clickable ? "" : "fixed", ...(clickable ? { tabindex: "0", "aria-label": `${e.label}: open on the Router tab` } : {}) },
      h("td", {}, h("span", { class: "dot", style: "background:" + e.color + ";margin-right:6px" }), e.label),
      h("td", {}, pct(e.acc), e.ci ? h("span", { class: "ci" }, pct(e.ci[0]) + " – " + pct(e.ci[1])) : null),
      h("td", {}, usd(e.usd)),
      h("td", { class: cheap > 0 ? "pos" : cheap < 0 ? "neg" : "" }, e.key === "always-opus" ? "baseline" : cheap >= 0 ? cheap.toFixed(1) + "%" : Math.abs(cheap).toFixed(1) + "% dearer"),
      h("td", {}, e.key === "always-opus" ? "baseline" : sgn(dOp) + " pts"),
      h("td", {}, mixBar(e.mix), h("span", { class: "ci" }, `${e.mix.luna} / ${e.mix.sonnet} / ${e.mix.opus}`)),
      h("td", {}, badge));
    if (clickable) { tr.addEventListener("click", () => jump(e)); tr.addEventListener("keydown", (ev) => { if (ev.key === "Enter") jump(e); }); }
    return tr;
  });
  $("cmptable").tBodies[0].replaceChildren(...rowsHtml);
}
function wireCompare() {
  $("cmpds").addEventListener("change", (e) => { S.cmpds = e.target.value; writeHash(); renderCompare(); });
  $("cmpsrc").addEventListener("click", async (e) => {
    const b = e.target.closest("button"); if (!b) return;
    S.source = b.dataset.v; syncSegs(); writeHash(); renderCompare();
    if (isV3()) { renderDial(); await loadItems(); }
  });
}

boot();
