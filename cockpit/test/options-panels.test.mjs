// Plan 41, options view: the unit-value history (41.?options-marks-history), the guard runs and latches (41.?options-guard-holds), the day report
// (41.?options-day-report) and money at work (41.?options-money-at-work), drawn from the fixtures through the real Worker and poller.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { load, core, ui, PUB } from "./page-harness.mjs";

const FIX = path.join(PUB, "..", "test", "fixtures");
const read = (f) => fs.readFileSync(path.join(FIX, f), "utf8");
const json = (f) => JSON.parse(read(f));
const jsonl = (f) => read(f).split("\n").filter(Boolean).map((l) => JSON.parse(l));
const optOrders = json("orders-options.json");
const mk = (ledgerFile) => (name, body) => name === "ledger-options" ? read(ledgerFile) : name === "positions" ? JSON.stringify(JSON.parse(body).concat(json("positions-options.json"))) : body;
const L = await load({ extraOrders: optOrders, mutate: mk("ledger-options.jsonl") });
const H = await load({ extraOrders: optOrders, mutate: mk("ledger-options-halt.jsonl") });
const X = L.state.tracks.options;
const unesc = (s) => s.replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, "&");
const fromRecord = (html) => [...html.matchAll(/<(\w+)[^>]*\sdata-from-record[^>]*>([^<]*)<\/\1>/g)].map((m) => unesc(m[2]));
const panel = (html, attr) => { const i = html.indexOf(attr); assert.ok(i >= 0, "no panel " + attr); return html.slice(i, html.indexOf("</section>", i) + 10); };
const has = (h, s) => assert.ok(h.includes(s), `expected ${JSON.stringify(s)}`);

test("unit value over time: one line for each unit with marks and one drawn apart for the shadow unit, each last value a record's", () => {
  const p = panel(L.render("options").page, 'data-marks-history="options"');
  const R = X.records, keys = Object.keys(R.marks.units).sort(), sh = Object.keys(R.marks.shadow);
  assert.equal((p.match(/data-mh-unit="/g) || []).length, keys.length + sh.length);
  assert.equal((p.match(/<path class="ln k-/g) || []).length, keys.length + sh.length);
  for (const k of keys) {
    const last = R.marks.units[k].slice(-1)[0];
    assert.match(p, new RegExp(`data-mh-unit="${k.replace(/\|/g, "\\|")}" data-mh-shadow="false"`));
    has(p, ui.price(last.value));
    has(p, ui.esc(core.unitWords(k)));
  }
  assert.match(p, /data-mh-shadow="true"/);
  has(p, "hypothetical, no order");
  has(p, "quote");
  has(p, "3 marks");
  assert.ok(p.includes('data-series="shadow:SPY|2027-01-15|call|727|732"'));
});

test("unit value over time: with no marks the panel says No record yet", async () => {
  const E = await load({ extraOrders: optOrders, mutate: (n, b) => n === "ledger-options" ? read("ledger-options-empty.jsonl") : b });
  const p = panel(E.render("options").page, 'data-marks-history="options"');
  has(p, ui.NONE);
  assert.ok(!p.includes("data-mh-unit"));
});

test("guard runs: one button for each guard_run note, newest first, with the outcome and codes as written", () => {
  const p = panel(L.render("options").page, 'data-guard="options"');
  const runs = jsonl("ledger-options.jsonl").filter((r) => r.kind === "note" && r.payload.msg === "guard_run");
  assert.equal(runs.length, 2);
  const dates = [...p.matchAll(/data-guard-date="([^"]*)"/g)].map((m) => m[1]);
  assert.deepEqual(dates, runs.map((r) => r.payload.date).reverse());
  for (const r of runs) { has(p, ui.esc(r.payload.outcome)); for (const c of r.payload.codes) has(p, ui.esc(c)); }
  has(p, "activities not read");
  has(p, "due 1 · closed 0 · left open 1");
  assert.ok(!p.includes("data-latches"), "no latch on the main fixture");
  const ids = [...p.matchAll(/data-event-id="([^"]*)"/g)].map((m) => m[1]);
  for (const id of ids) assert.ok(X.events.some((e) => e.id === id && e.kind === "guard"), id);
  const got = fromRecord(p), all = new Set(JSON.stringify(runs).match(/"[^"]+"/g).map((x) => x.slice(1, -1)));
  for (const t of got) assert.ok(all.has(t), t);
});

test("latches: the halt an assignment set shows the note that set it and the assignment's own button", () => {
  const p = panel(H.render("options").page, 'data-guard="options"');
  has(p, 'data-latch="halt" data-state="set"');
  has(p, ui.esc("an assignment, exercise or expiry was seen"));
  const a = H.state.tracks.options.records.assignments[0];
  has(p, `data-event-id="${a.id}"`);
  has(p, "the assignment seen");
});

const day = () => json("analytics-options-2026-12-11.json");
const DAY = () => panel(L.render("options").page, 'data-dayreport="options"');

test("day report: the latest day with a file, its shadow unit, departures, open units and the sentence for the empty passed-over list, all from the file", () => {
  const p = DAY(), f = day(), D = core.optionsDay(f);
  has(p, "2026-12-11, UTC");
  assert.equal((p.match(/data-skip-day="/g) || []).length, 10);
  assert.match(p, /data-skip-day="2026-12-11"[^>]*aria-pressed="true"/);
  assert.equal((p.match(/data-shadow="/g) || []).length, f.shadow.length);
  assert.equal((p.match(/data-trade="/g) || []).length, f.trades.length);
  assert.equal((p.match(/data-departure/g) || []).length, f.departures.length);
  has(p, "Passed over for a limit (hypothetical)");
  has(p, ui.esc(f.departures[0].did));
  has(p, ui.esc(f.departures[0].why));
  has(p, ui.esc(D.passedOverWhy));
  has(p, ui.esc(f.shadow[0].refused_for[0]));
  has(p, ui.pct(f.day.pot_return_pct, 2));
  has(p, "open");
  has(p, `${f.missing.length} things the file says it could not work out`);
  const all = new Set(JSON.stringify(f).match(/"[^"]*"/g).map((x) => x.slice(1, -1)));
  for (const t of fromRecord(p)) assert.ok(all.has(t), t);
  assert.equal(core.optionsDay(null).trades.length, 0);
  assert.equal(core.optionsDay({}).passedOverWhy, null);
});

test("day report: a day with no file, and a route that failed", async () => {
  const v = L.render("options", 1100, { mode: {}, sym: {}, skipDay: { options: "2026-12-10" } }).page;
  has(panel(v, 'data-dayreport="options"'), "No day report for this day");
  const E = await load({ extraOrders: optOrders, mutate: mk("ledger-options.jsonl"), fail: { "analytics-options-2026-12-11": 502 } });
  const q = panel(E.render("options").page, 'data-dayreport="options"');
  assert.ok(q.includes(ui.NONE) || q.includes("No day report"));
});

test("money at work: the dollars at risk in open spreads over the pot, a bar a day, the last row the units held now", () => {
  const rows = X.risk, p = panel(L.render("options").page, 'data-atwork="options"');
  assert.equal(rows.at(-1).day, "now");
  assert.equal(core.cents(rows.at(-1).riskUsd), core.cents(X.units.reduce((a, u) => a + u.riskUsd, 0)));
  assert.equal(rows.at(-1).units, X.units.length);
  assert.equal((p.match(/class="xbar/g) || []).length, rows.length);
  has(p, ui.money(rows.at(-1).riskUsd));
  has(p, ui.share(rows.at(-1).share * 100, 0));
  assert.ok(rows.some((r) => r.riskUsd > 0), "some day boundary had a spread open");
  const flat = core.spreadRisk([], 2000, X.days);
  assert.ok(flat.every((r) => r.riskUsd === 0 && r.units === 0));
});
