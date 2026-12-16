// Spec 41, chunk "idle-measure" (A?idle-measure): core.exposure, the dollars at work of one track, one row a day.
// Orders are built here in the broker's shape; every expected figure is worked out by hand in the comment above it.
import test from "node:test";
import assert from "node:assert/strict";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const core = createRequire(import.meta.url)(path.join(here, "..", "public", "core.js"));
const near = (a, b, msg) => assert.ok(Math.abs(a - b) < 1e-6, `${msg || ""} ${a} vs ${b}`);
const H = 3600000;

let n = 0;
function ord(symbol, side, qty, price, at, cls = "us_equity") {
  n++;
  return { id: "id-" + n, client_order_id: "c-" + n, symbol, side, filled_qty: String(qty), filled_avg_price: String(price), filled_at: at, asset_class: cls, legs: null };
}
const stockDay = [   // New York in December is UTC-5: 09:30 is 14:30Z, 16:00 is 21:00Z
  ord("AAA", "buy", 5, 100, "2026-12-10T15:00:00Z"),    // A: $500 at 10:00
  ord("BBB", "buy", 3, 100, "2026-12-10T16:00:00Z"),    // B: $300 at 11:00
  ord("AAA", "sell", 5, 100, "2026-12-10T17:00:00Z"),   // A out at 12:00
  ord("BBB", "sell", 3, 100, "2026-12-10T20:00:00Z")    // B out at 15:00
];
const X = (orders, o) => core.exposure(orders, [], 2000, { takerBps: 0, ...o });
const row = (rows, day) => rows.find((r) => r.day === day);

test("a stock day with two overlapping positions: 09:30 to 16:00 New York", () => {
  const r = row(X(stockDay, { track: "stock", from: "2026-12-10", to: "2026-12-10", now: Date.parse("2026-12-11T12:00:00Z") }), "2026-12-10");
  assert.equal(r.windowStart, Date.parse("2026-12-10T14:30:00Z"));
  assert.equal(r.windowEnd, Date.parse("2026-12-10T21:00:00Z"));
  assert.equal(r.windowMs, 6.5 * H);
  assert.equal(r.partial, false);
  near(r.avgInvestedUsd, (500 * 1 + 800 * 1 + 300 * 3) / 6.5);   // 338.4615...
  near(r.peakInvestedUsd, 800);
  near(r.inMarketShare, 5 / 6.5);   // 10:00 to 15:00
  near(r.potUsd, 2000);
  near(r.avgIdleUsd, 2000 - 2200 / 6.5);
  assert.equal(r.session, undefined, "only the crypto row has a session");
});

test("a day with no fill: nothing invested, idle is the whole pot", () => {
  const rows = X(stockDay, { track: "stock", from: "2026-12-09", to: "2026-12-10", now: Date.parse("2026-12-11T12:00:00Z") });
  const r = row(rows, "2026-12-09");
  assert.equal(r.avgInvestedUsd, 0);
  assert.equal(r.peakInvestedUsd, 0);
  assert.equal(r.inMarketShare, 0);
  near(r.avgIdleUsd, 2000);
  assert.equal(r.windowMs, 6.5 * H);
  const none = X([], { track: "etf", from: "2026-12-09", to: "2026-12-09", now: Date.parse("2026-12-11T12:00:00Z") });
  assert.deepEqual([none[0].avgInvestedUsd, none[0].peakInvestedUsd, none[0].inMarketShare, none[0].avgIdleUsd], [0, 0, 0, 2000]);
});

test("a position carried in from the day before counts from the window's start", () => {
  const o = [ord("AAA", "buy", 5, 100, "2026-12-09T20:00:00Z"), ord("AAA", "sell", 5, 100, "2026-12-10T16:00:00Z")];
  const r = row(X(o, { track: "stock", from: "2026-12-10", to: "2026-12-10", now: Date.parse("2026-12-11T00:00:00Z") }), "2026-12-10");
  near(r.avgInvestedUsd, 500 * 1.5 / 6.5);   // 14:30Z to 16:00Z
  near(r.peakInvestedUsd, 500);
  near(r.inMarketShare, 1.5 / 6.5);
  near(r.potUsd, 2000);
});

test("today's window ends at the read's time; later days are left out", () => {
  const now = Date.parse("2026-12-10T18:00:00Z");   // 13:00 New York
  const rows = X(stockDay, { track: "stock", from: "2026-12-10", to: "2026-12-12", now });
  assert.deepEqual(rows.map((r) => r.day), ["2026-12-10"]);
  const r = rows[0];
  assert.equal(r.partial, true);
  assert.equal(r.windowEnd, now);
  assert.equal(r.windowMs, 3.5 * H);
  near(r.avgInvestedUsd, (500 * 1 + 800 * 1 + 300 * 1) / 3.5);   // B alone from 12:00 to 13:00
  near(r.peakInvestedUsd, 800);
  near(r.inMarketShare, 3 / 3.5);
});

test("before today's window opens there is no figure, not a zero", () => {
  const r = X(stockDay, { track: "stock", from: "2026-12-10", to: "2026-12-10", now: Date.parse("2026-12-10T13:00:00Z") })[0];
  assert.equal(r.windowMs, 0);
  for (const k of ["avgInvestedUsd", "peakInvestedUsd", "inMarketShare", "avgIdleUsd", "potUsd"]) assert.equal(r[k], null, k);
});

test("daylight saving: in July the same 09:30 to 16:00 New York is 13:30Z to 20:00Z", () => {
  const o = [ord("AAA", "buy", 5, 100, "2026-07-08T14:30:00Z"), ord("AAA", "sell", 5, 100, "2026-07-08T15:30:00Z")];   // 10:30 to 11:30 New York
  const r = X(o, { track: "stock", from: "2026-07-08", to: "2026-07-08", now: Date.parse("2026-07-09T00:00:00Z") })[0];
  assert.equal(r.windowStart, Date.parse("2026-07-08T13:30:00Z"));
  assert.equal(r.windowEnd, Date.parse("2026-07-08T20:00:00Z"));
  near(r.avgInvestedUsd, 500 / 6.5);
  near(r.inMarketShare, 1 / 6.5);
});

const coin = (side, qty, price, at) => ord("BTC/USD", side, qty, price, at, "crypto");

test("a crypto day gives the UTC day and, beside it, the 13:00 to 21:00 session", () => {
  const o = [coin("buy", 0.02, 50000, "2026-12-10T12:00:00Z"), coin("sell", 0.02, 50000, "2026-12-10T15:00:00Z")];   // $1,000 for three hours
  const r = X(o, { track: "crypto", from: "2026-12-10", to: "2026-12-10", now: Date.parse("2026-12-11T01:00:00Z") })[0];
  assert.equal(r.windowMs, 24 * H);
  near(r.avgInvestedUsd, 1000 * 3 / 24); near(r.peakInvestedUsd, 1000); near(r.inMarketShare, 3 / 24); near(r.avgIdleUsd, 2000 - 125);
  const s = r.session;
  assert.equal(s.windowStart, Date.parse("2026-12-10T13:00:00Z"));
  assert.equal(s.windowEnd, Date.parse("2026-12-10T21:00:00Z"));
  near(s.avgInvestedUsd, 1000 * 2 / 8); near(s.peakInvestedUsd, 1000); near(s.inMarketShare, 2 / 8); near(s.avgIdleUsd, 2000 - 250);
  near(s.potUsd, 2000);
});

test("the crypto session is cut at now too, and is empty before 13:00", () => {
  const o = [coin("buy", 0.02, 50000, "2026-12-10T14:00:00Z")];
  const mid = X(o, { track: "crypto", from: "2026-12-10", to: "2026-12-10", now: Date.parse("2026-12-10T17:00:00Z") })[0];
  assert.equal(mid.session.windowMs, 4 * H); assert.equal(mid.session.partial, true);
  near(mid.session.avgInvestedUsd, 1000 * 3 / 4);
  near(mid.session.inMarketShare, 3 / 4);
  const early = X(o, { track: "crypto", from: "2026-12-10", to: "2026-12-10", now: Date.parse("2026-12-10T12:00:00Z") })[0];
  assert.equal(early.session.avgInvestedUsd, null);
  assert.equal(early.windowMs, 12 * H);
});

test("an ETF day: the cost basis is flat all day and the window is the UTC day", () => {
  const o = [ord("QQQ", "buy", 0.78125, 640, "2026-12-09T14:35:00Z")];   // $500
  const rows = X(o, { track: "etf", from: "2026-12-09", to: "2026-12-11", now: Date.parse("2026-12-11T06:00:00Z") });
  assert.deepEqual(rows.map((r) => r.day), ["2026-12-09", "2026-12-10", "2026-12-11"]);
  const d10 = rows[1];
  assert.equal(d10.windowStart, Date.parse("2026-12-10T00:00:00Z"));
  near(d10.avgInvestedUsd, 500); near(d10.peakInvestedUsd, 500); near(d10.inMarketShare, 1); near(d10.avgIdleUsd, 1500);
  const d09 = rows[0];   // bought at 14:35: 9h25m of the day
  near(d09.avgInvestedUsd, 500 * (24 - 14 - 35 / 60) / 24); near(d09.inMarketShare, (24 - 14 - 35 / 60) / 24);
  assert.equal(rows[2].windowMs, 6 * H); assert.equal(rows[2].partial, true);
  assert.equal(rows[0].session, undefined);
});

test("fee dust left after a sell is not a position open", () => {
  // bought 0.02 BTC at $50,000 (a $1,000 cost), sold all but 1e-8 coin: a cost basis of $0.0005
  const o = [coin("buy", 0.02, 50000, "2026-12-10T12:00:00Z"), coin("sell", 0.01999999, 50000, "2026-12-10T15:00:00Z")];
  const st = core.replay(o, [], 2000, {});
  assert.equal(st.positions.length, 1, "replay still holds the dust");
  assert.ok(st.positions[0].cost < 0.01);
  const r = X(o, { track: "crypto", from: "2026-12-10", to: "2026-12-10", now: Date.parse("2026-12-11T01:00:00Z") })[0];
  near(r.inMarketShare, 3 / 24); near(r.avgInvestedUsd, 125, "the dust adds nothing"); near(r.peakInvestedUsd, 1000);
  const later = X(o, { track: "crypto", from: "2026-12-11", to: "2026-12-11", now: Date.parse("2026-12-12T00:00:00Z") })[0];
  assert.equal(later.inMarketShare, 0); assert.equal(later.avgInvestedUsd, 0); assert.equal(later.peakInvestedUsd, 0);
});

test("exposure is pure: it does not change its inputs and reads no price", () => {
  const before = JSON.stringify(stockDay);
  X(stockDay, { track: "stock", from: "2026-12-10", to: "2026-12-10", now: Date.parse("2026-12-11T12:00:00Z") });
  assert.equal(JSON.stringify(stockDay), before);
  assert.throws(() => core.exposure(stockDay, [], 2000, { track: "nope", now: 1 }));
  assert.throws(() => core.exposure(stockDay, [], 2000, { track: "stock" }));
});
