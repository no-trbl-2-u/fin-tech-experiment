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

// ---------------- finding 3: a wrong-shaped answer greys its own panel, the rest draws, one view's exception is an error line ----------------
const rawOnly = (name, body) => ({ mutate: (n, b) => (n === name ? body : b) });
const WRONG = {
  "live: positions is an object": { panel: "live", opts: mj("positions", () => ({})) },
  "orders is an object": { panel: "orders", opts: rawOnly("orders", '{"x":1}') },
  "orders is a string": { panel: "orders", opts: rawOnly("orders", '"nope"') },
  "fees is an object": { panel: "fees", opts: rawOnly("fees", '{"x":1}') },
  "bars is not an object": { panel: null, was: "bars", opts: { mutate: (n, b) => (n.startsWith("bars-") && !n.startsWith("bars-intraday") ? '"x"' : b) } },
  "ledger-stock is an object": { panel: null, was: "ledger-stock", opts: rawOnly("ledger-stock", '{"a":1}') },
  "a ledger line with no payload": { panel: null, opts: ml("ledger-crypto", (r) => ({ kind: r.kind, seq: r.seq })) },
  "a ledger line that is a number": { panel: null, opts: { mutate: (n, b) => (n === "ledger-stock" ? "12\n" + b : b) } },
  "loop-decisions is an object": { panel: null, was: "loop-decisions", opts: rawOnly("loop-decisions", '{"a":1}') },
};
for (const [name, w] of Object.entries(WRONG)) {
  test("3: " + name + ": assemble does not throw, the panel is greyed and named, the other views draw", async () => {
    const L = await load(w.opts);   // load() runs assemble twice: a throw fails here
    for (const h of HASHES) assert.doesNotThrow(() => L.render(h), h);
    if (w.panel) {
      const p = L.state.panels[w.panel];
      assert.ok(p.error && /unexpected shape|not a list/.test(p.error.message), "the panel is marked unreadable: " + JSON.stringify(p.error));
      assert.ok(p.grey);
      assert.ok(text(L.render("overview").page + L.render("stock").page).includes("/api/" + w.panel), "its route is named on the page");
      assert.match(L.render("overview").page, /data-fresh="failed"/);
    }
    // the rest still draws: the view for a track untouched by the damage keeps its content
    assert.match(L.render("overview").html, /class="card tcard/);
    assert.ok(text(L.render("architecture").html).length > 100);
  });
}

test("3: orders of the wrong shape leave the other panels drawn from their own data (the account's positions on the checks strip)", async () => {
  const L = await load(rawOnly("orders", '{"x":1}'));
  assert.equal(L.state.raw.orders, null);
  assert.ok(L.state.raw.live, "the live panel is untouched");
  assert.ok(L.state.raw.ledgers.stock.length > 0, "the ledgers are untouched");
});

test("3: one view's exception shows an error line in that view, not a dead page; a throwing strip shows one in the strip", async () => {
  const L = await load();
  const boom = { name: "boom", hashes: ["overview"], render() { throw new Error("kaput <b>"); } };
  const strip = { name: "checks-strip", render() { throw new Error("strip kaput"); } };
  const out = page.renderView({ boom, "checks-strip": strip }, "overview", L.state, {});
  assert.match(out.html, /class="fail"[^>]*role="alert"/);
  assert.ok(text(out.html).includes("kaput <b>"), "the message is shown, escaped");
  assert.ok(!out.html.includes("kaput <b>"));
  assert.match(out.checks, /class="fail"/);
  assert.ok(text(out.checks).includes("strip kaput"));
  const part = { name: "p", hashes: ["overview"], render(s, ctx) { return "<i>before</i>" + ctx.part("real-strip"); } };
  const out2 = page.renderView({ p: part, "real-strip": { name: "real-strip", render() { throw new Error("rs"); } } }, "overview", L.state, {});
  assert.ok(text(out2.html).includes("before") && text(out2.html).includes("rs"));
});

test("3: assemble itself guards the shape of every panel's data (the poller's own checks are not relied on)", async () => {
  const L = await load();
  const all = L.poller.all();
  const wrong = { live: { positions: {} }, orders: {}, fees: "x", "account-history": [], bars: [], "bars-intraday": "x", "ledger-etf": {}, "ledger-stock": 5, "ledger-crypto": {}, "loop-decisions": {} };
  for (const [name, data] of Object.entries(wrong)) {
    const panels = { ...all, [name]: { ...all[name], data, hasData: true, error: null } };
    let S;
    assert.doesNotThrow(() => { S = page.assemble(panels, limits, L.clock.now(), {}); }, name);
    const p = S.panels[name];
    assert.ok(p.error && /unexpected shape/.test(p.error.message) && p.grey && !p.hasData, name + " is unreadable: " + JSON.stringify(p.error));
    assert.equal(ui.freshOf(S, [name]).state, "failed");
    for (const h of HASHES) assert.doesNotThrow(() => page.renderView(VIEWS, h, S, {}), name + " " + h);
    assert.ok(text(page.renderView(VIEWS, "overview", S, {}).html).includes("/api/" + name) || ["bars-intraday", "ledger-etf", "ledger-stock", "ledger-crypto", "loop-decisions", "account-history"].includes(name), name + " named");
  }
});

// ---------------- finding 4: long unbroken record text must not widen the page (the browser pass is manual; the rules are tested here) ----------------
const CSS = fs.readFileSync(path.join(PUB, "cockpit.css"), "utf8");
const rulesOf = (css) => css.replace(/\/\*[\s\S]*?\*\//g, "").split("}").map((r) => r.split("{")).filter((p) => p.length === 2).map(([sel, body]) => ({ sels: sel.split(",").map((x) => x.trim()), body }));
const RULES = rulesOf(CSS);
const wraps = (selector) => RULES.some((r) => r.sels.includes(selector) && /overflow-wrap:\s*anywhere/.test(r.body));
test("4: every selector that carries record text wraps anywhere (decision and refusal reasons, symbols, problem texts, the reason sheet, architecture)", () => {
  const SELECTORS = ["#view", "#whyB", ".dec .why", ".dec b", ".dec .dx", ".dec .lvls", ".tr .sy", ".tr .sy b", ".tr .d", ".sym", ".tname", ".warn",
    "#whyB [data-from-record]", "#whyB .wcard p", "#whyB .codes", ".adet .at p", ".afiles li", ".cell b", ".facts b", ".chips .chip", ".tcard .sub"];
  for (const s of SELECTORS) assert.ok(wraps(s), "no overflow-wrap:anywhere rule for " + s);
});
test("4: the flex and grid boxes around record text can shrink (min-width:0)", () => {
  for (const s of [".dec .dx", ".dec", ".tr .sy", ".tr .d", ".grid>*", ".posns>*", ".warn", ".adet .at", "#whyB .wcard"]) {
    assert.ok(RULES.some((r) => r.sels.includes(s) && /min-width:\s*0/.test(r.body)), "no min-width:0 rule for " + s);
  }
});
test("4: every element the views mark as a record string in the reason sheet is covered by the wrap rule", async () => {
  const L = await load();
  const e = L.state.tracks.stock.events.find((x) => x.kind === "refusal");
  assert.ok(VIEWS.why.render(L.state, { id: e.id, track: "stock" }).includes("data-from-record"));
  assert.ok(wraps("#whyB [data-from-record]"));
});

// ---------------- 6: the SPY line says where it ends ----------------
test("6: the overview's chart caption says the SPY line ends at the last UTC day while the track lines run to now", async () => {
  const L = await load();
  const t = text(L.render("overview").html);
  assert.ok(L.state.combined.spy.ready);
  assert.ok(t.includes("The SPY line (dashed) ends at the last UTC day on record, " + L.state.combined.spy.lastDay), "names the day");
  assert.ok(t.includes("the track lines run to now"));
});
