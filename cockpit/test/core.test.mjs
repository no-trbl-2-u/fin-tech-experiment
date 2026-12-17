// Spec 41, chunk 41.2 (A3, A4, A5): cockpit/public/core.js on the fixtures. Run by tests/test_cockpit_node.py, or: node --test cockpit/test/
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import path from "node:path";

const here = path.dirname(fileURLToPath(import.meta.url));
const FIX = path.join(here, "fixtures");
const CORE = path.join(here, "..", "public", "core.js");
const require = createRequire(import.meta.url);
const core = require(CORE);
const json = (f) => JSON.parse(fs.readFileSync(path.join(FIX, f), "utf8"));
const jsonl = (f) => fs.readFileSync(path.join(FIX, f), "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
const limits = json("../../public/limits.json");
const START = limits.stock.pot_usd; // each pot starts at this (ETF: engine/slice.py VIRTUAL_USD, the same $2,000)
const orders = json("orders.json"), fees = json("fees.json");
const ledgers = { etf: jsonl("ledger-etf.jsonl"), stock: jsonl("ledger-stock.jsonl"), crypto: jsonl("ledger-crypto.jsonl") };
const PRICES = { QQQ: 640, "ETH/USD": 1456 };
const close = (a, b, msg) => assert.ok(Math.abs(a - b) < 1e-6, `${msg || ""} ${a} vs ${b}`);

function track(name) {
  const by = core.attribute(orders);
  const fe = core.attributeFees(orders, fees);
  const st = core.replay(by[name], fe, START, { ledger: ledgers[name], takerBps: limits.crypto.fee_taker_bps });
  return { st, m: core.mark(st, PRICES), fe };
}

test("two ways of loading give the same API: Node module and a browser script", () => {
  const src = fs.readFileSync(CORE, "utf8");
  const sandbox = { Intl };
  sandbox.self = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(src, sandbox, { filename: "core.js" });
  assert.equal(typeof sandbox.CockpitCore, "object", "one global, CockpitCore");
  assert.deepEqual(Object.keys(sandbox.CockpitCore).sort(), Object.keys(core).sort());
  assert.equal(sandbox.module, undefined);
  assert.equal(sandbox.CockpitCore.trackOfClientOrderId("dt-x"), "stock");
  assert.deepEqual(Object.keys(sandbox).filter((k) => !["Intl", "self", "CockpitCore"].includes(k)), [], "no other global leaks");
});

test("core.js touches no network, no clock, no DOM", () => {
  const src = fs.readFileSync(CORE, "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  for (const bad of ["fetch(", "XMLHttpRequest", "Date.now", "new Date()", "document.", "window.", "setTimeout", "require("]) {
    assert.ok(!src.includes(bad), bad);
  }
});

// ---- A3 ----
test("A3: every fixture order is on one track; a leg rides with its parent", () => {
  const by = core.attribute(orders);
  assert.deepEqual(Object.fromEntries(Object.entries(by).map(([k, v]) => [k, v.map((o) => o.symbol + ":" + o.side)])), {
    etf: ["QQQ:buy", "QQQ:buy"], stock: ["AAL:buy", "DAL:buy"], crypto: ["BTC/USD:buy", "BTC/USD:sell", "ETH/USD:buy", "ETH/USD:sell"], options: [], unknown: [],
  });
  assert.equal(by.stock[0].legs.length, 2, "legs stay on the parent");
  const total = Object.values(by).reduce((n, v) => n + v.length, 0);
  assert.equal(total, orders.length);
  const ids = Object.values(by).flat().map((o) => o.id);
  assert.equal(new Set(ids).size, ids.length, "none twice");
});

test("A3: a leg listed on its own is placed through its parent; one with no parent is unknown", () => {
  const parent = orders.find((o) => o.client_order_id.startsWith("dt-") && o.legs);
  const leg = { ...parent.legs[0], parent_order_id: parent.id };
  const by = core.attribute([parent, leg]);
  assert.equal(by.stock.length, 1, "the nested leg is not a second order");
  const flat = { ...parent.legs[0] }; // no parent_order_id: a bare UUID, a bracket leg
  const by2 = core.attribute([flat]);
  assert.deepEqual([by2.etf.length, by2.unknown.length], [0, 1], "not the daily loop's");
  const byParent = core.attribute([{ ...parent, legs: null }, { ...parent.legs[0], parent_order_id: parent.id }]);
  assert.equal(byParent.stock.length, 2, "a flat list: the leg goes to its parent's track");
  assert.equal(byParent.unknown.length, 0);
});

test("A3: orders it cannot place go under unknown", () => {
  const odd = [{ id: "z1", client_order_id: "manual-123", symbol: "SPY", side: "buy" }, { id: "z2", client_order_id: null }, { id: "z3" },
    { id: "z4", client_order_id: "xdt-1" }, { id: "z5", client_order_id: "e1000000-0000-4000-8000-000000000001", parent_order_id: "gone" }];
  const by = core.attribute(odd);
  assert.equal(by.unknown.length, 5);
  assert.equal(core.attribute([]).unknown.length, 0);
  assert.equal(core.attribute(undefined).etf.length, 0);
});

test("A3: prefixes decide: cdt- is crypto, dt- is stock, the -stop id follows its parent", () => {
  const t = core.trackOfClientOrderId;
  assert.equal(t("cdt-2026-12-11-1-00000001"), "crypto");
  assert.equal(t("cdt-2026-12-11-1-00000001-stop"), "crypto");
  assert.equal(t("dt-2026-12-11-1-x"), "stock");
  assert.equal(t("e1000000-0000-4000-8000-000000000001"), "etf");
  assert.equal(t("E1000000-0000-4000-8000-000000000001"), "etf");
  assert.equal(t("e1000000-0000-4000-8000-00000000000"), "unknown");
});

// ---- A4 (numbers from the repo's own pots, see fixtures README) ----
test("A4: ETF track equals engine/slice.py on the fixtures", () => {
  const { st, m } = track("etf");
  assert.equal(core.cents(m.cash), 1179.0);
  assert.equal(core.cents(m.equity), 1999.0);
  assert.equal(core.cents(m.pnl), -1.0);
  assert.deepEqual(st.positions.map((p) => [p.symbol, p.qty]), [["QQQ", 1.28125]]);
  assert.deepEqual(st.problems, []);
});

test("A4: stock track equals engine/daytrade/pot.py (flat, fees in)", () => {
  const { st, m } = track("stock");
  assert.equal(core.cents(m.cash), 2009.52);
  assert.equal(core.cents(m.equity), 2009.52);
  assert.equal(core.cents(m.realized), 9.52);
  assert.equal(st.positions.length, 0);
  assert.deepEqual(st.closed.map((c) => core.cents(c.pnl)), [19.78, -10.26]);
});

test("A4: crypto track equals engine/cryptotrade/pot.py (coin fee on the buy)", () => {
  const { st, m } = track("crypto");
  assert.equal(core.cents(m.cash), 1262.37);
  assert.equal(core.cents(m.equity), 1988.55);
  assert.equal(core.cents(m.realized), -12.63);
  assert.equal(core.cents(m.unrealized), 1.18);
  assert.deepEqual(st.positions.map((p) => [p.symbol, p.qty]), [["ETH/USD", 0.49875]]);
  assert.equal(st.estimatedFees, 0);
});

test("A4: the three pots add to the account's move, to the cent", () => {
  const sum = core.TRACKS.reduce((n, t) => n + track(t).m.pnl, 0);
  assert.equal(core.cents(sum), -2.93);
  assert.equal(core.cents(Number(json("account.json").equity) - 100000), -2.93);
});

test("A4: a position with no price is marked at its last fill and flagged", () => {
  const { st } = track("crypto");
  const m = core.mark(st, {});
  assert.equal(m.positions[0].marked, false);
  assert.equal(m.positions[0].price, 1450);
  const m2 = core.mark(st, { ETHUSD: 1456 });
  assert.equal(m2.positions[0].marked, true, "a symbol without the slash is found");
});

test("fees: every fixture fee row lands on the order it is about", () => {
  const fe = core.attributeFees(orders, fees);
  assert.deepEqual(fe.unmatched, []);
  assert.deepEqual(fe.byFill, {
    "b1000000-0000-4000-8000-000000000002": 0.02, // AAL sold on its target leg
    "b2000000-0000-4000-8000-000000000002": 0.01, // DAL sold on its stop leg
    "c1000000-0000-4000-8000-000000000001": 2.34, // BTC buy, CFEE in the coin
    "c1000000-0000-4000-8000-000000000002": 2.31, // BTC sell, CFEE in USD
    "c2000000-0000-4000-8000-000000000001": 1.8125, // ETH buy
  });
  assert.equal(fe.totalUsd, fe.matchedUsd);
});

test("fees: a row that matches nothing is returned, not spread; two matches split by notional and add up", () => {
  const stray = { id: "f9", activity_type: "FEE", date: "2026-11-01", net_amount: "-0.50", symbol: "AAL" };
  const fe = core.attributeFees(orders, [...fees, stray]);
  assert.deepEqual(fe.unmatched.map((r) => r.id), ["f9"]);
  const two = [orders[2].legs[0], { ...orders[2].legs[0], id: "x2", filled_qty: "15", client_order_id: "dt-x" }]
    .map((l, i) => ({ ...orders[2], id: "p" + i, client_order_id: "dt-" + i, legs: [l] }));
  const split = core.attributeFees(two, [fees[0]]);
  const parts = Object.values(split.byFill);
  assert.equal(parts.length, 2);
  close(parts[0] + parts[1], 0.02, "split adds up to the row");
});

test("fees: a crypto fill with no fee row is estimated at the taker rate and counted", () => {
  const by = core.attribute(orders);
  const st = core.replay(by.crypto, [], START, { takerBps: 25 });
  assert.equal(st.estimatedFees, 3, "three crypto fills are filled; the ETH stop is still resting");
  const st0 = core.replay(by.crypto, [], START);
  assert.equal(st0.estimatedFees, 0);
});

test("slippage: fill against est_price, decision entry, or the exit's trigger, in dollars", () => {
  const dec = [{ kind: "decision", payload: { client_order_id: "cdt-x", decision: { entry: 100 } } }];
  const f = (o) => ({ key: "k", coid: "cdt-x", symbol: "S", trigger: null, ...o });
  let s = core.slippage([f({ side: "buy", qty: 2, price: 101 })], dec);
  assert.equal(s.totalUsd, 2); assert.equal(s.perFill[0].source, "decision");
  const est = [...dec, { kind: "order", payload: { client_order_id: "cdt-x", order: { est_price: 99 } } }];
  s = core.slippage([f({ side: "buy", qty: 2, price: 101 })], est);
  assert.equal(s.totalUsd, 4); assert.equal(s.perFill[0].source, "est_price");
  s = core.slippage([f({ side: "sell", qty: 2, price: 97, trigger: 98 })], est);
  assert.equal(s.totalUsd, 2); assert.equal(s.perFill[0].source, "trigger");
  s = core.slippage([f({ side: "sell", qty: 2, price: 99, trigger: 98 })], est);
  assert.equal(s.totalUsd, -2, "a better price is a gain");
  s = core.slippage([f({ coid: "none", side: "buy", qty: 1, price: 5 })], est);
  assert.deepEqual([s.totalUsd, s.missing], [0, 1]);
});

test("slippage on the fixtures: the DAL gap and the BTC stop are the cost", () => {
  const s = core.slippage(core.fillsOf(orders), [...ledgers.etf, ...ledgers.stock, ...ledgers.crypto]);
  const by = Object.fromEntries(s.perFill.map((p) => [p.key, p.usd]));
  close(by["b2000000-0000-4000-8000-000000000002"], 0.25, "DAL stop 48 filled 47.95 x 5");
  close(by["c1000000-0000-4000-8000-000000000002"], 1.995, "BTC stop 46500 filled 46400 x 0.01995");
  assert.equal(s.missing, 0);
});

// ---- A5 ----
test("A5: the four parts add up to the total on every track, and the cent figures add exactly", () => {
  for (const t of core.TRACKS) {
    const { m } = track(t), p = core.pnlParts(m);
    close(p.realized + p.unrealized + p.fees + p.slippage, p.total, t);
    close(p.total, m.pnl, t + " total is equity less start");
    const c = p.cents;
    assert.equal(Math.round((c.realized + c.unrealized + c.fees + c.slippage) * 100), Math.round(c.total * 100), t + " cents");
  }
});

test("A5: fees and slippage are shown once, not inside realized and unrealized as well", () => {
  const stock = core.pnlParts(track("stock").m);
  close(stock.fees, -0.03); // 0.02 + 0.01 billed
  close(stock.realized, 9.52 + 0.03 + stock.slippage * -1, "realized stated before fees and slippage");
  const crypto = core.pnlParts(track("crypto").m);
  close(crypto.fees, -(2.34 + 2.31 + 1.8125));
  const etf = core.pnlParts(track("etf").m);
  assert.equal(etf.fees, 0);
});

test("A5: with no fees and no slippage the parts are the pots' own realized and unrealized", () => {
  const st = core.replay(core.attribute(orders).etf, [], START, {});
  const p = core.pnlParts(core.mark(st, PRICES));
  assert.deepEqual([p.realized, p.fees, p.slippage], [0, 0, 0]);
  close(p.unrealized, -1);
});
