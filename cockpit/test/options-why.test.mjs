// Plan 41, options view, chunks 41.?options-records and 41.?options-why: the options pot's own ledger read as events (core.spreadRecords) and the
// reason sheet for each. The page writes no reason: every element marked data-from-record is checked against the leaves of the ledger's records.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { load, core, ui, VIEWS, PUB } from "./page-harness.mjs";

const FIX = path.join(PUB, "..", "test", "fixtures");
const read = (f) => fs.readFileSync(path.join(FIX, f), "utf8");
const json = (f) => JSON.parse(read(f));
const jsonl = (f) => read(f).split("\n").filter(Boolean).map((l) => JSON.parse(l));
const optOrders = json("orders-options.json"), ledger = jsonl("ledger-options.jsonl");
const mk = (ledgerFile, edit) => (name, body) => name === "ledger-options" ? (edit ? edit(jsonl(ledgerFile)).map((r) => JSON.stringify(r)).join("\n") : read(ledgerFile)) : name === "positions" ? JSON.stringify(JSON.parse(body).concat(json("positions-options.json"))) : body;
const L = await load({ extraOrders: optOrders, mutate: mk("ledger-options.jsonl") });
const H = await load({ extraOrders: optOrders, mutate: mk("ledger-options-halt.jsonl") });
const X = L.state.tracks.options, why = VIEWS.why;
const unesc = (s) => s.replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, "&");
const fromRecord = (html) => [...html.matchAll(/<(\w+)[^>]*\sdata-from-record[^>]*>([^<]*)<\/\1>/g)].map((m) => unesc(m[2]));
function leaves(x, out = new Set()) {
  if (x === null || x === undefined) return out;
  if (typeof x === "string") out.add(x);
  else if (typeof x === "number" || typeof x === "boolean") out.add(String(x));
  else if (Array.isArray(x)) x.forEach((v) => leaves(v, out));
  else if (typeof x === "object") { for (const [k, v] of Object.entries(x)) { out.add(k); leaves(v, out); } }
  return out;
}
const sheet = (S, e) => why.render(S.state, { id: e.id, kind: e.kind, track: "options" });
const byKind = (S, k, f = () => true) => S.state.tracks.options.events.find((e) => e.kind === k && f(e));
const has = (h, s) => assert.ok(h.includes(s), `expected ${JSON.stringify(s)}`);

test("core.spreadRecords reads each kind of line of the options ledger, ids by ledger seq", () => {
  const R = core.spreadRecords(ledger);
  const kinds = R.events.map((e) => e.kind);
  for (const k of ["open", "close", "refusal", "hold", "guard"]) assert.ok(kinds.includes(k), k);
  assert.equal(R.events.filter((e) => e.kind === "open").length, 3 + 1, "three filled or part filled opens and the cancelled one");
  const first = R.events.find((e) => e.kind === "open");
  assert.equal(first.id, "options-seq-" + ledger.find((r) => r.kind === "order").seq);
  assert.ok(first.records.decision && first.records.fills.length === 1 && first.records.final.payload.status === "filled");
  const close = R.events.find((e) => e.kind === "close" && !e.noOrder);
  assert.equal(close.records.closeRequest.payload.why.kind, "early");
  assert.equal(R.events.filter((e) => e.kind === "close" && e.noOrder).length, 1, "the guard's close request no order followed");
  assert.equal(R.shadows.length, 1);
  assert.equal(R.guardRuns.length, 2);
  assert.deepEqual(Object.keys(R.marks.units).length, 3);
  assert.equal(R.marks.units["SPY|2027-01-15|call|717|722"].length, 3);
  assert.equal(R.marks.shadow["SPY|2027-01-15|call|727|732"].length, 1);
  assert.deepEqual(core.spreadRecords(null).events, []);
  assert.equal(core.unitWords("SPY|2027-01-15|call|717|722"), "SPY call 717/722 2027-01-15");
});

test("every event of the options track: the sheet opens, and each data-from-record text is a leaf of the ledger's records", () => {
  let checked = 0;
  for (const S of [L, H]) {
    const all = leaves(jsonl(S === L ? "ledger-options.jsonl" : "ledger-options-halt.jsonl"));
    for (const e of S.state.tracks.options.events) {
      const html = sheet(S, e);
      has(html, `data-why-id="${ui.esc(e.id)}"`);
      for (const t of fromRecord(html)) { assert.ok(all.has(t), `${e.id}: ${JSON.stringify(t)} is in no record`); checked++; }
    }
  }
  assert.ok(checked > 60, "checked " + checked);
});

test("an open: the decision's reason and inputs, the levels, the fill", () => {
  const e = byKind(L, "open", (x) => x.records.fills.length), d = e.records.decision.payload.decision, html = sheet(L, e);
  has(html, ui.esc(d.reason));
  for (const i of d.inputs) { has(html, ui.esc(i.kind)); has(html, ui.esc(i.ref)); has(html, ui.esc(i.time)); }
  has(html, "Asked by");
  has(html, "Agent");
  has(html, "Allowed");
  has(html, "Limit net");
  has(html, "contracts @ net");
  has(html, "Final state");
});

test("an open with no decision line says No reason on record", async () => {
  const E = await load({ extraOrders: optOrders, mutate: mk("ledger-options.jsonl", (rs) => rs.filter((r) => r.kind !== "decision")) });
  const e = byKind(E, "open", (x) => x.records.fills.length), html = sheet(E, e);
  has(html, ui.NO_REASON);
});

test("a refusal: codes, reasons, the decision, facts and order_size as written; an old one says the numbers are only in the sentences", () => {
  const withFacts = byKind(L, "refusal", (x) => x.records.refusal.payload.facts), old = byKind(L, "refusal", (x) => !x.records.refusal.payload.facts);
  const p = withFacts.records.refusal.payload, html = sheet(L, withFacts);
  for (const c of p.codes) has(html, ui.esc(c));
  for (const r of p.reasons) has(html, ui.esc(r));
  has(html, ui.esc(p.decision.reason));
  has(html, "What the governor measured");
  for (const k of ["rule", "limit", "cap", "measured", "unit"]) has(html, ui.esc(String(p.facts[0][k])));
  has(html, "The order’s size");
  has(html, ui.esc(String(p.order_size.notional_usd)));
  has(html, ui.esc(p.order_size.symbol));
  has(html, "Kept as a shadow unit");
  has(html, "Hypothetical");
  const oh = sheet(L, old);
  has(oh, "only inside the sentences above");
  has(oh, ui.NO_REASON);
  assert.ok(!oh.includes("What the governor measured"));
});

test("a close: the request's reason and why (kind, rule, mark, source); a guard's close request with no order says so", () => {
  const c = byKind(L, "close", (x) => !x.noOrder), g = byKind(L, "close", (x) => x.noOrder);
  const cr = c.records.closeRequest.payload, html = sheet(L, c);
  has(html, ui.esc(cr.reason));
  has(html, ui.esc(cr.why.rule));
  for (const k of ["kind", "mark", "source"]) has(html, ui.esc(String(cr.why[k])));
  has(html, "Why it was due");
  const gr = g.records.closeRequest.payload, gh = sheet(L, g);
  has(gh, "Guard");
  has(gh, ui.esc(gr.why.rule));
  has(gh, ui.esc(gr.reason));
  has(gh, "No order on record");
  const bare = JSON.parse(JSON.stringify(c)); delete bare.records.closeRequest.payload.why; bare.id = "options-seq-bare";
  X.events.push(bare); const bh = why.render({ ...L.state }, { id: bare.id, track: "options" }); X.events.pop();
  has(bh, "holds no why");
});

test("a hold: its reason, inputs and the number held", () => {
  const e = byKind(L, "hold"), n = e.records.note.payload, html = sheet(L, e);
  has(html, ui.esc(n.reason));
  has(html, ui.esc(n.inputs[0].ref));
  has(html, "Held");
  has(html, "No order: held");
});

test("a guard run: what was due, left open, the codes and the outcome as written", () => {
  const runs = X.events.filter((e) => e.kind === "guard"), bad = runs.find((e) => e.records.note.payload.outcome === "needs_owner");
  const g = bad.records.note.payload, html = sheet(L, bad);
  has(html, ui.esc(g.outcome));
  for (const c of g.codes) has(html, ui.esc(c));
  has(html, ui.esc(g.due[0]));
  has(html, "Left open");
  has(html, ui.esc(g.skipped[0].reasons[0]));
});

test("an assignment: the activity and the halt note that it set", () => {
  const e = byKind(H, "assignment"), a = e.records.note.payload, html = sheet(H, e);
  has(html, ui.esc(a.activity_type));
  has(html, ui.esc(a.symbol));
  has(html, "The halt it set");
  has(html, ui.esc("an assignment, exercise or expiry was seen"));
  assert.ok(!byKind(L, "assignment"), "the main fixture has none");
});

test("the feed's cards are buttons with the event's id; the sheet's earlier and later buttons walk the day's events", () => {
  const v = L.render("options").page;
  const ids = [...v.matchAll(/<button type="button" class="card dec tap" data-event-id="([^"]*)"/g)].map((m) => m[1]);
  assert.ok(ids.length >= 8);
  for (const id of ids) assert.ok(X.events.some((e) => e.id === id), id);
  for (const k of ["order", "refusal", "hold", "close_request"]) has(v, `data-feed-kind="${k}"`);
  const day = X.events.filter((e) => e.at.slice(0, 10) === "2026-12-11"), mid = day[2];
  const html = why.render(L.state, { id: mid.id, track: "options" });
  has(html, `data-go="${day[1].id}"`);
  has(html, `data-go="${day[3].id}"`);
  has(html, `${3} of ${day.length} on 2026-12-11 UTC`);
  assert.ok(!why.render(L.state, { id: "options-seq-9999", track: "options" }).includes("data-from-record"));
});

test("the cards' reason lines are record strings", () => {
  const v = L.render("options").page, all = leaves([ledger, json("analytics-options-2026-12-11.json")]);
  const got = fromRecord(v);
  assert.ok(got.length >= 8, "checked " + got.length);
  for (const t of got) assert.ok(all.has(t), JSON.stringify(t) + " is in no record");
});
