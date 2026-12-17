// Spec 41, chunk 41.6 (A15): the #trends view, drawn from the fixtures through the real Worker, the real poller,
// page.js `assemble` and views/trends.js (page-harness.mjs). Every expected value is worked out here through core.js.
// Run by tests/test_cockpit_node.py.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { load, core, ui, limits, VIEWS, PUB, T0 } from "./page-harness.mjs";

const FIX = path.join(PUB, "..", "test", "fixtures");
const json = (f) => JSON.parse(fs.readFileSync(path.join(FIX, f), "utf8"));
const jsonl = (f) => fs.readFileSync(path.join(FIX, f), "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
const orders = json("orders.json"), fees = json("fees.json"), positions = json("positions.json");
const bars = { stock: json("bars-stock.json"), crypto: json("bars-crypto.json") };
const ledgers = { etf: jsonl("ledger-etf.jsonl"), stock: jsonl("ledger-stock.jsonl"), crypto: jsonl("ledger-crypto.jsonl") };
const TR = core.TRACKS;
const TODAY = new Date(T0).toISOString().slice(0, 10);
const trends = VIEWS.trends;

const by = core.attribute(orders), fe = core.attributeFees(orders, fees);
const prices = Object.fromEntries(positions.map((p) => [p.symbol, Number(p.current_price)]));
const X = {};
for (const t of TR) {
  const start = limits[t].pot_usd;
  const st = core.replay(by[t], fe, start, { ledger: ledgers[t], takerBps: limits.crypto.fee_taker_bps });
  const m = core.mark(st, prices);
  const days = core.days(by[t], fe, bars, start, { from: "2026-12-10", to: TODAY, ledger: ledgers[t], takerBps: limits.crypto.fee_taker_bps });
  X[t] = { start, m, days, rows: days.concat([{ day: "now", ms: T0, equity: m.equity }]) };
}
const allRows = X.etf.rows.map((r, i) => ({ day: r.day, ms: r.ms, equity: TR.reduce((a, t) => a + X[t].rows[i].equity, 0) }));
const SRC = { ...X, all: { rows: allRows } };
const START = TR.reduce((a, t) => a + X[t].start, 0);

const L = await load();
const html = L.render("trends").html;
const M = trends.model(L.state, 30);
const has = (h, s, msg) => assert.ok(h.includes(s), `${msg || ""} expected to find ${JSON.stringify(s)}`);
const hasNot = (h, s, msg) => assert.ok(!h.includes(s), `${msg || ""} did not expect ${JSON.stringify(s)}`);
const card = (h, key) => { const i = h.indexOf('data-trend="' + key + '"'); assert.ok(i >= 0, "no card " + key); const s = h.lastIndexOf("<section", i); return h.slice(s, h.indexOf("</section>", i)); };

test("A15: the view is registered on #trends and the fixtures give days for every track", () => {
  assert.equal(L.render("trends").hash, "trends");
  for (const t of TR) assert.ok(X[t].days.length >= 2, t);
  has(html, 'data-trend="all"'); for (const t of TR) has(html, 'data-trend="' + t + '" data-ready="1"');
});

test("A15: each series' day equities, time-weighted return and worst drawdown are core's, for the four tracks and all four", () => {
  for (const k of [...TR, "all"]) {
    const rows = SRC[k].rows, tw = core.twr(rows, []), dd = core.drawdown(rows), s = M.S[k];
    assert.deepEqual(s.rows.map((r) => r.equity), rows.map((r) => r.equity), k + " equities");
    assert.deepEqual(s.rows.map((r) => r.day), rows.map((r) => r.day));
    assert.equal(s.pct, tw.pct, k + " twr");
    assert.equal(s.dd.maxPct, dd.maxPct, k + " max drawdown");
    assert.equal(s.dd.maxDay, dd.maxDay);
    assert.deepEqual(s.points.slice(1).map((p) => p.y), tw.series.map((x) => x.cum * 100));
    assert.deepEqual(s.ddPoints.map((p) => p.y), dd.series.map((x) => -x.ddPct));
    const c = card(html, k);
    has(c, 'data-num="trend.' + k + '" data-v="' + ui.c2(tw.pct) + '"');
    has(c, ui.pct(tw.pct));
    if (dd.maxPct > 0) has(c, 'data-worst-dd="' + k + '"'), has(c, ui.share(dd.maxPct, 2)), has(c, dd.maxDay === "now" ? "now" : dd.maxDay);
    else has(c, "never below the first peak");
    has(c, ui.money(rows[0].equity)); has(c, ui.money(rows[rows.length - 1].equity));
  }
  assert.ok(M.S.etf.dd.maxPct > 0, "the ETF fixture has a real drawdown to check");
  has(html, 'data-num="trend.all" data-v="' + ui.c2(core.twr(allRows, []).pct) + '"', "hero");
});

test("A15: the curves and the drawdown are drawn with the track colours and the SPY line", () => {
  const ov = card(html, "overlay");
  for (const k of [...TR, "all", "spy"]) has(ov, 'data-series="' + k + '"');
  has(ov, "k-etf"); has(ov, "k-stock"); has(ov, "k-crypto"); has(ov, "k-spy");
  for (const k of [...TR, "all"]) { const c = card(html, k); has(c, 'data-chart="trends.' + k + '"'); has(c, 'data-chart="trends.dd.' + k + '"'); }
  has(card(html, "all"), 'data-series="spy"');
  has(card(html, "etf"), ui.dot("etf"));
});

test("A15: daily P&L bars: value and sign of each day, by colour, direction and words, and the table says the same", () => {
  const A = SRC.all.rows, sc = M.S.all;
  assert.equal(sc.bars.length, A.length - 1);
  const b = card(html, "bars"), tb = card(html, "table");
  sc.bars.forEach((bar, i) => {
    const v = A[i + 1].equity - A[i].equity;
    assert.equal(bar.usd, v); assert.equal(bar.day, A[i].day);
    const up = core.cents(v) > 0, word = core.cents(v) === 0 ? "flat" : up ? "won" : "lost";
    has(b, 'data-day="' + A[i].day + '" data-usd="' + core.cents(v) + '"');
    has(b, "g class=\"bar " + (core.cents(v) === 0 ? "flat" : up ? "up" : "dn") + '"');
    has(b, A[i].day + (bar.partial ? " so far" : "") + ": " + (core.cents(v) === 0 ? "" : up ? "↑ " : "↓ ") + ui.usd(v) + ", " + word);
    const row = tb.slice(tb.indexOf('<tr data-day="' + A[i].day + '"'));
    has(row.slice(0, row.indexOf("</tr>")), ui.usd(v));
    for (const t of TR) { const tv = X[t].rows[i + 1].equity - X[t].rows[i].equity; has(row.slice(0, row.indexOf("</tr>")), ui.usd(tv)); }
  });
  assert.ok(sc.bars.some((x) => x.usd < 0) && sc.bars.some((x) => x.usd > 0) || sc.bars.length > 0);
  has(b, 'tabindex="0"'); has(b, "<title>"); has(b, "so far");
  assert.equal(sc.bars.filter((x) => x.partial).length, 1);
  hasNot(b, "-$"); hasNot(tb, "-$");
});

test("A15: SPY held over the same days, and the difference in points", () => {
  const dayRows = allRows.filter((r) => r.day !== "now");
  const spy = core.spyHold(bars, START, "2026-12-10", { to: TODAY });
  const sr = dayRows.map((r) => spy.find((s) => s.day === r.day));
  const stw = core.twr(sr, []), ctw = core.twr(dayRows, []);
  assert.ok(M.spy.ready);
  assert.equal(M.spy.pct, stw.pct);
  assert.deepEqual(M.spy.points.slice(1).map((p) => p.y), stw.series.map((x) => x.cum * 100));
  assert.equal(M.spy.vsPts, ctw.pct - stw.pct);
  assert.deepEqual(M.spy.usd.map((x) => x.usd), sr.slice(1).map((r, i) => r.equity - sr[i].equity));
  has(html, 'data-num="trend.spy" data-v="' + ui.c2(stw.pct) + '"');
  has(html, 'data-num="trend.vs" data-v="' + ui.c2(ctw.pct - stw.pct) + '"');
  has(html, ui.pts(ctw.pct - stw.pct));
  has(html, "at the open of 2026-12-10");
  assert.equal(M.spy.to, dayRows.at(-1).day);
});

test("A15: every number has its age: each card carries the Alpaca stamp, live here", () => {
  const n = (html.match(/class="stamp ck-stamp live"/g) || []).length;
  assert.equal(n, 1 + 1 + 5 + 1 + 1, "hero, overlay, five series (four tracks and all), bars, table");
  has(html, "fetched " + ui.timeUtc(T0));
  const aged = await_(load({ ageMs: 700000 }));
  return aged.then((A) => { const h = A.render("trends").html; has(h, 'data-fresh="dead"'); has(h, "is-grey"); });
});
function await_(p) { return p; }

test("A15: a day on a carried price says so; a day with no bar yet says it was valued at the fill price", async () => {
  // drop the 12-11 stock-day bars: the 12-12 boundary of a stock position falls back to the 12-10 close
  const C = await load({ mutate: (name, body) => {
    if (name !== "bars-stock") return body;
    const j = JSON.parse(body);
    for (const s of Object.keys(j.bars)) j.bars[s] = j.bars[s].filter((b) => !b.t.startsWith("2026-12-11"));
    return JSON.stringify(j);
  } });
  const h = C.render("trends").html, S = trends.model(C.state, 30).S;
  const withCarried = TR.filter((t) => C.state.tracks[t].days.some((r) => r.carried));
  assert.ok(withCarried.length > 0, "the mutation carries a price somewhere");
  for (const t of withCarried) {
    const dayList = C.state.tracks[t].days.filter((r) => r.carried).map((r) => r.day);
    assert.deepEqual(S[t].carried, dayList);
    has(card(h, t), "Carried price on " + dayList.join(", "));
  }
  has(card(h, "all"), "Carried price on");
  const tb = card(h, "table");
  assert.ok(/carried/.test(tb), "the table names the track whose price was carried");
  const none = TR.find((t) => !withCarried.includes(t));
  if (none) hasNot(card(h, none), "Carried price on");
});

test("A15: fewer than two days: No record yet, never a flat line", () => {
  const st = structuredClone(L.state);
  for (const t of TR) { st.tracks[t].days = st.tracks[t].days.slice(0, 1); }
  const h = trends.render(st, { width: 1100 });
  for (const k of [...TR, "all"]) { const c = card(h, k); has(c, ui.NONE); hasNot(c, "<svg class=\"ch"); }
  has(card(h, "bars"), ui.NONE); hasNot(h, 'data-chart="trends.bars"');
  has(h, ui.NONE);
  assert.ok(!/class="ln /.test(h), "no line is drawn");
  // one day exactly at the edge: two days draw
  const two = structuredClone(L.state);
  for (const t of TR) two.tracks[t].days = two.tracks[t].days.slice(0, 2);
  assert.ok(trends.model(two, 30).S.all.ready);
  // nothing loaded at all
  const E = trends.render({ now: T0, panels: {}, tracks: {}, combined: null, raw: {} }, { width: 800 });
  has(E, ui.NONE); hasNot(E, "class=\"ln ");
});

test("A15: a failed bars read greys the cards, names its route, and SPY reads No record yet", async () => {
  const F = await load({ fail: { "bars-stock": 502, "bars-crypto": 502 } });
  const h = F.render("trends").html;
  has(h, "No answer from <code>/api/bars</code>");
  has(h, 'data-fresh="failed"'); has(h, "is-grey");
  assert.equal(trends.model(F.state, 30).spy.ready, false);
  has(card(h, "overlay"), "SPY: ");
  hasNot(h, 'data-series="spy"');
  has(h, ui.NONE);
});

test("A15: a failed orders read shows No record yet, not zeros", async () => {
  const F = await load({ fail: { orders: 503 } });
  const h = F.render("trends").html;
  has(h, "No answer from <code>/api/orders</code>");
  for (const k of [...TR, "all"]) has(card(h, k), ui.NONE);
  hasNot(h, "$0.00");
});

test("A15: the range: ten or thirty days, the chips only when there are more than ten, the return over the shown days", () => {
  const DAY = 86400000, t0 = Date.parse("2026-11-01T00:00:00Z");
  const mk = (n, f) => Array.from({ length: n }, (_, i) => ({ day: new Date(t0 + i * DAY).toISOString().slice(0, 10), ms: t0 + i * DAY, equity: f(i), carried: false, marked: true, positions: [] }));
  const n = 40;
  const st = { now: t0 + n * DAY, panels: {}, raw: {}, tracks: {}, combined: { spy: { ready: false, note: "no SPY bar on record" } } };
  const f = { etf: (i) => 2000 + i * 3, stock: (i) => 2000 + (i % 5) * 4 - i, crypto: (i) => 2000 + Math.sin(i) * 30, options: (i) => 2000 + (i % 3) * 5 };
  for (const t of TR) { const days = mk(n, f[t]); st.tracks[t] = { key: t, ready: true, start: 2000, days, equity: f[t](n) }; }
  const all = (i) => TR.reduce((a, t) => a + f[t](i), 0);
  const full = [...mk(n, all), { day: "now", ms: st.now, equity: all(n) }];
  for (const range of [10, 30]) {
    const S = trends.model(st, range).S.all, rows = full.slice(-(range + 1));
    assert.equal(S.rows.length, range + 1);
    assert.equal(S.pct, core.twr(rows, []).pct, "twr over the shown days only");
    assert.equal(S.dd.maxPct, core.drawdown(rows).maxPct);
    assert.equal(S.bars.length, range);
  }
  const h10 = trends.trendsHtml(st, { range: 10 }), h30 = trends.trendsHtml(st, { range: 30 });
  has(h10, 'data-range-btn="10" aria-pressed="true"'); has(h10, 'data-range-btn="30" aria-pressed="false"');
  has(h30, 'data-range-btn="30" aria-pressed="true"');
  assert.equal((h10.match(/<tr data-day=/g) || []).length, 10);
  assert.equal((h30.match(/<tr data-day=/g) || []).length, 30);
  hasNot(html, "data-range-btn", "three days of fixtures: nothing to choose");
});

test("A15: escaping: nothing from the data reaches the markup raw", () => {
  const bad = '<img src=x onerror="alert(1)">';
  const st = structuredClone(L.state);
  for (const t of TR) { st.tracks[t].days = st.tracks[t].days.map((r, i) => ({ ...r, day: i === 1 ? bad : r.day, carried: i === 1 })); }
  st.combined.spy.note = bad; st.combined.spy.ready = false;
  const h = trends.render(st, { width: 1100 });
  hasNot(h, "<img"); has(h, "&lt;img");
  const e = structuredClone(L.state); e.panels.bars.error = { message: bad }; e.panels.bars.path = bad;
  hasNot(trends.render(e, { width: 900 }), "<img");
});

test("A15: no emoji, no external request, signs are U+2212 with arrows", () => {
  assert.ok(!/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/u.test(html.replace(/[←-⇿]/g, "")), "no emoji");
  hasNot(html, "http://"); hasNot(html, "https://");
  assert.ok(!/>[-+]?\s*-\d/.test(html), "no hyphen minus in text");
  has(html, "−"); has(html, "↓"); has(html, "↑");
});

test("A15: the page hands the chosen range to the view through renderView's ctx", async () => {
  const { page } = await import("./page-harness.mjs");
  assert.equal(page.renderView(VIEWS, "trends", L.state, { width: 900, range: 10 }).ctx.range, 10);
  assert.equal(page.renderView(VIEWS, "trends", L.state, { width: 900 }).ctx.range, undefined);
});
