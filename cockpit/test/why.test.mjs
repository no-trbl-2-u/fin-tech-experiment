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

// ---------- spec 42, chunk 42.11 (A11): the sheet reads the new fields, each only when the record has it ----------
// The fixtures hold lines as written before spec 42; these tests add the new fields to copies of them on the way out of the fake
// upstream (the shapes are the contract table of plan/42-ledger-reasons.md), so every word on the sheet is still a record's.
const FACTS = [{ code: "max_order", rule: "order notional exceeds max_order_pct of equity", limit_key: "max_order_pct", limit: 10, cap: 9876.5, measured: 12000, unit: "usd" },
               { code: "blocked_symbol", rule: "symbol is on the blocked list", limit_key: null, limit: null, cap: null, measured: null, unit: "count" }];
const ORDER_SIZE = { symbol: "ALK", side: "buy", qty: 45, est_price: 38.99, notional_usd: 1754.55 };
const ETF_INPUTS = [{ rule: "VolTarget", as_of: "2026-12-09", window: 20, measured: { realised_vol: 0.1834 }, steps: [{ name: "raw_scale", value: 0.8179 }, { name: "capped", value: 0.8 }], weight: 0.8 }];
const HOLD = { msg: "agent_hold", source: "daytrade_order", broker: "alpaca_paper_dt", symbol: "ALK", qty_held: 45, reason: "Holding: the 5m low held above the stop (fixture text).",
               inputs: [{ kind: "bars", ref: "daytrade_data.py bars ALK 5m", time: "2026-12-11T16:00:00Z" }], at: "2026-12-11T16:01:00Z" };
const CHOLD = { msg: "agent_hold", source: "crypto_order", broker: "alpaca_paper_cdt", symbol: "BTC/USD", qty_held: "0.02", reason: "Holding: higher low on the 15m (fixture text).", inputs: [], at: "2026-12-11T20:00:00Z" };
const WHY = { kind: "stop", rule: "the resting stop of its entry", at: "2026-12-11T19:30:09Z", stop_price: 46035, parent_client_order_id: "cdt-2026-12-11-1-00000001", source: "crypto_order" };
const FWHY = { kind: "flatten", rule: "flat by 19:50 UTC", at: "2026-12-12T19:50:00Z", stop_price: null, parent_client_order_id: null, source: "crypto_flatten" };

const edit = (name, fn) => (n, body) => {
  if (n !== name) return body;
  const recs = body.split("\n").filter(Boolean).map((l) => JSON.parse(l));
  fn(recs);
  return recs.map((r) => JSON.stringify(r)).join("\n") + "\n";
};
const lastSeq = (recs) => recs.reduce((m, r) => Math.max(m, r.seq || 0), 0);
const add = (recs, kind, payload, ts) => recs.push({ hash: "x".repeat(64), kind, payload, prev_hash: "x".repeat(64), seq: lastSeq(recs) + 1, ts_utc: ts });
const chain = (...fns) => (name, body) => fns.reduce((b, f) => f(name, b), body);

// the stop leg's fill in the crypto fixtures says its coid; its own order record gets a `why`
const stopEv = EVENTS.find((e) => e.kind === "stop_out" && e.suffix === "stop");
const sellCoid = stopEv.clientOrderId;
const LX = await load({
  mutate: chain(
    edit("ledger-stock", (r) => { const x = r.find((q) => q.kind === "refusal"); x.payload.facts = FACTS; x.payload.order_size = ORDER_SIZE; add(r, "note", HOLD, "2026-12-11T16:01:00Z"); }),
    edit("ledger-etf", (r) => { r.find((q) => q.kind === "decision").payload.inputs = ETF_INPUTS; }),
    edit("ledger-crypto", (r) => { add(r, "order", { broker: "alpaca_paper_cdt", client_order_id: sellCoid, order: { symbol: "BTC/USD", side: "sell", qty: 0.02 }, why: WHY }, "2026-12-11T19:30:00Z"); add(r, "note", CHOLD, "2026-12-11T20:00:00Z"); }),
  ),
});
const XEVENTS = TR.flatMap((t) => LX.state.tracks[t].events);
const xsheet = (e) => why.render(LX.state, { id: e.id, kind: e.kind, track: e.track });

test("A11: with the new fields in the records every data-from-record text is still a leaf of that event's records", () => {
  let checked = 0;
  for (const e of XEVENTS) {
    const html = xsheet(e), own = recordsOf(e);
    for (const t of fromRecord(html)) { assert.ok(own.has(t), `${e.id}: ${JSON.stringify(t)} is not in its records`); checked++; }
  }
  assert.ok(checked > 60, "checked " + checked);
});

test("A11: a refusal's facts and order_size show as record strings; an old refusal keeps its sentence only", () => {
  const withF = XEVENTS.find((e) => e.kind === "refusal" && e.records.refusal.payload.facts);
  const html = xsheet(withF);
  for (const t of ["max_order", "order notional exceeds max_order_pct of equity", "10", "9876.5", "12000", "usd", "blocked_symbol", "ALK", "buy", "45", "38.99", "1754.55"]) has(html, `data-from-record>${ui.esc(t)}</b>`, t);
  hasNot(html, "only inside the sentences above");
  hasNot(html, 'class="obw"');
  const old = EVENTS.filter((e) => e.kind === "refusal").find((e) => !e.records.refusal.payload.facts);
  const oh = sheet(L.state, old);
  has(oh, "only inside the sentences above"); hasNot(oh, "What the governor measured"); hasNot(oh, "The order’s size");
});

test("A11: a null fact is not shown, nothing is shown as zero or as a made-up number", () => {
  const html = xsheet(XEVENTS.find((e) => e.kind === "refusal" && e.records.refusal.payload.facts));
  const blocked = html.slice(html.indexOf("blocked_symbol"));
  hasNot(blocked.split("The order")[0], "null"); hasNot(blocked.split("The order")[0], "Limit");
});

test("A11: the ETF decision's inputs show when the record has them, and not otherwise", () => {
  const e = XEVENTS.find((x) => x.kind === "buy" && x.track === "etf" && x.records.decision.payload.inputs);
  const html = xsheet(e);
  has(html, "What the weight was made from");
  for (const t of ["VolTarget", "2026-12-09", "20", "0.1834", "0.8179", "0.8"]) has(html, `data-from-record>${ui.esc(t)}</b>`, t);
  for (const t of ["rule", "as_of", "window", "weight", "realised_vol", "raw_scale", "capped"]) has(html, `data-from-record>${t}</span>`, t);
  has(html, "No reason on record");
  const plain = EVENTS.find((x) => x.kind === "buy" && x.track === "etf" && x.records.decision && x.records.decision.payload.strategy && !x.records.decision.payload.inputs);
  hasNot(sheet(L.state, plain), "What the weight was made from");
});

test("A11: an exit's why on the order record shows its rule and fields; without it the sheet says No reason on record", () => {
  const e = XEVENTS.find((x) => x.clientOrderId === sellCoid && x.kind === "stop_out");
  const html = xsheet(e);
  has(html, `<p data-from-record>${ui.esc(WHY.rule)}</p>`);
  for (const t of ["stop", "2026-12-11T19:30:09Z", "46035", "cdt-2026-12-11-1-00000001", "crypto_order"]) has(html, `data-from-record>${ui.esc(t)}</b>`, t);
  hasNot(html, "No reason on record");
  const other = XEVENTS.filter((x) => x.kind === "stop_out" && x.clientOrderId !== sellCoid);
  assert.ok(other.length > 0);
  for (const o of other) has(xsheet(o), "No reason on record");
});

test("A11: a flatten's why shows null fields as nothing", () => {
  const src = XEVENTS.find((x) => x.kind === "sell" && x.track === "crypto") || XEVENTS.find((x) => x.kind === "sell");
  const fl = JSON.parse(JSON.stringify(src));
  fl.records.exitOrder = { kind: "order", payload: { client_order_id: "x-f-1", why: FWHY } }; fl.suffix = "flatten"; fl.id = "fl-2";
  const S = { ...LX.state, tracks: { [fl.track]: { events: [fl] } } };
  const html = why.render(S, { id: "fl-2", track: fl.track });
  has(html, ui.esc(FWHY.rule)); has(html, "flatten"); has(html, "crypto_flatten");
  hasNot(html, "Stop price"); hasNot(html, 'Parent order</span><b data-from-record'); hasNot(html, "No reason on record");
  for (const t of fromRecord(html)) assert.ok(recordsOf(fl).has(t), t);
});

test("A11: an agent_hold note shows its reason, inputs and held quantity on the stock and the crypto track", () => {
  const holds = XEVENTS.filter((e) => e.hold);
  assert.deepEqual(holds.map((e) => e.track).sort(), ["crypto", "stock"]);
  for (const e of holds) {
    const p = e.records.note.payload, html = xsheet(e);
    assert.equal(e.kind, "note"); assert.equal(e.side, null);
    has(html, `<p data-from-record>${ui.esc(p.reason)}</p>`);
    has(html, `data-from-record>${ui.esc(String(p.qty_held))}</b>`); has(html, `data-from-record>${ui.esc(p.at)}</b>`);
    for (const i of p.inputs) { has(html, ui.esc(i.kind)); has(html, ui.esc(i.ref)); }
    has(html, "Hold "); has(html, "No order on record"); hasNot(html, "Sell ");
  }
});

test("A11: a hold with no reason says No reason on record", async () => {
  const LN = await load({ mutate: edit("ledger-stock", (r) => { const h = { ...HOLD }; delete h.reason; add(r, "note", h, "2026-12-11T16:01:00Z"); }) });
  const e = LN.state.tracks.stock.events.find((x) => x.hold);
  const html = why.render(LN.state, { id: e.id, track: "stock" });
  has(html, "No reason on record"); hasNot(html, "Holding:");
});

test("A11: red proof: reason text that is not in the records is caught on the new parts too", () => {
  const e = XEVENTS.find((x) => x.hold);
  const bad = xsheet(e).replace("</section>", "<p data-from-record>Held because the trend is up.</p></section>");
  assert.ok(fromRecord(bad).some((t) => !recordsOf(e).has(t)));
});

test("A11: a hostile hold reason and fact text are escaped", async () => {
  const evil = "<img src=x onerror=alert(1)>";
  const LH = await load({ mutate: edit("ledger-stock", (r) => { add(r, "note", { ...HOLD, reason: evil }, "2026-12-11T16:01:00Z"); r.find((q) => q.kind === "refusal").payload.facts = [{ ...FACTS[0], rule: evil }]; }) });
  const h = LH.state.tracks.stock.events.find((x) => x.hold), rf = LH.state.tracks.stock.events.find((x) => x.kind === "refusal");
  for (const e of [h, rf]) { const html = why.render(LH.state, { id: e.id, track: "stock" }); hasNot(html, "<img src=x"); has(html, "&lt;img src=x onerror=alert(1)&gt;"); }
});

test("A11: the options pot has no reason sheet: its rows open nothing, so no options record is read here", () => {
  const out = L.render("options").html;
  assert.ok(!/data-event-id=/.test(out));
  assert.ok(!TR.includes("options"));
});
