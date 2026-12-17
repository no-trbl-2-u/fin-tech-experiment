// Spec 41, the 41.5 review fixes: replay problems visible (1), no null/undefined text (2), no crash on a wrong-shaped answer (3),
// no horizontal overflow from long record text (4), and the assertions the reviewer's mutations showed missing (5).
// Drawn from the fixtures through the real Worker, poller, page.js `assemble` and the view modules (page-harness.mjs).
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { load, core, ui, page, limits, VIEWS, PUB, T0 } from "./page-harness.mjs";
const SHARE_TRACKS = core.TRACKS.filter((t) => t !== "options");   // the three pots of shares; the options pot has its own tests (options.test.mjs)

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
    for (const t of SHARE_TRACKS) for (const e of L.state.tracks[t].events) {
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

// ---------------- finding 5: the assertions the reviewer's mutations showed missing ----------------
const orders = json("orders.json"), fees = json("fees.json"), positions = json("positions.json"), account = json("account.json");
const bars = { stock: json("bars-stock.json"), crypto: json("bars-crypto.json") };
const ledgers = { etf: jsonl("ledger-etf.jsonl"), stock: jsonl("ledger-stock.jsonl"), crypto: jsonl("ledger-crypto.jsonl") };
const by = core.attribute(orders), fe = core.attributeFees(orders, fees);
const prices = Object.fromEntries(positions.map((p) => [p.symbol, Number(p.current_price)]));
const TODAY = new Date(T0).toISOString().slice(0, 10);
const X = {};
for (const t of SHARE_TRACKS) {
  const start = limits[t].pot_usd;
  const st = core.replay(by[t], fe, start, { ledger: ledgers[t], takerBps: limits.crypto.fee_taker_bps });
  const m = core.mark(st, prices);
  const days = core.days(by[t], fe, bars, start, { from: "2026-12-10", to: TODAY, ledger: ledgers[t], takerBps: limits.crypto.fee_taker_bps });
  X[t] = { m, dd: core.drawdown(days.concat([{ day: "now", equity: m.equity }])),
    lv: core.limitsView({ track: t, now: T0, orders: by[t], days, marked: m, account: { equity: account.equity, last_equity: account.last_equity, positions } }, limits, ledgers[t]) };
}
const LW = { usd: (v) => ui.money(v), pct: (v) => ui.share(v, 2), count: (v) => String(Math.round(v)) };
const L5 = await load();
const view5 = Object.fromEntries(SHARE_TRACKS.map((t) => [t, L5.render(t).html]));
const cardOf = (html, attr) => { const i = html.indexOf(attr); assert.ok(i >= 0, "no " + attr); const s = html.lastIndexOf("<section", i); return html.slice(s, html.indexOf("</section>", i)); };
const gaugeOf = (html, key) => { const i = html.indexOf('data-limit="' + key + '"'); assert.ok(i >= 0, "no gauge " + key); return html.slice(html.lastIndexOf("<div", i), html.indexOf('<div class="foot">', i)); };

test("5: each gauge's head shows the value of the limit and then the limit, and its bar is that share of the limit (value, not limit; width not 0)", () => {
  let widthChecked = 0;
  for (const t of SHARE_TRACKS) {
    const card = cardOf(view5[t], `data-limits="${t}"`);
    for (const r of X[t].lv.rows) {
      const g = gaugeOf(card, r.key);
      if (typeof r.value === "number" && r.limit > 0) {
        assert.ok(g.includes(`<b>${LW[r.unit](r.value)} of ${LW[r.unit](r.limit)}</b>`), `${t} ${r.key}: head shows ${LW[r.unit](r.value)} of ${LW[r.unit](r.limit)} in ${g.match(/<b>[^<]*<\/b>/)}`);
        const w = Math.min(100, r.value / r.limit * 100).toFixed(2);
        assert.ok(g.includes(`<span data-w="${w}">`), `${t} ${r.key}: bar width ${w}`);
        if (Number(w) > 0) widthChecked++;
      } else assert.ok(g.includes(`<span data-w="0">`), `${t} ${r.key}: no bar without a value and a limit`);
    }
  }
  assert.ok(widthChecked >= 4, "several non-zero bars were checked");
  // two gauges whose value and limit differ must not read alike
  const cg = gaugeOf(cardOf(view5.crypto, 'data-limits="crypto"'), "max_position_pct");
  assert.ok(cg.includes(`${ui.share(X.crypto.lv.rows.find((r) => r.key === "max_position_pct").value, 2)} of ${ui.share(limits.crypto.max_position_pct, 2)}`) || new RegExp(`<b>[\\d.]+% of ${limits.crypto.max_position_pct}\\.00%</b>`).test(cg));
});

const posCardOf = (html, sym) => { const i = html.indexOf('<div class="card posn" data-symbol="' + sym + '">'); assert.ok(i >= 0, "no position card " + sym); return html.slice(i, html.indexOf("</section>", i)); };
test("5: the position card shows the entry, the mark, the stop and the target each from its own field", () => {
  const pos = X.crypto.m.positions.find((p) => p.symbol === "ETH/USD");
  const dec = ledgers.crypto.find((r) => r.kind === "decision" && r.payload.decision && r.payload.decision.symbol === "ETH/USD").payload.decision;
  const px = Number(positions.find((p) => p.symbol === "ETHUSD").current_price);
  assert.ok(new Set([pos.avg, px, dec.stop, dec.target].map((v) => ui.price(v))).size === 4, "the four prices differ in the fixture");
  const card = posCardOf(view5.crypto, "ETH/USD");
  const t = text(card);
  assert.ok(t.includes("in " + ui.price(pos.avg)), "entry");
  assert.ok(t.includes("mark " + ui.price(px) + " (broker's mark)"), "mark is the price, not the average: " + t);
  assert.ok(t.includes("stop " + ui.price(dec.stop) + " (resting order)"), "stop is the stop: " + t);
  assert.ok(t.includes("target " + ui.price(dec.target) + " watched: no order, the agent sells"), "target is the target: " + t);
  assert.ok(!t.includes("stop " + ui.price(dec.target)), "the stop never shows the target");
  // the etf position: no stop and no target on record
  const e = text(posCardOf(view5.etf, "QQQ"));
  assert.ok(e.includes("stop " + ui.NONE) && e.includes("target " + ui.NONE), e);
});

test("5: a track's tape is newest first, and starts with the newest order or leg", () => {
  for (const t of SHARE_TRACKS) {
    const body = view5[t].slice(view5[t].indexOf(`data-tape="${t}"`));
    const times = [...body.slice(0, body.indexOf("</section>")).matchAll(/<span class="t">(\d\d-\d\d \d\d:\d\d:\d\d)<\/span>/g)].map((m) => m[1]);
    assert.ok(times.length >= 2, t + " has rows");
    assert.deepEqual(times, [...times].sort().reverse(), t + " tape is newest first");
    const stamps = [];
    for (const o of by[t]) for (const x of [o, ...(o.legs || [])]) stamps.push(Number(x.filled_qty) > 0 && Number(x.filled_avg_price) > 0 ? (x.filled_at || x.updated_at || x.submitted_at) : (x.submitted_at || x.created_at));
    assert.equal(times[0], ui.tapeTime(stamps.sort().at(-1)), t + " first row is the newest");
  }
});

test("5: the hero's drawdown chip shows the current drawdown, then the worst, each from its own figure (asserted on the hero)", () => {
  const dd = X.crypto.dd;
  assert.notEqual(ui.share(dd.currentPct, 2), ui.share(dd.maxPct, 2), "the fixture's current and worst drawdown differ");
  const hero = view5.crypto.match(/<section class="hero[\s\S]*?<\/section>/)[0];
  const m = hero.match(/drawdown <b><span class="num">([^<]*)<\/span> <span class="sub">worst ([^<]*)<\/span>/);
  assert.ok(m, "the hero has the drawdown chip");
  assert.equal(m[1], ui.share(dd.currentPct, 2));
  assert.equal(m[2], ui.share(dd.maxPct, 2));
});

test("5: the daily loop's last line reads kept when the rule did not change, and before and after when it did", async () => {
  const kept = text(view5.etf.match(/<button type="button" class="card dec loop[\s\S]*?<\/button>/)[0]);
  assert.match(kept, /rule kept: strategy buyhold, symbol QQQ, vol_target 0\.15/);
  assert.ok(!/before:/.test(kept));
  const C = await load(ml("loop-decisions", (r) => (r.attempt_count === 2 ? { ...r, action: "changed", rule_after: { strategy: "buyhold", symbol: "QQQ", vol_target: 0.2 } } : r)));
  const html = C.render("etf").html;
  const card = html.match(/<button type="button" class="card dec loop[\s\S]*?<\/button>/)[0];
  assert.match(card, /<span class="v ch">/);
  const t = text(card);
  assert.ok(t.includes("rule before: strategy buyhold, symbol QQQ, vol_target 0.15; after: strategy buyhold, symbol QQQ, vol_target 0.2"), t);
  assert.ok(!/rule kept/.test(t));
  assert.match(t, /Changed/);
});

// freshness: one panel of a card aged while the others stay live
const aged = (state, name, freshness = "stale") => {
  const s = JSON.parse(JSON.stringify(state));
  s.panels[name] = { ...s.panels[name], freshness, grey: true, fetchedAt: s.panels[name].fetchedAt - 120000 };
  return s;
};
const freshOfCard = (html, attr) => {
  const i = html.indexOf(attr); assert.ok(i >= 0, "no " + attr);
  const s = html.lastIndexOf("<section", i);
  const open = html.slice(s, html.indexOf(">", s));
  return { fresh: open.match(/data-fresh="(\w+)"/)[1], grey: /is-grey/.test(open), stamp: html.slice(html.indexOf('<span class="stamp', s), html.indexOf("</span></span>", html.indexOf('<span class="stamp', s))).match(/data-fresh="(\w+)"/)[1] };
};
const draw5 = (S, h) => page.renderView(VIEWS, h, S, {}).html;
test("5: a card reads stale when ANY of its panels is stale, not only the first", () => {
  // the decisions card reads [ledger, orders]: the second panel stale
  const a = aged(L5.state, "orders"), h = draw5(a, "stock");
  assert.deepEqual([freshOfCard(h, 'data-feed="stock"').fresh, freshOfCard(h, 'data-feed="stock"').stamp], ["stale", "stale"], "decisions card: the orders panel counts");
  assert.ok(freshOfCard(h, 'data-feed="stock"').grey);
  // the limits card reads [live orders fees bars ledger]: the LAST panel (the ledger) stale
  const b = aged(L5.state, "ledger-stock"), hb = draw5(b, "stock");
  assert.deepEqual([freshOfCard(hb, 'data-limits="stock"').fresh, freshOfCard(hb, 'data-limits="stock"').stamp], ["stale", "stale"], "limits card: the ledger panel counts");
  // and the cards that do not read that panel stay live
  assert.equal(freshOfCard(hb, 'data-tape-card="stock"').fresh, "live");
  assert.equal(freshOfCard(hb, 'data-parts="stock"').fresh, "live");
  // the tape card reads orders and only orders
  const tp = draw5(a, "stock");
  assert.equal(freshOfCard(tp, 'data-tape-card="stock"').fresh, "stale");
  const lv = draw5(aged(L5.state, "live"), "stock");
  assert.equal(freshOfCard(lv, 'data-tape-card="stock"').fresh, "live", "an aged live panel does not age the tape");
  assert.equal(freshOfCard(lv, 'data-limits="stock"').fresh, "stale");
  // the stamp's own words and time name the oldest panel
  const f = ui.freshOf(a, ["ledger-stock", "orders"]);
  assert.equal(f.state, "stale");
  assert.equal(f.fetchedAt, a.panels.orders.fetchedAt, "the oldest decides the time");
});
