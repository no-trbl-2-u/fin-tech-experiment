// Spec 41, chunk 41.8 (A17): reconcile() in cockpit/public/core.js on the fixtures, then one mutation per kind of difference.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const FIX = path.join(here, "fixtures");
const require = createRequire(import.meta.url);
const core = require(path.join(here, "..", "public", "core.js"));
const json = (f) => JSON.parse(fs.readFileSync(path.join(FIX, f), "utf8"));
const jsonl = (f) => fs.readFileSync(path.join(FIX, f), "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
const limits = json("../../public/limits.json");
const BASE = 100000; // the page reads the account base from a data source; the test supplies it as an argument
const PRICES = { QQQ: 640, "ETH/USD": 1456 };
const clone = (x) => JSON.parse(JSON.stringify(x));

function build({ orders = json("orders.json"), live, ledgers } = {}) {
  const fees = json("fees.json");
  live = live || { account: json("account.json"), positions: json("positions.json"), openOrders: json("orders-open.json"), clock: json("clock.json") };
  ledgers = ledgers || { etf: jsonl("ledger-etf.jsonl"), stock: jsonl("ledger-stock.jsonl"), crypto: jsonl("ledger-crypto.jsonl"), options: [] };   // the options pot of the base fixtures is flat
  const by = core.attribute(orders), fe = core.attributeFees(orders, fees), tracks = {};
  for (const t of core.TRACKS) {
    if (t === "options") {
      const st = core.replaySpreads(by.options, limits.options.pot_usd), px = Object.fromEntries(live.positions.map((p) => [p.symbol, Number(p.current_price)])), marks = {};
      for (const u of st.units) { const m = core.spreadMarkOf(u, px); if (m !== undefined) marks[u.key] = m; }
      tracks[t] = Object.assign({}, core.markSpreads(st, marks), { fills: core.spreadFills(by.options) });
      continue;
    }
    const st = core.replay(by[t], fe, limits.stock.pot_usd, { ledger: ledgers[t], takerBps: limits.crypto.fee_taker_bps });
    tracks[t] = Object.assign({}, core.mark(st, PRICES), { fills: core.fillsOf(by[t]) });
  }
  return { tracks, live, ledgers, opts: { accountBaseUsd: BASE, unplaced: by.unknown } };
}
const run = (a) => core.reconcile(a.tracks, a.live, a.ledgers, a.opts);
const kinds = (r) => r.checks.map((c) => c.key + ":" + c.status).join(" ");

test("fixtures: all three checks are ok with no difference", () => {
  const r = run(build());
  assert.equal(kinds(r), "positions:ok money:ok ledgers:ok");
  assert.equal(r.ok, true);
  for (const c of r.checks) { assert.deepEqual(c.differences, [], c.key); assert.deepEqual(c.reasons, []); }
  assert.equal(r.byKey.money.diff, 0);
  assert.ok(Math.abs(r.byKey.money.potsPnl - -2.93) < 1e-6, "pots' P&L add up to -2.93");
  assert.equal(r.byKey.money.accountPnl.toFixed(2), "-2.93");
});

test("fixtures: positions reconcile with ETHUSD against ETH/USD, and the coin fee is already inside the pot", () => {
  const p = run(build()).byKey.positions;
  assert.deepEqual(p.rows.map((x) => x.symbol), ["ETH/USD", "QQQ"]);
  const eth = p.rows[0], qqq = p.rows[1];
  assert.equal(eth.broker, 0.49875); assert.equal(eth.trackSum, 0.49875); assert.equal(eth.diff, 0);
  assert.equal(qqq.broker, 1.28125); assert.equal(qqq.tracks.etf, 1.28125); assert.equal(qqq.diff, 0);
  assert.equal(p.tolerance, 1e-8);
});

test("fixtures: ledger counts and dollars per track match the broker's (ETF reconcile record is shown, not counted)", () => {
  const l = run(build()).byKey.ledgers;
  assert.deepEqual(l.rows.map((x) => [x.track, x.ledgerCount, x.brokerCount]), [["etf", 2, 2], ["stock", 4, 4], ["crypto", 3, 3], ["options", 0, 0]]);
  for (const x of l.rows) { assert.equal(x.usdDiff, 0); assert.equal(x.behind, null); }
  const etf = l.rows[0];
  assert.equal(etf.engineReconcile.ok, false, "the engine's own record is passed on for the page to show");
  assert.equal(etf.status, "ok", "and it does not change this check (it is about a missing starting-cash note)");
});

test("a missing ledger fill: ledgers red, count -1 and dollars -925.68, others stay ok", () => {
  const a = build(); const led = a.ledgers.crypto;
  const i = led.findIndex((r) => r.kind === "fill" && r.payload.client_order_id.endsWith("-stop"));
  assert.ok(i >= 0 && i < led.length - 1, "a hole, not the tail");
  led.splice(i, 1);
  const r = run(a);
  assert.equal(kinds(r), "positions:ok money:ok ledgers:red");
  const d = r.byKey.ledgers.differences;
  assert.equal(d.length, 1);
  assert.deepEqual([d[0].kind, d[0].track, d[0].value, d[0].unit, d[0].usd], ["missing_in_ledger", "crypto", -1, "fills", -925.68]);
  const row = r.byKey.ledgers.rows.find((x) => x.track === "crypto");
  assert.deepEqual([row.countDiff, row.usdDiff, row.behind], [-1, -925.68, null]);
  assert.equal(r.ok, false);
});

test("a ledger behind: the broker's fills after the ledger's last line say how many and since when", () => {
  const a = build(); const led = a.ledgers.crypto;
  const i = led.findIndex((r) => r.kind === "fill" && r.payload.symbol === "ETH/USD");
  a.ledgers.crypto = led.slice(0, i);
  const r = run(a);
  assert.equal(kinds(r), "positions:ok money:ok ledgers:red");
  const d = r.byKey.ledgers.differences;
  assert.equal(d.length, 1);
  assert.deepEqual([d[0].kind, d[0].value, d[0].usd, d[0].since], ["behind", -1, -725, "2026-12-12T14:10:03.200000Z"]);
  const b = r.byKey.ledgers.rows.find((x) => x.track === "crypto").behind;
  assert.deepEqual([b.count, b.usd, b.since], [1, 725, "2026-12-12T14:10:03.200000Z"]);
});

test("a ledger fill the broker lacks is a difference of its own kind", () => {
  const a = build();
  const extra = clone(a.ledgers.etf.find((r) => r.kind === "fill"));
  extra.payload.order_id = "a9999999-0000-4000-8000-000000000009"; extra.seq = 99;
  a.ledgers.etf.push(extra);
  const d = run(a).byKey.ledgers.differences;
  assert.deepEqual(d.map((x) => [x.kind, x.track, x.value, x.unit]), [["missing_at_broker", "etf", 1, "fills"]]);
  assert.equal(d[0].usd, 500);
});

test("a changed fill price: count equal, dollars differ by the signed amount", () => {
  const a = build();
  a.ledgers.stock.find((r) => r.kind === "fill" && r.payload.symbol === "DAL" && r.payload.side === "sell").payload.price = 47.0; // broker 47.95, qty 5
  const r = run(a);
  assert.equal(kinds(r), "positions:ok money:ok ledgers:red");
  const d = r.byKey.ledgers.differences;
  assert.deepEqual([d.length, d[0].kind, d[0].unit], [1, "mismatch", "usd"]);
  assert.ok(Math.abs(d[0].value - -4.75) < 1e-6);
  const row = r.byKey.ledgers.rows.find((x) => x.track === "stock");
  assert.deepEqual([row.countDiff, row.usdDiff], [0, -4.75]);
});

test("an extra broker position turns positions red only, with the signed quantity", () => {
  const a = build();
  a.live.positions.push({ symbol: "SPY", qty: "3", side: "long", asset_class: "us_equity" });
  const r = run(a);
  assert.equal(kinds(r), "positions:red money:ok ledgers:ok");
  const d = r.byKey.positions.differences;
  assert.deepEqual(d.map((x) => [x.kind, x.symbol, x.value, x.unit]), [["broker_only", "SPY", -3, "qty"]]);
});

test("a position some track holds that the broker lacks, and a wrong quantity", () => {
  const a = build();
  a.live.positions = a.live.positions.filter((p) => p.symbol !== "QQQ");
  assert.deepEqual(run(a).byKey.positions.differences.map((x) => [x.kind, x.value]), [["tracks_only", 1.28125]]);
  const b = build();
  b.live.positions.find((p) => p.symbol === "ETHUSD").qty = "0.5";
  const d = run(b).byKey.positions.differences;
  assert.deepEqual(d.map((x) => [x.kind, x.symbol]), [["quantity", "ETH/USD"]]);
  assert.ok(Math.abs(d[0].value - -0.00125) < 1e-9, "the coin fee: the pot holds 0.49875, a broker that said 0.5 would differ by it");
});

test("a stray unplaced order: money red, named, and the account's P&L difference is shown to the cent", () => {
  const orders = clone(json("orders.json"));
  orders.push({ id: "f0000000-0000-4000-8000-000000000001", client_order_id: "manual-1", symbol: "IWM", asset_class: "us_equity", side: "buy", type: "market",
    order_class: "simple", status: "filled", qty: "2", filled_qty: "2", filled_avg_price: "200", filled_at: "2026-12-11T15:00:00Z", created_at: "2026-12-11T14:59:00Z" });
  const a = build({ orders });
  a.live.account.equity = "99996.07"; // the stray order's P&L is in the account and in no pot: -1.00 more than the pots' -2.93... less 1
  const r = run(a);
  assert.equal(kinds(r).split(" ")[1], "money:red");
  const m = r.byKey.money;
  assert.equal(m.unplaced.length, 1);
  assert.deepEqual([m.unplaced[0].symbol, m.unplaced[0].usd], ["IWM", 400]);
  assert.deepEqual(m.differences.map((x) => [x.kind, x.value, x.unit]), [["money", 1, "usd"], ["unplaced_order", 400, "usd"]]);
  assert.equal(m.diff, 1);
});

test("money: the pots and the account differ by cents -> red with the signed cents", () => {
  const a = build(); a.live.account.equity = "99997.00";
  const m = run(a).byKey.money;
  assert.equal(m.status, "red");
  assert.deepEqual([m.differences[0].value, m.differences[0].unit], [0.07, "usd"]);
  const c = build(); c.live.account.equity = "99997.10"; // 3 cents over nine fills: inside the cent-rounding allowance, still shown
  const mc = run(c).byKey.money;
  assert.deepEqual([mc.status, mc.diff, mc.tolerance], ["ok", -0.03, 0.03]);
  const b = build(); b.live.account.equity = "99997.074"; // under half a cent: ok
  assert.equal(run(b).byKey.money.status, "ok");
});

test("missing inputs are unknown with the reason, never ok and never red by themselves", () => {
  const noBase = build(); delete noBase.opts.accountBaseUsd;
  let r = run(noBase);
  assert.equal(kinds(r), "positions:ok money:unknown ledgers:ok");
  assert.match(r.byKey.money.reasons[0], /account base/);
  assert.equal(r.ok, false); assert.equal(r.status, "unknown");

  const noLive = build(); noLive.live = null;
  r = run(noLive);
  assert.equal(kinds(r), "positions:unknown money:unknown ledgers:ok");

  const noLedger = build(); noLedger.ledgers.stock = null;
  r = run(noLedger);
  assert.equal(kinds(r), "positions:ok money:ok ledgers:unknown");
  assert.equal(r.byKey.ledgers.rows.find((x) => x.track === "stock").status, "unknown");
  assert.equal(r.status, "unknown");

  const noTrack = build(); noTrack.tracks.crypto = null;
  assert.equal(kinds(run(noTrack)), "positions:unknown money:unknown ledgers:unknown");

  assert.equal(core.reconcile(null, null, null).status, "unknown");
});

test("red wins over unknown: a difference found while another input is missing stays red", () => {
  const a = build(); a.ledgers.stock = null; a.live.positions.push({ symbol: "SPY", qty: "1", side: "long", asset_class: "us_equity" });
  const r = run(a);
  assert.equal(r.status, "red");
  assert.equal(kinds(r), "positions:red money:ok ledgers:unknown");
});

// Seen live on 2026-12-17: the stock trader writes one ledger line per partial fill (SKYD 35 + 10 on one order), and the
// check paired only the first line with the broker's whole order, so every split order read as short and as a duplicate.
function splitFill(led, pred, parts) {
  const i = led.findIndex(pred); const f = led[i]; const p = f.payload;
  let cum = 0;
  const lines = parts.map(([q, px], k) => { cum += q; const l = clone(f); Object.assign(l.payload, { qty: q, price: px, cumulative_qty: cum, status: k < parts.length - 1 ? "partially_filled" : "filled" }); l.seq = f.seq + k / 10; return l; });
  assert.equal(cum, p.qty, "the parts add up to the order");
  led.splice(i, 1, ...lines);
  return lines;
}

test("an order filled in parts: the ledger's lines are added up, and the check stays ok", () => {
  const a = build();
  splitFill(a.ledgers.stock, (r) => r.kind === "fill" && r.payload.symbol === "AAL" && r.payload.side === "buy", [[30, 12.67], [7, 12.67], [8, 12.67]]);
  const r = run(a);
  assert.equal(kinds(r), "positions:ok money:ok ledgers:ok");
  const row = r.byKey.ledgers.rows.find((x) => x.track === "stock");
  assert.deepEqual([row.ledgerCount, row.brokerCount, row.usdDiff], [4, 4, 0]);
});

test("an order filled in parts at prices whose average the broker rounds: equal to the half cent", () => {
  const a = build();
  // 45 at a broker average of 12.67: parts at 12.6700004 and 12.669999 leave a few millionths of a dollar
  splitFill(a.ledgers.stock, (r) => r.kind === "fill" && r.payload.symbol === "AAL" && r.payload.side === "buy", [[20, 12.6700004], [25, 12.669999]]);
  assert.equal(run(a).byKey.ledgers.status, "ok");
});

test("an order filled in parts with one part missing is still a difference", () => {
  const a = build();
  const lines = splitFill(a.ledgers.stock, (r) => r.kind === "fill" && r.payload.symbol === "AAL" && r.payload.side === "buy", [[30, 12.67], [15, 12.67]]);
  a.ledgers.stock.splice(a.ledgers.stock.indexOf(lines[1]), 1);
  const d = run(a).byKey.ledgers.differences;
  assert.deepEqual(d.map((x) => [x.kind, x.symbol]), [["mismatch", "AAL"]]);
  assert.ok(Math.abs(d[0].value - -15 * 12.67) < 1e-6);
});

test("a ledger line written twice is named a duplicate", () => {
  const a = build();
  const lines = splitFill(a.ledgers.stock, (r) => r.kind === "fill" && r.payload.symbol === "AAL" && r.payload.side === "buy", [[30, 12.67], [15, 12.67]]);
  a.ledgers.stock.splice(a.ledgers.stock.indexOf(lines[1]) + 1, 0, clone(lines[1]));
  const d = run(a).byKey.ledgers.differences;
  assert.deepEqual(d.map((x) => x.kind).sort(), ["ledger_duplicate", "mismatch"]);
  const dup = d.find((x) => x.kind === "ledger_duplicate");
  assert.ok(Math.abs(dup.usd - 15 * 12.67) < 1e-6);
});

test("fixtures with the options pot's history: its legs, its money and its ledger's fills reconcile with the broker, and a dollar off is caught", () => {
  // The broker's own sum of the options account, from nothing the page works out: every filled leg's cash, plus every held leg at
  // its price, a sold leg negative. 200 on a 2000 start. (This read 440 until 2026-12-28: the page valued the QQQ credit unit, sold
  // 3.6 and bought 2.4, at 0 instead of 1.2 a share, 240 too much, and the test took the page's number as the broker's.)
  let legCash = 0;
  json("orders-options.json").forEach((o) => (o.legs || []).forEach((l) => { legCash += (l.side === "sell" ? 1 : -1) * Number(l.filled_qty || 0) * Number(l.filled_avg_price || 0) * 100; }));
  const legValue = json("positions-options.json").reduce((s, p) => s + (p.side === "short" ? -1 : 1) * Number(p.qty) * 100 * Number(p.current_price), 0);
  const account = json("account.json"), OPT_PNL = core.cents(legCash + legValue);
  assert.equal(OPT_PNL, 200);
  const orders = json("orders.json").concat(json("orders-options.json"));
  const live = { account: { ...account, equity: String(Number(account.equity) + OPT_PNL) }, positions: json("positions.json").concat(json("positions-options.json")), openOrders: json("orders-open.json"), clock: json("clock.json") };
  const ledgers = { etf: jsonl("ledger-etf.jsonl"), stock: jsonl("ledger-stock.jsonl"), crypto: jsonl("ledger-crypto.jsonl"), options: jsonl("ledger-options.jsonl") };
  const a = build({ orders, live, ledgers });
  assert.equal(core.cents(a.tracks.options.equity), 2200);
  const r = run(a);
  assert.equal(kinds(r), "positions:ok money:ok ledgers:ok");
  assert.ok(r.byKey.positions.rows.some((x) => x.symbol === "SPY270115C00722000" && x.tracks.options === -2 && x.broker === -2), "a sold leg is negative on both sides");
  assert.deepEqual(r.byKey.ledgers.rows.map((x) => [x.track, x.ledgerCount, x.brokerCount]).filter((x) => x[0] === "options"), [["options", 4, 4]]);
  const off = clone(a); off.live.account.equity = String(Number(off.live.account.equity) + 1);
  assert.equal(kinds(run(off)), "positions:ok money:red ledgers:ok");
  const gone = clone(a); gone.ledgers.options = gone.ledgers.options.filter((x) => !(x.kind === "fill" && x.payload.client_order_id.endsWith("00000002")));
  assert.equal(run(gone).byKey.ledgers.status, "red");
});
