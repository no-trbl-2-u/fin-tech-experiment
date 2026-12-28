// Spec 41, chunks 41.8 and 41.9, the page halves (A17, A18): the checks strip above every view, the real-money strip on the
// overview and the #real view, drawn from the fixtures through the real Worker, the real poller, page.js `assemble` and
// the view modules (page-harness.mjs). The sums come from core.js and the fixture files, not typed here. Fake values only.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { load, core, ui, page, limits, VIEWS, PUB, T0 } from "./page-harness.mjs";

const FIX = path.join(PUB, "..", "test", "fixtures");
const text = (f) => fs.readFileSync(path.join(FIX, f), "utf8");
const json = (f) => JSON.parse(text(f));
const orders = json("orders.json"), account = json("account.json"), positions = json("positions.json"), history = json("account-history.json");
const realRows = json("real-money.json").rows;
const TR = core.TRACKS;
const MINUS = "−";

const has = (html, s, msg) => assert.ok(html.includes(s), `${msg || ""} expected to find ${JSON.stringify(s)} in ${html.length > 400 ? html.slice(0, 400) + "..." : html}`);
const hasNot = (html, s, msg) => assert.ok(!html.includes(s), `${msg || ""} did not expect ${JSON.stringify(s)}`);
const section = (html, attr) => { const i = html.indexOf(attr); assert.ok(i >= 0, "no " + attr); const s = html.lastIndexOf("<section", i); return html.slice(s, html.indexOf("</section>", i)); };
const noSvg = (html) => html.replace(/<svg[\s\S]*?<\/svg>/g, "");
const pill = (strip, key) => { const m = strip.match(new RegExp(`<span class="chk [^"]*" data-check="${key}" data-status="(\\w+)"`)); assert.ok(m, key); return m[1]; };
const statuses = (strip) => Object.fromEntries(["positions", "money", "ledgers"].map((k) => [k, pill(strip, k)]));
const detail = (strip, key) => { const i = strip.indexOf(`data-check-detail="${key}"`); assert.ok(i >= 0, key); const e = strip.indexOf("</section>", i); return strip.slice(i, e); };
const jsonl = (f, fn) => text(f).split("\n").filter(Boolean).map((l) => JSON.parse(l)).map(fn).filter(Boolean).map((r) => JSON.stringify(r)).join("\n") + "\n";
const only = (name, fn) => (n, body) => (n === name ? fn(body) : body);

const L = await load();
const base = L.render("overview");
const strip0 = base.checks;

// ---------------- A17: the checks strip ----------------

test("A17: on the fixtures all three checks are ok with zero differences, and the values are shown", () => {
  assert.deepEqual(statuses(strip0), { positions: "ok", money: "ok", ledgers: "ok" });
  assert.equal(L.state.checks.status, "ok");
  for (const k of ["positions", "money", "ledgers"]) assert.deepEqual(L.state.checks.byKey[k].differences, [], k);
  assert.ok(!/class="chkdiff"/.test(strip0), "no difference is listed");
  // Money: the pots' P&L sum is -2.93 and the account's equity less its base is -2.93, to the cent
  const pots = TR.reduce((a, t) => a + L.state.tracks[t].pnl, 0), acct = Number(account.equity) - history.base_value;
  assert.equal(core.cents(pots), -2.93);
  assert.equal(core.cents(acct), -2.93);
  const m = detail(strip0, "money");
  has(m, `pots sum</span> <b class="num">${ui.usd(pots)}</b>`);
  has(m, `account P&amp;L</span> <b class="num">${ui.usd(acct)}</b>`);
  has(m, `data-value="0" data-unit="usd">+$0.00</b>`);
  has(m, `equity ${ui.money(account.equity)} less base ${ui.money(history.base_value)}`);
  for (const t of TR) has(m, ui.SHORT[t] + " " + ui.usd(L.state.tracks[t].pnl));
  // Positions: what the pots hold equals what the broker holds, symbol by symbol
  const p = detail(strip0, "positions");
  has(p, '<b>QQQ</b> <span class="sub">tracks</span> 1.28125');
  has(p, '<b>ETH/USD</b> <span class="sub">tracks</span> 0.49875');
  assert.equal((p.match(/data-unit="qty">\+0 qty</g) || []).length, 2);
  // Ledgers: per track, the ledger's fills and dollars against the broker's
  const ledgerFills = (f) => text(f).split("\n").filter(Boolean).map((l) => JSON.parse(l)).filter((r) => r.kind === "fill");
  const lg = detail(strip0, "ledgers");
  for (const [t, f] of [["etf", "ledger-etf.jsonl"], ["stock", "ledger-stock.jsonl"], ["crypto", "ledger-crypto.jsonl"]]) {
    const fills = ledgerFills(f), usd = fills.reduce((a, r) => a + r.payload.qty * r.payload.price, 0);
    has(lg, `<li data-track="${t}" data-status="ok"><b>${ui.SHORT[t]}</b> <span class="sub">ledger</span> ${fills.length} fills, ${ui.money(usd)} <span class="sub">broker</span> ${fills.length} fills, ${ui.money(usd)}`);
  }
  // the account base is the broker's own, never typed
  assert.equal(L.state.checks.byKey.money.accountBaseUsd, history.base_value);
  for (const f of ["page.js", "views/checks-strip.js"]) assert.ok(!/100[_,]?000/.test(fs.readFileSync(path.join(PUB, f), "utf8")), f + " types no account base");
});

test("A17: the checks strip is above every view, in the order Positions, Money, Ledgers, and the real strip only on the overview", () => {
  for (const hash of page.VIEWS) {
    const r = L.render(hash);
    assert.deepEqual([...r.checks.matchAll(/data-check="(\w+)" data-status/g)].map((m) => m[1]), ["positions", "money", "ledgers"], hash);
    assert.ok(r.page.startsWith(r.checks.slice(0, 40)), hash + ": the strip comes first");
    assert.equal(r.html.includes("realstrip"), hash === "overview", hash);
  }
});

test("A17: an extra broker position turns Positions red only, with the signed difference", async () => {
  const x = await load({ mutate: only("positions", (b) => JSON.stringify([...JSON.parse(b), { ...positions[0], symbol: "SPY", qty: "3", asset_id: "5a000000-0000-4000-8000-0000000000aa" }])) });
  const s = x.render("overview").checks;
  assert.deepEqual(statuses(s), { positions: "red", money: "ok", ledgers: "ok" });
  const d = x.state.checks.byKey.positions.differences;
  assert.equal(d.length, 1);
  assert.deepEqual([d[0].kind, d[0].symbol, d[0].value, d[0].unit], ["broker_only", "SPY", -3, "qty"]);
  const p = detail(s, "positions");
  has(p, `data-diff="broker_only"><b class="num dn" data-value="-3" data-unit="qty">${MINUS}3 qty</b>`);
  has(p, "<b>SPY</b> tracks 0, broker 3");
  has(s, `Positions <span class="sub">fail: ${MINUS}3 qty SPY</span>`);
  has(s, '<details class="chkmore" data-status="red" open>');
});

test("A17: a position the tracks hold and the broker lacks is +, a wrong quantity is the signed rest", async () => {
  const flat = await load({ mutate: only("positions", (b) => JSON.stringify(JSON.parse(b).filter((p) => p.symbol !== "QQQ"))) });
  const t = detail(flat.render("overview").checks, "positions");
  has(t, 'data-diff="tracks_only"><b class="num dn" data-value="1.28125" data-unit="qty">+1.28125 qty</b>');
  const off = await load({ mutate: only("positions", (b) => JSON.stringify(JSON.parse(b).map((p) => (p.symbol === "ETHUSD" ? { ...p, qty: "0.5" } : p)))) });
  const q = detail(off.render("overview").checks, "positions");
  has(q, 'data-diff="quantity"><b class="num dn" data-value="-0.00125" data-unit="qty">' + MINUS + "0.00125 qty</b>");
});

test("A17: a ledger fill missing in the middle turns Ledgers red only, -1 fill and its dollars", async () => {
  const x = await load({ mutate: only("ledger-crypto", (b) => jsonl("ledger-crypto.jsonl", (r) => (r.kind === "fill" && r.payload.side === "sell" ? null : r))) });
  const s = x.render("overview").checks;
  assert.deepEqual(statuses(s), { positions: "ok", money: "ok", ledgers: "red" });
  const sell = orders.find((o) => o.symbol === "BTC/USD" && o.side === "sell");
  const usd = Number(sell.filled_qty) * Number(sell.filled_avg_price);
  const l = detail(s, "ledgers");
  has(l, `data-diff="missing_in_ledger"><b class="num dn" data-value="-1" data-unit="fills">${MINUS}1 fill</b>`);
  has(l, `<li data-track="crypto" data-status="red">`);
  has(l, `<span class="sub">ledger</span> 2 fills`);
  has(l, `<span class="sub">broker</span> 3 fills`);
  has(l, `data-value="${-Math.round(usd * 100) / 100}" data-unit="usd">${ui.usd(-usd)}</b>`);
  has(s, "Ledgers <span class=\"sub\">fail:");
});

test("A17: a ledger behind the broker says 'behind by N fills since <time UTC>'", async () => {
  const x = await load({ mutate: only("ledger-crypto", (b) => jsonl("ledger-crypto.jsonl", (r) => (r.seq < 8 ? r : null))) });   // cut before the ETH fill (line 8): the ledger is behind
  const s = x.render("overview").checks;
  assert.deepEqual(statuses(s), { positions: "ok", money: "ok", ledgers: "red" });
  const eth = orders.find((o) => o.symbol === "ETH/USD" && o.side === "buy");
  const usd = Number(eth.filled_qty) * Number(eth.filled_avg_price);
  const l = detail(s, "ledgers");
  has(l, `<div class="chkbehind" data-behind="crypto">behind by 1 fill since ${ui.stampUtc(eth.filled_at)}`);
  has(l, `data-diff="behind"><b class="num dn" data-value="-1" data-unit="fills">${MINUS}1 fill</b>`);
  has(l, ui.usd(-usd));
  assert.equal(x.state.checks.byKey.ledgers.rows.find((r) => r.track === "crypto").behind.since, eth.filled_at);
});

test("the daily ETF run's fill waits for its next run when the page has the schedule (architecture.json), and is red without it", async () => {
  // the ETF ledger cut after the order record of 2026-12-11 14:35:02Z: the broker filled it at 14:35:04Z, the run has not written it yet
  const cut = only("ledger-etf", () => jsonl("ledger-etf.jsonl", (r) => (r.ts_utc < "2026-12-11T14:35:03" ? r : null)));
  const x = await load({ mutate: cut, t0: Date.parse("2026-12-11T20:00:00Z") });
  assert.equal(x.state.checks.byKey.ledgers.status, "red", "no schedule read: the ten minutes of any fill");
  const ARCH = JSON.parse(text("../../public/architecture.json"));
  const now = x.clock.now();
  const st = page.assemble(x.poller.all(), limits, now, { architecture: { data: ARCH, fetchedAt: now } });
  const row = st.checks.byKey.ledgers.rows.find((r) => r.track === "etf");
  assert.deepEqual([st.checks.byKey.ledgers.status, row.waiting.count, row.waiting.why, row.waiting.until], ["wait", 1, "daily_run", "2026-12-12T02:15:00.000Z"]);
  const later = page.assemble(x.poller.all(), limits, Date.parse("2026-12-12T02:16:00Z"), { architecture: { data: ARCH, fetchedAt: now } });
  assert.deepEqual(later.checks.byKey.ledgers.differences.map((d) => [d.kind, d.track, d.value]), [["behind", "etf", -1]]);
});

test("A17: a ledger fill the broker lacks is +1 fill; a changed fill price is the signed dollar difference", async () => {
  const extra = await load({ mutate: only("orders", (b) => JSON.stringify(JSON.parse(b).filter((o) => o.symbol !== "ETH/USD"))) });
  has(detail(extra.render("overview").checks, "ledgers"), 'data-diff="missing_at_broker"><b class="num dn" data-value="1" data-unit="fills">+1 fill</b>');
  const px = await load({ mutate: only("ledger-stock", (b) => jsonl("ledger-stock.jsonl", (r) => (r.kind === "fill" && r.payload.symbol === "DAL" && r.payload.side === "sell" ? { ...r, payload: { ...r.payload, price: 47.0 } } : r))) });
  const s = px.render("overview").checks;
  assert.equal(statuses(s).ledgers, "red");
  const leg = orders.find((o) => o.symbol === "DAL").legs.find((l) => l.status === "filled");
  const diff = Math.round((5 * 47.0 - Number(leg.filled_qty) * Number(leg.filled_avg_price)) * 100) / 100;
  assert.equal(diff, -4.75);
  const l = detail(s, "ledgers");
  has(l, `data-diff="mismatch"><b class="num dn" data-value="-4.75" data-unit="usd">${MINUS}$4.75</b>`);
  has(l, "ledger 5 at 47.00, broker 5 at 47.95");
});

test("A17: a stray filled order no track owns turns Money red and is listed with its order", async () => {
  const stray = { ...orders[0], id: "f0000000-0000-4000-8000-000000000098", client_order_id: "manual-order-by-hand", symbol: "IWM", side: "buy", qty: "2", filled_qty: "2", filled_avg_price: "200", notional: null,
                  submitted_at: "2026-12-12T16:00:00Z", filled_at: "2026-12-12T16:00:01Z" };
  const x = await load({ extraOrders: [stray] });
  const s = x.render("overview").checks;
  assert.equal(statuses(s).money, "red");
  const m = detail(s, "money");
  has(m, `data-diff="unplaced_order"><b class="num dn" data-value="400" data-unit="usd">+$400.00</b>`);
  has(m, `<li data-unplaced="${stray.id}"><b>IWM</b> BUY 2 at 200.00`);
  has(m, "client_order_id <code>manual-order-by-hand</code>");
  assert.equal(x.state.checks.byKey.money.unplaced.length, 1);
});

test("A17: money off by cents is red with the signed cents, in dollars and cents", async () => {
  const x = await load({ mutate: only("account", (b) => JSON.stringify({ ...JSON.parse(b), equity: "99997.00" })) });
  const s = x.render("overview").checks;
  assert.deepEqual(statuses(s), { positions: "ok", money: "red", ledgers: "ok" });
  const m = detail(s, "money");
  const pots = TR.reduce((a, t) => a + x.state.tracks[t].pnl, 0);
  assert.equal(core.cents(pots - (99997.00 - 100000)), 0.07);
  has(m, `data-diff="money"><b class="num dn" data-value="0.07" data-unit="usd">+$0.07</b>`);
  has(m, `pots' P&amp;L ${ui.usd(pots)} against the account's ${ui.usd(-3)}`);
  has(m, `difference, pots less account</span> <b class="num dn" data-value="0.07" data-unit="usd">+$0.07</b>`);
  has(s, `Money <span class="sub">fail: +$0.07</span>`);
  has(m, 'allowance for cent rounding $0.03');
  // under half a cent is not a difference
  const ok = await load({ mutate: only("account", (b) => JSON.stringify({ ...JSON.parse(b), equity: "99997.074" })) });
  assert.equal(statuses(ok.render("overview").checks).money, "ok");
});

test("A17: a missing input is unknown with its reason and route: not green, not red", async () => {
  const noHist = await load({ fail: { history: 502 } });
  let s = noHist.render("overview").checks;
  assert.deepEqual(statuses(s), { positions: "ok", money: "unknown", ledgers: "ok" });
  has(s, '<span class="chk none" data-check="money" data-status="unknown"');
  has(detail(s, "money"), "/api/account-history answered: HTTP 502");
  has(detail(s, "money"), "neither passed nor failed");
  hasNot(detail(s, "money"), "pots sum");
  has(s, '<details class="chkmore" data-status="unknown" open>');
  // the route answers but has no base_value: the base is never guessed
  const noBase = await load({ mutate: only("history", (b) => { const h = JSON.parse(b); delete h.base_value; return JSON.stringify(h); }) });
  s = noBase.render("overview").checks;
  assert.equal(statuses(s).money, "unknown");
  has(detail(s, "money"), "/api/account-history has no base_value");
  assert.equal(noBase.state.checks.byKey.money.accountBaseUsd, null);
  // a ledger that failed: Ledgers unknown, naming its route
  const noLedger = await load({ fail: { "ledger-stock": 502 } });
  s = noLedger.render("overview").checks;
  assert.deepEqual(statuses(s), { positions: "unknown", money: "unknown", ledgers: "unknown" });
  has(detail(s, "ledgers"), "/api/ledger/stock answered: HTTP 502");
  has(detail(s, "ledgers"), '<li data-track="stock" data-status="unknown"><b>Stock</b> <span class="sub">ledger not loaded</span></li>');
  // everything failed or not yet read: three unknowns, never an ok
  const none = page.assemble({}, limits, T0);
  const sN = VIEWS["checks-strip"].render(none);
  assert.deepEqual(statuses(sN), { positions: "unknown", money: "unknown", ledgers: "unknown" });
  assert.ok(!sN.includes('data-status="ok"') && !sN.includes('data-status="red"'));
});

test("A17: a difference found while another input is missing stays red", async () => {
  const x = await load({ fail: { history: 502 }, mutate: only("positions", (b) => JSON.stringify([...JSON.parse(b), { ...positions[0], symbol: "SPY", qty: "3" }])) });
  assert.deepEqual(statuses(x.render("overview").checks), { positions: "red", money: "unknown", ledgers: "ok" });
});

test("A17: the engine's own reconcile record is shown as the ledger's statement, not as this page's check", () => {
  const l = detail(strip0, "ledgers");
  const rec = text("ledger-etf.jsonl").split("\n").filter(Boolean).map((r) => JSON.parse(r)).filter((r) => r.kind === "reconcile").at(-1);
  assert.equal(rec.payload.ok, false);
  has(l, `<div class="chkengine" data-engine-reconcile="etf"><span class="sub">The ledger's own reconcile record (${ui.stampUtc(rec.ts_utc)}), the engine's statement, not this page's check:</span> <b>not ok</b>`);
  assert.equal(statuses(strip0).ledgers, "ok", "it does not change the check");
  assert.ok(!detail(strip0, "ledgers").includes('data-engine-reconcile="stock"'));
});

test("A17: the age of each input, the oldest decides, and a failed input names its route", async () => {
  for (const [key, routes] of [["positions", ["live", "orders"]], ["money", ["live", "orders", "fees", "bars", "account-history"]], ["ledgers", ["orders", "ledger/etf", "ledger/stock", "ledger/crypto"]]]) {
    const d = detail(strip0, key);
    for (const r of routes) has(d, `<code>/api/${r}</code> fetched ${ui.timeUtc(T0)}, 5 s ago, <b>live</b>`, key);
    has(d, `oldest input fetched ${ui.stampUtc(T0)}, 5 s ago`);
  }
  // time moves on: 130 s later the inputs are stale, and the oldest decides the pill
  const old = await load({ ageMs: 130000 });
  const s = old.render("overview").checks;
  has(detail(s, "positions"), "fetched " + ui.timeUtc(T0) + ", 2 min ago, <b>stale</b>");
  has(s, 'data-check="positions" data-status="ok" data-fresh="stale"');
  has(s, "pass, an input is stale");
  // a failed read names its route in every check that uses it
  const F = await load({ fail: { fees: 502 } });
  const f = F.render("overview").checks;
  for (const k of ["positions", "money"]) {
    has(detail(f, k), '<li data-input="fees" data-fresh="failed"><code>/api/fees</code>');
    has(detail(f, k), "/api/fees answered: HTTP 502");
  }
  hasNot(detail(f, "ledgers"), "/api/fees");
});

test("A17: a pot worked out without an input it needs is unknown, never a false red (no fee rows, no ledger, no price)", async () => {
  // no fee rows: the pots' quantities and P&L would differ from the broker for that reason alone
  const F = await load({ fail: { fees: 502 } });
  assert.deepEqual(statuses(F.render("overview").checks), { positions: "unknown", money: "unknown", ledgers: "ok" });
  // no ledger of one track: that pot is not whole, the ledgers check names the route
  const G = await load({ fail: { "ledger-stock": 502 } });
  assert.deepEqual(statuses(G.render("overview").checks), { positions: "unknown", money: "unknown", ledgers: "unknown" });
  for (const k of ["positions", "money", "ledgers"]) has(detail(G.render("overview").checks, k), "/api/ledger/stock answered: HTTP 502");
});

test("A17: the strip is compact when all ok (a closed details) and open when not; the pills carry words, not only colour", () => {
  has(strip0, '<details class="chkmore" data-status="ok"><summary>All three checks pass');
  for (const [k, w] of [["positions", "Positions"], ["money", "Money"], ["ledgers", "Ledgers"]]) has(strip0, `${w} <span class="sub">pass</span>`);
  assert.ok(!/is-grey/.test(strip0));
});

test("A17: every value from data is escaped in the strip", async () => {
  const evil = "<img src=x onerror=alert(1)>";
  const x = await load({ mutate: only("positions", (b) => JSON.stringify([...JSON.parse(b), { ...positions[0], symbol: evil, qty: "1" }])), extraOrders: [{ ...orders[0], id: "f0000000-0000-4000-8000-000000000097", client_order_id: evil, symbol: "IWM" }] });
  const s = x.render("overview").checks;
  hasNot(s, "<img");
  has(s, "&lt;img src=x onerror=alert(1)&gt;");
  assert.equal(statuses(s).positions, "red");
});

// ---------------- A18: the real-money strip and #real ----------------

const newest = (l4) => realRows.filter((r) => r.last4 === l4).sort((a, b) => (a.as_of_utc < b.as_of_utc ? 1 : -1));
const NOWMS = T0 + 5000;
const hoursOld = (r) => (NOWMS - Date.parse(r.as_of_utc)) / 3600000;
const R = L.render("real");

test("A18: #real shows each account's last copy: label and last four only, total, cash, equity, crypto, positions, time and age", () => {
  const html = R.html;
  assert.equal(R.def.name, "real");
  assert.equal(R.def.badge, "Real money");
  assert.equal((html.match(/<section class="card racct/g) || []).length, 2);
  for (const l4 of ["0000", "1111"]) {
    const r = newest(l4)[0], card = section(html, `data-account="${l4}"`);
    has(card, `${r.account_label} ····${l4}</h2>`);
    has(card, `<span class="mid num" data-field="total_value">${ui.money(r.total_value)}</span>`);
    has(card, `data-field="cash"><span class="sub">Cash</span><span class="num">${ui.money(r.cash)}</span>`);
    has(card, `data-field="equity_value"><span class="sub">Equity value</span><span class="num">${ui.money(r.equity_value)}</span>`);
    has(card, `data-field="crypto_value"><span class="sub">Crypto value</span><span class="num">${ui.money(r.crypto_value)}</span>`);
    for (const p of r.positions) has(card, `<li data-symbol="${p.symbol}"><b>${p.symbol}</b><span class="num">${ui.qty(p.quantity)}</span><span class="num">${ui.money(p.value)}</span></li>`);
    has(card, `copied <time datetime="${r.as_of_utc}">${ui.stampUtc(r.as_of_utc)}</time>, ${hoursOld(r).toFixed(1)} h ago`);
  }
  // the fresh copy (2 h) is not stale, the old one (40 h) is, and the page says so
  has(section(html, 'data-account="0000"'), 'data-stale="0"');
  const old = section(html, 'data-account="1111"');
  has(old, 'data-stale="1"');
  has(old, '<span class="kd REFUSED stale" data-stale="1">stale</span> <span class="sub">older than 36 h</span>');
  hasNot(section(html, 'data-account="0000"'), 'class="kd REFUSED stale"');
  has(html, 'data-real-state="stale"');
  assert.deepEqual(L.state.real.accounts.map((a) => [a.last4, a.stale]), [["0000", false], ["1111", true]]);
  // each copy carries its stamp (the fetched time and live)
  has(section(html, 'data-account="0000"'), `data-fetched="${new Date(T0).toISOString()}"`);
});

test("A18: the short history of the last copies, newest first, with the signed change between copies", () => {
  for (const l4 of ["0000", "1111"]) {
    const rows = newest(l4), card = section(R.html, `data-account="${l4}"`);
    has(card, `data-history="${rows.length}"`);
    rows.forEach((r, i) => {
      const li = card.slice(card.indexOf(`<li data-copy="${r.as_of_utc}">`));
      has(li, `<span class="sub">${ui.stampUtc(r.as_of_utc)}</span><span class="num">${ui.money(r.total_value)}</span>`);
      if (i + 1 < rows.length) has(li.slice(0, li.indexOf("</li>")), ui.signed(r.total_value - rows[i + 1].total_value));
      else has(li.slice(0, li.indexOf("</li>")), "first copy on record");
    });
  }
  has(section(R.html, 'data-account="0000"'), `${MINUS}$10.25`);
  has(section(R.html, 'data-account="0000"'), "+$50.50");
});

test("A18: three empty real-money track slots, named, marked not live, with no number", () => {
  const slots = section(R.html, 'data-slots="3"');
  assert.equal((slots.match(/class="card slot"/g) || []).length, 3);
  for (const [i, t] of ["etf", "stock", "crypto"].entries()) {
    const s = slots.slice(slots.indexOf(`data-slot="${t}"`));
    has(s, ui.NAME[t]);
    assert.equal(L.state.real.slots[i].name, ui.NAME[t]);
    has(s.slice(0, s.indexOf("</div>")), "not live");
  }
  const words = noSvg(slots).replace(/<[^>]*>/g, " ");
  assert.ok(!/[$\d]/.test(words), "a slot holds no number: " + words);
  // with no account at all the three slots are still there
  assert.equal(page.assemble({}, limits, T0).real.slots.length, 3);
});

test("A18: the real-money strip on the overview shows each account's total and the copy's age, stale marked", () => {
  const strip = section(L.render("overview").html, "realstrip");
  for (const l4 of ["0000", "1111"]) {
    const r = newest(l4)[0], row = strip.slice(strip.indexOf(`data-account="${l4}"`));
    has(row, `${r.account_label} ····${l4}`);
    has(row, `<span class="num">${ui.money(r.total_value)}</span><span class="sub">copied ${hoursOld(r).toFixed(1)} h ago</span>`);
  }
  assert.equal((strip.match(/class="kd REFUSED stale"/g) || []).length, 1);
  has(strip, 'href="#real"');
});

test("A18: 35.9 hours is not stale and 36 hours is stale, by a clock argument", () => {
  const panels = L.poller.all(), copy = Date.parse(newest("0000")[0].as_of_utc);
  const at = (h) => page.assemble(panels, limits, copy + h * 3600000);
  const young = at(35.9), edge = at(36);
  assert.equal(young.real.accounts.find((a) => a.last4 === "0000").stale, false);
  assert.equal(edge.real.accounts.find((a) => a.last4 === "0000").stale, true);
  assert.equal(core.REAL_STALE_HOURS, 36);
  const html = (st) => section(page.renderView(VIEWS, "real", st).html, 'data-account="0000"');
  has(html(young), 'data-stale="0"');
  hasNot(html(young), "kd REFUSED stale");
  has(html(young), "35.9 h ago");
  has(html(edge), 'data-stale="1"');
  has(html(edge), "kd REFUSED stale");
  has(html(edge), "36.0 h ago");
  // the strip says the same
  const strip = (st) => section(page.renderView(VIEWS, "overview", st).html, 'realstrip');
  assert.ok(!strip(young).includes('data-account="0000" data-stale="1"'));
  has(strip(edge), 'data-account="0000" data-stale="1"');
});

test("A18: no row yet reads No record yet, with the three slots, in both places", async () => {
  const E = await load({ db: { rows: [] } });
  assert.deepEqual(E.state.real.accounts, []);
  assert.equal(E.state.real.empty, true);
  const v = E.render("real").html;
  has(v, 'data-accounts="0"');
  has(v, `<p>${ui.none()}</p><div class="sub">Shows after the first daily copy</div>`);
  has(v, 'data-real-state="empty"');
  assert.equal((v.match(/class="card slot"/g) || []).length, 3);
  assert.ok(!/\$\d/.test(v), "no money figure");
  const strip = section(E.render("overview").html, "realstrip");
  has(strip, ui.NONE);
  assert.ok(!/\$\d/.test(strip));
  hasNot(strip, "stale");
});

for (const [name, db, status, msg] of [
  ["503 database not bound", "none", "HTTP 503", "database not bound"],
  ["502 database failed", { throws: true }, "HTTP 502", "database failed"],
  ["500 malformed row", { results: [{ as_of_utc: "not a time", last4: "1" }] }, "HTTP 500", "malformed row"],
]) {
  test(`A18: a failed read (${name}) greys the panel, names /api/real, shows no zero`, async () => {
    const E = await load({ db });
    for (const hash of ["real", "overview"]) {
      const html = E.render(hash).html;
      const card = hash === "real" ? section(html, 'data-panels="real"') : section(html, "realstrip");
      has(card, "is-grey");
      has(card, 'data-fresh="failed"');
      has(card, "No answer from <code>/api/real</code>");
      has(card, status);
      has(card, msg);
      has(card, ui.NONE);
      assert.ok(!/\$\d/.test(card), hash + ": no money figure for a failed read");
      assert.ok(!/log ?in|sign ?in/i.test(card));
    }
    assert.equal(E.state.panels.real.error.status, Number(status.slice(5)));
    assert.equal(E.state.real.empty, true);
    has(E.render("real").html, 'data-real-state="failed"');
    has(E.render("real").html, "no answer from <code>/api/real</code>");
    assert.equal((E.render("real").html.match(/class="card slot"/g) || []).length, 3, "the slots stay");
    // only this panel greys: the other cards and the checks strip are untouched
    assert.deepEqual(statuses(E.render("overview").checks), { positions: "ok", money: "ok", ledgers: "ok" });
    assert.ok(!E.render("overview").html.replace(section(E.render("overview").html, "realstrip"), "").includes("/api/real"));
  });
}

test("A18: only the last four digits of an account ever appear: a long number in a label is cut, last4 is never widened", async () => {
  const planted = "123456789012";
  const rows = realRows.map((r) => (r.last4 === "0000" ? { ...r, account_label: "Individual " + planted } : r));
  const E = await load({ db: { rows } });
  for (const html of [E.render("real").html, section(E.render("overview").html, "realstrip")]) {
    const t = noSvg(html);
    hasNot(t, planted);
    hasNot(t, "56789012");
    has(t, "Individual ····9012 ····0000");
    assert.ok(!/\d{5,}/.test(t), "no run of five digits anywhere: " + (t.match(/\d{5,}/) || [])[0]);
  }
  // the view itself prints no more of last4 than it is given
  const mk = (last4, label = "Roth") => ({ real: core.realView({ accounts: [{ account_label: label, last4, as_of_utc: "2026-12-12T21:30:00Z", total_value: 5, cash: 5, equity_value: 0, crypto_value: 0, positions: [] }] }, T0),
    raw: { real: null }, panels: L.state.panels, now: T0 });
  for (const [given, shown] of [["12", "····12"], ["1234", "····1234"], ["1234567890", "····7890"], [undefined, "····"], ["ab12", "····12"]]) {
    for (const html of [VIEWS.real.render(mk(given)), VIEWS["real-strip"].render(mk(given))]) {
      const t = noSvg(html);
      has(t, "Roth " + shown + "<");
      assert.ok(!/\d{5,}/.test(t), String(given));
      hasNot(t, "1234567890");
    }
  }
  // the page's source does not take the number from anywhere else: the answer carries last4 only
  assert.ok(!/account_number|accountNumber/.test(fs.readFileSync(path.join(PUB, "views", "real.js"), "utf8").replace(/\/\*[\s\S]*?\*\//, "")));
});

test("A18: every value from the answer is escaped on #real and its strip", async () => {
  const evil = "<script>alert(1)</script>";
  const rows = realRows.map((r) => (r.last4 === "0000" ? { ...r, account_label: evil, positions: [{ symbol: evil, quantity: 1, value: 2 }] } : r));
  const E = await load({ db: { rows } });
  for (const html of [E.render("real").html, E.render("overview").html]) {
    hasNot(html, "<script>");
    has(html, "&lt;script&gt;alert(1)&lt;/script&gt;");
  }
});

test("A18: the dev server and the harness give the DB binding from the fixture; the port map names the board", () => {
  const port = json("../../../design/handoff/2026-12-14/port.json");
  assert.ok(Array.isArray(port.boards.Real) && port.boards.Real.includes("cockpit/public/views/real.js") && port.boards.Real.includes("cockpit/public/views/real-strip.js"));
  for (const f of port.boards.Real) assert.ok(fs.existsSync(path.join(PUB, "..", "..", f)), f);
  const serve = fs.readFileSync(path.join(PUB, "..", "test", "serve-fixtures.mjs"), "utf8");
  has(serve, "fixtureEnv");
});
