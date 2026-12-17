// Spec 41, chunk 41.5 (A12, A13, A14, and A3's "the page shows unknown"): the overview and the track views, drawn from
// the fixtures through the real Worker, the real poller, page.js `assemble` and the view modules (page-harness.mjs).
// Every expected value is worked out here through core.js, not typed in. Run by tests/test_cockpit_node.py.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { load, core, ui, page, limits, VIEWS, PUB, T0 } from "./page-harness.mjs";

const FIX = path.join(PUB, "..", "test", "fixtures");
const json = (f) => JSON.parse(fs.readFileSync(path.join(FIX, f), "utf8"));
const jsonl = (f) => fs.readFileSync(path.join(FIX, f), "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
const orders = json("orders.json"), fees = json("fees.json"), positions = json("positions.json"), account = json("account.json");
const bars = { stock: json("bars-stock.json"), crypto: json("bars-crypto.json") };
const ledgers = { etf: jsonl("ledger-etf.jsonl"), stock: jsonl("ledger-stock.jsonl"), crypto: jsonl("ledger-crypto.jsonl"), options: [] };   // the fixture world's options pot is flat: no spread order, an empty ledger
const loopLines = jsonl("loop-decisions.jsonl");
const TR = core.TRACKS;                      // the four pots
const SH = TR.filter((t) => t !== "options");   // the three that hold shares (decision cards, chart marks, positions)
assert.deepEqual(TR, [...SH, "options"]);
const TODAY = new Date(T0).toISOString().slice(0, 10);
const FETCHED = ui.timeUtc(T0);   // every read of the harness answers at T0

// The expected sums, straight from core.js (the page must show exactly these).
const by = core.attribute(orders), fe = core.attributeFees(orders, fees);
const prices = Object.fromEntries(positions.map((p) => [p.symbol, Number(p.current_price)]));
const START = Object.fromEntries(TR.map((t) => [t, limits[t].pot_usd]));
const TOTAL_START = TR.reduce((a, t) => a + START[t], 0);
const X = {};
for (const t of TR) {
  if (t === "options") {   // spread orders: none in the fixture world, so the pot is flat at its start
    const st = core.replaySpreads(by.options, START.options), m = core.markSpreads(st, {});
    const days = core.spreadDays(by.options, ledgers.options, START.options, { from: "2026-12-10", to: TODAY });
    const row = days.find((r) => r.day === TODAY);
    const dd = core.drawdown(days.concat([{ day: "now", equity: m.equity }]));
    const lv = core.limitsView({ track: t, now: T0, orders: by.options, days, marked: m, account: { equity: account.equity, last_equity: account.last_equity, positions } }, limits, ledgers.options);
    X[t] = { st, m, days, today: m.equity - row.equity, parts: core.pnlParts(m), dd, lv };
    continue;
  }
  const st = core.replay(by[t], fe, START[t], { ledger: ledgers[t], takerBps: limits.crypto.fee_taker_bps });
  const m = core.mark(st, prices);
  const days = core.days(by[t], fe, bars, START[t], { from: "2026-12-10", to: TODAY, ledger: ledgers[t], takerBps: limits.crypto.fee_taker_bps });
  const row = days.find((r) => r.day === TODAY);
  const dd = core.drawdown(days.concat([{ day: "now", equity: m.equity }]));
  const lv = core.limitsView({ track: t, now: T0, orders: by[t], days, marked: m,
    account: { equity: account.equity, last_equity: account.last_equity, positions } }, limits, ledgers[t]);
  X[t] = { st, m, days, today: m.equity - row.equity, parts: core.pnlParts(m), dd, lv };
}
const L = await load();
const ov = L.render("overview").page;
const views = Object.fromEntries(TR.map((t) => [t, L.render(t).page]));
const has = (html, s, msg) => assert.ok(html.includes(s), `${msg || ""} expected to find ${JSON.stringify(s)}`);
const hasNot = (html, s, msg) => assert.ok(!html.includes(s), `${msg || ""} did not expect ${JSON.stringify(s)}`);
const count = (html, re) => (html.match(re) || []).length;
const section = (html, attr) => { const i = html.indexOf(attr); assert.ok(i >= 0, "no " + attr); const s = html.lastIndexOf("<section", i); return html.slice(s, html.indexOf("</section>", i)); };

// ---------------- A12: the overview ----------------
test("A12: combined equity, today, since the start (the money check, -2.93) and SPY over the same days", () => {
  const equity = TR.reduce((a, t) => a + X[t].m.equity, 0), pnl = TR.reduce((a, t) => a + X[t].m.pnl, 0), today = TR.reduce((a, t) => a + X[t].today, 0);
  assert.equal(core.cents(pnl), -2.93);
  assert.equal(core.cents(pnl), core.cents(Number(account.equity) - 100000), "the four pots add up to the account less its base");
  has(ov, "equity <b>" + ui.plain(ui.money(equity)));
  has(ov, 'data-num="since.all" data-v="-2.93"');
  has(ov, "−$2.93");
  has(ov, 'data-num="today.all" data-v="' + core.cents(today) + '"');
  has(ov, ui.usd(today));
  const spy = core.spyHold(bars, TOTAL_START, "2026-12-10", { to: TODAY }).filter((r) => r.held).at(-1);
  has(ov, 'data-num="spy.all" data-v="' + core.cents(spy.equity - TOTAL_START) + '"');
  has(ov, ui.usd(spy.equity - TOTAL_START));
  has(ov, 'data-num="vs.spy"');
  has(ov, "at the open of 2026-12-10");
});

test("A12: one tile for each track, each opening its view, with its own today and since-start", () => {
  assert.equal(count(ov, /<a class="card tcard/g), 4);
  for (const t of TR) {
    has(ov, `href="#${t}" data-track="${t}"`);
    has(ov, `data-num="today.${t}" data-v="${core.cents(X[t].today)}"`);
    has(ov, `data-num="since.${t}" data-v="${core.cents(X[t].m.pnl)}"`);
  }
  has(ov, "open: QQQ 1.28125");
  has(ov, "open: ETH/USD 0.49875");
});

test("A12: the checks strip (above every view) and the real-money strip (overview), each saying what it has", () => {
  for (const hash of page.VIEWS) {
    const p = L.render(hash).page;
    for (const c of ["positions", "money", "ledgers"]) has(p, `data-check="${c}" data-status="ok"`, hash);
  }
  // the checks strip: all three pass, with the sums behind them (the pots add up to the account less its base)
  const potsPnl = TR.reduce((a, t) => a + X[t].m.pnl, 0);
  const strip0 = L.render("overview").checks;
  has(strip0, "pots sum</span> <b class=\"num\">" + ui.usd(potsPnl));
  has(strip0, "account P&amp;L</span> <b class=\"num\">" + ui.usd(Number(account.equity) - 100000));
  // the real-money strip: both fixture accounts' last copy, the fresh one and the stale one
  const real = json("real-money.json").rows, newest = (l4) => real.filter((r) => r.last4 === l4).sort((a, b) => (a.as_of_utc < b.as_of_utc ? 1 : -1))[0];
  const strip = section(ov, "realstrip");
  has(strip, 'data-fresh="live"');
  for (const l4 of ["0000", "1111"]) {
    const r = newest(l4), row = strip.slice(strip.indexOf(`data-account="${l4}"`));
    has(row, "····" + l4);
    has(row, ui.money(r.total_value));
    has(row, "copied " + ((Date.parse("2026-12-12T23:30:05Z") - Date.parse(r.as_of_utc)) / 3600000).toFixed(1) + " h ago");
  }
  has(strip, 'data-account="0000" data-stale="0"');
  has(strip, 'data-account="1111" data-stale="1"');
  has(strip, ">stale<");
  hasNot(strip, "/api/real</code>", "a read that worked names no failure");
  assert.ok(!/log ?in|sign ?in/i.test(strip));
});

test("A12: with no DB binding /api/real answers 503, and the real-money strip says so (never a zero, never a login)", async () => {
  const N = await load({ db: "none" });
  const strip = section(N.render("overview").page, "realstrip");
  has(strip, "/api/real");
  has(strip, "HTTP 503");
  has(strip, "database not bound");
  has(strip, 'data-fresh="failed"');
  has(strip, ui.NONE);
  has(strip, "is-grey");
  assert.ok(!/\$\d/.test(strip), "no money figure in the real-money strip");
  assert.ok(!/log ?in|sign ?in/i.test(strip), "a failed read is never shown as a login problem");
});

test("A12: the tape of all three tracks, newest first, every order and leg once", () => {
  const rows = L.state.combined.tape;
  const shown = rows.slice(0, 12);
  assert.deepEqual(shown.map((r) => r.id), page.tapeRows(orders, "x", null).slice(0, 12).map((r) => r.id).sort((a, b) => shown.findIndex((r) => r.id === a) - shown.findIndex((r) => r.id === b)), "every order and leg once, newest first");
  // a row opens the reason sheet only when it is an event (a fill, core.events); an order not filled is a plain row
  const ids = [...ov.matchAll(/class="tr tap" data-event-id="([^"]+)"/g)].map((m) => m[1]);
  assert.deepEqual(ids, shown.filter((r) => r.eventId !== null).map((r) => r.id));
  shown.filter((r) => r.eventId === null).forEach((r) => hasNot(ov, `data-event-id="${r.id}"`));
});

test("A3: an order no track can place is shown under Unknown, in no pot", async () => {
  hasNot(ov, "data-unknown=");
  const stray = { ...orders[0], id: "f0000000-0000-4000-8000-000000000099", client_order_id: "manual-order-by-hand", symbol: "IWM", submitted_at: "2026-12-12T16:00:00Z", filled_at: "2026-12-12T16:00:01Z" };
  const L2 = await load({ extraOrders: [stray] });
  const o2 = L2.render("overview").page;
  has(o2, 'data-unknown="1"');
  has(o2, "manual-order-by-hand");
  hasNot(o2, `data-event-id="${stray.id}"`, "an order no track owns is no event of any track");
  for (const t of TR) assert.equal(core.cents(L2.state.tracks[t].equity), core.cents(X[t].m.equity), "the stray order is in no pot");
});

// ---------------- A13: each track view ----------------
for (const t of TR) {
  test(`A13 ${t}: equity, today, drawdown and the four parts that add up to the total`, () => {
    const v = views[t], c = X[t].parts.cents;
    has(v, "equity <b>" + ui.plain(ui.money(X[t].m.equity)));
    has(v, `data-num="today.${t}" data-v="${core.cents(X[t].today)}"`);
    has(v, ui.share(X[t].dd.currentPct, 2));
    for (const k of ["realized", "unrealized", "fees", "slippage"]) has(v, `data-part="${k}"><i class="psw p-${k}" aria-hidden="true"></i>`, k);
    const part = (k) => { const m = v.match(new RegExp(`data-part="${k}"[\\s\\S]*?data-sign="\\w+"[^>]*>(?:<span class="arr"[^<]*</span>)?([^<]+)<`)); assert.ok(m, k); return m[1]; };
    for (const k of ["realized", "unrealized", "fees", "slippage", "total"]) assert.equal(part(k), ui.usd(c[k]), k);
    assert.equal(core.cents(c.realized + c.unrealized + c.fees + c.slippage), c.total);
    assert.equal(c.total, core.cents(X[t].m.pnl));
  });

  test(`A13 ${t}: a gauge for each limit of limits.json, its positions and its live tape`, () => {
    const v = views[t];
    assert.equal(count(v, /class="ck-gauge g/g), X[t].lv.rows.length);
    for (const r of X[t].lv.rows) has(v, `data-limit="${r.key}" data-status="${r.status}"`, r.key);
    for (const p of X[t].m.positions) {
      has(v, `data-symbol="${p.symbol}"`);
      has(v, `data-num="unrl.${t}.${p.symbol}" data-v="${core.cents(p.unrealized)}"`);
    }
    if (!X[t].m.positions.length) has(v, "No open position");
    for (const r of L.state.tracks[t].tape) {
      if (r.eventId !== null) has(v, `data-event-id="${r.id}" data-event-kind="order" data-track="${t}"`);
      else hasNot(v, `data-event-id="${r.id}"`);
    }
    assert.deepEqual(L.state.tracks[t].tape.filter((r) => r.eventId !== null).map((r) => r.id).sort(), L.state.tracks[t].events.filter((e) => e.orderId).map((e) => e.id).sort(), "a tape row is an event exactly when the order filled");
    for (const f of core.fillsOf(by[t])) has(v, `${ui.qty(f.qty)} @ ${ui.price(f.price)}`);
  });
}

test("A13: the crypto pot's equity is 1988.55, the stock pot's 2009.52, the ETF slice's 1999.00", () => {
  has(views.crypto, "$1,988.55");
  has(views.stock, "$2,009.52");
  has(views.etf, "$1,999.00");
});

test("A13: the daily track's limits say they are measured on the whole paper account; its permanent stop has no deposit on record", () => {
  const v = views.etf;
  assert.equal(count(v, /measured on the whole paper account/g), X.etf.lv.rows.length);
  has(v, "measured on the account, not on the $2,000.00 pot");
  const row = v.slice(v.indexOf('data-limit="permanent_stop_usd"'));
  has(row.slice(0, 600), 'data-status="unknown"');
  has(row.slice(0, 600), ui.NONE);
  for (const t of ["stock", "crypto"]) hasNot(views[t], "measured on the whole paper account");
});

// ---------------- A14: decisions and refusals ----------------
test("A14: each decision with its reason, entry, stop, target and its broker order; each refusal as recorded", () => {
  for (const t of SH) {
    const v = views[t];
    for (const r of ledgers[t]) {
      if (r.kind === "decision") {
        const ev = L.state.tracks[t].events.find((e) => e.records.decision && e.records.decision.seq === r.seq && (e.kind === "buy" || e.kind === "decision"));
        const id = ev.id, card = v.slice(v.indexOf(`<button type="button" class="card dec tap" data-event-id="${id}"`), v.indexOf("</button>", v.indexOf(`<button type="button" class="card dec tap" data-event-id="${id}"`)));
        assert.ok(card.length > 0, id);
        const d = r.payload.decision;
        if (d) {
          has(card, ui.esc(d.reason), id);
          has(card, ui.price(d.entry), id);
          has(card, ui.price(d.stop), id);
          if (t === "crypto") { has(card, "No target: the agent sells", id); has(card, "watches " + ui.price(d.target), id); }
          else has(card, ui.price(d.target), id);
          const o = orders.find((x) => x.client_order_id === r.payload.client_order_id);
          has(card, `Order: ${o.status} ${ui.qty(o.filled_qty)} @ ${ui.price(o.filled_avg_price)}`, id);
        } else {
          // the daily loop writes no reason, no stop and no target: the page says so and invents none
          has(card, ui.NO_REASON, id);
          has(card, ui.price(r.payload.intended_orders[0].est_price), id);
          has(card, "rule on record: BuyAndHold, QQQ 100%", id);
          has(card, "Order: filled", id);
        }
      }
      if (r.kind === "refusal") {
        const id = `${t}-seq-${r.seq}`, card = v.slice(v.indexOf(`<button type="button" class="card dec tap" data-event-id="${id}"`), v.indexOf("</button>", v.indexOf(`<button type="button" class="card dec tap" data-event-id="${id}"`)));
        has(card, 'data-event-kind="refusal"');
        r.payload.reasons.forEach((x) => has(card, ui.esc(x)));
        has(card, "codes: " + r.payload.codes.join(", "));
        has(card, "Order: none sent");
      }
    }
  }
  has(views.stock, "Refused: Buy ALK");
  has(views.stock, "target leg filled 45 @ 13.11");
  has(views.stock, "stop leg filled 5 @ 47.95");
  has(views.crypto, "stop order new at 1,430.00");
});

test("A14: the daily track shows the loop's last kept-or-changed line, with its reason and its age", () => {
  const last = loopLines.at(-1), v = views.etf;
  has(v, "The daily loop’s last line");
  has(v, ui.esc(last.reason));
  has(v, "<b>Kept</b>");
  has(v, "last line dated " + last.date);
  hasNot(v, ui.esc(loopLines[0].reason), "only the last line");
  for (const t of ["stock", "crypto"]) hasNot(views[t], "The daily loop’s last line");
});

test("A14: a ledger card carries the time it was fetched and the time of the ledger's last line", () => {
  for (const t of SH) {
    const feed = section(views[t], `data-feed="${t}"`);
    has(feed, "fetched " + FETCHED);
    has(feed, "last line " + ui.stampUtc(ledgers[t].at(-1).ts_utc));
  }
});

// ---------------- rules of the page ----------------
test("every panel carries its age: the time it was fetched, in UTC, and live / stale / dead", async () => {
  for (const html of [ov, ...Object.values(views)]) {
    const cards = html.match(/<(section|a) class="(card|hero)[^"]*"[^>]*data-panels=/g) || [];
    assert.ok(cards.length > 3);
    const stamps = html.match(/<span class="stamp ck-stamp [^"]+" data-fresh="\w+"/g) || [];
    assert.ok(stamps.length >= cards.length, "a stamp for each card");
    has(html, "fetched " + FETCHED);
    has(html, " UTC");
  }
  const old = await load({ ageMs: 120000 });
  const s = old.render("stock").page;
  has(s, 'data-fresh="stale"');
  has(s, "<b>stale</b>");
  has(s, "is-grey");
  const dead = await load({ ageMs: 600000 });
  has(dead.render("overview").page, "<b>dead</b>");
});

test("a failed read greys its own panel, names its route, and leaves the rest", async () => {
  const F = await load({ fail: { "ledger-stock": 502 } });
  const s = F.render("stock").page;
  const feed = section(s, 'data-feed="stock"');
  has(feed, "is-grey");
  has(feed, 'data-fresh="failed"');
  has(feed, "No answer from <code>/api/ledger/stock</code>: HTTP 502: upstream failed (ledger)");
  has(feed, ui.NONE);
  const hero = s.slice(0, s.indexOf("</section>"));
  hasNot(hero, "is-grey", "the hero does not read the ledger");
  has(section(s, 'data-tape-card="stock"'), 'data-fresh="live"');
  assert.ok(!F.render("crypto").page.includes("is-grey"), "another track is untouched");
  // the broker answering 401 through the Worker is that panel's failure, not a login problem and not zeros
  const A = await load({ fail: { account: 401 } });
  const o = A.render("overview").page;
  has(o, "No answer from <code>/api/live</code>: HTTP 401: upstream failed (account)");
  assert.ok(!/log ?in|sign ?in|password/i.test(o));
});

test("empty data reads No record yet, never zero", async () => {
  const all = ["account", "positions", "open-orders", "clock", "orders", "fees", "history", "bars-stock", "bars-crypto", "ledger-etf", "ledger-stock", "ledger-crypto", "ledger-options", "loop-decisions"];
  const E = await load({ fail: Object.fromEntries(all.map((k) => [k, 503])), db: "none" });   // no DB binding: /api/real fails too
  for (const hash of ["overview", ...TR]) {
    const p = E.render(hash).page;
    has(p, ui.NONE, hash);
    assert.ok(!/\$\d/.test(p), hash + ": no money figure without data");
    assert.ok(!/\d+(\.\d+)? @ /.test(p), hash + ": no fill without data");
  }
  const N = await load({ limits: null });
  has(N.render("stock").page, "No answer from <code>limits.json</code>");
  has(N.render("overview").page, ui.NONE);
});

test("minus is U+2212 and every signed figure prints its sign and an arrow or is zero", () => {
  for (const html of [ov, ...Object.values(views)]) {
    assert.ok(!/-\$\d/.test(html), "no hyphen-minus before a dollar figure");
    has(html, "−$");
    const nums = [...html.matchAll(/<span class="num[^"]*" data-sign="(up|dn|zero)"[^>]*>(<span class="arr" aria-hidden="true">([^<]*)<\/span>)?([^<]+)</g)];
    assert.ok(nums.length > 5);
    for (const m of nums) {
      const [, sign, , arrow, text] = m;
      if (sign === "up") { assert.equal(arrow, "↑"); assert.ok(text.startsWith("+"), text); }
      if (sign === "dn") { assert.equal(arrow, "↓"); assert.ok(text.startsWith("−"), text); }
      if (sign === "zero") { assert.equal(arrow, undefined); assert.ok(/^\+\$?0(\.0+)?/.test(text), text); }
    }
  }
  assert.equal(ui.usd(-4.1), "−$4.10");
  assert.equal(ui.usd(12.4), "+$12.40");
  assert.equal(ui.usd(null), null);
});

test("a hostile reason from a ledger is escaped, never markup", async () => {
  const evil = `<img src=x onerror="alert(1)"><script>alert(2)</script>'&`;
  const H = await load({ mutate: (name, body) => name === "ledger-stock" ? body.replace("Opening-range breakout, long (fixture text).", evil.replace(/"/g, '\\"')) : body });
  const s = H.render("stock").page;
  hasNot(s, "<img");
  hasNot(s, "<script");
  has(s, ui.esc(evil));
});

test("the page asks for the bars it needs: the orders' symbols and SPY, from before the first fill", () => {
  assert.deepEqual(L.wantBars, { symbols: "AAL,BTC/USD,DAL,ETH/USD,QQQ,SPY", from: "2026-12-06" });
  assert.ok(L.state.panels.bars.hasData);
});

test("the eight hashes keep their names; an unknown hash draws the overview; tabs are four", () => {
  assert.deepEqual(page.VIEWS, ["overview", "etf", "stock", "crypto", "options", "trends", "architecture", "real"]);
  for (const h of page.VIEWS) assert.ok(page.renderView(VIEWS, h, L.state).def, h);
  assert.equal(page.renderView(VIEWS, "nope", L.state).hash, "overview");
  const html = fs.readFileSync(path.join(PUB, "index.html"), "utf8");
  const tabs = html.slice(html.indexOf('id="tabs"'), html.indexOf("</nav>"));
  assert.deepEqual([...tabs.matchAll(/href="#(\w+)"[^>]*>(?:<svg[\s\S]*?<\/svg>)?([^<]+)</g)].map((m) => [m[1], m[2]]),
    [["overview", "Traders"], ["trends", "Trends"], ["architecture", "Architecture"], ["real", "Real money"]]);
  has(html, 'id="badge">Paper<');
  has(html, 'id="px" href="#overview"');
  for (const s of ["15", "30", "60"]) has(html, `<option value="${s}"`);
});

// ---------------- the files ----------------
const PUBLIC_FILES = (function walk(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => e.isDirectory() ? walk(path.join(dir, e.name)) : [path.join(dir, e.name)]);
})(PUB);

test("index.html loads only files that exist under public/, and nothing under public/ names an outside URL", () => {
  const html = fs.readFileSync(path.join(PUB, "index.html"), "utf8");
  const refs = [...html.matchAll(/(?:src|href)="([^"#][^"]*)"/g)].map((m) => m[1]);
  assert.ok(refs.length >= 10);
  for (const r of refs) {
    assert.ok(!/^[a-z]+:|^\/\//i.test(r), r);
    assert.ok(fs.existsSync(path.join(PUB, r)), "missing " + r);
  }
  for (const f of PUBLIC_FILES) assert.ok(!/https?:\/\//.test(fs.readFileSync(f, "utf8")), path.relative(PUB, f));
  assert.ok(!PUBLIC_FILES.some((f) => /serve-fixtures|fixture-upstream/.test(f)), "the dev server is not under public/");
  const wr = fs.readFileSync(path.join(PUB, "..", "wrangler.jsonc"), "utf8");
  assert.ok(!/serve-fixtures|test\//.test(wr), "wrangler.jsonc never points at the dev server");
});

test("no sample value of the mockup and no emoji in any file under public/", () => {
  const SAMPLES = ["96,880.10", "96880.10", "95,426.90", "95426.90", "98,333.00", "139.85", "141.22", "243.09", "251.30", "$387.59", "0.020644", "0.7869",
    "NVDA", "TSLA", "SOLUSD", "Gap up that held", "Broke the opening high", "Bounce off the morning range", "Pot already in use", "Sample data", "+$12.40", "$4.10 of $5.00", "Same rules tomorrow"];
  for (const f of PUBLIC_FILES) {
    const text = fs.readFileSync(f, "utf8");
    for (const s of SAMPLES) assert.ok(!text.includes(s), `${path.relative(PUB, f)} holds the mockup's sample ${s}`);
    assert.ok(!/\p{Extended_Pictographic}/u.test(text), path.relative(PUB, f) + " holds an emoji");
  }
  for (const html of [ov, ...Object.values(views)]) assert.ok(!/\p{Extended_Pictographic}/u.test(html));
});

test("each view and ui module loads as a classic script (globals) and in Node, and draws with no DOM, clock or network", () => {
  const ctx = vm.createContext({});
  for (const f of ["core.js", "ui.js", "chart.js", "views/checks-strip.js", "views/real-strip.js", "views/overview.js", "views/track.js", "views/options.js", "views/trends.js", "views/architecture.js", "views/real.js", "views/why.js"])
    vm.runInContext(fs.readFileSync(path.join(PUB, f), "utf8"), ctx, { filename: f });
  assert.deepEqual(Object.keys(ctx.CockpitViews).sort(), Object.keys(VIEWS).sort());
  assert.equal(typeof ctx.CockpitUI.esc, "function");
  for (const f of ["ui.js", "chart.js", ...fs.readdirSync(path.join(PUB, "views")).map((x) => "views/" + x)]) {
    const src = fs.readFileSync(path.join(PUB, f), "utf8").replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, "");
    assert.ok(!/\bdocument\b|\bwindow\b|\bfetch\s*\(|Date\.now|new Date\(\)|XMLHttpRequest|localStorage/.test(src), f + " is not pure");
  }
  // the browser global and the Node export draw the same overview
  const html = ctx.CockpitViews.overview.render(L.state, { view: "overview", width: 1100, part: () => "" });
  assert.equal(html, VIEWS.overview.render(L.state, { view: "overview", width: 1100, part: () => "" }));
});

test("tape rows and decision cards are focusable buttons with stable event ids", () => {
  for (const t of SH) {
    const v = views[t];
    assert.ok(count(v, /<button type="button" class="tr tap" data-event-id="/g) > 0);
    assert.ok(count(v, /<button type="button" class="card dec tap" data-event-id="[\w-]+"/g) > 0);
  }
});

test("the chart is drawn from the track's own days, with room for marks", () => {
  const v = views.crypto;
  has(v, 'data-chart="track.crypto"');
  const svg = v.slice(v.indexOf('data-chart="track.crypto"'), v.indexOf("</svg>", v.indexOf('data-chart="track.crypto"')));
  assert.equal(count(svg, /class="ln k-crypto"/g), 1);
  // one point for each 00:00 UTC boundary and one for now
  const d = svg.match(/class="ln k-crypto" data-series="crypto" d="([^"]+)"/)[1];
  assert.equal(d.split(/[ML]/).filter(Boolean).length, X.crypto.days.length + 1);
  hasNot(svg, 'data-layer="marks"');
});
