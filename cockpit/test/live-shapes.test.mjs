// The shapes Alpaca really sends, as read on the first live day (2026-12-17), with ids and amounts changed.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url)), require = createRequire(import.meta.url);
const core = require(path.join(here, "..", "public", "core.js")), ui = require(path.join(here, "..", "public", "ui.js"));
const near = (a, b, tol = 1e-8) => assert.ok(Math.abs(a - b) <= tol, `${a} is not ${b}`);

const coin = (id, symbol, side, qty, px, at) => ({ id, client_order_id: "cdt-" + id, symbol, asset_class: "crypto", side, type: "market", status: "filled", filled_qty: qty, filled_avg_price: px, filled_at: at });
const stock = (id, coid, symbol, side, qty, px, at) => ({ id, client_order_id: coid, symbol, asset_class: "us_equity", side, type: "market", status: "filled", filled_qty: qty, filled_avg_price: px, filled_at: at });
const coinFee = (id, symbol, qty, price, at, date) => ({ id, activity_type: "CFEE", date, created_at: at, net_amount: "0", symbol, qty, price, description: "Coin Pair Transaction Fee (Non USD)" });
const usdFee = (id, usd, at, date) => ({ id, activity_type: "CFEE", date, created_at: at, net_amount: usd, description: "Coin Pair Transaction Fee (USD)" });
const dayFee = (id, sub, usd, date) => ({ id, activity_type: "FEE", activity_sub_type: sub, date, created_at: date + "T23:59:00Z", net_amount: usd });

// 2026-12-12 is a Saturday: its fee rows are dated Monday the 14th
const C = [
  coin("b1", "BTC/USD", "buy", "0.020000008", "40000", "2026-12-12T15:52:04Z"), coin("s1", "BTC/USD", "sell", "0.019950007", "40100", "2026-12-12T16:26:23Z"),
  coin("b2", "BTC/USD", "buy", "0.01", "41000", "2026-12-12T18:00:00Z"),
];
const CF = [
  coinFee("f1", "BTCUSD", "-0.000050001", "40000", "2026-12-12T15:52:06Z", "2026-12-14"),
  usdFee("f2", "-1.98", "2026-12-12T16:26:25Z", "2026-12-14"), usdFee("f3", "-0.03", "2026-12-12T16:26:25Z", "2026-12-14"),
  coinFee("f4", "BTCUSD", "-0.000025", "41000", "2026-12-12T18:00:02Z", "2026-12-14"),
];

test("a coin fee (net_amount 0, the fee in qty) is valued in dollars and lands on its own buy by time, not by its date", () => {
  const fe = core.attributeFees(C, CF);
  assert.deepEqual(fe.unmatched, []);
  near(fe.byFill.b1, 2.00004); near(fe.byFill.b2, 1.025);
  near(fe.byFill.s1, 2.01);   // two rows of one sale add up
  near(fe.totalUsd, fe.matchedUsd);
});

test("a nine-decimal coin sale of exactly what is held is no problem and leaves nothing", () => {
  for (const fees of [CF.slice(0, 3), []]) {   // with the real fee rows, and before they post (estimated at 25 bps)
    const st = core.replay(C.slice(0, 2), fees, 2000, { takerBps: 25 });
    assert.deepEqual(st.problems, []);
    assert.deepEqual(st.positions, []);
  }
  const over = core.replay([C[0], { ...C[1], filled_qty: "0.01995002" }], CF.slice(0, 3), 2000, {});
  assert.equal(over.problems.length, 1, "a real oversell is still named");
});

test("a crypto fee row far from every fill stays unmatched", () => {
  assert.deepEqual(core.attributeFees(C, [usdFee("f9", "-1", "2026-12-12T17:26:25Z", "2026-12-14")]).unmatched.map((r) => r.id), ["f9"]);
});

test("the account's daily REG fee goes to the day's sales and CAT to all the day's trades, across tracks, to the cent", () => {
  const orders = [
    stock("e1", "11111111-0000-4000-8000-000000000001", "QQQ", "sell", "1", "600", "2026-12-14T14:30:00Z"),
    stock("d1", "dt-1", "AAL", "buy", "20", "10", "2026-12-14T15:00:00Z"), stock("d2", "dt-2", "AAL", "sell", "20", "10", "2026-12-14T20:50:00Z"),
    stock("d3", "dt-3", "AAL", "buy", "20", "10", "2026-12-15T15:00:00Z"), ...C,
  ];
  const reg = core.attributeFees(orders, [dayFee("r", "REG", "-0.04", "2026-12-14")]);
  assert.deepEqual(reg.byFill, { e1: 0.03, d2: 0.01 });
  const cat = core.attributeFees(orders, [dayFee("c", "CAT", "-0.05", "2026-12-14")]);
  assert.deepEqual(cat.byFill, { e1: 0.03, d1: 0.01, d2: 0.01 });
  assert.deepEqual(core.attributeFees(orders, [dayFee("x", "REG", "-0.01", "2026-12-15")]).unmatched.length, 1, "no sale that day: shown, not spread");
});

test("a daily decision with no order says so, with what was too small to send", () => {
  const rec = (p) => [{ kind: "decision", seq: 1, ts_utc: "2026-12-17T01:17:16Z", payload: { strategy: "VolTarget", symbol: "QQQ", ...p } }];
  const small = rec({ intended_orders: [], skipped_small: [{ side: "buy", symbol: "QQQ", qty: 0.001072, notional: 0.69 }] });
  const e = core.events([], small, { track: "etf" })[0];
  assert.equal(e.kind, "decision"); assert.equal(e.side, undefined);
  assert.equal(ui.noOrderText(e.noOrder), "none, too small to send: buy QQQ 0.001072 ($0.69)");
  assert.equal(ui.noOrderText(core.noOrderOf(rec({ intended_orders: [] })[0].payload)), "none, the rule asked for no trade");
  assert.equal(core.noOrderOf({ intended_orders: [{ symbol: "QQQ" }] }), null);
  assert.equal(core.noOrderOf({ decision: { symbol: "AAL" } }), null, "a trader's decision carries no such list");
});

test("a nine-decimal ledger fill equals the broker's: the ledgers check stays ok", () => {
  const led = C.map((o, i) => ({ kind: "fill", seq: i + 1, ts_utc: o.filled_at, payload: { order_id: o.id, client_order_id: o.client_order_id, symbol: o.symbol, side: o.side, qty: Number(o.filled_qty), price: Number(o.filled_avg_price), cumulative_qty: Number(o.filled_qty) } }));
  const t = (fills) => ({ positions: [], pnl: 0, fills });
  const r = core.reconcile({ etf: t([]), stock: t([]), crypto: t(core.fillsOf(C)) }, { positions: [], account: { equity: "100000" } }, { etf: [], stock: [], crypto: led }, { accountBaseUsd: 100000 });
  assert.deepEqual(r.byKey.ledgers.differences, []);
});

test("a coin fee row with a rounded price still takes its exact coins: buying and selling all leaves nothing", () => {
  const o = [coin("e", "ETH/USD", "buy", "0.690050665", "1444.799", "2026-12-11T22:30:16Z"), coin("x", "ETH/USD", "sell", "0.688325538", "1448.95", "2026-12-11T23:55:06Z")];
  const st = core.replay(o, [coinFee("f", "ETHUSD", "-0.001725127", "1444.79", "2026-12-11T22:30:18Z", "2026-12-11")], 2000, { takerBps: 25 });
  assert.deepEqual([st.positions, st.problems], [[], []]);
});

test("a broker fill younger than 10 minutes with no ledger line is waiting, and red after that", () => {
  const sold = coin("w1", "BTC/USD", "sell", "0.01", "40000", "2026-12-17T20:50:51Z");
  const led = [{ kind: "fill", seq: 1, ts_utc: "2026-12-17T18:00:00Z", payload: { order_id: "b2", qty: 0.01, price: 41000, side: "buy", symbol: "BTC/USD" } }];
  const t = (fills) => ({ positions: [], pnl: 0, fills });
  const run = (now) => core.reconcile({ etf: t([]), stock: t([]), crypto: t(core.fillsOf([C[2], sold])), options: t([]) }, { positions: [], account: { equity: "100000" } },
    { etf: [], stock: [], crypto: led, options: [] }, { accountBaseUsd: 100000, nowMs: Date.parse(now) });
  const w = run("2026-12-17T20:55:24Z").byKey.ledgers;
  assert.deepEqual([w.status, w.differences.length, w.waiting.length, w.waiting[0].count], ["wait", 0, 1, 1]);
  assert.equal(w.rows.find((r) => r.track === "crypto").waiting.until, "2026-12-17T21:00:51.000Z");
  const r = run("2026-12-17T21:01:00Z").byKey.ledgers;
  assert.deepEqual([r.status, r.differences[0].kind], ["red", "behind"]);
  assert.equal(run("2026-12-17T20:55:24Z").status, "wait", "the page's verdict is waiting, not failed");
  const strip = require(path.join(here, "..", "public", "views", "checks-strip.js"));
  const html = strip.render({ checks: run("2026-12-17T20:55:24Z"), panels: {} });
  assert.ok(html.includes('data-check="ledgers" data-status="wait"') && html.includes("1 new fill not in the ledger yet"), html.slice(0, 400));
  assert.ok(html.includes("1 waiting for the ledger") && html.includes("Red if still missing at"));
});

// As read on 2026-12-28 (ids and amounts changed): the daily ETF run sent two orders at 2026-12-25T01:17Z, they filled at Monday's open,
// and its ledger gets their fill lines only at its next run (.github/workflows/paper-run.yml), Tuesday 01:15 UTC.
const CRON = JSON.parse(fs.readFileSync(path.join(here, "..", "public", "architecture.json"), "utf8")).schedules.etf_order_run;
const etfDay = () => {
  const o = [stock("q1", "e7000000-0000-4000-8000-000000000001", "QQQ", "buy", "0.75", "672", "2026-12-28T14:30:01Z"),
             stock("q2", "e7000000-0000-4000-8000-000000000002", "BIL", "sell", "5.5", "91.3", "2026-12-28T14:30:01Z")];
  const led = [];
  o.forEach((x) => {
    led.push({ kind: "order", ts_utc: "2026-12-25T01:17:18Z", payload: { client_order_id: x.client_order_id, order: { symbol: x.symbol, side: x.side } } });
    led.push({ kind: "note", ts_utc: "2026-12-25T01:17:18Z", payload: { msg: "order submitted, not yet filled", client_order_id: x.client_order_id, order_id: x.id, status: "accepted" } });
  });
  led.push({ kind: "decision", ts_utc: "2026-12-26T01:17:08Z", payload: {} });
  const t = (fills) => ({ positions: [], pnl: 0, fills });
  const run = (now, ledger) => core.reconcile({ etf: t(core.fillsOf(o)), stock: t([]), crypto: t([]), options: t([]) }, { positions: [], account: { equity: "100000" } },
    { etf: ledger || led, stock: [], crypto: [], options: [] }, { accountBaseUsd: 100000, nowMs: Date.parse(now), etfRunCron: CRON });
  return { o, led, run };
};

test("the daily ETF run's next run: the first 01:15 UTC of a Tuesday to Saturday after the fill, the workflow's own schedule", () => {
  const next = (iso) => new Date(core.nextEtfRunMs(Date.parse(iso), CRON)).toISOString();
  assert.equal(next("2026-12-28T14:30:01Z"), "2026-12-29T01:15:00.000Z", "Monday's open: Tuesday's run");
  assert.equal(next("2026-12-29T01:00:00Z"), "2026-12-29T01:15:00.000Z", "before the run of the same day");
  assert.equal(next("2026-12-25T20:00:00Z"), "2026-12-26T01:15:00.000Z", "Friday's session: Saturday's run");
  assert.equal(next("2026-12-26T01:15:00Z"), "2026-12-29T01:15:00.000Z", "at the run itself: the next one, past Sunday and Monday");
  assert.equal(next("2026-12-27T12:00:00Z"), "2026-12-29T01:15:00.000Z");
  const yml = fs.readFileSync(path.join(here, "..", "..", ".github", "workflows", "paper-run.yml"), "utf8");
  const crons = [...yml.matchAll(/^\s*- cron:\s*"([^"]+)"/gm)].map((m) => m[1]);
  assert.deepEqual(crons, [CRON], "architecture.json holds the workflow's schedule (scripts/cockpit_architecture.py)");
  assert.equal(new Date(core.nextEtfRunMs(Date.parse("2026-12-28T14:30:01Z"), "5 23 * * 0,3")).toISOString(), "2026-12-30T23:05:00.000Z", "the schedule is read, not typed");
  for (const bad of [undefined, "", "*/5 * * * *", "15 1 1 * *", "15 1 * * mon"]) assert.ok(Number.isNaN(core.nextEtfRunMs(Date.parse("2026-12-28T14:30:01Z"), bad)), String(bad));
});

test("an ETF fill of an order the ledger already names is waiting until the next daily run is due, and red after it", () => {
  const { led, run } = etfDay();
  const w = run("2026-12-28T16:18:15Z");
  assert.equal(w.status, "wait", "the page's verdict is waiting, not failed");
  const row = w.byKey.ledgers.rows.find((r) => r.track === "etf");
  assert.deepEqual([row.status, row.differences.length, row.waiting.count, row.waiting.why, row.waiting.until], ["wait", 0, 2, "daily_run", "2026-12-29T02:15:00.000Z"]);
  assert.equal(run("2026-12-29T02:14:59Z").byKey.ledgers.status, "wait", "an hour's allowance for a late run");
  const late = run("2026-12-29T02:15:01Z").byKey.ledgers;
  assert.deepEqual([late.status, late.differences.map((d) => [d.kind, d.value])], ["red", [["behind", -2]]], "no run wrote the fills: the ledger is behind");
  // the run came and wrote lines but not the fills: missing, whatever the hour
  const ran = led.concat([{ kind: "decision", ts_utc: "2026-12-29T01:17:08Z", payload: {} }]);
  assert.deepEqual(run("2026-12-29T01:20:00Z", ran).byKey.ledgers.differences.map((d) => d.kind), ["missing_in_ledger", "missing_in_ledger"]);
  // the run wrote both fills: ok
  const done = ran.concat([{ kind: "fill", ts_utc: "2026-12-29T01:17:09Z", payload: { order_id: "q1", symbol: "QQQ", side: "buy", qty: 0.75, price: 672, cumulative_qty: 0.75 } },
                           { kind: "fill", ts_utc: "2026-12-29T01:17:09Z", payload: { order_id: "q2", symbol: "BIL", side: "sell", qty: 5.5, price: 91.3, cumulative_qty: 5.5 } }]);
  assert.equal(run("2026-12-29T01:20:00Z", done).byKey.ledgers.status, "ok");
  const strip = require(path.join(here, "..", "public", "views", "checks-strip.js"));
  const html = strip.render({ checks: w, panels: {} });
  assert.ok(html.includes('data-check="ledgers" data-status="wait"') && html.includes("2 new fills not in the ledger yet"), html.slice(0, 400));
  assert.ok(html.includes("the daily run writes a fill at its next run") && html.includes("Red if still missing at") && !html.includes("a few minutes behind"), html);
});

test("an ETF fill of an order the ledger does not name gets the ten minutes of any fill, then red", () => {
  const { led, run } = etfDay();
  const bare = led.filter((r) => !(r.payload.client_order_id || "").endsWith("2"));   // the ledger never heard of the BIL order
  const r = run("2026-12-28T16:18:15Z", bare).byKey.ledgers, row = r.rows.find((x) => x.track === "etf");
  assert.deepEqual([r.status, r.differences.map((d) => [d.kind, d.value, d.orderIds])], ["red", [["behind", -1, ["q2"]]]]);
  assert.deepEqual([row.waiting.count, row.waiting.orderIds], [1, ["q1"]], "the named order still waits for its run");
  assert.equal(run("2026-12-28T14:35:00Z", bare).byKey.ledgers.status, "wait", "inside ten minutes both wait");
  // no clock given: nothing can wait
  const noClock = core.reconcile({ etf: { positions: [], pnl: 0, fills: core.fillsOf(etfDay().o) }, stock: { positions: [], pnl: 0, fills: [] }, crypto: { positions: [], pnl: 0, fills: [] }, options: { positions: [], pnl: 0, fills: [] } },
    { positions: [], account: { equity: "100000" } }, { etf: led, stock: [], crypto: [], options: [] }, { accountBaseUsd: 100000 });
  assert.deepEqual(noClock.byKey.ledgers.differences.map((d) => [d.kind, d.value]), [["behind", -2]]);
  // no schedule given: the ten minutes of any fill
  const noCron = (now) => core.reconcile({ etf: { positions: [], pnl: 0, fills: core.fillsOf(etfDay().o) }, stock: { positions: [], pnl: 0, fills: [] }, crypto: { positions: [], pnl: 0, fills: [] }, options: { positions: [], pnl: 0, fills: [] } },
    { positions: [], account: { equity: "100000" } }, { etf: led, stock: [], crypto: [], options: [] }, { accountBaseUsd: 100000, nowMs: Date.parse(now) }).byKey.ledgers;
  assert.deepEqual([noCron("2026-12-28T14:35:00Z").status, noCron("2026-12-28T16:18:15Z").status], ["wait", "red"]);
});

test("an order that never traded is drawn faint on the tape", () => {
  const row = (status) => ui.tapeRow({ kind: "SELL", symbol: "CMPS", track: "stock", at: "2026-12-17T18:56:01Z", status, detail: { limit: 11.6, qty: 31 }, isLeg: true, eventId: null });
  assert.ok(row("canceled").startsWith('<div class="tr is-off">'));
  assert.ok(row("new").startsWith('<div class="tr">'));
});
