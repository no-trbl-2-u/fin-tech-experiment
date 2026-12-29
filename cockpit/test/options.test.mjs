// Options pot (spec 41, options chunk, A?options-pot): cockpit/public/core.js rebuilds the options spread pot from the broker's
// order list. The engine side of the same sums is tests/test_cockpit_options_matches_engine.py; this file pins the page's own rules.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import path from "node:path";

const here = path.dirname(fileURLToPath(import.meta.url));
const FIX = path.join(here, "fixtures");
const require = createRequire(import.meta.url);
const core = require(path.join(here, "..", "public", "core.js"));
const json = (f) => JSON.parse(fs.readFileSync(path.join(FIX, f), "utf8"));
const limits = json("../../public/limits.json");
const START = limits.options.pot_usd;
const orders = json("orders-options.json");
const MARKS = { "SPY|2027-01-15|call|717|722": 2.6, "QQQ|2027-01-15|put|595|600": 1.2, "IWM|2027-01-15|call|240|245": 2.1 };
const near = (a, b, msg) => assert.ok(Math.abs(a - b) < 1e-9, `${msg || ""} ${a} vs ${b}`);
const clone = (x) => JSON.parse(JSON.stringify(x));

test("the osp- prefix is the options track; a bare id and the other prefixes are not", () => {
  assert.equal(core.trackOfClientOrderId("osp-2026-12-10-1-00000001"), "options");
  assert.equal(core.trackOfClientOrderId("dt-x"), "stock");
  assert.equal(core.trackOfClientOrderId("cdt-x"), "crypto");
  assert.equal(core.trackOfClientOrderId("e1000000-0000-4000-8000-000000000001"), "etf");
  assert.equal(core.trackOfClientOrderId("xosp-1"), "unknown");
  assert.equal(core.SPREAD_PREFIX, limits.options.prefix, "the page's prefix is the config's");
});

test("attribute puts every spread parent on options, its legs with it, and nothing else there", () => {
  const by = core.attribute(orders);
  assert.equal(by.options.length, orders.length);
  assert.ok(by.options.every((o) => o.legs.length === 2), "legs stay on the parent");
  assert.deepEqual([by.etf, by.stock, by.crypto, by.unknown].map((l) => l.length), [0, 0, 0, 0]);
  // a leg listed on its own goes through its parent, not to the daily loop
  const parent = orders[0], leg = { ...parent.legs[0], parent_order_id: parent.id };
  const flat = core.attribute([{ ...parent, legs: null }, leg]);
  assert.equal(flat.options.length, 2);
  assert.equal(flat.unknown.length + flat.etf.length, 0);
});

test("a spread order gives no share fill: no stock fee can attach to it", () => {
  assert.deepEqual(core.fillsOf(orders), []);
  const fee = [{ id: "f1", activity_type: "FEE", date: "2026-12-10", net_amount: "-0.05", activity_sub_type: "REG", symbol: "" }];
  const r = core.attributeFees(orders, fee);
  assert.equal(r.unmatched.length, 1, "the fee finds no fill");
  assert.deepEqual(r.byFill, {});
});

test("replaySpreads: x100, net prices, a credit's held-back cash, a part-filled order's hold", () => {
  const st = core.replaySpreads(core.attribute(orders).options, START);
  assert.deepEqual(st.problems, []);
  // SPY debit 3 at 2.10 then 1 closed at 2.45: cash -630 + 245; QQQ credit 2 at 1.45: +290; IWM debit 1 at 1.95: -195
  near(st.cash, 2000 - 630 + 245 + 290 - 195);
  near(st.realized, 35, "the closed contract earned (2.45 - 2.10) * 100");
  assert.deepEqual(st.units.map((u) => [u.key, u.qty, u.netSide]), [
    ["IWM|2027-01-15|call|240|245", 1, "debit"], ["QQQ|2027-01-15|put|595|600", 2, "credit"], ["SPY|2027-01-15|call|717|722", 2, "debit"]]);
  near(st.creditWidthUsd, 5 * 100 * 2, "a credit holds its width back");
  assert.equal(st.pending.length, 1);
  near(st.pending[0].holdUsd, 3 * 100 * 2.0, "an open order holds the loss of the contracts not yet filled");
  near(st.freeCash, st.cash - 1000 - 600);
  near(st.openRiskUsd, 600 + 195 + 2 * 100 * (5 - 1.45) + 2 * 100 * 2.1);
  assert.deepEqual(st.positions.map((p) => [p.symbol, p.qty]).sort(), [
    ["IWM270115C00240000", 1], ["IWM270115C00245000", -1], ["QQQ270115P00595000", 2], ["QQQ270115P00600000", -2],
    ["SPY270115C00717000", 2], ["SPY270115C00722000", -2]].sort());
});

test("markSpreads: equity is cash plus debit values less credit values, a mark kept between 0 and the width", () => {
  const st = core.replaySpreads(core.attribute(orders).options, START);
  const m = core.markSpreads(st, MARKS);
  near(m.equity, st.cash + 2 * 100 * 2.6 + 1 * 100 * 2.1 - 2 * 100 * 1.2);
  near(m.pnl, m.equity - START);
  near(m.unrealized + m.realized, m.pnl);
  const wild = core.markSpreads(st, { ...MARKS, "SPY|2027-01-15|call|717|722": 99, "QQQ|2027-01-15|put|595|600": -4 });
  near(wild.equity, st.cash + 2 * 100 * 5 + 100 * 2.1 - 0, "99 is kept at the width, -4 at 0");
  const none = core.markSpreads(st, {});
  assert.ok(none.units.every((u) => !u.marked), "no mark: valued at entry, and it says so");
  near(none.equity, st.cash + 2 * 100 * 2.1 + 100 * 1.95 - 2 * 100 * 1.45);
});

test("spreadMarkOf: the bought leg's price less the sold leg's, kept inside 0 and the width, none when a leg has no price", () => {
  const st = core.replaySpreads(core.attribute(orders).options, START);
  const u = st.units.find((x) => x.key.startsWith("SPY"));
  near(core.spreadMarkOf(u, { SPY270115C00717000: 10.3, SPY270115C00722000: 7.7 }), 2.6);
  near(core.spreadMarkOf(u, { SPY270115C00717000: 1, SPY270115C00722000: 7 }), 0);
  near(core.spreadMarkOf(u, { SPY270115C00717000: 20, SPY270115C00722000: 1 }), 5);
  assert.equal(core.spreadMarkOf(u, { SPY270115C00717000: 1 }), undefined);
});

test("spreadMarkOf: a credit unit is worth the sold leg's price less the bought leg's, what buying it back costs (engine/spreadtrade/quotes.py)", () => {
  const st = core.replaySpreads(core.attribute(orders).options, START);
  const u = st.units.find((x) => x.key.startsWith("QQQ"));
  assert.equal(u.netSide, "credit");
  near(core.spreadMarkOf(u, { QQQ270115P00595000: 2.4, QQQ270115P00600000: 3.6 }), 1.2, "sold 3.6 less bought 2.4");
  near(core.spreadMarkOf(u, { QQQ270115P00595000: 3, QQQ270115P00600000: 1 }), 0, "kept at 0");
  near(core.spreadMarkOf(u, { QQQ270115P00595000: 1, QQQ270115P00600000: 9 }), 5, "kept at the width");
  assert.equal(core.spreadMarkOf(u, { QQQ270115P00600000: 3.6 }), undefined);
  // the pot at the account's leg prices is the pot at the engine's marks (MARKS): the credit unit is a debt of 2 x 100 x 1.2
  const prices = Object.fromEntries(json("positions-options.json").map((p) => [p.symbol, Number(p.current_price)])), marks = {};
  for (const x of st.units) marks[x.key] = core.spreadMarkOf(x, prices);
  near(core.markSpreads(st, marks).equity, core.markSpreads(st, MARKS).equity);
  // and it is the broker's own sum: cash plus each leg at its price, a sold leg negative
  const legs = json("positions-options.json").reduce((a, p) => a + (p.side === "short" ? -1 : 1) * Number(p.qty) * 100 * Number(p.current_price), 0);
  near(core.markSpreads(st, marks).equity, st.cash + legs);
});

test("the parent's own net price is never used: only the legs are priced", () => {
  const bent = clone(orders);
  bent.forEach((o) => { o.filled_avg_price = "123.45"; });
  const a = core.replaySpreads(core.attribute(orders).options, START), b = core.replaySpreads(core.attribute(bent).options, START);
  assert.equal(a.cash, b.cash);
});

test("a credit order's limit price may carry either sign: the hold uses its size", () => {
  const flip = clone(orders);
  flip.forEach((o) => { if (o.limit_price) o.limit_price = o.limit_price.startsWith("-") ? o.limit_price.slice(1) : "-" + o.limit_price; });
  const a = core.replaySpreads(core.attribute(orders).options, START), b = core.replaySpreads(core.attribute(flip).options, START);
  assert.equal(a.freeCash, b.freeCash);
});

test("kinds are told from the strikes: a bull put is a credit, a bear put a debit, a bull call a debit, a bear call a credit", () => {
  const mk = (right, longK, shortK) => {
    const o = clone(orders[0]);
    const occ = (k) => `SPY270115${right}${String(k * 1000).padStart(8, "0")}`;
    o.legs[0].symbol = occ(longK); o.legs[1].symbol = occ(shortK);
    return core.spreadOrders([o]).orders[0].netSide;
  };
  assert.deepEqual([mk("P", 595, 600), mk("P", 600, 595), mk("C", 717, 722), mk("C", 722, 717)], ["credit", "debit", "debit", "credit"]);
});

test("fail closed: uneven legs, a close of more than is held, a close of an unheld unit, an unreadable order are problems and count nothing", () => {
  const uneven = clone(orders);
  uneven.find((o) => o.status === "partially_filled").legs[1].filled_qty = "0";
  const st = core.replaySpreads(core.attribute(uneven).options, START);
  assert.ok(st.problems.some((p) => /unevenly/.test(p)));
  assert.ok(!st.units.some((u) => u.key.startsWith("IWM")), "the uneven order is not a unit");

  const big = clone(orders);
  const close = big.find((o) => o.legs[0].position_intent === "sell_to_close");
  close.qty = "9"; close.legs.forEach((l) => { l.qty = "9"; l.filled_qty = "9"; });
  const st2 = core.replaySpreads(core.attribute(big).options, START);
  assert.ok(st2.problems.some((p) => /but 3 held/.test(p)), st2.problems.join(";"));
  assert.equal(st2.units.find((u) => u.key.startsWith("SPY")).qty, 3, "the close is not applied");

  const orphan = clone(orders).filter((o) => o.legs[0].position_intent !== "buy_to_open" || !o.legs[0].symbol.startsWith("SPY270115C00717"));
  assert.ok(core.replaySpreads(core.attribute(orphan).options, START).problems.some((p) => /not held/.test(p)));

  const odd = clone(orders);
  odd[0].legs = odd[0].legs.slice(0, 1);
  assert.ok(core.spreadOrders(odd).problems.some((p) => /1 legs/.test(p)));
  const mixed = clone(orders);
  mixed[0].legs[0].position_intent = "buy_to_close";
  assert.ok(core.spreadOrders(mixed).problems.some((p) => /intent/.test(p)));
});

test("spreadFills: one fill for each order that filled, in contracts at a net price", () => {
  const f = core.spreadFills(orders);
  assert.equal(f.length, 4, "the cancelled order has none");
  const first = f.find((x) => x.side === "open" && x.unit.startsWith("SPY"));
  assert.equal(first.qty, 3);
  near(first.price, 2.1);
  near(first.usd, 630);
});

test("replaySpreads until: only fills before the boundary count", () => {
  const until = Date.parse("2026-12-11T00:00:00Z");
  const st = core.replaySpreads(core.attribute(orders).options, START, { until });
  near(st.cash, 2000 - 630 + 290);
  assert.equal(st.pending.length, 0, "the IWM order was sent after the boundary");
});

test("core.js still loads in a sandbox with no other global", () => {
  assert.equal(typeof core.replaySpreads, "function");
  assert.ok(!/fetch\(|Date\.now|new Date\(\)/.test(fs.readFileSync(path.join(here, "..", "public", "core.js"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "")));
});
