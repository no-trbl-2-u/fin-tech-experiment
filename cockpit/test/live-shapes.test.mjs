// The shapes Alpaca really sends, as read on the first live day (2026-12-17), with ids and amounts changed.
import test from "node:test";
import assert from "node:assert/strict";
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

test("an order that never traded is drawn faint on the tape", () => {
  const row = (status) => ui.tapeRow({ kind: "SELL", symbol: "CMPS", track: "stock", at: "2026-12-17T18:56:01Z", status, detail: { limit: 11.6, qty: 31 }, isLeg: true, eventId: null });
  assert.ok(row("canceled").startsWith('<div class="tr is-off">'));
  assert.ok(row("new").startsWith('<div class="tr">'));
});
