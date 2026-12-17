// Spec 41, chunk 41.3 (A8): cockpit/public/poller.js, run with a fake fetch and a fake clock. No real timer, no network.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";
import path from "node:path";

const here = path.dirname(fileURLToPath(import.meta.url));
const FIX = path.join(here, "fixtures");
const PUB = path.join(here, "..", "public");
const require = createRequire(import.meta.url);
const { createPoller, PANELS, PAGE } = require(path.join(PUB, "poller.js"));
const { ROUTES } = await import(pathToFileURL(path.join(here, "..", "src", "routes.js")).href);
const text = (f) => fs.readFileSync(path.join(FIX, f), "utf8");
const json = (f) => JSON.parse(text(f));
const orders = json("orders.json");
const flush = async () => { for (let i = 0; i < 6; i++) await new Promise((r) => setImmediate(r)); };

class Clock {
  constructor(t0 = Date.parse("2026-12-12T12:00:00Z")) { this.t = t0; this.timers = []; this.seq = 0; }
  now = () => this.t;
  setTimeout = (fn, ms) => { const id = ++this.seq; this.timers.push({ id, at: this.t + ms, fn }); return id; };
  clearTimeout = (id) => { this.timers = this.timers.filter((x) => x.id !== id); };
  async advance(ms) {
    const end = this.t + ms;
    await flush();
    for (;;) {
      const due = this.timers.filter((x) => x.at <= end).sort((a, b) => a.at - b.at || a.id - b.id)[0];
      if (!due) break;
      this.timers = this.timers.filter((x) => x !== due);
      this.t = Math.max(this.t, due.at);
      due.fn();
      await flush();
    }
    this.t = end;
    await flush();
  }
}
const ok = (body) => ({ ok: true, status: 200, text: async () => (typeof body === "string" ? body : JSON.stringify(body)) });
const bad = (status, body = { error: "upstream failed", route: "x" }) => ({ ok: false, status, text: async () => JSON.stringify(body) });

// A fake Worker: answers each route from the fixtures. `mode(path)` can be overridden to fail or hang one route.
function fakeWorker(over = {}) {
  const calls = [];
  const fn = (url) => {
    calls.push(url);
    const u = new URL(url, "http://x");
    if (over[u.pathname]) return over[u.pathname](u);
    const p = u.pathname;
    if (p === "/api/live") return ok({ account: json("account.json"), positions: json("positions.json"), openOrders: json("orders-open.json"), clock: json("clock.json") });
    if (p === "/api/orders") return ok(orders);
    if (p === "/api/fees") return ok(json("fees.json"));
    if (p === "/api/account-history") return ok(json("account-history.json"));
    if (p === "/api/bars") return ok({ stock: json("bars-stock.json"), crypto: json("bars-crypto.json") });
    if (p === "/api/bars-intraday") return ok({ stock: json("bars-intraday-stock.json"), crypto: json("bars-intraday-crypto.json") });
    if (p.startsWith("/api/ledger/")) return ok(text(`ledger-${p.split("/").pop()}.jsonl`));
    if (p === "/api/loop-decisions") return ok(text("loop-decisions.jsonl"));
    if (p === "/api/stop-flag") return ok({ set: false });
    if (p === "/api/health") return ok({ commit: "abc", time: "2026-12-12T12:00:00Z" });
    if (p === "/api/real") return bad(501, { error: "not implemented yet", route: "real" });
    return bad(404);
  };
  fn.calls = calls;
  return fn;
}
const hang = () => new Promise(() => {});
function make(over = {}, extra = {}) {
  const clock = new Clock(), worker = fakeWorker(over), changes = [];
  const p = createPoller({ fetch: worker, now: clock.now, setTimeout: clock.setTimeout, clearTimeout: clock.clearTimeout, onChange: (n, v) => changes.push([clock.t, n, v.freshness]), ...extra });
  return { clock, worker, p, changes };
}

test("the panel table matches the route table of the Worker: names, paths and pollSec", () => {
  const byName = Object.fromEntries(ROUTES.map((r) => [r.name, r]));
  assert.deepEqual(PANELS.map((x) => x.name).sort(), ROUTES.map((r) => r.name).sort());
  for (const x of PANELS) {
    assert.equal(x.path, byName[x.name].path, x.name);
    assert.equal(x.pollSec, byName[x.name].pollSec, x.name);
  }
  assert.deepEqual(PAGE, { orders: 500, fees: 100 }, "the page sizes of the route table");
});

test("poller.js is pure logic: no fetch, no real timer, no clock, no DOM", () => {
  const src = fs.readFileSync(path.join(PUB, "poller.js"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*$/gm, "");
  for (const bad of ["XMLHttpRequest", "Date.now", "new Date()", "document.", "window.", "setInterval", "localStorage"]) assert.ok(!src.includes(bad), bad);
  assert.ok(!/[^.\w]fetch\(/.test(src), "fetch is only ever deps.fetch");
  assert.ok(!/[^.\w]setTimeout\(/.test(src), "setTimeout is only ever deps.setTimeout");
  assert.equal((src.match(/require\(/g) || []).length, 1, "the one require is core.js in the Node branch");
});

test("two ways of loading: a Node module, and a browser script after core.js", () => {
  const sandbox = { Intl };
  sandbox.self = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(fs.readFileSync(path.join(PUB, "core.js"), "utf8"), sandbox);
  vm.runInContext(fs.readFileSync(path.join(PUB, "poller.js"), "utf8"), sandbox);
  assert.equal(typeof sandbox.CockpitPoller.createPoller, "function");
  assert.deepEqual(Object.keys(sandbox.CockpitPoller).sort(), Object.keys(require(path.join(PUB, "poller.js"))).sort());
  assert.deepEqual(Object.keys(sandbox).filter((k) => !["Intl", "self", "CockpitCore", "CockpitPoller"].includes(k)), []);
});

test("start reads every panel; each panel keeps its data, fetch time and freshness", async () => {
  const { clock, p, worker } = make();
  p.setParams("bars", { symbols: "SPY,QQQ,BTC/USD", from: "2026-12-10" });
  p.start();
  await clock.advance(1);
  const all = p.all();
  assert.deepEqual(Object.keys(all).sort(), PANELS.map((x) => x.name).sort());
  for (const n of ["live", "orders", "fees", "account-history", "bars", "ledger-etf", "ledger-stock", "ledger-crypto", "loop-decisions", "stop-flag", "health"]) {
    const v = all[n];
    assert.equal(v.hasData, true, n);
    assert.equal(v.freshness, "live", n);
    assert.equal(v.grey, false, n);
    assert.equal(v.error, null, n);
    assert.equal(v.fetchedAt, clock.t - 1 + 0, n);
    assert.equal(v.fetchedAtIso, "2026-12-12T12:00:00.000Z", n);
  }
  assert.equal(all.live.data.account.equity, "99997.07");
  assert.equal(all.orders.data.length, 8);
  assert.equal(all["ledger-stock"].data.length, 12, "ledger lines parsed to records");
  assert.equal(all["ledger-stock"].meta.lastRecordAt, JSON.parse(text("ledger-stock.jsonl").trim().split("\n").at(-1)).ts_utc, "the time of the ledger's last line");
  assert.equal(all["loop-decisions"].data.length, 2);
  assert.equal(all.real.error.status, 501);
  assert.equal(all.real.hasData, false);
  assert.ok(worker.calls.includes("/api/bars?symbols=SPY%2CQQQ%2CBTC%2FUSD&from=2026-12-10"), worker.calls.join(" "));
  p.stop();
});

test("each route is polled at its own interval; real and health are read once", async () => {
  const { clock, p, worker } = make();
  p.setParams("bars", { symbols: "SPY", from: "2026-12-10" });
  p.start();
  await clock.advance(1);
  const count = (path) => worker.calls.filter((c) => c.split("?")[0] === path).length;
  assert.equal(count("/api/live"), 1);
  await clock.advance(31 * 1000);
  assert.deepEqual([count("/api/live"), count("/api/orders"), count("/api/stop-flag"), count("/api/fees")], [2, 2, 1, 1], "after 31 s: the 30 s routes");
  await clock.advance(30 * 1000);
  assert.deepEqual([count("/api/stop-flag"), count("/api/ledger/etf")], [2, 2], "after 61 s: the 60 s routes");
  await clock.advance(300 * 1000);
  assert.ok(count("/api/fees") === 2 && count("/api/bars") === 2 && count("/api/loop-decisions") === 2 && count("/api/account-history") === 2, "the 5 min routes");
  assert.equal(count("/api/health"), 1);
  assert.equal(count("/api/real"), 1);
  p.stop();
});

test("the live interval is the page's choice: 15, 30 or 60, default 30; nothing else", async () => {
  const { clock, p, worker } = make();
  assert.equal(p.getLiveSec(), 30);
  assert.throws(() => p.setLiveSec(20), /15, 30, 60/);
  assert.throws(() => createPoller({ fetch() {}, now() {}, setTimeout() {}, clearTimeout() {}, liveSec: 45 }), /liveSec/);
  assert.throws(() => createPoller({}), /deps\.fetch/);
  p.start();
  await clock.advance(1);
  p.setLiveSec(15);
  await clock.advance(15 * 1000);
  const live = () => worker.calls.filter((c) => c === "/api/live").length;
  assert.equal(live(), 2, "the next read of a live panel moved to 15 s");
  assert.equal(worker.calls.filter((c) => c === "/api/stop-flag").length, 1, "a fixed route is not moved");
  p.setLiveSec(60);
  await clock.advance(59 * 1000);
  assert.equal(live(), 2);
  await clock.advance(1000);
  assert.equal(live(), 3);
  p.stop();
});

// ---------------- A8 ----------------
test("A8: with a fetch that stops answering, every panel is stale within 60 seconds", async () => {
  let dead = false;
  // a fetch that answers until `dead`, then never settles
  const real = fakeWorker();
  const clock2 = new Clock();
  const changes2 = [];
  const q = createPoller({ fetch: (u) => (dead ? hang() : real(u)), now: clock2.now, setTimeout: clock2.setTimeout, clearTimeout: clock2.clearTimeout, onChange: (n, v) => changes2.push([clock2.t - t0, n, v.freshness]) });
  const t0 = clock2.t;
  q.setParams("bars", { symbols: "SPY", from: "2026-12-10" });
  q.start();
  await clock2.advance(1000);
  for (const v of Object.values(q.all())) if (v.hasData) assert.equal(v.freshness, "live", v.name);
  dead = true;
  await clock2.advance(58 * 1000);               // 59 s after the first read: the polls at 30 s hang
  for (const v of Object.values(q.all())) if (v.hasData) assert.equal(v.freshness, "live", `${v.name} is live at 59 s`);
  await clock2.advance(1000 + 1);                // 60 s after the first read
  const all = q.all();
  for (const v of Object.values(all)) {
    assert.equal(v.freshness, "stale", `${v.name} stale at 60 s`);
    assert.equal(v.grey, true, v.name);
  }
  // and the page was told, panel by panel, without waiting for any read to end
  const told = new Set(changes2.filter(([, , f]) => f === "stale").map(([, n]) => n));
  assert.deepEqual([...told].sort(), PANELS.map((x) => x.name).sort());
  for (const [at, , f] of changes2) if (f === "stale") assert.ok(at <= 60 * 1000 + 1001, `told at ${at}`);
  assert.ok(Object.values(all).filter((v) => v.hasData).every((v) => v.data !== null), "the last good data is kept");
  // a hung read ends in a timeout, which is recorded, and the next read is tried
  await clock2.advance(30 * 1000);
  assert.equal(q.get("live").error.kind, "timeout");
  assert.ok(q.get("live").data.account, "the old data is still there");
  // 5 minutes after the last good read: dead
  await clock2.advance(5 * 60 * 1000);
  assert.equal(q.get("live").freshness, "dead");
  q.stop();
});

test("A8: a first read that never answers marks its panel stale at 60 s counted from the start", async () => {
  const { clock, p } = make({ "/api/live": hang });
  p.start();
  await clock.advance(59 * 1000);
  assert.equal(p.get("live").freshness, "live", "no data yet, but not old yet");
  assert.equal(p.get("live").hasData, false);
  await clock.advance(1000);
  assert.equal(p.get("live").freshness, "stale");
  assert.equal(p.get("live").grey, true);
  assert.equal(p.get("health").freshness, "stale", "a panel read once at the start is 60 s old too");
  p.stop();
});

test("a failed or hanging read greys only its own panel and keeps its old data", async () => {
  let mode = "ok";
  const { clock, p } = make({ "/api/live": (u) => (mode === "500" ? bad(500) : mode === "html" ? ok("<html>") : mode === "throw" ? Promise.reject(new Error("boom")) : fakeWorker()("/api/live")) });
  p.start();
  await clock.advance(1);
  const good = p.get("live").data;
  for (const m of ["500", "html", "throw"]) {
    mode = m;
    await clock.advance(30 * 1000);
    const v = p.get("live");
    assert.deepEqual(v.data, good, `${m}: old data kept`);
    assert.equal(v.grey, true, m);
    assert.equal(v.error.kind, { 500: "http", html: "parse", throw: "network" }[m]);
    assert.equal(p.get("orders").grey, false, `${m}: another panel is not greyed`);
    assert.equal(p.get("ledger-etf").error, null);
  }
  assert.equal(p.get("live").error.status, null);
  mode = "500"; await clock.advance(30 * 1000);
  assert.equal(p.get("live").error.status, 500);
  assert.match(p.get("live").error.message, /HTTP 500: upstream failed/);
  mode = "ok";
  await clock.advance(30 * 1000);
  assert.equal(p.get("live").error, null, "it recovers by itself");
  assert.equal(p.get("live").grey, false);
  p.stop();
});

test("a read that never answers times out (default 20 s), is aborted, and the panel is tried again", async () => {
  let aborted = 0, n = 0;
  class AC { constructor() { this.signal = {}; } abort() { aborted++; } }
  const clock = new Clock();
  const p = createPoller({
    fetch: (u, init) => { if (u === "/api/stop-flag") { n++; return n === 1 ? Promise.resolve(ok({ set: false })) : hang(); } return Promise.resolve(ok({})); },
    now: clock.now, setTimeout: clock.setTimeout, clearTimeout: clock.clearTimeout, AbortController: AC, panels: [{ name: "stop-flag", path: "/api/stop-flag", pollSec: 60, kind: "json" }],
  });
  p.start();
  await clock.advance(1);
  await clock.advance(60 * 1000);                 // second read starts at 60 s and hangs
  assert.equal(p.get("stop-flag").inFlight, true);
  await clock.advance(20 * 1000);
  assert.equal(aborted, 1);
  assert.equal(p.get("stop-flag").inFlight, false);
  assert.equal(p.get("stop-flag").error.kind, "timeout");
  await clock.advance(60 * 1000);
  assert.equal(n, 3, "tried again after the interval");
  p.stop();
});

test("a body that never arrives is also a timeout", async () => {
  const { clock, p } = make({ "/api/health": () => Promise.resolve({ ok: true, status: 200, text: hang }) });
  p.start();
  await clock.advance(20 * 1000);
  assert.equal(p.get("health").error.kind, "timeout");
  p.stop();
});

test("stop ends every timer: nothing is read again", async () => {
  const { clock, p, worker } = make();
  p.start();
  await clock.advance(1);
  p.stop();
  const n = worker.calls.length;
  await clock.advance(20 * 60 * 1000);
  assert.equal(worker.calls.length, n);
  assert.equal(clock.timers.length, 0);
});

test("bars wait until the page says which symbols; a changed query is read at once", async () => {
  const { clock, p, worker } = make();
  p.start();
  await clock.advance(1);
  assert.equal(p.get("bars").waiting, true);
  assert.equal(p.get("bars").hasData, false);
  assert.ok(!worker.calls.some((c) => c.startsWith("/api/bars")));
  p.setParams("bars", { symbols: "SPY", from: "2026-12-10" });
  await clock.advance(1);
  assert.equal(p.get("bars").hasData, true);
  assert.equal(p.get("bars").waiting, false);
  p.setParams("bars", { symbols: "SPY", from: "2026-12-10" });
  await clock.advance(1);
  assert.equal(worker.calls.filter((c) => c.startsWith("/api/bars")).length, 1, "the same query is not read again");
  p.setParams("bars", { symbols: "SPY,QQQ", from: "2026-12-10" });
  await clock.advance(1);
  assert.equal(worker.calls.filter((c) => c.startsWith("/api/bars")).length, 2);
  p.stop();
});

// ---------------- paging ----------------
function pagedServer(allOrders, size, feeRows = [], feeSize = 2) {
  const seen = { orders: [], fees: [] };
  const stamp = (o) => Date.parse(o.submitted_at || o.created_at);
  const server = {
    orders: allOrders,
    fn: (url) => {
      const u = new URL(url, "http://x"), after = u.searchParams.get("after");
      if (u.pathname === "/api/orders") {
        seen.orders.push(url);
        const rows = server.orders.filter((o) => !after || stamp(o) > Date.parse(after)).sort((a, b) => stamp(a) - stamp(b)).slice(0, size);
        return ok(rows);
      }
      if (u.pathname === "/api/fees") {
        seen.fees.push(url);
        const rows = feeRows.filter((r) => !after || Date.parse(r.date + "T00:00:00Z") > Date.parse(after)).slice(0, feeSize);
        return ok(rows);
      }
      return bad(404);
    },
    seen,
  };
  return server;
}
function pager(server, sizes) {
  const clock = new Clock();
  const p = createPoller({ fetch: server.fn, now: clock.now, setTimeout: clock.setTimeout, clearTimeout: clock.clearTimeout, pageSize: sizes,
    panels: PANELS.filter((x) => ["orders", "fees"].includes(x.name)) });
  return { clock, p };
}

test("paging: /api/orders is walked forward with after (encoded, Z form) until a page is short; every order once", async () => {
  const server = pagedServer(orders, 3);
  const { clock, p } = pager(server, { orders: 3, fees: 2 });
  p.start();
  await clock.advance(1);
  const v = p.get("orders");
  assert.deepEqual(v.data.map((o) => o.id), orders.map((o) => o.id));
  assert.equal(v.meta.pages, 3, "3 + 3 + 2");
  assert.equal(v.meta.truncated, false);
  assert.equal(server.seen.orders[0], "/api/orders", "the first page has no after");
  const second = new URL(server.seen.orders[1], "http://x").searchParams.get("after");
  assert.equal(second, orders.slice().sort((a, b) => Date.parse(a.submitted_at) - Date.parse(b.submitted_at))[2].submitted_at);
  assert.ok(/^\/api\/orders\?after=\d{4}-\d\d-\d\dT\d\d%3A\d\d%3A\d\d(\.\d+)?Z$/.test(server.seen.orders[1]), server.seen.orders[1]);
  p.stop();
});

test("paging: a time with a +00:00 offset is encoded so the Worker still reads it", async () => {
  const rows = [0, 1, 2].map((i) => ({ id: "o" + i, status: "filled", submitted_at: `2026-12-1${i}T10:00:00+00:00` }));
  const server = pagedServer(rows, 2);
  const { clock, p } = pager(server, { orders: 2, fees: 2 });
  p.start();
  await clock.advance(1);
  assert.equal(server.seen.orders[1], "/api/orders?after=2026-12-11T10%3A00%3A00%2B00%3A00");
  assert.equal(p.get("orders").data.length, 3);
  p.stop();
});

test("paging: the next round starts just before the oldest open order, so a fill shows; rows are replaced by id", async () => {
  const mine = orders.map((o) => ({ ...o }));
  const server = pagedServer(mine, 500);
  const { clock, p } = pager(server, { orders: 500, fees: 100 });
  p.start();
  await clock.advance(1);
  const open = p.get("orders").data.find((o) => o.status === "new");
  assert.ok(open, "the fixture has a resting ETH stop");
  server.seen.orders.length = 0;
  const idx = mine.findIndex((o) => o.id === open.id);
  mine[idx] = { ...mine[idx], status: "filled", filled_qty: mine[idx].qty, filled_avg_price: "1400", filled_at: "2026-12-12T22:00:00Z" };
  await clock.advance(30 * 1000);
  const after = Date.parse(new URL(server.seen.orders[0], "http://x").searchParams.get("after"));
  assert.equal(after, Date.parse(open.submitted_at) - 1, "one millisecond before the open order");
  const v = p.get("orders");
  assert.equal(v.data.length, 8, "no duplicate");
  assert.equal(v.data.find((o) => o.id === open.id).status, "filled");
  // all final now: the next round starts at the newest order, and a new order is appended
  server.seen.orders.length = 0;
  mine.push({ ...mine[0], id: "new-order", status: "new", submitted_at: "2026-12-12T23:45:00Z", created_at: "2026-12-12T23:45:00Z" });
  await clock.advance(30 * 1000);
  const newest = orders.map((o) => Date.parse(o.submitted_at)).sort((a, b) => b - a)[0];
  assert.equal(Date.parse(new URL(server.seen.orders[0], "http://x").searchParams.get("after")), newest);
  assert.equal(p.get("orders").data.at(-1).id, "new-order");
  assert.equal(p.get("orders").data.length, 9);
  p.stop();
});

test("paging: a round that fails keeps the old rows and the old cursor", async () => {
  const clock = new Clock();
  let calls = 0;
  const server = pagedServer(orders, 3);
  const p = createPoller({ fetch: (u) => { calls++; return calls === 4 ? bad(502) : server.fn(u); }, now: clock.now, setTimeout: clock.setTimeout,
    clearTimeout: clock.clearTimeout, pageSize: { orders: 3, fees: 2 }, panels: PANELS.filter((x) => x.name === "orders") });
  p.start();
  await clock.advance(1);                        // reads 1 to 3: the first round
  assert.equal(p.get("orders").data.length, 8);
  await clock.advance(30 * 1000);                // read 4 is the first page of the second round: it fails
  assert.equal(p.get("orders").error.status, 502);
  assert.equal(p.get("orders").data.length, 8);
  assert.equal(p.get("orders").grey, true);
  await clock.advance(30 * 1000);                // the next round works again
  assert.equal(p.get("orders").error, null);
  p.stop();
});

test("paging: a full page that does not move the cursor ends the round and says truncated", async () => {
  const same = [0, 1, 2].map((i) => ({ id: "o" + i, status: "filled", submitted_at: "2026-12-11T10:00:00Z" }));
  const clock = new Clock();
  let calls = 0;
  const p = createPoller({ fetch: () => { calls++; return ok(same); }, now: clock.now, setTimeout: clock.setTimeout, clearTimeout: clock.clearTimeout,
    pageSize: { orders: 3, fees: 2 }, panels: PANELS.filter((x) => x.name === "orders") });
  p.start();
  await clock.advance(1);
  assert.equal(calls, 2, "the second page moved to the same time: stop");
  assert.equal(p.get("orders").meta.truncated, true);
  assert.equal(p.get("orders").data.length, 3);
  p.stop();
});

test("paging: /api/fees is walked with after, a day behind the newest row, and kept by id", async () => {
  const rows = [["f1", "2026-12-08"], ["f2", "2026-12-09"], ["f3", "2026-12-10"], ["f4", "2026-12-11"], ["f5", "2026-12-12"]].map(([id, date]) => ({ id, date, activity_type: "FEE", net_amount: "-0.01" }));
  const server = pagedServer([], 500, rows, 2);
  const { clock, p } = pager(server, { orders: 500, fees: 2 });
  p.start();
  await clock.advance(1);
  assert.deepEqual(p.get("fees").data.map((r) => r.id), ["f1", "f2", "f3", "f4", "f5"]);
  assert.equal(server.seen.fees[0], "/api/fees");
  assert.equal(new URL(server.seen.fees[1], "http://x").searchParams.get("after"), "2026-12-08T00:00:00Z", "a day before the page's last row (2026-12-09)");
  server.seen.fees.length = 0;
  await clock.advance(300 * 1000);
  assert.equal(new URL(server.seen.fees[0], "http://x").searchParams.get("after"), "2026-12-11T00:00:00Z", "a day behind the newest row");
  assert.equal(p.get("fees").data.length, 5, "re-read rows are not doubled");
  p.stop();
});

test("paging: the fixture fees and orders come through the real page sizes in one page each", async () => {
  const { clock, p, worker } = make();
  p.start();
  await clock.advance(1);
  assert.equal(p.get("fees").data.length, 5);
  assert.equal(p.get("fees").meta.pages, 1);
  assert.equal(worker.calls.filter((c) => c.startsWith("/api/orders")).length, 1);
  p.stop();
});

test("subscribe tells each listener about a panel when it changes, and an unsubscribed one is not told", async () => {
  const { clock, p } = make();
  const got = [];
  const off = p.subscribe((n, v) => got.push(n + ":" + v.freshness));
  p.subscribe(() => { throw new Error("a listener that fails does not stop the poller"); });
  p.start();
  await clock.advance(1);
  assert.ok(got.includes("live:live"));
  off();
  const n = got.length;
  await clock.advance(31 * 1000);
  assert.equal(got.length, n);
  assert.equal(p.get("live").freshness, "live");
  p.stop();
});

test("refresh reads a panel now; get on an unknown panel throws", async () => {
  const { clock, p, worker } = make();
  p.start();
  await clock.advance(1);
  p.refresh("stop-flag");
  await clock.advance(1);
  assert.equal(worker.calls.filter((c) => c === "/api/stop-flag").length, 2);
  assert.throws(() => p.get("nope"), /no panel/);
  p.stop();
});

test("bars-intraday waits for its query, is read every 5 minutes, and a changed query is read at once", async () => {
  const { p, worker, clock } = make();
  p.start();
  await flush();
  assert.equal(p.get("bars-intraday").waiting, true);
  assert.ok(!worker.calls.some((c) => c.startsWith("/api/bars-intraday")));
  p.setParams("bars-intraday", { symbols: "AAL,ETH/USD", from: "2026-12-11" });
  await flush();
  assert.equal(p.get("bars-intraday").hasData, true);
  assert.equal(p.get("bars-intraday").intervalSec, 300);
  assert.ok(worker.calls.includes("/api/bars-intraday?symbols=AAL%2CETH%2FUSD&from=2026-12-11"), worker.calls.join(" "));
  assert.ok(Object.keys(p.get("bars-intraday").data.stock.bars).includes("AAL"));
  p.stop();
});

test("a panel read every 5 minutes stays live between its reads while every read answers", async () => {
  const { clock, p } = make();
  p.setParams("bars", { symbols: "SPY", from: "2026-12-10" });
  p.start();
  await clock.advance(1000);
  await clock.advance(4 * 60 * 1000);                     // 4 min: the 30 s panels have read eight times, fees not again
  assert.equal(p.get("fees").freshness, "live", "not stale between its own reads");
  assert.equal(p.get("live").freshness, "live");
  assert.ok(p.get("real").grey && p.get("real").error, "a route that fails greys only itself");
  // its limits start from its own interval: stale once a read is 60 s overdue
  const core = require(path.join(PUB, "core.js"));
  assert.deepEqual(core.freshLimits(300), { liveUnder: 360, deadFrom: 600 });
  assert.deepEqual(core.freshLimits(30), { liveUnder: 60, deadFrom: 300 }, "under 60 s the spec's own ages hold");
  p.stop();
});
