// Spec 41, chunk 41.9 (A18, data half): realView of cockpit/public/core.js. Fake values only.
import test from "node:test";
import assert from "node:assert/strict";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const { realView, REAL_STALE_HOURS, TRACKS } = createRequire(import.meta.url)(path.join(here, "..", "public", "core.js"));

const NOW = Date.parse("2026-12-15T12:00:00Z");
const at = (hoursAgo) => new Date(NOW - hoursAgo * 3600000).toISOString();
const acct = (last4, hoursAgo) => ({ account_label: "Individual", last4, as_of_utc: at(hoursAgo), total_value: 1, cash: 1, equity_value: 0, crypto_value: 0, positions: [] });

test("35.9 hours is not stale, 36 hours is", () => {
  const v = realView({ accounts: [acct("0001", 35.9), acct("0002", 36), acct("0003", 100)] }, NOW);
  assert.deepEqual(v.accounts.map((a) => a.stale), [false, true, true]);
  assert.ok(Math.abs(v.accounts[0].ageHours - 35.9) < 1e-9);
  assert.equal(v.accounts[1].ageHours, 36);
  assert.equal(v.anyStale, true);
  assert.equal(REAL_STALE_HOURS, 36);
});

test("a fresh copy is not stale, and keeps the answer's fields", () => {
  const a = acct("0001", 2);
  const v = realView({ accounts: [a] }, new Date(NOW));
  assert.equal(v.anyStale, false);
  assert.equal(v.accounts[0].last4, "0001");
  assert.equal(v.accounts[0].total_value, 1);
  assert.equal(Object.hasOwn(a, "ageHours"), false, "the input is not changed");
});

test("a time in the future counts as age 0; an unreadable time is stale with no age", () => {
  const v = realView({ accounts: [acct("0001", -5), { ...acct("0002", 1), as_of_utc: "garbage" }] }, NOW);
  assert.equal(v.accounts[0].ageHours, 0);
  assert.equal(v.accounts[0].stale, false);
  assert.equal(v.accounts[1].ageHours, null);
  assert.equal(v.accounts[1].stale, true);
});

test("no rows (or no answer) is the honest empty state, not a stale account", () => {
  for (const a of [{ accounts: [] }, null, undefined, {}, { accounts: "x" }]) {
    const v = realView(a, NOW);
    assert.deepEqual(v.accounts, []);
    assert.equal(v.empty, true);
    assert.equal(v.anyStale, false);
  }
});

test("three empty slots, always, one for each track, with no number", () => {
  for (const a of [{ accounts: [] }, { accounts: [acct("0001", 1), acct("0002", 1)] }, null]) {
    const { slots } = realView(a, NOW);
    assert.equal(slots.length, 3);
    assert.deepEqual(slots.map((s) => s.track), ["etf", "stock", "crypto"]);   // the three real-money tracks of ADR-0064; the options pot has no real-money slot
    assert.deepEqual(slots.map((s) => s.name), ["Daily ETF loop", "Stock day trader", "Crypto day trader"]);
    for (const s of slots) {
      assert.equal(s.empty, true);
      assert.deepEqual(Object.keys(s).sort(), ["empty", "label", "name", "track"]);
      assert.equal(typeof s.label, "string");
    }
  }
});
