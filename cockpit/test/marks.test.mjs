// Spec 41, chunk 41.?marks (A?marks): core.events and the session chart on each track view, drawn from the fixtures through
// the real Worker, the real poller, page.js `assemble` and the view modules (page-harness.mjs). Every expected value is
// worked out here from the fixture records themselves or through core.js, not typed in. Run by tests/test_cockpit_node.py.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { load, core, ui, chart, marks, page, limits, VIEWS, PUB, T0 } from "./page-harness.mjs";

const FIX = path.join(PUB, "..", "test", "fixtures");
const json = (f) => JSON.parse(fs.readFileSync(path.join(FIX, f), "utf8"));
const jsonl = (f) => fs.readFileSync(path.join(FIX, f), "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
const orders = json("orders.json");
const ledgers = { etf: jsonl("ledger-etf.jsonl"), stock: jsonl("ledger-stock.jsonl"), crypto: jsonl("ledger-crypto.jsonl") };
const by = core.attribute(orders);
const TR = core.TRACKS.filter((t) => t !== "options");   // the three pots of shares: the options pot has no events or reason sheet
const L = await load();
const has = (html, s, msg) => assert.ok(html.includes(s), `${msg || ""} expected to find ${JSON.stringify(s)}`);
const hasNot = (html, s, msg) => assert.ok(!html.includes(s), `${msg || ""} did not expect ${JSON.stringify(s)}`);
const ms = (iso) => Date.parse(iso);
const seqOf = (track, kind, pred = () => true) => ledgers[track].filter((r) => r.kind === kind && pred(r.payload)).map((r) => r.seq);
const card = (state, t, ctxUi) => marks.card(state, t, { width: 1100, ui: ctxUi || { mode: {}, sym: {} } });
const markIds = (html) => [...html.matchAll(/<g class="mk [^"]*" data-event-id="([^"]+)"/g)].map((m) => m[1]);

// ---------------------------------------------------------------- core.events

// What each track's records hold, counted straight from the fixture files.
const FILLS = Object.fromEntries(TR.map((t) => [t, core.fillsOf(by[t])]));
const orderById = {};
for (const o of orders) { orderById[o.id] = o; for (const l of o.legs || []) orderById[l.id] = l; }

test("events: one event for each buy, sell, stop-out, refusal and note of each track, counted from the records", () => {
  const E = Object.fromEntries(TR.map((t) => [t, core.events(by[t], ledgers[t], { track: t })]));
  const count = (t, k) => E[t].filter((e) => e.kind === k).length;
  for (const t of TR) {
    const stopType = (f) => ["stop", "stop_limit"].includes(orderById[f.key].type);
    const buys = FILLS[t].filter((f) => f.side === "buy").length;
    const stops = FILLS[t].filter((f) => f.side === "sell" && stopType(f)).length;
    const sells = FILLS[t].filter((f) => f.side === "sell" && !stopType(f)).length;
    assert.equal(count(t, "buy"), buys, t + " buys");
    assert.equal(count(t, "sell"), sells, t + " sells");
    assert.equal(count(t, "stop_out"), stops, t + " stop-outs");
    assert.equal(count(t, "refusal"), ledgers[t].filter((r) => r.kind === "refusal").length, t + " refusals");
    assert.equal(count(t, "note"), ledgers[t].filter((r) => r.kind === "note" && core.NOTE_MSGS.includes(r.payload.msg)).length, t + " notes");
    assert.equal(count(t, "decision"), 0, t + ": every decision of the fixtures filled");
    assert.equal(E[t].length, buys + sells + stops + count(t, "refusal") + count(t, "note"), t + " total: nothing else is an event");
    assert.equal(new Set(E[t].map((e) => e.id)).size, E[t].length, t + " ids are unique");
    assert.deepEqual(E[t].map((e) => e.at), E[t].map((e) => e.at).slice().sort(), t + " oldest first");
    for (const e of E[t]) assert.equal(e.track, t);
  }
  // the numbers the brief names, as a cross-check of the counting above (the fixtures' own history, README)
  assert.deepEqual(TR.map((t) => [count(t, "buy"), count(t, "sell"), count(t, "stop_out"), count(t, "refusal"), count(t, "note")]),
    [[2, 0, 0, 0, 0], [2, 1, 1, 1, 0], [2, 0, 1, 0, 1]]);
});

test("events: a fill's id is the broker order or leg id, its time and price are the broker's, and it joins its decision by client_order_id", () => {
  for (const t of TR) {
    const evs = core.events(by[t], ledgers[t], { track: t }).filter((e) => e.orderId);
    assert.equal(evs.length, FILLS[t].length);
    for (const f of FILLS[t]) {
      const e = evs.find((x) => x.id === f.key);
      assert.ok(e, "an event for " + f.key);
      assert.equal(e.symbol, f.symbol); assert.equal(e.side, f.side);
      assert.equal(e.qty, f.qty); assert.equal(e.price, f.price);
      assert.equal(e.at, new Date(f.filledAt).toISOString());
      assert.equal(e.records.order.id, f.key);
      const base = String(f.coid).replace(/-stop$/, "");
      const decision = ledgers[t].find((r) => r.kind === "decision" && r.payload.client_order_id === base);
      if (t === "etf") {
        // the daily decision has no client_order_id: the ledger order line that follows it joins it
        const lo = ledgers.etf.find((r) => r.kind === "order" && r.payload.client_order_id === base);
        const dec = ledgers.etf.filter((r) => r.kind === "decision" && r.seq < lo.seq).at(-1);
        assert.equal(e.records.decision.seq, dec.seq);
        assert.equal(e.ledgerSeqs.includes(lo.seq), true);
      } else if (decision) {
        assert.equal(e.records.decision.seq, decision.seq, f.key + " joins its decision");
        assert.ok(e.ledgerSeqs.includes(decision.seq));
      }
      const lf = ledgers[t].find((r) => r.kind === "fill" && r.payload.order_id === f.key);
      assert.equal(e.records.fill.seq, lf.seq, "its ledger fill line");
      assert.ok(e.ledgerSeqs.includes(lf.seq));
    }
  }
});

test("events: the stock bracket's legs ride with their parent; a filled stop leg is a stop-out, a filled target leg a sell", () => {
  const E = core.events(by.stock, ledgers.stock, { track: "stock" });
  const aal = orders.find((o) => o.symbol === "AAL"), dal = orders.find((o) => o.symbol === "DAL");
  const tp = aal.legs.find((l) => l.status === "filled"), sl = dal.legs.find((l) => l.status === "filled");
  const eTp = E.find((e) => e.id === tp.id), eSl = E.find((e) => e.id === sl.id);
  assert.equal(eTp.kind, "sell"); assert.equal(eTp.leg, "take_profit"); assert.equal(eTp.parentOrderId, aal.id);
  assert.equal(eSl.kind, "stop_out"); assert.equal(eSl.leg, "stop_loss"); assert.equal(eSl.parentOrderId, dal.id);
  // the decision is the parent's; its seq is on the leg fill, with the bracket's order_final note
  const decSeq = seqOf("stock", "decision", (p) => p.client_order_id === aal.client_order_id)[0];
  assert.equal(eTp.records.decision.seq, decSeq);
  const finalSeq = ledgers.stock.find((r) => r.kind === "note" && r.payload.msg === "order_final" && r.payload.order_id === aal.id).seq;
  assert.ok(eTp.ledgerSeqs.includes(finalSeq) && eTp.ledgerSeqs.includes(decSeq));
  // the canceled legs are not events
  assert.equal(E.some((e) => aal.legs.concat(dal.legs).filter((l) => l.status === "canceled").some((l) => l.id === e.id)), false);
  // the realized result of a closing fill comes from replay().closed
  const st = core.replay(by.stock, core.attributeFees(orders, json("fees.json")), limits.stock.pot_usd, { ledger: ledgers.stock });
  const E2 = core.events(by.stock, ledgers.stock, { track: "stock", closed: st.closed });
  for (const c of st.closed) assert.equal(E2.find((e) => e.id === c.key).pnl, c.pnl);
  assert.equal(E2.filter((e) => e.pnl !== undefined).length, st.closed.length);
  assert.equal(E2.find((e) => e.kind === "buy").pnl, undefined, "an entry has no realized result");
});

test("events: a crypto stop is '<parent>-stop' and joins its parent's decision; a stop-out is read only from the order that filled", () => {
  const E = core.events(by.crypto, ledgers.crypto, { track: "crypto" });
  const stop = orders.find((o) => o.client_order_id.endsWith("-stop") && o.status === "filled");
  const e = E.find((x) => x.id === stop.id);
  assert.equal(e.kind, "stop_out"); assert.equal(e.suffix, "stop");
  assert.equal(e.records.decision.payload.client_order_id, stop.client_order_id.replace(/-stop$/, ""));
  const placed = ledgers.crypto.find((r) => r.kind === "note" && r.payload.msg === "stop_placed" && r.payload.client_order_id === stop.client_order_id);
  assert.ok(e.ledgerSeqs.includes(placed.seq), "the stop_placed note rides on the stop's event");
  // the resting ETH stop has not filled: it is no event
  assert.equal(E.some((x) => x.id === orders.find((o) => o.client_order_id.endsWith("-stop") && o.status === "new").id), false);
  // a market sell with no stop behind it, and a flatten (id carries -f-), are sells, never stop-outs
  const mk = (id, coid, extra = {}) => ({ id, client_order_id: coid, symbol: "ETH/USD", side: "sell", type: "market", order_type: "market", asset_class: "crypto", qty: "0.1", filled_qty: "0.1", filled_avg_price: "1500", filled_at: "2026-12-12T16:00:00Z", status: "filled", created_at: "2026-12-12T16:00:00Z", submitted_at: "2026-12-12T16:00:00Z", legs: null, ...extra });
  const flat = mk("f1000000-0000-4000-8000-000000000001", "cdt-2026-12-12-f-1-aaaaaaaa-0000-4000-8000-000000000001");
  const agent = mk("f1000000-0000-4000-8000-000000000002", "cdt-2026-12-12-sell-0000000a");
  const E3 = core.events(by.crypto.concat([flat, agent]), ledgers.crypto, { track: "crypto" });
  const eFlat = E3.find((x) => x.id === flat.id), eAgent = E3.find((x) => x.id === agent.id);
  assert.equal(eFlat.kind, "sell"); assert.equal(eFlat.suffix, "flatten"); assert.equal(eFlat.records.decision, null, "a flatten has no decision on record");
  assert.equal(eAgent.kind, "sell"); assert.equal(eAgent.suffix, "sell");
  // the agent's target_sell note joins the sell of that client_order_id when there is one, and says "no order" when there is not
  const note = E.find((x) => x.kind === "note");
  assert.equal(note.orderId, null);
  const E4 = core.events(by.crypto.concat([mk("f1000000-0000-4000-8000-000000000003", "cdt-2026-12-12-sell-0000000a")]), ledgers.crypto, { track: "crypto" });
  assert.equal(E4.find((x) => x.kind === "note").orderId, "f1000000-0000-4000-8000-000000000003");
});

test("events: refusals and agent notes are events of their own, with the ledger seq in the id and the record behind them", () => {
  const E = core.events(by.stock, ledgers.stock, { track: "stock" }), ref = E.find((e) => e.kind === "refusal");
  const rr = ledgers.stock.find((r) => r.kind === "refusal");
  assert.equal(ref.id, "stock-seq-" + rr.seq); assert.deepEqual(ref.ledgerSeqs, [rr.seq]);
  assert.equal(ref.symbol, rr.payload.decision.symbol); assert.equal(ref.at, new Date(rr.ts_utc).toISOString());
  assert.equal(ref.records.refusal.payload.reasons[0], rr.payload.reasons[0]);
  const C = core.events(by.crypto, ledgers.crypto, { track: "crypto" }), note = C.find((e) => e.kind === "note");
  const nr = ledgers.crypto.find((r) => r.kind === "note" && r.payload.msg === "target_sell");
  assert.equal(note.id, "crypto-seq-" + nr.seq); assert.equal(note.symbol, nr.payload.symbol); assert.equal(note.records.note.payload.reason, nr.payload.reason);
  // bookkeeping notes (stop_placed, order_final, dry_run) are no marks
  assert.equal(C.filter((e) => e.kind === "note").length, 1);
});

test("events: a decision whose order never filled is a 'decision' event; ledger-only fills still count once", () => {
  const led = ledgers.crypto.filter((r) => !(r.kind === "fill" && r.payload.client_order_id.startsWith("cdt-2026-12-12-1")));
  const E = core.events(by.crypto.filter((o) => !o.client_order_id.startsWith("cdt-2026-12-12-1")), led, { track: "crypto" });
  const d = E.find((e) => e.kind === "decision");
  assert.equal(d.id, "crypto-seq-" + seqOf("crypto", "decision", (p) => p.client_order_id.startsWith("cdt-2026-12-12-1"))[0]);
  assert.equal(d.symbol, "ETH/USD");
  // ledger fills with the broker's orders missing: one event each, from the ledger
  const E2 = core.events([], ledgers.stock, { track: "stock" });
  assert.equal(E2.filter((e) => e.from === "ledger" && ["buy", "sell", "stop_out"].includes(e.kind)).length, ledgers.stock.filter((r) => r.kind === "fill").length);
  assert.equal(E2.find((e) => e.id === "b2000000-0000-4000-8000-000000000002").kind, "stop_out", "a ledger fill whose leg is stop_loss");
});

// ---------------------------------------------------------------- the chart's marks are the events

test("the chart's marks are the events of the chart day: same count, same ids, in order", () => {
  for (const t of TR) {
    const T = L.state.tracks[t], day = T.chartDay;
    const want = T.events.filter((e) => e.at.slice(0, 10) === day).map((e) => e.id);
    assert.ok(want.length > 0);
    const html = L.render(t).html, ids = markIds(html);
    assert.deepEqual(ids, want, t);
    const M = marks.model(L.state, t, {});
    assert.deepEqual(M.events.map((e) => e.id), want);
    // each mark is a focusable button with an accessible name and the id its tape row and card open
    for (const id of ids) {
      const g = html.slice(html.indexOf(`data-event-id="${id}"`, html.indexOf("data-layer=\"marks\"")), html.indexOf("</g></g>", html.indexOf(`data-event-id="${id}"`, html.indexOf("data-layer=\"marks\""))));
      has(g, 'tabindex="0"'); has(g, 'role="button"'); has(g, 'aria-label="'); has(g, `data-track="${t}"`);
    }
  }
  has(L.render("stock").html, 'aria-label="Buy AAL 15:01 UTC. Open the reason."');
  has(L.render("stock").html, 'aria-label="Sell AAL 17:42 UTC, +$');
  has(L.render("stock").html, 'aria-label="Stop-out DAL 18:05 UTC, −$');
  has(L.render("stock").html, 'aria-label="Refusal ALK 15:10 UTC. Open the reason."');
  has(L.render("crypto").html, 'aria-label="Note ETH/USD 15:05 UTC. Open the reason."');
});

test("chart, tape rows and decision cards open the same event ids", () => {
  for (const t of TR) {
    const html = L.render(t).html, T = L.state.tracks[t];
    const opens = (re) => new Set([...html.matchAll(re)].map((m) => m[1]));
    const tape = opens(/<button type="button" class="tr tap" data-event-id="([^"]+)"/g);
    const cards = opens(/<button type="button" class="card dec tap" data-event-id="([^"]+)"/g);
    const ids = new Set(T.events.map((e) => e.id));
    for (const id of [...tape, ...cards]) assert.ok(ids.has(id), t + " " + id + " is an event");
    for (const e of T.events) {
      const onChart = e.at.slice(0, 10) === T.chartDay;
      if (onChart) has(html, `<g class="mk`, t);
      if (e.orderId && e.kind !== "decision") assert.ok(tape.has(e.id), t + " tape row for " + e.id);
      if (e.kind === "refusal") assert.ok(cards.has(e.id), t + " card for " + e.id);
      if (e.kind === "buy" && e.records.decision) assert.ok(cards.has(e.id), t + " the decision card opens the entry fill");
    }
  }
});

// ---------------------------------------------------------------- the open interval, levels, views

test("spans are the intervals a position was open, from the fills", () => {
  const M = marks.model(L.state, "stock", {});
  const f = Object.fromEntries(FILLS.stock.map((x) => [x.key + "", x]));
  const aal = orders.find((o) => o.symbol === "AAL"), dal = orders.find((o) => o.symbol === "DAL");
  const iv = (sym) => M.spans.filter((s) => s.symbol === sym).map((s) => [s.x0, s.x1]);
  assert.deepEqual(iv("AAL"), [[ms(aal.filled_at), ms(aal.legs.find((l) => l.status === "filled").filled_at)]]);
  assert.deepEqual(iv("DAL"), [[ms(dal.filled_at), ms(dal.legs.find((l) => l.status === "filled").filled_at)]]);
  assert.equal(M.spans.length, 2);
  void f;
  // a coin's fee in coins leaves no residue: the BTC span closes at the stop although 0.00005 BTC was lost to the fee
  const idx = L.state.tracks.crypto;
  const btcBuy = idx.events.find((e) => e.kind === "buy" && e.symbol === "BTC/USD"), btcStop = idx.events.find((e) => e.kind === "stop_out");
  assert.ok(btcBuy && btcStop);
  const M2 = marks.model({ ...L.state, tracks: { ...L.state.tracks, crypto: { ...idx, chartDay: "2026-12-11" } } }, "crypto", {});
  assert.deepEqual(M2.spans.map((s) => [s.symbol, s.x0, s.x1]), [["BTC/USD", ms(btcBuy.at), ms(btcStop.at)]]);
  // the position still open runs to the end of the axis; one carried from the day before starts at its start
  const eth = marks.model(L.state, "crypto", {}), ethBuy = L.state.tracks.crypto.events.find((e) => e.symbol === "ETH/USD" && e.kind === "buy");
  assert.deepEqual(eth.spans.map((s) => [s.symbol, s.x0, s.x1]), [["ETH/USD", ms(ethBuy.at), eth.end]]);
  const etf = marks.model(L.state, "etf", {});
  assert.deepEqual(etf.spans.map((s) => [s.symbol, s.x0]), [["QQQ", etf.window.from]]);
  has(L.render("stock").html, 'class="span" data-span="AAL"');
});

test("the price view draws the decision's entry, stop and target; crypto has no target line, the daily track no stop", () => {
  const dec = (t, i) => ledgers[t].filter((r) => r.kind === "decision")[i].payload.decision;
  const price = (t, sym) => marks.model(L.state, t, { mode: "price", symbol: sym });
  const lv = (M) => Object.fromEntries(M.levels.map((l) => [l.kind, l.v]));
  const aal = price("stock", "AAL"), dal = price("stock", "DAL");
  assert.deepEqual(lv(aal), { entry: dec("stock", 0).entry, stop: dec("stock", 0).stop, target: dec("stock", 0).target });
  assert.deepEqual(lv(dal), { entry: dec("stock", 1).entry, stop: dec("stock", 1).stop, target: dec("stock", 1).target });
  const eth = price("crypto", "ETH/USD");
  assert.deepEqual(lv(eth), { entry: dec("crypto", 1).entry, stop: dec("crypto", 1).stop });
  assert.ok(dec("crypto", 1).target > 0, "the record holds a target; the crypto chart does not draw it");
  const etf = price("etf", "QQQ");
  assert.deepEqual(lv(etf), { entry: ledgers.etf.filter((r) => r.kind === "decision")[1].payload.intended_orders[0].est_price }, "the daily decision holds no stop and no target");
  const html = L.render("crypto", 1100, { mode: { crypto: "price" }, sym: {} }).html;
  has(html, 'data-level="entry"'); has(html, 'data-level="stop"'); hasNot(html, 'data-level="target"');
  has(html, ui.price(dec("crypto", 1).stop));
  const sh = L.render("stock", 1100, { mode: { stock: "price" }, sym: { stock: "DAL" } }).html;
  has(sh, 'data-level="target"'); has(sh, "target " + ui.price(dec("stock", 1).target));
  // a level is drawn only across the trade it belongs to: from the entry to the exit
  const aalLv = aal.levels.find((l) => l.kind === "stop"), aalBuy = L.state.tracks.stock.events.find((e) => e.symbol === "AAL" && e.kind === "buy");
  assert.equal(aalLv.x0, ms(aalBuy.at));
  assert.equal(aalLv.x1, aal.spans[0].x1);
});

test("two views by chips: dollars won and lost (default) and the price of one symbol, with a chip for each symbol traded or held", () => {
  const pnl = L.render("stock").html;
  has(pnl, 'data-mode="pnl" data-fk="mode-pnl-stock" aria-pressed="true">Won / lost');
  has(pnl, 'data-mode="price" data-fk="mode-price-stock" aria-pressed="false">Price');
  hasNot(pnl, "data-sym=");
  const pr = L.render("stock", 1100, { mode: { stock: "price" }, sym: { stock: "DAL" } }).html;
  has(pr, 'data-mode="price" data-fk="mode-price-stock" aria-pressed="true">Price');
  has(pr, 'data-sym="AAL" data-fk="sym-AAL-stock" aria-pressed="false"'); has(pr, 'data-sym="DAL" data-fk="sym-DAL-stock" aria-pressed="true"');
  assert.deepEqual(marks.model(L.state, "stock", { mode: "price" }).symbols, ["AAL", "DAL"], "the symbols traded that day");
  // the price view shows the marks of its symbol only
  assert.deepEqual(markIds(pr), L.state.tracks.stock.events.filter((e) => e.symbol === "DAL").map((e) => e.id));
  // one symbol: a plain label, not a chip to press; a held symbol counts as traded
  const one = L.render("crypto", 1100, { mode: { crypto: "price" }, sym: {} }).html;
  has(one, '<span class="chip"><b>ETH/USD</b></span>'); hasNot(one, "data-sym=");
  // the line of the price view is the 5-minute closes and the fills of the symbol
  const bars = json("bars-intraday-stock.json").bars.DAL, M = marks.model(L.state, "stock", { mode: "price", symbol: "DAL" });
  const inside = bars.filter((b) => ms(b.t) + 300000 > M.window.from && ms(b.t) + 300000 <= M.end);
  assert.equal(M.points.filter((p) => inside.some((b) => ms(b.t) + 300000 === p.x && b.c === p.y)).length, inside.length);
  assert.equal(M.points.length, inside.length + 2, "plus the symbol's two fills");
  // the chips are state of the page, not of the record: with no choice the default is Won / lost
  assert.equal(marks.model(L.state, "stock", {}).mode, "pnl");
  assert.equal(marks.model(L.state, "stock", { mode: "price", symbol: "NOPE" }).symbol, "AAL", "an unknown symbol falls back to the first");
});

// ---------------------------------------------------------------- the readout

test("the readout: the value at a known time is the track's dollars won and lost then, from the fills and the 5-minute bars", () => {
  const M = marks.model(L.state, "stock", {});
  const i5 = json("bars-intraday-stock.json").bars, close = (s, t) => i5[s].find((b) => b.t === t).c;
  const t16 = ms("2026-12-11T16:00:00Z");   // the 15:55 bar has ended: it marks both positions
  const want = 45 * (close("AAL", "2026-12-11T15:55:00Z") - 12.67) + 5 * (close("DAL", "2026-12-11T15:55:00Z") - 50.0);
  const r = marks.readout(M, t16);
  assert.ok(Math.abs(r.v - want) < 1e-6, `${r.v} vs ${want}`);
  assert.equal(r.text, "16:00 UTC · " + ui.usd(want));
  // flat again at the end: the day's dollars are the pot's realized result
  const st = core.replay(by.stock, core.attributeFees(orders, json("fees.json")), limits.stock.pot_usd, { ledger: ledgers.stock });
  const end = marks.readout(M, M.end);
  assert.ok(Math.abs(end.v - st.realized) < 1e-6);
  // before the first fill nothing is won or lost (a stock buy has no fee), between two points it is on the straight line
  assert.equal(marks.readout(M, ms("2026-12-11T15:00:00Z")).v, 0);
  const a = M.points.find((p) => p.x === ms("2026-12-11T16:00:00Z")), b = M.points.find((p) => p.x === ms("2026-12-11T16:05:00Z"));
  assert.ok(Math.abs(marks.valueAt(M.points, ms("2026-12-11T16:02:30Z")) - (a.y + b.y) / 2) < 1e-9);
  // the price view reads a price
  const P = marks.model(L.state, "stock", { mode: "price", symbol: "AAL" });
  assert.equal(marks.readout(P, ms("2026-12-11T16:00:00Z")).text, "16:00 UTC · " + ui.price(close("AAL", "2026-12-11T15:55:00Z")));
  // the pointer: a click at the middle of the axis is the time in the middle of the axis
  const g = { l: 50, r: 14, t: 12, b: 24, vw: 1000, vh: 250, x0: M.window.from, x1: M.window.to, lo: -10, hi: 20 };
  const c = marks.crosshair(g, M.points, 500 + 1000 / 2, { left: 500, width: 1000 });
  assert.equal(Math.round(c.ms), Math.round(g.x0 + (g.x1 - g.x0) * (500 - 50) / (1000 - 64)));
  assert.equal(c.x, 500);
  assert.equal(marks.crosshair(g, M.points, -5000, { left: 0, width: 1000 }).ms, g.x0, "clamped to the axis");
  // the svg carries what the pointer code needs, and the points for the readout
  const html = L.render("stock").html;
  has(html, `data-x0="${M.window.from}"`); has(html, `data-x1="${M.window.to}"`); has(html, "data-pts=");
  has(html, "data-xh"); has(html, 'role="group" tabindex="0"');
});

// ---------------------------------------------------------------- the clock comes from limits.json

test("the axis is the session clock in UTC, read from limits.json: change the file and the axis moves", async () => {
  const xs = (html) => [Number(html.match(/data-x0="(\d+)"/)[1]), Number(html.match(/data-x1="(\d+)"/)[1])];
  const base = xs(L.render("crypto").html);
  assert.deepEqual(base, [ms("2026-12-12T" + limits.crypto.session_start + ":00Z"), ms("2026-12-12T" + limits.crypto.session_end + ":00Z")]);
  const moved = JSON.parse(JSON.stringify(limits));
  moved.crypto.session_start = "12:00"; moved.crypto.session_end = "22:30"; moved.crypto.last_entry = "22:00";
  const L2 = await load({ limits: moved });
  assert.deepEqual(xs(L2.render("crypto").html), [ms("2026-12-12T12:00:00Z"), ms("2026-12-12T22:30:00Z")]);
  has(L2.render("crypto").html, 'data-session-mark="last_entry"');
  // crypto's flat_from is after the session: it is on record but not drawn
  const M = marks.model(L.state, "crypto", {});
  assert.equal(M.sessionMarks.find((m) => m.key === "flat_by").drawn, false);
  assert.deepEqual(M.sessionMarks.filter((m) => m.drawn).map((m) => m.key), ["open", "last_entry"]);
  // the stock axis: entry_open and flat_by are New York clock times put on the UTC clock of that day
  const [s0, s1] = xs(L.render("stock").html);
  assert.equal(s0, marks.nyToUtc("2026-12-11", limits.stock.entry_open));
  assert.equal(new Date(s0).toISOString(), "2026-12-11T14:35:00.000Z");
  assert.equal(new Date(s1).toISOString(), "2026-12-11T20:50:00.000Z");
  assert.equal(new Date(marks.nyToUtc("2026-07-01", "09:35")).toISOString(), "2026-07-01T13:35:00.000Z", "summer time");
  const moved2 = JSON.parse(JSON.stringify(limits)); moved2.stock.entry_open = "09:55"; moved2.stock.flat_by = "15:30";
  const L3 = await load({ limits: moved2 });
  assert.deepEqual(xs(L3.render("stock").html), [ms("2026-12-11T14:55:00Z"), ms("2026-12-11T20:30:00Z")]);
  // the three session marks of the stock chart, the last entry from entry_stops_minutes_before_flat
  const sm = marks.model(L.state, "stock", {}).sessionMarks;
  assert.deepEqual(sm.map((m) => m.key), ["open", "last_entry", "flat_by"]);
  assert.equal(sm[1].at, s1 - limits.stock.entry_stops_minutes_before_flat * 60000);
  // the daily loop has no session: the UTC day
  assert.deepEqual(xs(L.render("etf").html), [ms("2026-12-11T00:00:00Z"), ms("2026-12-12T00:00:00Z")]);
  // no limits.json: the card cannot draw its chart and says so (no number is made up)
  const L4 = await load({ limits: null });
  hasNot(L4.render("stock").html, 'class="mk ');
  // the axis widens to hold an event outside the session, never narrows
  const ev = L.state.tracks.crypto.events.find((e) => e.kind === "buy" && e.symbol === "ETH/USD");
  const early = JSON.parse(JSON.stringify(limits)); early.crypto.session_start = "14:30"; early.crypto.session_end = "16:00";
  const L5 = await load({ limits: early }), [e0, e1] = xs(L5.render("crypto").html);
  assert.ok(e0 <= ms(ev.at) && e1 >= ms("2026-12-12T15:05:00Z"), "the buy at 14:10 and the note at 15:05 are inside the axis");
});

// ---------------------------------------------------------------- the day, empty, missing bars, escaping

test("the chart's day: today when the track has an event today, else the day of its last event, and the card says which", () => {
  assert.equal(page.chartDayOf([], "2026-12-12"), "2026-12-12");
  assert.equal(page.chartDayOf([{ at: "2026-12-10T10:00:00.000Z" }, { at: "2026-12-11T10:00:00.000Z" }], "2026-12-12"), "2026-12-11");
  assert.equal(page.chartDayOf([{ at: "2026-12-12T01:00:00.000Z" }, { at: "2026-12-11T10:00:00.000Z" }], "2026-12-12"), "2026-12-12");
  assert.equal(L.state.tracks.etf.chartDay, "2026-12-11"); assert.equal(L.state.tracks.stock.chartDay, "2026-12-11"); assert.equal(L.state.tracks.crypto.chartDay, "2026-12-12");
  has(L.render("stock").html, "Session chart · 2026-12-11 UTC"); has(L.render("stock").html, "No event yet today");
  hasNot(L.render("crypto").html, "No event yet today");
  assert.deepEqual(L.state.wantIntraday, { symbols: "AAL,DAL,ETH/USD,QQQ", from: "2026-12-11" }, "asked only for the symbols traded or held on a chart day, from the first of those days");
});

test("an empty day reads 'No record yet': no chart, no mark, no zero", () => {
  const state = page.assemble({}, limits, T0);
  for (const t of TR) {
    const html = card(state, t);
    has(html, ui.NONE); hasNot(html, "<svg class=\"ch"); hasNot(html, "class=\"mk ");
    assert.equal(marks.model(state, t, {}).empty, true);
  }
});

test("missing intraday bars: the chart still draws, from the fills, and says prices between fills are not on record", async () => {
  const LF = await load({ fail: { "bars-intraday-stock": 502, "bars-intraday-crypto": 502 } });
  assert.equal(LF.poller.get("bars-intraday").error !== null, true);
  const html = LF.render("stock").html;
  has(html, "Prices between fills are not on record"); has(html, ui.stamp(LF.state, ["bars-intraday"], {}).slice(0, 20));
  has(html, "/api/bars-intraday");   // the failed read names its route
  assert.deepEqual(markIds(html), L.state.tracks.stock.events.map((e) => e.id), "every mark is still there");
  const M = marks.model(LF.state, "stock", {});
  const fillTimes = new Set(FILLS.stock.map((f) => ms(f.filledAt)).concat([M.window.from, M.end]));
  assert.ok(M.points.length >= 3 && M.points.every((p) => fillTimes.has(p.x)), "points at the fills only: no price between them is made up");
  assert.ok(Math.abs(M.points.at(-1).y - 9.52) < 1e-9);
  // not read at all (no panel data, not failed): the same words
  const state = page.assemble({ ...L.poller.all(), "bars-intraday": { name: "bars-intraday", path: "/api/bars-intraday", data: null, hasData: false, freshness: "dead", grey: true, error: null, waiting: false } }, limits, T0 + 5000);
  has(card(state, "stock"), "Prices between fills are not on record");
  // a symbol the bars do not hold is named
  const part = await load({ mutate: (name, body) => (name === "bars-intraday-stock" ? JSON.stringify({ bars: { AAL: JSON.parse(body).bars.AAL }, next_page_token: null }) : body) });
  has(part.render("stock").html, "Prices between fills are not on record for DAL");
  // a page token means the broker cut the answer
  const cut = await load({ mutate: (name, body) => (name === "bars-intraday-stock" ? JSON.stringify({ ...JSON.parse(body), next_page_token: "x" }) : body) });
  has(cut.render("stock").html, ui.esc("The 5-minute bars stop at the broker's page size"));
});

test("every value from data is escaped: a hostile symbol never becomes markup", async () => {
  const evil = "A<img src=x onerror=alert(1)>&\"'";
  const stray = { ...orders[0], id: "f0000000-0000-4000-8000-000000000042", client_order_id: "f0000000-0000-4000-8000-000000000043", symbol: evil, filled_at: "2026-12-11T16:00:00Z", submitted_at: "2026-12-11T16:00:00Z", created_at: "2026-12-11T16:00:00Z", filled_avg_price: "10", filled_qty: "1", qty: "1", notional: null };
  const LE = await load({ extraOrders: [stray] });
  const html = LE.render("etf").html + LE.render("etf", 1100, { mode: { etf: "price" }, sym: { etf: evil } }).html;
  hasNot(html, "<img src=x"); hasNot(html, "onerror=alert(1)>");
  has(html, "A&lt;img src=x onerror=alert(1)&gt;&amp;&quot;");
  has(html, `data-sym="A&lt;img`);
});

// ---------------------------------------------------------------- fixtures and the layers

test("the 5-minute fixtures are consistent with the fills: each fill's price lies within its own bar", () => {
  const bars = { ...json("bars-intraday-stock.json").bars, ...json("bars-intraday-crypto.json").bars };
  for (const o of orders) for (const x of [o, ...(o.legs || [])]) {
    if (!(Number(x.filled_qty) > 0)) continue;
    const t = ms(x.filled_at), bar = (bars[x.symbol] || []).find((b) => ms(b.t) <= t && t < ms(b.t) + 300000);
    assert.ok(bar, `a 5-minute bar for ${x.symbol} at ${x.filled_at}`);
    assert.ok(bar.l <= Number(x.filled_avg_price) && Number(x.filled_avg_price) <= bar.h, `${x.symbol} ${x.filled_avg_price} in [${bar.l}, ${bar.h}]`);
  }
  for (const list of Object.values(bars)) for (const b of list) assert.ok(b.l <= Math.min(b.o, b.c) && b.h >= Math.max(b.o, b.c) && ms(b.t) % 300000 === 0);
});

test("the layers: chart.js draws them only when a view passes them; the daily chart passes none and is unchanged", () => {
  assert.equal(typeof chart.layers.marks, "function"); assert.equal(typeof chart.layers.spans, "function"); assert.equal(typeof chart.layers.levels, "function");
  const base = { width: 600, height: 200, series: [{ key: "x", cls: "etf", points: [{ x: 0, y: 1 }, { x: 10, y: 3 }] }] };
  const plain = chart.render(base);
  hasNot(plain, "data-layer");
  const withLayers = chart.render({ ...base, layers: { spans: [], levels: [{ v: 9, x0: 0, x1: 10, cls: "stop", kind: "stop", label: "stop 9" }], marks: [] } });
  has(withLayers, 'data-layer="levels"');
  const sc = chart.scale({ ...base, layers: { levels: [{ v: 9 }] } });
  assert.ok(sc.hi >= 9, "a level line keeps its value on the axis");
  has(L.render("stock").html, 'data-chart="track.stock"');   // the daily chart is still there
  const day = L.render("stock").html, i = day.indexOf('data-chart="track.stock"');
  hasNot(day.slice(i, day.indexOf("</svg>", i)), "data-layer");
  assert.deepEqual(Object.keys(VIEWS.track).sort(), ["hashes", "name", "render", "tab"]);
});

test("the page rules: no number without its age, the minus sign, UTC, no emoji, no external request", () => {
  const html = L.render("stock").html;
  const c = html.slice(html.indexOf('data-session="stock"'), html.indexOf("</section>", html.indexOf('data-session="stock"')));
  has(c, 'data-fresh="'); has(c, "fetched "); has(c, "UTC");
  hasNot(c, "-$"); hasNot(c, "http");
  assert.doesNotMatch(c, /\p{Extended_Pictographic}/u);
  // marks.js reads no clock and makes no request; only wire(win) touches the page, through the window it is handed
  assert.doesNotMatch(fs.readFileSync(path.join(PUB, "marks.js"), "utf8"), /\bfetch\(|XMLHttpRequest|Date\.now\(|new Date\(\)|\bdocument\.|[^.\w]window\./);
});
