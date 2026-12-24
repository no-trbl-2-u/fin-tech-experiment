// Chunk "options views" (spec 41 with spec 43): the options pot as the fourth track, drawn from the fixtures through the real Worker, the
// real poller, page.js `assemble` and views/options.js. The options pot's history (orders-options.json, positions-options.json,
// ledger-options.jsonl) is added to the fixture world here; every expected number is worked out through core.js, not typed in.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { load, core, ui, limits, PUB, T0 } from "./page-harness.mjs";

const FIX = path.join(PUB, "..", "test", "fixtures");
const read = (f) => fs.readFileSync(path.join(FIX, f), "utf8");
const json = (f) => JSON.parse(read(f));
const jsonl = (f) => read(f).split("\n").filter(Boolean).map((l) => JSON.parse(l));
const optOrders = json("orders-options.json"), optLedger = jsonl("ledger-options.jsonl");
const mutate = (name, body) => name === "ledger-options" ? read("ledger-options.jsonl") : name === "positions" ? JSON.stringify(JSON.parse(body).concat(json("positions-options.json"))) : body;
const L = await load({ extraOrders: optOrders, mutate });
const flat = await load();
const X = L.state.tracks.options;
const has = (html, s, msg) => assert.ok(html.includes(s), `${msg || ""} expected to find ${JSON.stringify(s)}`);
const hasNot = (html, s, msg) => assert.ok(!html.includes(s), `${msg || ""} did not expect ${JSON.stringify(s)}`);

test("four tracks everywhere: the order of core, the page and the screen's names", () => {
  assert.deepEqual(core.TRACKS, ["etf", "stock", "crypto", "options"]);
  assert.deepEqual(ui.TRACKS, core.TRACKS);
  for (const t of core.TRACKS) assert.ok(ui.NAME[t] && ui.SHORT[t] && ui.ICON[t], t);
  assert.equal(ui.NAME.options, "Options spread trader");
  assert.deepEqual(Object.keys(L.state.tracks), core.TRACKS);
});

test("the options pot's state is core's: replaySpreads, markSpreads at the account's option prices, the day-by-day equity from the ledger's marks", () => {
  const by = core.attribute(L.state.raw.orders).options;
  const st = core.replaySpreads(by, limits.options.pot_usd);
  const prices = Object.fromEntries(json("positions-options.json").map((p) => [p.symbol, Number(p.current_price)]));
  const marks = {};
  for (const u of st.units) marks[u.key] = core.spreadMarkOf(u, prices);
  const m = core.markSpreads(st, marks);
  assert.equal(X.ready, true);
  assert.equal(core.cents(X.equity), core.cents(m.equity));
  assert.equal(core.cents(X.pnl), core.cents(m.pnl));
  assert.equal(X.start, limits.options.pot_usd);
  assert.deepEqual(X.units.map((u) => u.key), st.units.map((u) => u.key));
  assert.ok(X.units.every((u) => u.marked && u.markSource === "account"));
  assert.deepEqual(X.days.map((r) => r.day), core.spreadDays(by, optLedger, X.start, { from: L.state.range.from, to: L.state.today }).map((r) => r.day));
  assert.equal(core.cents(X.days.at(-1).equity), core.cents(core.spreadDays(by, optLedger, X.start, { from: L.state.range.from, to: L.state.today }).at(-1).equity));
});

test("a unit with no price from the account takes the ledger's last mark, written after it was opened, else its entry price", async () => {
  const noPos = await load({ extraOrders: optOrders, mutate: (n, b) => n === "ledger-options" ? read("ledger-options.jsonl") : b });
  const T = noPos.state.tracks.options;
  assert.ok(T.units.length > 0 && T.units.every((u) => u.marked && /^ledger/.test(u.markSource)), "the ledger's marks note stands in");
  const none = await load({ extraOrders: optOrders });
  assert.ok(none.state.tracks.options.units.every((u) => !u.marked), "no mark at all: valued at the entry net price");
  assert.deepEqual(none.state.tracks.options.unmarked.sort(), none.state.tracks.options.units.map((u) => u.key).sort());
});

test("the options view: hero, units, cash and room, limits from limits.json, the ledger's orders and the tape of spread orders", () => {
  const v = L.render("options").page;
  has(v, "equity <b>" + ui.plain(ui.money(X.equity)));
  has(v, `data-num="today.options"`);
  has(v, `data-num="since.options" data-v="${core.cents(X.pnl)}"`);
  for (const u of X.units) { has(v, `data-unit="${u.key}"`); has(v, `data-num="unrl.options.${u.key}" data-v="${core.cents(u.unrealized)}"`); }
  has(v, `data-room="options"`);
  has(v, ui.money(X.rooms.freeCash));
  assert.equal((v.match(/class="ck-gauge g/g) || []).length, X.limits.rows.length);
  for (const r of X.limits.rows) has(v, `data-limit="${r.key}" data-status="${r.status}"`, r.key);
  const feed = X.feed.filter((f) => f.kind === "order");
  assert.equal(feed.length, optLedger.filter((r) => r.kind === "order").length);
  assert.equal((v.match(/data-feed-kind="order"/g) || []).length, Math.min(feed.length, 12));
  assert.equal((v.match(/<div class="tr(?: is-off)?">/g) || []).length, X.tape.length, "one tape row for each spread order, none a button");
  has(v, "contracts @ net ");
  has(v, "paper");
  const ids = [...v.matchAll(/data-event-id="([^"]*)"/g)].map((m) => m[1]);   // the reason sheet opens from the feed's cards: each id names an event of the track
  assert.ok(ids.length > 0 && ids.every((id) => X.events.some((e) => e.id === id)), "every data-event-id is an event of the options track");
  assert.equal(X.pending.length, 1, "the part-filled IWM order waits at the broker");
  has(v, 'data-pending="1"');
});

test("a close is on the tape with what the unit earned, an open with its fill", () => {
  const closes = X.tape.filter((r) => r.kind === "CLOSE"), opens = X.tape.filter((r) => r.kind === "OPEN");
  assert.equal(closes.length, 1);
  assert.equal(closes[0].pnl, core.replaySpreads(core.attribute(L.state.raw.orders).options, X.start).closed[0].pnl);
  assert.ok(opens.length >= 3);
  assert.deepEqual(L.state.combined.tape.filter((r) => r.track === "options").map((r) => r.id), X.tape.map((r) => r.id));
});

test("the overview has four tiles and the options one opens #options; the combined figures add the fourth pot", () => {
  const ov = L.render("overview").page;
  assert.equal((ov.match(/<a class="card tcard/g) || []).length, 4);
  has(ov, 'href="#options" data-track="options"');
  has(ov, "All four, today");
  hasNot(ov, "All three");
  const C = L.state.combined;
  assert.equal(core.cents(C.equity), core.cents(core.TRACKS.reduce((a, t) => a + L.state.tracks[t].equity, 0)));
  assert.equal(C.start, core.TRACKS.reduce((a, t) => a + limits[t].pot_usd, 0));
});

test("the checks strip counts the options pot: its ledger fills against the broker's spread fills, and its legs against the account's positions", () => {
  const ck = L.state.checks;
  const row = ck.byKey.ledgers.rows.find((r) => r.track === "options");
  assert.deepEqual([row.ledgerCount, row.brokerCount, row.status], [4, 4, "ok"]);
  assert.equal(ck.byKey.positions.status, "ok");
  const flatRow = flat.state.checks.byKey.ledgers.rows.find((r) => r.track === "options");
  assert.deepEqual([flatRow.ledgerCount, flatRow.brokerCount], [0, 0], "the base fixture world's options pot is flat");
});

test("the options pot's ledger is read from /api/ledger/options and shown on the strip's panel list", () => {
  assert.ok(L.state.panels["ledger-options"], "a panel named ledger-options");
  assert.equal(L.state.tracks.options.ledger.panel, "ledger-options");
  assert.equal(L.state.tracks.options.ledger.lines, optLedger.length);
  assert.equal(ui.SOURCE["ledger-options"], "spread-ledger");
});

test("with no answer from the broker the options view says No record yet and shows no figure", async () => {
  const E = await load({ fail: { orders: 503, positions: 503, account: 503, "ledger-options": 503 } });
  const v = E.render("options").page;
  has(v, ui.NONE);
  assert.ok(!/\$\d/.test(v), "no money figure without data");
});

test("the options view holds no order call, no write and no key: it is a pure string of the state", () => {
  const src = fs.readFileSync(path.join(PUB, "views", "options.js"), "utf8").replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, "");
  assert.ok(!/\bdocument\b|\bwindow\b|\bfetch\s*\(|Date\.now|XMLHttpRequest|localStorage|POST|PUT|DELETE/.test(src));
  const a = L.render("options").page, b = L.render("options").page;
  assert.equal(a, b);
});
