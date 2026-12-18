// Spec 41, chunk 41.?why (A?why): the reason sheet. For every event of every track on the fixtures the sheet is rendered and every
// element marked data-from-record must hold text that is a string (or number) leaf of the records the event came from: the page
// writes no reason of its own. Run by tests/test_cockpit_node.py.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { load, core, ui, marks, VIEWS, PUB } from "./page-harness.mjs";

const FIX = path.join(PUB, "..", "test", "fixtures");
const jsonl = (f) => fs.readFileSync(path.join(FIX, f), "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
const L = await load();
const TR = core.TRACKS.filter((t) => t !== "options");   // the three pots of shares: the options pot has no events or reason sheet
const why = VIEWS.why;
const has = (h, s, m) => assert.ok(h.includes(s), `${m || ""} expected ${JSON.stringify(s)}`);
const hasNot = (h, s, m) => assert.ok(!h.includes(s), `${m || ""} did not expect ${JSON.stringify(s)}`);
const unesc = (s) => s.replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, "&");
const sheet = (state, e) => why.render(state, { id: e.id, kind: e.kind, track: e.track });
const fromRecord = (html) => [...html.matchAll(/<(\w+)[^>]*\sdata-from-record[^>]*>([^<]*)<\/\1>/g)].map((m) => unesc(m[2]));

// every string and number leaf of some records, as text
function leaves(x, out = new Set()) {
  if (x === null || x === undefined) return out;
  if (typeof x === "string") out.add(x);
  else if (typeof x === "number" || typeof x === "boolean") out.add(String(x));
  else if (Array.isArray(x)) x.forEach((v) => leaves(v, out));
  else if (typeof x === "object") { for (const [k, v] of Object.entries(x)) { out.add(k); leaves(v, out); } }
  return out;
}
const recordsOf = (e) => leaves(Object.values(e.records || {}));
const EVENTS = TR.flatMap((t) => L.state.tracks[t].events);

test("the fixtures give events on every track, so the checks below are not empty", () => {
  for (const t of TR) assert.ok(L.state.tracks[t].events.length > 0, t);
  assert.ok(EVENTS.some((e) => e.kind === "refusal") && EVENTS.some((e) => e.kind === "note") && EVENTS.some((e) => e.kind === "stop_out"));
});

test("every event of every track: every data-from-record text is a leaf of the records of that event", () => {
  let checked = 0;
  for (const e of EVENTS) {
    const html = sheet(L.state, e), own = recordsOf(e);
    has(html, `data-why-id="${ui.esc(e.id)}"`);
    for (const t of fromRecord(html)) { assert.ok(own.has(t), `${e.id}: ${JSON.stringify(t)} is not in its records`); checked++; }
  }
  assert.ok(checked > 20, "checked " + checked);
});

test("the loop's lines open a sheet too, their words from the line itself", () => {
  const lines = jsonl("loop-decisions.jsonl");
  for (const l of lines) {
    const id = `loop-${l.date}-${l.attempt_count}`;
    const html = why.render(L.state, { id, kind: "loop", track: "etf" });
    has(html, `data-why-id="${id}"`);
    const own = leaves(l);
    const got = fromRecord(html);
    assert.ok(got.length >= 3);
    for (const t of got) assert.ok(own.has(t), t);
    has(html, ui.esc(l.reason));
  }
});

test("red proof: a made-up sentence in the view is caught by the substring check", () => {
  const e = EVENTS.find((x) => x.kind === "buy");
  const bad = sheet(L.state, e).replace("</section>", "<p data-from-record>Bought because the price looked low.</p></section>");
  assert.ok(fromRecord(bad).some((t) => !recordsOf(e).has(t)), "the check must see the invented sentence");
});

test("a decision made by the agent shows its reason and inputs exactly as recorded", () => {
  const agent = EVENTS.filter((e) => e.kind === "buy" && e.records.decision && !e.records.decision.payload.strategy && e.records.decision.payload.decision && e.records.decision.payload.decision.reason);
  assert.ok(agent.length > 0);
  for (const e of agent) {
    const d = e.records.decision.payload.decision, html = sheet(L.state, e);
    has(html, ui.esc(d.reason)); has(html, "Agent");
    for (const i of d.inputs || []) { has(html, ui.esc(i.kind)); has(html, ui.esc(i.ref)); }
    hasNot(html, "No reason on record", e.id);
  }
});

test("the daily loop's buy shows its rule and says No reason on record for the reason", () => {
  const e = EVENTS.find((x) => x.kind === "buy" && x.records.decision && x.records.decision.payload.strategy);
  assert.ok(e, "an ETF rule buy in the fixtures");
  const html = sheet(L.state, e);
  has(html, "No reason on record"); has(html, "Rule"); has(html, ui.esc(e.records.decision.payload.strategy));
});

test("stop legs and crypto -stop fills say No reason on record, show the id and what the suffix is", () => {
  const stops = EVENTS.filter((e) => e.kind === "stop_out");
  assert.ok(stops.length > 0);
  for (const e of stops) {
    const html = sheet(L.state, e);
    has(html, "No reason on record", e.id);
    if (e.clientOrderId) has(html, ui.esc(e.clientOrderId));
    if (e.suffix === "stop") has(html, "The id ends in -stop");
    if (e.leg) has(html, ui.esc(e.leg));
  }
  assert.ok(stops.some((e) => e.suffix === "stop"), "a crypto -stop fill is in the fixtures");
});

test("an end-of-day flatten (an -f- id) says what its id is and holds no reason", async () => {
  const src = EVENTS.find((e) => e.kind === "sell" && e.track === "stock" && e.clientOrderId) || EVENTS.find((e) => e.kind === "sell");
  const fl = JSON.parse(JSON.stringify(src));
  fl.suffix = "flatten"; fl.clientOrderId = (src.clientOrderId || "x") + "-f-1"; fl.id = "fl-1";
  const S = JSON.parse(JSON.stringify({ ...L.state, tracks: undefined })); S.tracks = { [fl.track]: { events: [fl] } };
  const html = why.render(S, { id: "fl-1", track: fl.track });
  has(html, "No reason on record"); has(html, "-f-"); has(html, "end-of-day flatten"); has(html, ui.esc(fl.clientOrderId));
});

test("a refusal shows its codes and reasons verbatim, and no over-limit bar", () => {
  const refs = EVENTS.filter((e) => e.kind === "refusal");
  assert.ok(refs.length > 0);
  for (const e of refs) {
    const p = e.records.refusal.payload, html = sheet(L.state, e);
    for (const c of p.codes) has(html, `<code data-from-record>${ui.esc(c)}</code>`);
    for (const r of p.reasons) has(html, `<p data-from-record>${ui.esc(r)}</p>`);
    has(html, "Refused");
    for (const bad of ['class="obw"', 'class="ob"', "data-w=", 'class="lim"']) hasNot(html, bad, e.id);
  }
});

test("a note shows the agent's reason and says no order was sent when there is none", () => {
  const n = EVENTS.find((e) => e.kind === "note");
  const html = sheet(L.state, n);
  has(html, ui.esc(n.records.note.payload.reason)); has(html, "No order on record");
});

test("earlier and later go through the track's events of that UTC day in time order, disabled at the ends", () => {
  for (const t of TR) {
    const days = {};
    for (const e of L.state.tracks[t].events) (days[e.at.slice(0, 10)] ||= []).push(e);
    for (const [day, list] of Object.entries(days)) {
      const ats = list.map((e) => Date.parse(e.at));
      assert.deepEqual(ats, [...ats].sort((a, b) => a - b));
      list.forEach((e, i) => {
        const html = sheet(L.state, e);
        const prev = html.match(/data-dir="prev"([^>]*)>/)[1], next = html.match(/data-dir="next"([^>]*)>/)[1];
        if (i === 0) has(prev, "disabled"); else has(prev, `data-go="${ui.esc(list[i - 1].id)}"`);
        if (i === list.length - 1) has(next, "disabled"); else has(next, `data-go="${ui.esc(list[i + 1].id)}"`);
        has(html, `${i + 1} of ${list.length} on ${day} UTC`);
      });
    }
  }
});

test("a hostile reason is escaped in the sheet", async () => {
  const evil = "<img src=x onerror=alert(1)> & \"q\"";
  const LH = await load({ mutate: (name, body) => (name === "ledger-crypto" ? body.replace(/Took profit early: [^"]*/g, () => evil.replace(/"/g, '\\"')) : body) });
  const n = LH.state.tracks.crypto.events.find((e) => e.kind === "note");
  const html = sheet(LH.state, n);
  hasNot(html, "<img src=x"); has(html, "&lt;img src=x onerror=alert(1)&gt; &amp; &quot;q&quot;");
});

test("one id gives one sheet: from a chart mark, a tape row and a decision card", () => {
  const out = L.render("stock").html + L.render("crypto").html + L.render("etf").html;
  const ids = [...out.matchAll(/data-event-id="([^"]+)"/g)].map((m) => unesc(m[1]));
  assert.ok(ids.length > 0);
  const sheets = new Map();
  const surfaces = { mark: 0, tape: 0, card: 0 };
  for (const m of out.matchAll(/<(g|button)\b[^>]*data-event-id="([^"]+)"[^>]*>/g)) {
    const el = m[0], id = unesc(m[2]);
    if (id.startsWith("loop-")) continue;
    const kind = m[1] === "g" ? "mark" : /class="[^"]*\btr\b/.test(el) ? "tape" : "card";
    surfaces[kind]++;
    const tr = (el.match(/data-track="([^"]+)"/) || [])[1];
    const html = why.render(L.state, { id, track: tr });
    has(html, `data-why-id="${m[2]}"`);
    if (!sheets.has(id)) sheets.set(id, html); else assert.equal(html, sheets.get(id), id);
    assert.ok(EVENTS.some((e) => e.id === id), id + " is an event");
  }
  assert.ok(surfaces.mark > 0 && surfaces.tape > 0 && surfaces.card > 0, JSON.stringify(surfaces));
});

test("an unknown id reads No record yet, nothing invented", () => {
  const html = why.render(L.state, { id: "nope" });
  has(html, "No record yet"); assert.deepEqual(fromRecord(html), []);
});

test("the view writes nothing outside fixed labels: no emoji, minus is U+2212, times say UTC", () => {
  for (const e of EVENTS) {
    const html = sheet(L.state, e);
    assert.ok(!/[\u{1F300}-\u{1FAFF}\u2600-\u27BF]/u.test(html), e.id);
    assert.ok(!/>-\d/.test(html), e.id + " ascii minus before a figure");
    if (/\d{4}-\d\d-\d\d \d\d:\d\d:\d\d/.test(html)) has(html, " UTC");
  }
});

test("page.js opens the sheet with the event id, moves focus into it and returns it to the opener", () => {
  const src = fs.readFileSync(path.join(PUB, "page.js"), "utf8");
  has(src, "id: id, eventId: id"); has(src, "showModal()"); has(src, "data-close"); has(src, '"close"');
  has(src, "same.focus()");
});
