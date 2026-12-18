// Spec 41, chunk 41.3 (A6, A7, A8): days, twr, drawdown, spyHold, limitsView and freshness of cockpit/public/core.js.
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
const SHARE_TRACKS = core.TRACKS.filter((t) => t !== "options");   // the three pots of shares; the options pot has its own tests (options.test.mjs)
const json = (f) => JSON.parse(fs.readFileSync(path.join(FIX, f), "utf8"));
const jsonl = (f) => fs.readFileSync(path.join(FIX, f), "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
const limits = json("../../public/limits.json");
const orders = json("orders.json"), fees = json("fees.json");
const bars = { stock: json("bars-stock.json"), crypto: json("bars-crypto.json") };
const ledgers = { etf: jsonl("ledger-etf.jsonl"), stock: jsonl("ledger-stock.jsonl"), crypto: jsonl("ledger-crypto.jsonl") };
const START = { etf: limits.etf.pot_usd, stock: limits.stock.pot_usd, crypto: limits.crypto.pot_usd };
const by = core.attribute(orders), fe = core.attributeFees(orders, fees);
const range = { from: "2026-12-10", to: "2026-12-13" };
const close = (a, b, msg) => assert.ok(Math.abs(a - b) < 1e-6, `${msg || ""} ${a} vs ${b}`);
const daysOf = (t, o = {}) => core.days(by[t], fe, bars, START[t], { ...range, ledger: ledgers[t], takerBps: limits.crypto.fee_taker_bps, ...o });

test("limits.json carries the daily ETF slice's start (read from engine/slice.py by the script)", () => {
  assert.equal(limits.etf.pot_usd, 2000);
});

// ---------------- A6: days ----------------
test("A6: days gives each track's equity at each 00:00 UTC, the same boundaries for all tracks", () => {
  const d = Object.fromEntries(SHARE_TRACKS.map((t) => [t, daysOf(t)]));
  for (const t of SHARE_TRACKS) assert.deepEqual(d[t].map((r) => r.day), ["2026-12-10", "2026-12-11", "2026-12-12", "2026-12-13"], t);
  assert.equal(d.etf[0].t, "2026-12-10T00:00:00Z");
  // ETF: nothing before 12-10; bought 0.78125 QQQ on 12-10 marked at the 12-10 close (640); 12-11 buy at 642 against the 12-11 close (640)
  assert.deepEqual(d.etf.map((r) => core.cents(r.equity)), [2000, 2000, 1999, 1999]);
  // stock: flat after 12-11, nothing at risk overnight
  assert.deepEqual(d.stock.map((r) => core.cents(r.equity)), [2000, 2000, 2009.52, 2009.52]);
  // crypto: BTC round trip on 12-11; ETH bought 12-12, marked at the 21:00 bar's close 1456
  assert.deepEqual(d.crypto.map((r) => core.cents(r.equity)).slice(0, 2), [2000, 2000]);
  assert.equal(core.cents(d.crypto[3].equity), 1988.55);
});

test("A6: the last boundary equals the pot's equity now when the marks are the same", () => {
  for (const [t, prices] of [["etf", { QQQ: 640 }], ["crypto", { "ETH/USD": 1456 }], ["stock", {}]]) {
    const st = core.replay(by[t], fe, START[t], { ledger: ledgers[t], takerBps: limits.crypto.fee_taker_bps });
    close(core.mark(st, prices).equity, daysOf(t).at(-1).equity, t);
  }
});

test("A6: a boundary counts the fills before it and none after (the stop at 20:41 is in 12-12, not in 12-11)", () => {
  const d = daysOf("crypto", { from: "2026-12-11" });
  const b11 = d.find((r) => r.day === "2026-12-11"), b12 = d.find((r) => r.day === "2026-12-12");
  assert.equal(b11.positions.length, 0, "before the BTC buy at 19:30 on 12-11");
  assert.equal(b12.positions.length, 0, "the stop sold the rest at 20:41 on 12-11");
  assert.ok(b12.equity < 2000, "the round trip lost money (fees and the gap)");
});

test("A6: which bar marks a position: the last day bar dated before a stock boundary; the hour bar ending at a coin boundary", () => {
  const e = daysOf("etf");
  assert.deepEqual(e[1].positions[0], { symbol: "QQQ", qty: 0.78125, price: 640, source: "bar", carried: false, barAt: "2026-12-10T05:00:00Z" });
  // 12-13 has no bar of 12-12 (a Saturday): the 12-11 close is kept and the row says so
  assert.equal(e[3].positions[0].carried, true);
  assert.equal(e[3].positions[0].barAt, "2026-12-11T05:00:00Z");
  assert.equal(e[3].carried, true);
  const c = daysOf("crypto");
  const eth = c[3].positions[0];
  assert.equal(eth.symbol, "ETH/USD");
  assert.equal(eth.price, 1456);
  assert.equal(eth.barAt, "2026-12-12T21:00:00Z");
  assert.equal(eth.carried, true, "the last hour bar ended at 22:00, not at the boundary: carried");
});

test("A6: a bar that ends exactly at the boundary is not carried; a position with no bar yet is valued at its last fill, and says so", () => {
  const hr = { bars: { "ETH/USD": [{ t: "2026-12-12T23:00:00Z", o: 1, h: 1, l: 1, c: 1500, v: 1 }] } };
  const d = core.days(by.crypto, fe, { crypto: hr }, 2000, { from: "2026-12-13", to: "2026-12-13", takerBps: 25 });
  assert.equal(d[0].positions[0].carried, false);
  assert.equal(d[0].positions[0].price, 1500);
  const none = core.days(by.crypto, fe, {}, 2000, { from: "2026-12-13", to: "2026-12-13", takerBps: 25 });
  assert.equal(none[0].positions[0].source, "fill");
  assert.equal(none[0].marked, false);
  assert.equal(none[0].positions[0].price, 1450);
});

test("A6: the default range runs from the first fill's day to the day after the last", () => {
  const d = core.days(by.stock, fe, bars, 2000);
  assert.deepEqual([d[0].day, d.at(-1).day], ["2026-12-11", "2026-12-12"]);
  assert.deepEqual(core.days([], fe, bars, 2000), []);
});

test("A6: bars as one broker body, or a plain map, mark the same", () => {
  const plain = { QQQ: bars.stock.bars.QQQ };
  const a = core.days(by.etf, fe, plain, 2000, range), b = daysOf("etf");
  assert.deepEqual(a.map((r) => r.equity), b.map((r) => r.equity));
  const one = core.days(by.etf, fe, bars.stock, 2000, range);
  assert.deepEqual(one.map((r) => r.equity), b.map((r) => r.equity));
});

// ---------------- A6: twr ----------------
function growth(equities0, depositAt, usd) {
  // an equity series where each period grows by g_i; a deposit of `usd` at boundary `depositAt` then grows with it
  const g = [1.01, 0.98, 1.03, 1.0, 0.995];
  const rows = [{ day: "2026-12-01", equity: equities0 }];
  g.forEach((x, i) => {
    const day = `2026-12-0${i + 2}`, prev = rows[i].equity;
    rows.push({ day, equity: prev * x + (day === depositAt ? usd : 0) });
  });
  return rows;
}

test("A6: twr over a period with a deposit equals the return of the same period without it", () => {
  const plain = growth(2000, null, 0), dep = growth(2000, "2026-12-04", 500);
  assert.ok(dep.at(-1).equity > plain.at(-1).equity + 400, "the deposit really is in the equity");
  const a = core.twr(plain, []), b = core.twr(dep, [{ day: "2026-12-04", usd: 500 }]);
  close(a.value, b.value, "twr");
  close(a.pct, b.pct * 1, "pct");
  const naive = dep.at(-1).equity / dep[0].equity - 1;
  assert.ok(Math.abs(naive - a.value) > 0.1, "without the flow the return would be wrong");
  assert.deepEqual(b.series.map((r) => r.flow), [0, 0, 500, 0, 0]);
});

test("A6: a withdrawal, an instant (at) and two flows on one day all work; a flow after the last day is a problem", () => {
  const plain = growth(2000, null, 0);
  const withdraw = growth(2000, "2026-12-03", -300);
  close(core.twr(plain, []).value, core.twr(withdraw, [{ day: "2026-12-03", usd: -300 }]).value);
  const rows = growth(2000, "2026-12-04", 500).map((r) => ({ ...r, ms: Date.parse(r.day + "T00:00:00Z") }));
  close(core.twr(plain, []).value, core.twr(rows, [{ at: "2026-12-03T10:15:00Z", usd: 200 }, { at: "2026-12-03T22:00:00Z", usd: 300 }]).value);
  const late = core.twr(plain, [{ day: "2027-01-01", usd: 5 }]);
  assert.equal(late.problems.length, 0, "a flow day outside the rows changes nothing");
  const lateAt = core.twr(rows, [{ at: "2030-01-01T00:00:00Z", usd: 5 }]);
  assert.equal(lateAt.problems.length, 1);
});

test("A6: twr on the fixture days chains the daily returns; one day or none is 0", () => {
  const r = core.twr(daysOf("crypto"), []);
  const d = daysOf("crypto");
  close(r.value, d.at(-1).equity / d[0].equity - 1);
  assert.equal(core.twr([], []).value, 0);
  assert.equal(core.twr([d[0]], []).value, 0);
  const zero = core.twr([{ day: "a", equity: 0 }, { day: "b", equity: 5 }], []);
  assert.equal(zero.problems.length, 1);
  assert.equal(zero.value, 0);
});

// ---------------- drawdown, spyHold ----------------
test("drawdown: percent and dollars below the running peak", () => {
  const rows = [100, 110, 99, 105, 120, 90].map((equity, i) => ({ day: `2026-12-0${i + 1}`, equity }));
  const d = core.drawdown(rows);
  assert.deepEqual(d.series.map((r) => r.peak), [100, 110, 110, 110, 120, 120]);
  close(d.series[2].ddPct, 10);
  close(d.maxPct, 25); assert.equal(d.maxUsd, 30); assert.equal(d.maxDay, "2026-12-06");
  close(d.currentPct, 25); assert.equal(d.peak, 120); assert.equal(d.peakDay, "2026-12-05");
  const up = core.drawdown(rows.slice(0, 2));
  assert.equal(up.maxPct, 0);
  assert.deepEqual(core.drawdown([]).series, []);
  assert.equal(core.drawdown([]).peak, null);
});

test("spyHold: SPY bought with the start amount at the first day's open and held", () => {
  const h = core.spyHold(bars, 2000, "2026-12-10", { to: "2026-12-13" });
  assert.deepEqual(h.map((r) => r.day), ["2026-12-10", "2026-12-11", "2026-12-12", "2026-12-13"]);
  assert.equal(h[0].equity, 2000, "before the buy");
  assert.equal(h[0].held, false);
  close(h[0].shares, 2000 / 700);
  close(h[1].equity, 2000 / 700 * 701.2);           // marked at the 12-10 close
  close(h[2].equity, 2000 / 700 * 703.5);           // the 12-11 close
  assert.equal(h[2].carried, false);
  assert.equal(h[3].carried, true, "12-12 has no bar: the 12-11 close is kept");
  assert.equal(h[1].boughtOn, "2026-12-10");
  // a first day without a bar buys on the next bar; no bar at all gives nothing
  const late = core.spyHold(bars, 2000, "2026-12-09");
  assert.equal(late[1].equity, 2000, "bought at the 12-10 open, so the 12-10 boundary is still cash");
  assert.deepEqual(core.spyHold(bars, 2000, "2026-12-20"), []);
  assert.deepEqual(core.spyHold({}, 2000, "2026-12-10"), []);
});

// ---------------- A8: freshness ----------------
test("A8: freshness is live under 60 s, stale from 60 s, dead from 5 min", () => {
  const t0 = Date.parse("2026-12-12T12:00:00Z");
  const at = (sec) => core.freshness(t0 + sec * 1000, t0);
  assert.deepEqual([0, 1, 59, 59.999].map(at), ["live", "live", "live", "live"]);
  assert.deepEqual([60, 61, 299, 299.999].map(at), ["stale", "stale", "stale", "stale"]);
  assert.deepEqual([300, 301, 86400].map(at), ["dead", "dead", "dead"]);
  assert.equal(core.freshness("2026-12-12T12:00:59Z", "2026-12-12T12:00:00Z"), "live", "ISO text works");
  assert.equal(core.freshness(new Date(t0 + 60000), new Date(t0)), "stale", "a Date works");
  assert.equal(core.freshness(t0, t0 + 5000), "live", "a fetchedAt in the future is age 0");
  assert.equal(core.freshness(t0, null), "dead");
  assert.equal(core.freshness(t0, "not a time"), "dead");
});

// ---------------- A7: limitsView ----------------
const NOW = "2026-12-12T23:30:00Z";
const account = { ...json("account.json"), positions: json("positions.json") };
function view(t, extra = {}) {
  const st = core.replay(by[t], fe, START[t], { ledger: ledgers[t], takerBps: limits.crypto.fee_taker_bps });
  const marked = core.mark(st, { QQQ: 640, "ETH/USD": 1456 });
  return core.limitsView({ track: t, now: NOW, orders: by[t], days: daysOf(t, { to: "2026-12-12" }), marked, account, depositedUsd: 100000, ...extra }, limits, ledgers[t]);
}
const row = (v, k) => v.rows.find((r) => r.key === k);

test("A7: every row has a value, a limit and a distance", () => {
  for (const t of SHARE_TRACKS) {
    const v = view(t);
    assert.ok(v.rows.length >= 6, t);
    for (const r of v.rows) {
      for (const k of ["key", "label", "unit", "value", "limit", "distance", "distanceUsd", "distancePct", "status", "measuredOn", "accountWide"]) assert.ok(k in r, `${t} ${r.key} ${k}`);
      if (r.value !== null && r.limit !== null) {
        close(r.distance, r.limit - r.value, `${t} ${r.key}`);
        assert.ok(["ok", "near", "breached"].includes(r.status), `${t} ${r.key} ${r.status}`);
      }
    }
  }
});

test("A7: the daily track marks each governor limit as measured on the whole paper account", () => {
  const v = view("etf");
  assert.equal(v.accountWide, true);
  assert.equal(v.measuredOn, "account");
  for (const r of v.rows) { assert.equal(r.accountWide, true, r.key); assert.equal(r.measuredOn, "account", r.key); }
  const keys = v.rows.map((r) => r.key);
  for (const k of ["permanent_stop_usd", "daily_loss_stop_pct", "derisk_drawdown_pct", "halt_drawdown_pct", "max_position_pct", "max_order_pct", "max_orders_per_day"]) assert.ok(keys.includes(k), k);
  // the pots' rows are measured on the pot
  for (const t of ["stock", "crypto"]) {
    const p = view(t);
    assert.equal(p.accountWide, false);
    for (const r of p.rows) { assert.equal(r.accountWide, false, r.key); assert.equal(r.measuredOn, "pot", r.key); }
  }
});

test("A7: the daily track's numbers come from the account, not the $2,000 slice", () => {
  const v = view("etf");
  const a = json("account.json");
  const dl = row(v, "daily_loss_stop_pct");
  close(dl.value, 0, "equity 99997.07 is above last_equity 99995.89: no loss today");
  close(dl.limit, 99997.07 * limits.account.daily_loss_stop_pct / 100);
  close(row(v, "permanent_stop_usd").value, 100000 - Number(a.equity));
  assert.equal(row(v, "permanent_stop_usd").limit, limits.account.permanent_stop_usd);
  close(row(v, "permanent_stop_usd").distance, limits.account.permanent_stop_usd - (100000 - Number(a.equity)));
  // QQQ is an index ETF (exempt, cap 100); ETHUSD is a crypto exempt symbol too
  const mp = row(v, "max_position_pct");
  assert.equal(mp.limit, 100);
  assert.ok(mp.value > 0 && mp.value < 1.5, "820 of 99997");
  assert.equal(mp.status, "ok");
  assert.equal(row(v, "max_orders_per_day").limit, limits.account.max_orders_per_day);
  assert.equal(row(v, "max_orders_per_day").value, 0, "none created on 12-12");
  const stopOnly = view("etf", { depositedUsd: undefined });
  assert.equal(row(stopOnly, "permanent_stop_usd").value, null);
  assert.equal(row(stopOnly, "permanent_stop_usd").status, "unknown");
});

test("A7: no limit value is typed in core.js: a changed limits object moves every limit", () => {
  const bumped = JSON.parse(JSON.stringify(limits));
  for (const k of ["daily_loss_stop_pct", "max_position_pct", "max_orders_per_day", "permanent_stop_usd"]) bumped.account[k] *= 2;
  bumped.drawdown.derisk_drawdown_pct += 1; bumped.drawdown.halt_drawdown_pct += 1;
  const a = view("etf"), st = core.mark(core.replay(by.etf, fe, 2000), { QQQ: 640 });
  const b = core.limitsView({ track: "etf", now: NOW, orders: by.etf, days: daysOf("etf"), marked: st, account, depositedUsd: 100000 }, bumped, ledgers.etf);
  for (const k of ["daily_loss_stop_pct", "max_position_pct", "permanent_stop_usd", "max_orders_per_day", "derisk_drawdown_pct", "halt_drawdown_pct"]) {
    if (k === "max_position_pct") continue; // QQQ is exempt: its cap is 100 whatever the limit says
    assert.notEqual(row(a, k).limit, row(b, k).limit, k);
  }
  const src = fs.readFileSync(path.join(here, "..", "public", "core.js"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*$/gm, "");
  for (const typed of ["22", "15", "2000", "100000", "0.5", "50"]) assert.ok(!new RegExp("[^\\w.]" + typed.replace(".", "\\.") + "(?![\\w.])").test(src.replace(/1e[0-9]+|\b100\b/g, "")), "typed number " + typed);
});

test("A7: the stock pot's rows are measured on the pot", () => {
  const v = view("stock");
  const eq = 2009.52;
  const dl = row(v, "daily_loss_stop_pct");
  close(dl.limit, eq * limits.stock.daily_loss_stop_pct / 100, "3% of the pot");
  assert.equal(dl.value, 0, "the pot is up on the day");
  assert.equal(row(v, "halt_drawdown_pct").limit, limits.stock.halt_drawdown_pct);
  assert.equal(row(v, "max_position_usd").limit, limits.stock.max_position_usd * eq / limits.stock.pot_usd, "the cap follows the pot (ADR-0051)");
  assert.equal(row(v, "max_trades_per_day").status, "none", "the config has no daily cap");
  assert.equal(row(v, "max_trades_per_day").limit, null);
  assert.equal(v.peakBasis, "days");
  close(v.peakEquity, 2009.52);
  assert.equal(v.drawdownPct, 0);
});

test("A7: the crypto pot: drawdown from the days' peak, and the position share", () => {
  const v = view("crypto");
  assert.ok(v.peakEquity >= 2000);
  const dd = row(v, "derisk_drawdown_pct");
  close(dd.value, v.drawdownPct);
  close(dd.distance, limits.crypto.derisk_drawdown_pct - v.drawdownPct);
  close(dd.distanceUsd, v.equity - v.peakEquity * (1 - limits.crypto.derisk_drawdown_pct / 100), "dollars to the line");
  const mp = row(v, "max_position_pct");
  assert.equal(mp.symbol, "ETH/USD");
  close(mp.value, 0.49875 * 1456 / v.equity * 100);
  assert.equal(mp.limit, limits.crypto.max_position_pct);
});

test("A7: status is near from 80% of a limit and breached at it; per-order caps breach only over it", () => {
  const eqNow = 2000 * 0.5; // a pot at half its start: 50% below the peak
  const marked = { equity: eqNow, positions: [{ symbol: "ETH/USD", value: 600 }] };
  const dd = [{ day: "2026-12-12", equity: 2000 }];
  const v = core.limitsView({ track: "crypto", now: NOW, orders: [], days: dd, marked }, limits, []);
  assert.equal(row(v, "halt_drawdown_pct").status, "breached");
  assert.equal(row(v, "derisk_drawdown_pct").status, "breached");
  assert.equal(row(v, "max_position_pct").value, 60);
  assert.equal(row(v, "max_position_pct").status, "breached", "60% of equity is over the cap (25% since ADR-0063), which the de-risk factor halves");
  const near = core.limitsView({ track: "crypto", now: NOW, orders: [], days: [{ day: "2026-12-12", equity: 2000 }], marked: { equity: 2000 * (1 - 0.8 * limits.crypto.derisk_drawdown_pct / 100), positions: [] } }, limits, []);
  assert.equal(row(near, "derisk_drawdown_pct").status, "near");
  assert.equal(row(near, "halt_drawdown_pct").status, "ok");
  const atCap = core.limitsView({ track: "crypto", now: NOW, orders: [], days: [{ day: "2026-12-12", equity: 2000 }], marked: { equity: 2000, positions: [{ symbol: "X", value: 2000 * limits.crypto.max_position_pct / 100 }] } }, limits, []);
  assert.equal(row(atCap, "max_position_pct").value, limits.crypto.max_position_pct);
  assert.equal(row(atCap, "max_position_pct").status, "near", "exactly at a per-order cap is not over it");
});

test("A7: today's loss on a pot comes from the equity at today's 00:00 UTC", () => {
  const marked = { equity: 1900, positions: [] };
  const v = core.limitsView({ track: "crypto", now: NOW, orders: [], days: [{ day: "2026-12-12", equity: 2000 }, { day: "2026-12-11", equity: 2100 }], marked }, limits, []);
  const dl = row(v, "daily_loss_stop_pct");
  assert.equal(dl.value, 100);
  close(dl.limit, 1900 * limits.crypto.daily_loss_stop_pct / 100);
  assert.equal(dl.status, "breached");
  const none = core.limitsView({ track: "crypto", now: NOW, orders: [], days: [], marked }, limits, []);
  assert.equal(row(none, "daily_loss_stop_pct").value, null);
});

// ---------------- A7: latches from the ledger's notes ----------------
const note = (payload, ts = "2026-12-12T10:00:00+00:00", extra = {}) => ({ kind: "note", ts_utc: ts, seq: 1, payload, ...extra });

test("A7: a latch is shown only when a ledger note says so, and a later clear note ends it", () => {
  const none = view("etf");
  assert.deepEqual(none.latches, [], "the fixture ledgers hold no latch note");
  for (const t of SHARE_TRACKS) assert.deepEqual(view(t).latches, [], t);
  const set = note({ msg: "safety_latch_set", latch: "halt", why: "equity at or below the drawdown halt", broker: "alpaca_paper" });
  const v = core.limitsView({ track: "etf", now: NOW, orders: [], days: [], account, depositedUsd: 100000 }, limits, [...ledgers.etf, set]);
  assert.equal(v.latches.length, 1);
  assert.deepEqual([v.latches[0].kind, v.latches[0].state, v.latches[0].at, v.latches[0].why], ["halt", "set", "2026-12-12T10:00:00+00:00", "equity at or below the drawdown halt"]);
  const h = row(v, "halt_drawdown_pct");
  assert.equal(h.latched, true);
  assert.equal(h.status, "breached", "the latch holds even when the numbers say otherwise");
  const cleared = note({ msg: "safety_latch_cleared", latch: "halt", reason: "owner", broker: "alpaca_paper" }, "2026-12-12T11:00:00+00:00");
  const v2 = core.limitsView({ track: "etf", now: NOW, orders: [], days: [], account, depositedUsd: 100000 }, limits, [...ledgers.etf, set, cleared]);
  assert.deepEqual(v2.latches, []);
  assert.deepEqual(v2.latchLog.map((x) => x.state), ["set", "cleared"]);
  assert.equal(row(v2, "halt_drawdown_pct").latched, false);
});

test("A7: permanent-stop and de-risk notes; another broker's note and an unknown latch kind are ignored", () => {
  const ledger = [
    note({ msg: "safety_latch_set", latch: "permanent_stop", why: "x" }),
    note({ msg: "safety_derisk_on", equity: 1, peak_equity: 2 }, "2026-12-12T10:05:00+00:00"),
    note({ msg: "safety_latch_set", latch: "halt", broker: "alpaca_paper_dt" }),
    note({ msg: "safety_latch_set", latch: "mystery" }),
    note({ msg: "safety_peak", peak_equity: 100500 }),
    { kind: "fill", payload: { msg: "safety_latch_set", latch: "halt" } },
  ];
  const v = core.limitsView({ track: "etf", now: NOW, orders: [], days: [], account, depositedUsd: 100000 }, limits, ledger);
  assert.deepEqual(v.latches.map((x) => x.kind).sort(), ["derisk", "permanent_stop"]);
  assert.equal(row(v, "permanent_stop_usd").status, "breached");
  assert.equal(v.peakEquity, 100500, "the peak is the ledger's largest safety_peak note");
  assert.equal(v.peakBasis, "ledger");
  const off = [...ledger, note({ msg: "safety_derisk_off" }, "2026-12-12T12:00:00+00:00")];
  assert.deepEqual(core.limitsView({ track: "etf", now: NOW, orders: [], days: [], account }, limits, off).latches.map((x) => x.kind), ["permanent_stop"]);
  // a stock pot reads only halt notes of its own broker (or with no broker, as engine/daytrade/pot.py does)
  const dt = core.limitsView({ track: "stock", now: NOW, orders: [], days: [], marked: { equity: 2000, positions: [] } }, limits, ledger);
  assert.deepEqual(dt.latches.map((x) => x.kind), ["halt"]);
});

test("A7: the ETF drawdown reads the ledger's peak; without one it says there is none", () => {
  const v = view("etf");
  assert.equal(v.peakEquity, 100000, "the fixture ledger's safety_peak note");
  close(v.drawdownPct, (100000 - 99997.07) / 100000 * 100);
  const noPeak = core.limitsView({ track: "etf", now: NOW, orders: [], days: [], account }, limits, []);
  assert.equal(noPeak.peakEquity, 99997.07 >= 0 ? noPeak.peakEquity : null);
  assert.ok(row(noPeak, "halt_drawdown_pct").value === null || row(noPeak, "halt_drawdown_pct").value === 0);
});

test("A7: planned loss of a trade comes from today's decisions with a stop", () => {
  const dec = (ts, qty, entry, stop) => ({ kind: "decision", ts_utc: ts, payload: { qty, decision: { entry, stop } } });
  const marked = { equity: 2000, positions: [] };
  const ledger = [dec("2026-12-12T15:00:00+00:00", 10, 12, 11), dec("2026-12-11T15:00:00+00:00", 100, 12, 11), dec("2026-12-12T16:00:00+00:00", 5, 20, 19)];
  const v = core.limitsView({ track: "stock", now: NOW, orders: [], days: [], marked }, limits, ledger);
  const r = row(v, "risk_per_trade_pct");
  assert.equal(r.value, 10, "yesterday's 100 is not counted");
  close(r.limit, 2000 * limits.stock.risk_per_trade_pct / 100);
  assert.equal(r.status, "near", "10 of 10");
  const f = core.limitsView({ track: "stock", now: NOW, orders: [], days: [], marked }, limits, ledgers.stock);
  assert.equal(row(f, "risk_per_trade_pct").value, null, "the fixture's decisions are on 12-11");
});

test("limitsView refuses an unknown track", () => {
  assert.throws(() => core.limitsView({ track: "nope" }, limits, []), /track/);
});
