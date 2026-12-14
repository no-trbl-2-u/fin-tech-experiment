// Spec 41, the 41.5 review fixes: replay problems visible (1), no null/undefined text (2), no crash on a wrong-shaped answer (3),
// no horizontal overflow from long record text (4), and the assertions the reviewer's mutations showed missing (5).
// Drawn from the fixtures through the real Worker, poller, page.js `assemble` and the view modules (page-harness.mjs).
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { load, core, ui, page, limits, VIEWS, PUB, T0 } from "./page-harness.mjs";

const FIX = path.join(PUB, "..", "test", "fixtures");
const json = (f) => JSON.parse(fs.readFileSync(path.join(FIX, f), "utf8"));
const jsonl = (f) => fs.readFileSync(path.join(FIX, f), "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
const mj = (nm, fn) => ({ mutate: (n, b) => (n === nm ? JSON.stringify(fn(JSON.parse(b))) : b) });
const ml = (nm, fn) => ({ mutate: (n, b) => (n === nm ? b.split("\n").filter(Boolean).map((l) => JSON.stringify(fn(JSON.parse(l)))).join("\n") : b) });
const both = (...os) => ({ mutate: (n, b) => os.reduce((acc, o) => o.mutate(n, acc), b), limits: os.map((o) => o.limits).find((x) => x !== undefined) });
const ENT = { "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'" };
/** The text content of an html string: tags (and their attributes) gone, entities decoded, white space folded. */
const text = (h) => h.replace(/<(script|style)[\s\S]*?<\/\1>/g, " ").replace(/<[^>]+>/g, " ").replace(/&(amp|lt|gt|quot|#39);/g, (m) => ENT[m]).replace(/\s+/g, " ");
const HASHES = page.VIEWS;
const cryptoBuyNull = mj("orders", (o) => o.map((x) => (x.client_order_id && x.client_order_id.startsWith("cdt-") && x.side === "buy" ? { ...x, filled_avg_price: null } : x)));

// ---------------- finding 1: replay problems are visible ----------------
test("1: a track whose replay has problems says so on its view and its tile, naming each problem, and its money is greyed", async () => {
  const L = await load(cryptoBuyNull);
  const probs = L.state.tracks.crypto.problems;
  assert.ok(probs.length >= 1, "the damaged orders make the replay complain");
  const cv = L.render("crypto").html, ov = L.render("overview").html;
  const warn = cv.match(/<div class="warn" role="alert" data-problems="crypto">[\s\S]*?<\/div>/);
  assert.ok(warn, "a warning banner on the track view");
  for (const p of probs) assert.ok(text(warn[0]).includes(p), "the banner names the problem: " + p);
  assert.match(text(warn[0]), /cannot be trusted/);
  // the hero and the money cards are greyed and marked
  assert.match(cv, /<section class="hero is-grey"[^>]*data-unreliable="1"/);
  for (const attr of ["data-parts=\"crypto\"", "data-cc=\"crypto\"", "data-positions=\"crypto\""]) {
    const i = cv.indexOf(attr), s = cv.lastIndexOf("<section", i);
    assert.match(cv.slice(s, i), /is-grey/, attr + " greyed");
    assert.match(cv.slice(s, i), /data-unreliable="1"/);
  }
  // the other tracks are untouched
  assert.ok(!L.render("stock").html.includes("data-problems"));
  assert.match(L.render("stock").html, /<section class="hero"/);
  // the tile on the overview
  const tile = ov.match(/<a class="card tcard[^>]*data-track="crypto"[\s\S]*?<\/a>/)[0];
  assert.match(tile, /is-grey/);
  assert.match(tile, /data-problems="crypto"/);
  for (const p of probs) assert.ok(text(tile).includes(p), "the tile names the problem");
  assert.ok(!/is-grey/.test(ov.match(/<a class="card tcard[^>]*data-track="stock"/)[0]));
  // the combined figures carry the warning too
  const all = ov.match(/<div class="warn" role="alert" data-problems="all">[\s\S]*?<\/div>/);
  assert.ok(all, "the combined hero has the warning");
  for (const p of probs) assert.ok(text(all[0]).includes(p));
  assert.match(ov, /<section class="hero is-grey"[^>]*data-unreliable="1"/);
});

test("1: the figures are still the computed ones (nothing invented, nothing hidden), and a clean run has no warning", async () => {
  const L = await load(cryptoBuyNull);
  assert.ok(L.render("crypto").html.includes(ui.money(L.state.tracks.crypto.equity)), "the computed equity stays on the page");
  const clean = await load();
  for (const h of HASHES) assert.ok(!clean.render(h).page.includes("data-problems"), h);
  for (const h of HASHES) assert.ok(!clean.render(h).page.includes("data-unreliable"), h);
});

test("1: a problem text is escaped", async () => {
  const L = await load();
  const s = JSON.parse(JSON.stringify(L.state));
  s.tracks.stock.problems = ['<img src=x onerror=alert(1)> & "q"'];
  const cv = page.renderView(VIEWS, "stock", s, {}).html, ov = page.renderView(VIEWS, "overview", s, {}).html;
  for (const h of [cv, ov]) {
    assert.ok(!h.includes("<img src=x"), "no raw tag");
    assert.ok(h.includes("&lt;img src=x onerror=alert(1)&gt; &amp; &quot;q&quot;"));
  }
});

test("1: the checks strip does not report a pass for the damaged pot (the money and positions checks fail or say no data)", async () => {
  const L = await load(cryptoBuyNull);
  const by = L.state.checks.byKey;
  assert.ok(by.money.status !== "ok" || by.positions.status !== "ok", "the strip is not all green");
  assert.match(L.render("crypto").checks, /data-check="money" data-status="(red|unknown)"/);
});

test("1: a sell larger than the lot held, and a partial fill (the reviewer's second repro), are named on the page", async () => {
  const L = await load(mj("orders", (o) => o.map((x) => (x.symbol === "BTC/USD" && x.side === "sell" ? { ...x, filled_qty: "0.2", qty: "0.2" } : x))));
  const probs = L.state.tracks.crypto.problems;
  assert.ok(probs.length >= 1, "the oversell makes the replay complain");
  assert.ok(text(L.render("crypto").html).includes(probs[0]));
  assert.ok(text(L.render("overview").html).includes(probs[0]));
  const P = await load(mj("orders", (o) => o.map((x) => (x.symbol === "AAL" && x.side === "buy" ? { ...x, status: "partially_filled", filled_qty: "20", qty: "45" } : x))));
  const sp = P.state.tracks.stock.problems;
  assert.ok(sp.length >= 1, "the partial fill makes the replay complain");
  assert.ok(text(P.render("stock").html).includes(sp[0]));
});

// ---------------- finding 2: no "null", "undefined", "NaN", "Infinity" or "[object Object]" in the text of any view ----------------
const BAD = /null|undefined|NaN|Infinity|\[object Object\]/;
const nullPrice = (o) => ({ ...o, filled_avg_price: null, legs: (o.legs || []).map((l) => ({ ...l, filled_avg_price: null })) });
const stripped = { etf: { pot_usd: limits.etf.pot_usd }, stock: { pot_usd: limits.stock.pot_usd }, crypto: { pot_usd: limits.crypto.pot_usd } };
const DAMAGED = {
  "clean fixtures": {},
  "filled_avg_price null on every order and leg": mj("orders", (o) => o.map(nullPrice)),
  "filled_avg_price null on the buys only": mj("orders", (o) => o.map((x) => (x.side === "buy" ? nullPrice(x) : x))),
  "filled_avg_price null on the stop-leg and -stop orders only": mj("orders", (o) => o.map((x) => ({ ...x, filled_avg_price: /-stop$/.test(x.client_order_id || "") ? null : x.filled_avg_price, legs: (x.legs || []).map((l) => ({ ...l, filled_avg_price: null })) }))),
  "filled_avg_price null on the sells only": mj("orders", (o) => o.map((x) => (x.side === "sell" ? nullPrice(x) : x))),
  "qty and filled_qty missing": mj("orders", (o) => o.map((x) => { const y = { ...x, legs: (x.legs || []).map((l) => { const z = { ...l }; delete z.qty; delete z.filled_qty; return z; }) }; delete y.qty; delete y.filled_qty; return y; })),
  "limits.json stripped to the pots": { limits: stripped },
  "a refusal whose reasons hold objects": ml("ledger-stock", (r) => { if (r.kind === "refusal") r.payload.reasons = [{ a: 1 }, null, 5]; return r; }),
  "a position with no price": mj("positions", (p) => p.map((x) => { const y = { ...x }; delete y.current_price; delete y.market_value; return y; })),
  "a position with null price": mj("positions", (p) => p.map((x) => ({ ...x, current_price: null, avg_entry_price: null }))),
  "a decision with null levels": ml("ledger-stock", (r) => { if (r.payload && r.payload.decision) Object.assign(r.payload.decision, { entry: null, stop: null, target: null, reason: null }); return r; }),
};
for (const [name, opts] of Object.entries(DAMAGED)) {
  test("2: no null, undefined, NaN, Infinity or [object Object] in the text of any view: " + name, async () => {
    const L = await load(opts);
    for (const h of HASHES) {
      const t = text(L.render(h).page);
      const m = t.match(new RegExp(".{0,50}(" + BAD.source + ").{0,30}"));
      assert.ok(!m, h + ": " + (m && m[0]));
    }
    for (const t of core.TRACKS) for (const e of L.state.tracks[t].events) {
      const t2 = text(VIEWS.why.render(L.state, { id: e.id, kind: e.kind, track: t }));
      const m = t2.match(new RegExp(".{0,50}(" + BAD.source + ").{0,30}"));
      assert.ok(!m, "reason sheet " + e.id + ": " + (m && m[0]));
    }
  });
}

test("2: an order with no fill price reads No record yet in the decision card, not null", async () => {
  const L = await load(DAMAGED["filled_avg_price null on every order and leg"]);
  const t = text(L.render("stock").html);
  assert.match(t, /Order: filled [\d.,]+ @ No record yet/);
});
