// Spec 41, chunk 41.4: the Worker that only reads (A9, A10, A11). Run by tests/test_cockpit_node.py, or: node --test cockpit/test/
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { handle, makeCache, upstreamUrl, TTL_MS } from "../src/worker.js";
import { ROUTES, ALLOWED_HOSTS, KEYED_HOSTS, REPO } from "../src/routes.js";

const KEY_ID = "TESTKEYID-9f3a1c55";
const KEY_SECRET = "TESTSECRET-77b2e0d4aa";
const ENV = { APCA_API_KEY_ID: KEY_ID, APCA_API_SECRET_KEY: KEY_SECRET };
const ORIGIN = "https://cockpit.test";

const fx = (name) => readFileSync(new URL(`./fixtures/${name}`, import.meta.url), "utf8");

// The fixture an upstream URL answers, chosen by host, path and (for /v2/orders) the status parameter.
function fixtureFor(u) {
  if (u.host === "raw.githubusercontent.com") {
    if (u.pathname.endsWith("/paper-ledger/ledger.jsonl")) return fx("ledger-etf.jsonl");
    if (u.pathname.endsWith("/daytrade-ledger/ledger.jsonl")) return fx("ledger-stock.jsonl");
    if (u.pathname.endsWith("/crypto-ledger/ledger.jsonl")) return fx("ledger-crypto.jsonl");
    if (u.pathname.endsWith("/spread-ledger/ledger.jsonl")) return fx("ledger-options.jsonl");
    if (u.pathname.endsWith("/decisions.jsonl")) return fx("loop-decisions.jsonl");
    return "1\n";
  }
  switch (u.pathname) {
    case "/v2/account": return fx("account.json");
    case "/v2/positions": return fx("positions.json");
    case "/v2/clock": return fx("clock.json");
    case "/v2/orders": return u.searchParams.get("status") === "open" ? fx("orders-open.json") : fx("orders.json");
    case "/v2/account/activities": return fx("fees.json");
    case "/v2/account/portfolio/history": return fx("account-history.json");
    case "/v2/stocks/bars": return fx(u.searchParams.get("timeframe") === "5Min" ? "bars-intraday-stock.json" : "bars-stock.json");
    case "/v1beta3/crypto/us/bars": return fx(u.searchParams.get("timeframe") === "5Min" ? "bars-intraday-crypto.json" : "bars-crypto.json");
    default: return "{}";
  }
}

// A fake fetch that records every call. `reply(url, init)` may return a Response, or throw, to override.
function fakeFetch(reply) {
  const calls = [];
  const f = async (url, init = {}) => {
    const u = new URL(url);
    calls.push({ url: u, host: u.host, path: u.pathname, init, headers: init.headers || {} });
    if (reply) {
      const r = await reply(u, init);
      if (r) return r;
    }
    return new Response(fixtureFor(u), { status: 200 });
  };
  f.calls = calls;
  return f;
}

function clock(start = 1_800_000_000_000) {
  const c = { t: start, now: () => c.t, tick(ms) { c.t += ms; } };
  return c;
}

function deps(f, c = clock(), cache = makeCache()) {
  return { fetch: f, now: c.now, cache };
}

const req = (path, method = "GET", headers = {}) => new Request(ORIGIN + path, { method, headers });
const goodPath = (r) => (r.query.length === 0 ? r.path : r.path + "?" + goodQuery(r));
function goodQuery(r) {
  const v = { after: "2026-12-01T00:00:00Z", symbols: "SPY,QQQ,BTC/USD", from: "2026-12-01" };
  return r.query.map((k) => `${k}=${encodeURIComponent(v[k])}`).join("&");
}
const allText = async (res) => `${[...res.headers.entries()].map(([k, v]) => `${k}: ${v}`).join("\n")}\n${await res.text()}`;

// ---- A9 ----

test("A9: every route answers 405 to every method but GET, and nothing is fetched", async () => {
  for (const r of ROUTES) {
    for (const method of ["POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"]) {
      const f = fakeFetch();
      let res;
      try { res = await handle(req(goodPath(r), method), ENV, deps(f)); } catch (e) { assert.fail(`${method} ${r.path}: ${e}`); }
      assert.equal(res.status, 405, `${method} ${r.path}`);
      assert.equal(res.headers.get("allow"), "GET");
      assert.equal(f.calls.length, 0, `${method} ${r.path} fetched`);
    }
  }
});

test("A9: a method other than GET is refused before the route, the query or the secrets are looked at", async () => {
  const f = fakeFetch();
  assert.equal((await handle(req("/api/live?bogus=1", "POST"), {}, deps(f))).status, 405);
  assert.equal((await handle(req("/nowhere", "DELETE"), {}, deps(f))).status, 405);
  assert.equal(f.calls.length, 0);
});

test("A9: a path outside the table is 404", async () => {
  const paths = ["/", "/api", "/api/", "/api/unknown", "/api/live/", "/api/live/extra", "/api/ledger", "/api/ledger/other",
    "/api/ledger/etf/x", "/api/LIVE", "/api/live%2f", "/api/live%2fx", "/api/ledger%2fetf", "//evil.test/api/live",
    "/api/live;x", "/v2/account", "/index.html", "/api/%2e%2e/live", "/api/live%00"];
  for (const p of paths) {
    const f = fakeFetch();
    const res = await handle(req(p), ENV, deps(f));
    assert.equal(res.status, 404, p);
    assert.equal(f.calls.length, 0, p);
  }
});

// ---- A10 ----

test("A10: every upstream URL is on one of the three hosts, at the table's path, over https", async () => {
  for (const r of ROUTES) {
    const f = fakeFetch();
    const res = await handle(req(goodPath(r)), ENV, deps(f));
    assert.ok([200, 503].includes(res.status), `${r.name} ${res.status}`); // real: 503 with no DB binding
    assert.equal(f.calls.length, r.upstreams.reduce((n, u) => n + (u.days || 1), 0), r.name); // a day-file upstream is one call a day
    for (const c of f.calls) {
      assert.ok(ALLOWED_HOSTS.includes(c.host), `${r.name} ${c.host}`);
      assert.equal(c.url.protocol, "https:");
      assert.equal(c.url.username + c.url.password, "");
      assert.equal(c.url.hash, "");
      assert.equal(c.init.method, "GET");
      assert.equal(c.init.redirect, "manual");
      assert.ok(r.upstreams.some((u) => u.host === c.host && (u.days ? c.path.startsWith(u.path) && /^\d{4}-\d{2}-\d{2}\.json$/.test(c.path.slice(u.path.length)) : u.path === c.path)), `${r.name} ${c.host}${c.path}`);
    }
  }
});

test("A10: a route's upstream query holds only the table's fixed keys and the passed ones, nothing else", async () => {
  for (const r of ROUTES) {
    const f = fakeFetch();
    await handle(req(goodPath(r)), ENV, deps(f));
    for (const c of f.calls) {
      const up = r.upstreams.find((u) => u.host === c.host && (u.days ? c.path.startsWith(u.path) : u.path === c.path) && Object.entries(u.fixed).every(([k, v]) => c.url.searchParams.get(k) === v));
      assert.ok(up, `${r.name} ${c.url}`);
      const allowed = new Set([...Object.keys(up.fixed), ...Object.values(up.pass)]);
      for (const k of c.url.searchParams.keys()) assert.ok(allowed.has(k), `${r.name} key ${k}`);
    }
  }
});

const HOSTILE = [
  "x=1", "after=2026-12-01T00:00:00Z&x=1", "host=evil.test", "url=https://evil.test/", "path=/v2/account", "start=2026-01-01",
  "symbols=a&symbols=b", "after=2026-12-01T00:00:00Z&after=2026-12-02T00:00:00Z", "from=2026-12-01&from=2026-12-02",
  "after=../../v2/account", "after=https://evil.test/", "after=%2e%2e%2f", "symbols=https://evil.test/", "symbols=../x",
  "symbols=a%2fb%2f..%2f", "symbols=a%0d%0aHost:evil.test", "symbols=%00", "symbols=a b", "symbols=" + "A".repeat(201),
  "from=2026-12-01T00:00:00Z", "from=2026-1-1", "from=../", "after=2026-12-01", "after=2026-12-01T00:00:00 00:00", "%2e%2e=1",
  "symbols[]=a", "after=", "from=", "symbols=",
];

test("A10: a hostile query is answered 400 on every route and nothing is fetched", async () => {
  for (const r of ROUTES.filter((x) => x.upstreams.length)) {
    for (const q of HOSTILE) {
      const f = fakeFetch();
      const res = await handle(req(`${r.path}?${q}`), ENV, deps(f));
      assert.equal(res.status, 400, `${r.name}?${q}`);
      assert.equal(f.calls.length, 0, `${r.name}?${q}`);
      const body = JSON.parse(await res.text());
      assert.equal(body.route, r.name);
    }
  }
});

test("A10: a header from the browser changes neither host nor path", async () => {
  const hdrs = { "X-Forwarded-Host": "evil.test", "X-Forwarded-For": "1.2.3.4", Host: "evil.test", "X-Original-URL": "/v2/orders", "X-Rewrite-URL": "/v2/orders",
    Origin: "https://evil.test", Referer: "https://evil.test/", "APCA-API-KEY-ID": "browser-key", "Authorization": "Bearer browser", "Cookie": "a=b" };
  for (const r of ROUTES.filter((x) => x.upstreams.length)) {
    const f = fakeFetch();
    const res = await handle(req(goodPath(r), "GET", hdrs), ENV, deps(f));
    assert.equal(res.status, 200, r.name);
    for (const c of f.calls) {
      assert.ok(r.upstreams.some((u) => u.host === c.host && (u.days ? c.path.startsWith(u.path) : u.path === c.path)), `${r.name} ${c.host}${c.path}`);
      const sent = JSON.stringify(c.init.headers);
      assert.doesNotMatch(sent, /evil\.test|browser-key|Bearer browser|a=b/);
    }
  }
});

test("A10: a value that fits its pattern lands only in the upstream query, never in the host or the path", async () => {
  const f = fakeFetch();
  const res = await handle(req("/api/bars?symbols=" + encodeURIComponent("//,/,A/B,x,BTC/USD") + "&from=2026-12-01"), ENV, deps(f));
  assert.equal(res.status, 200);
  assert.equal(f.calls.length, 2);
  for (const c of f.calls) {
    assert.ok(["/v2/stocks/bars", "/v1beta3/crypto/us/bars"].includes(c.path));
    assert.equal(c.host, "data.alpaca.markets");
    assert.equal(c.url.searchParams.get("start"), "2026-12-01");
  }
  const stock = f.calls.find((c) => c.path === "/v2/stocks/bars");
  const crypto = f.calls.find((c) => c.path !== "/v2/stocks/bars");
  assert.equal(stock.url.searchParams.get("symbols"), "x");
  assert.equal(crypto.url.searchParams.get("symbols"), "//,/,A/B,BTC/USD".split(",").filter((s) => s.includes("/")).join(","));
});

test("A10: upstreamUrl on a table with a bad host cannot be reached by a browser value", () => {
  const up = ROUTES.find((r) => r.name === "orders").upstreams[0];
  const u = upstreamUrl(up, { after: "2026-12-01T00:00:00Z" });
  assert.equal(u.host, up.host);
  assert.equal(u.pathname, up.path);
  assert.equal(u.searchParams.get("after"), "2026-12-01T00:00:00Z");
});

test("A10: the broker key goes only to the keyed hosts, as the two headers, and never to raw.githubusercontent.com", async () => {
  for (const r of ROUTES.filter((x) => x.upstreams.length)) {
    const f = fakeFetch();
    await handle(req(goodPath(r)), ENV, deps(f));
    for (const c of f.calls) {
      const h = c.init.headers;
      if (KEYED_HOSTS.includes(c.host)) {
        assert.equal(h["APCA-API-KEY-ID"], KEY_ID, r.name);
        assert.equal(h["APCA-API-SECRET-KEY"], KEY_SECRET, r.name);
      } else {
        assert.equal(c.host, "raw.githubusercontent.com");
        assert.equal(JSON.stringify([c.url.toString(), h]).includes(KEY_ID), false);
        assert.equal(JSON.stringify([c.url.toString(), h]).includes(KEY_SECRET), false);
        assert.deepEqual(Object.keys(h).filter((k) => /apca|authorization|key|secret/i.test(k)), []);
      }
      assert.equal(c.url.toString().includes(KEY_ID) || c.url.toString().includes(KEY_SECRET), false);
    }
  }
});

// ---- the answers ----

test("a single upstream is passed through as its raw text; a ledger is text, a broker body is JSON", async () => {
  const f = fakeFetch();
  let res = await handle(req("/api/orders"), ENV, deps(f));
  assert.equal(res.status, 200);
  assert.match(res.headers.get("content-type"), /application\/json/);
  assert.equal(await res.text(), fx("orders.json"));
  res = await handle(req("/api/ledger/etf"), ENV, deps(fakeFetch()));
  assert.match(res.headers.get("content-type"), /text\/plain/);
  assert.equal(await res.text(), fx("ledger-etf.jsonl"));
  res = await handle(req("/api/ledger/options"), {}, deps(fakeFetch())); // the options pot's ledger is the spread-ledger branch
  assert.equal(await res.text(), fx("ledger-options.jsonl"));
  res = await handle(req("/api/ledger/crypto"), {}, deps(fakeFetch())); // a ledger needs no secret
  assert.equal(res.status, 200);
  assert.equal(await res.text(), fx("ledger-crypto.jsonl"));
});

test("every answer says no-store to the browser", async () => {
  for (const r of ROUTES) {
    const res = await handle(req(goodPath(r)), ENV, deps(fakeFetch()));
    assert.equal(res.headers.get("cache-control"), "no-store", r.name);
  }
});

test("a route with several upstreams answers {key: body} that is valid JSON, joined from the raw texts", async () => {
  let res = await handle(req("/api/live"), ENV, deps(fakeFetch()));
  assert.equal(res.status, 200);
  const live = JSON.parse(await res.text());
  assert.deepEqual(Object.keys(live), ["account", "positions", "openOrders", "clock"]);
  assert.deepEqual(live.account, JSON.parse(fx("account.json")));
  assert.deepEqual(live.positions, JSON.parse(fx("positions.json")));
  assert.deepEqual(live.openOrders, JSON.parse(fx("orders-open.json")));
  assert.deepEqual(live.clock, JSON.parse(fx("clock.json")));

  res = await handle(req("/api/bars?symbols=SPY,BTC%2FUSD&from=2026-12-01"), ENV, deps(fakeFetch()));
  const bars = JSON.parse(await res.text());
  assert.deepEqual(bars.stock, JSON.parse(fx("bars-stock.json")));
  assert.deepEqual(bars.crypto, JSON.parse(fx("bars-crypto.json")));
});

test("bars with only stock symbols (or only crypto) calls one upstream and answers the other as an empty page", async () => {
  let f = fakeFetch();
  let res = await handle(req("/api/bars?symbols=SPY,QQQ"), ENV, deps(f));
  assert.equal(f.calls.length, 1);
  let b = JSON.parse(await res.text());
  assert.deepEqual(b.crypto, { bars: {}, next_page_token: null });
  assert.deepEqual(b.stock, JSON.parse(fx("bars-stock.json")));
  f = fakeFetch();
  res = await handle(req("/api/bars?symbols=" + encodeURIComponent("BTC/USD")), ENV, deps(f));
  assert.equal(f.calls.length, 1);
  b = JSON.parse(await res.text());
  assert.deepEqual(b.stock, { bars: {}, next_page_token: null });
  f = fakeFetch();
  res = await handle(req("/api/bars"), ENV, deps(f));
  assert.equal(f.calls.length, 0);
  assert.equal(res.status, 200);
});

test("bars-intraday: the same two hosts and query keys as bars, 5-minute timeframe, the symbols split by the same rule, nothing else", async () => {
  const bars = ROUTES.find((r) => r.name === "bars"), intra = ROUTES.find((r) => r.name === "bars-intraday");
  assert.equal(intra.method, "GET");
  assert.deepEqual(intra.query, bars.query);
  assert.deepEqual(intra.upstreams.map((u) => [u.key, u.host, u.path, u.symbols, u.keyed, u.pass]), bars.upstreams.map((u) => [u.key, u.host, u.path, u.symbols, u.keyed, u.pass]));
  for (const [i, u] of intra.upstreams.entries()) assert.deepEqual({ ...u.fixed, timeframe: "x" }, { ...bars.upstreams[i].fixed, timeframe: "x" }, "only the timeframe differs");
  assert.deepEqual(intra.upstreams.map((u) => u.fixed.timeframe), ["5Min", "5Min"]);
  assert.equal(intra.upstreams[0].fixed.feed, "iex");
  const f = fakeFetch();
  const res = await handle(req("/api/bars-intraday?symbols=" + encodeURIComponent("AAL,QQQ,ETH/USD") + "&from=2026-12-11"), ENV, deps(f));
  assert.equal(res.status, 200);
  assert.equal(f.calls.length, 2);
  const stock = f.calls.find((c) => c.path === "/v2/stocks/bars"), crypto = f.calls.find((c) => c.path === "/v1beta3/crypto/us/bars");
  assert.equal(stock.url.searchParams.get("symbols"), "AAL,QQQ");
  assert.equal(crypto.url.searchParams.get("symbols"), "ETH/USD");
  for (const c of [stock, crypto]) {
    assert.equal(c.host, "data.alpaca.markets");
    assert.equal(c.url.searchParams.get("timeframe"), "5Min");
    assert.equal(c.url.searchParams.get("start"), "2026-12-11");
    assert.equal(c.init.headers["APCA-API-KEY-ID"], KEY_ID);
    assert.equal(c.init.headers["APCA-API-SECRET-KEY"], KEY_SECRET);
  }
  const body = JSON.parse(await res.text());
  assert.deepEqual(body.stock, JSON.parse(fx("bars-intraday-stock.json")));
  assert.deepEqual(body.crypto, JSON.parse(fx("bars-intraday-crypto.json")));
  // the day route is untouched
  const f2 = fakeFetch();
  await handle(req("/api/bars?symbols=AAL"), ENV, deps(f2));
  assert.equal(f2.calls[0].url.searchParams.get("timeframe"), "1Day");
  // the same refusals as bars: 405, 400, and a path beside it is 404
  assert.equal((await handle(req("/api/bars-intraday", "POST"), ENV, deps(fakeFetch()))).status, 405);
  assert.equal((await handle(req("/api/bars-intraday?symbols=a%20b"), ENV, deps(fakeFetch()))).status, 400);
  assert.equal((await handle(req("/api/bars-intraday?after=2026-12-11T00:00:00Z"), ENV, deps(fakeFetch()))).status, 400);
  assert.equal((await handle(req("/api/bars-intraday/x"), ENV, deps(fakeFetch()))).status, 404);
});

test("the upstreams of a route are fetched in parallel", async () => {
  let open = 0, peak = 0;
  const f = fakeFetch(async (u) => {
    open++; peak = Math.max(peak, open);
    await new Promise((r) => setTimeout(r, 5));
    open--;
    return new Response(fixtureFor(u));
  });
  await handle(req("/api/live"), ENV, deps(f));
  assert.equal(peak, 4);
});

// ---- A11 ----

test("A11: an upstream failure is passed on as its status with the route's name and the upstream's key", async () => {
  for (const status of [400, 401, 403, 404, 422, 429, 500, 502, 503]) {
    for (const r of ROUTES.filter((x) => x.upstreams.length && x.name !== "stop-flag" && !x.upstreams.some((u) => u.days))) { // day-file routes: analytics.test.mjs
      for (const up of r.upstreams) {
        const f = fakeFetch((u) => (u.host === up.host && u.pathname === up.path && (r.name !== "live" || (u.searchParams.get("status") === "open") === (up.key === "openOrders")) ? new Response("upstream says no", { status }) : null));
        const res = await handle(req(goodPath(r)), ENV, deps(f));
        assert.equal(res.status, status, `${r.name}/${up.key}`);
        const body = JSON.parse(await res.text());
        assert.equal(body.route, r.name);
        assert.equal(body.upstream, up.key);
        assert.equal(body.status, status);
        assert.ok(body.error);
      }
    }
  }
});

test("A11: a thrown fetch, a redirect and an unreadable body are failures (502), never an empty success", async () => {
  for (const mk of [
    () => { throw new TypeError("connect failed " + KEY_ID); },
    () => new Response(null, { status: 302, headers: { location: "https://evil.test/" + KEY_SECRET } }),
    () => ({ status: 200, text: async () => { throw new Error("body " + KEY_SECRET); } }),
  ]) {
    for (const r of ROUTES.filter((x) => x.upstreams.length)) {
      const res = await handle(req(goodPath(r)), ENV, deps(fakeFetch(mk)));
      assert.equal(res.status, 502, r.name);
      const body = await res.text();
      assert.equal(JSON.parse(body).route, r.name);
      assert.ok(!body.includes(KEY_ID) && !body.includes(KEY_SECRET));
    }
  }
});

test("A11: one failed upstream of several fails the whole route, not a partial 200", async () => {
  const f = fakeFetch((u) => (u.pathname === "/v2/positions" ? new Response("{}", { status: 500 }) : null));
  const res = await handle(req("/api/live"), ENV, deps(f));
  assert.equal(res.status, 500);
  const b = JSON.parse(await res.text());
  assert.deepEqual([b.route, b.upstream], ["live", "positions"]);
});

test("A11: no answer, for any route, holds either secret value, whatever the upstream does", async () => {
  const echo = `{"message":"forbidden","key":"${KEY_ID}","secret":"${KEY_SECRET}"}`;
  const behaviours = {
    ok: () => null,
    "401 echo": () => new Response(echo, { status: 401, headers: { "x-echo": KEY_ID } }),
    "403 echo": () => new Response(echo, { status: 403 }),
    "429 echo": () => new Response(echo, { status: 429 }),
    "500 echo": () => new Response(echo, { status: 500 }),
    "404 echo": () => new Response(echo, { status: 404 }),
    "200 echo": () => new Response(echo, { status: 200, headers: { "x-echo": KEY_SECRET } }),
    throws: () => { throw new Error(`fetch failed for ${KEY_ID} ${KEY_SECRET}`); },
  };
  for (const [name, mk] of Object.entries(behaviours)) {
    for (const r of ROUTES) {
      const res = await handle(req(goodPath(r)), ENV, deps(fakeFetch(mk)));
      const text = await allText(res);
      assert.ok(!text.includes(KEY_ID), `${name} ${r.name}: key id`);
      assert.ok(!text.includes(KEY_SECRET), `${name} ${r.name}: secret`);
    }
  }
});

test("A11: a success body that echoes the key is refused, not passed on", async () => {
  const f = fakeFetch(() => new Response(`{"leak":"${KEY_SECRET}"}`, { status: 200 }));
  const res = await handle(req("/api/orders"), ENV, deps(f));
  assert.equal(res.status, 502);
  assert.ok(!(await allText(res)).includes(KEY_SECRET));
});

test("A11: a bad request, a 404 and a 405 hold no secret either", async () => {
  for (const [p, m] of [["/api/live?x=1", "GET"], ["/nope", "GET"], ["/api/live", "POST"]]) {
    const text = await allText(await handle(req(p, m), ENV, deps(fakeFetch())));
    assert.ok(!text.includes(KEY_ID) && !text.includes(KEY_SECRET));
  }
});

test("a missing secret is a 503 that names the route and the secret's name only", async () => {
  for (const env of [{}, { APCA_API_KEY_ID: KEY_ID }, { APCA_API_SECRET_KEY: KEY_SECRET }, { APCA_API_KEY_ID: "", APCA_API_SECRET_KEY: KEY_SECRET }]) {
    const f = fakeFetch();
    const res = await handle(req("/api/live"), env, deps(f));
    assert.equal(res.status, 503);
    assert.equal(f.calls.length, 0);
    const b = JSON.parse(await res.text());
    assert.equal(b.route, "live");
    const want = ["APCA_API_KEY_ID", "APCA_API_SECRET_KEY"].filter((n) => !env[n]);
    assert.deepEqual(b.missing, want);
    const text = JSON.stringify(b);
    assert.ok(!text.includes(KEY_ID) && !text.includes(KEY_SECRET));
  }
});

test("a route with no keyed upstream does not need the secrets", async () => {
  for (const p of ["/api/ledger/etf", "/api/ledger/stock", "/api/ledger/crypto", "/api/loop-decisions", "/api/stop-flag", "/api/health"]) {
    const res = await handle(req(p), undefined, deps(fakeFetch()));
    assert.equal(res.status, 200, p);
  }
});

// ---- stop-flag, health, real ----

test("stop-flag: upstream 404 is 200 {set:false}, 200 is {set:true}, anything else fails with its status", async () => {
  let res = await handle(req("/api/stop-flag"), ENV, deps(fakeFetch(() => new Response("404: Not Found", { status: 404 }))));
  assert.equal(res.status, 200);
  assert.deepEqual(JSON.parse(await res.text()), { set: false });
  res = await handle(req("/api/stop-flag"), ENV, deps(fakeFetch(() => new Response("STOP\n", { status: 200 }))));
  assert.equal(res.status, 200);
  assert.deepEqual(JSON.parse(await res.text()), { set: true });
  for (const status of [403, 429, 500, 503]) {
    res = await handle(req("/api/stop-flag"), ENV, deps(fakeFetch(() => new Response("x", { status }))));
    assert.equal(res.status, status);
    assert.equal(JSON.parse(await res.text()).route, "stop-flag");
  }
  res = await handle(req("/api/stop-flag"), ENV, deps(fakeFetch(() => { throw new Error("down"); })));
  assert.equal(res.status, 502);
});

test("health: the commit from GIT_SHA (or unknown), the version id when bound, the time from the clock", async () => {
  const c = clock(Date.UTC(2026, 11, 14, 12, 30, 0));
  let res = await handle(req("/api/health"), {}, deps(fakeFetch(), c));
  assert.deepEqual(JSON.parse(await res.text()), { commit: "unknown", time: "2026-12-14T12:30:00.000Z" });
  c.tick(61_000);
  res = await handle(req("/api/health"), { GIT_SHA: "abc1234", CF_VERSION_METADATA: { id: "ver-1" } }, deps(fakeFetch(), c));
  assert.deepEqual(JSON.parse(await res.text()), { commit: "abc1234", time: "2026-12-14T12:31:01.000Z", version: "ver-1" });
  assert.equal(res.headers.get("cache-control"), "no-store");
});

// A fake D1 binding: prepare(sql).all() answers {results: rows}; every statement is recorded.
function fakeDb(rows, { throws = false } = {}) {
  const db = { sqls: [], binds: 0 };
  db.prepare = (sql) => {
    db.sqls.push(sql);
    const st = { bind() { db.binds++; return st; }, all: async () => { if (throws) throw new Error("D1_ERROR secret-detail"); return { results: rows }; } };
    return st;
  };
  return db;
}
const rrow = (last4, at, extra = {}, rn = 1) => ({
  as_of_utc: at, account_label: last4 === "0001" ? "Individual" : "Roth IRA", last4,
  total_value: 100.5, cash: 10.25, equity_value: 90.25, crypto_value: 0,
  positions_json: JSON.stringify([{ symbol: "AAA", quantity: 2, value: 90.25 }]), rn, ...extra,
});
const realGet = async (db, env = { DB: db }) => handle(req("/api/real"), env, deps(fakeFetch()));

test("real: the latest row of each account, its positions parsed, and a history without positions", async () => {
  const db = fakeDb([
    rrow("0001", "2026-12-14T21:30:00Z", {}, 1), rrow("0001", "2026-12-13T21:30:00Z", { cash: 9 }, 2),
    rrow("0002", "2026-12-14T21:31:00Z", {}, 1),
  ]);
  const res = await realGet(db);
  assert.equal(res.status, 200);
  assert.equal(res.headers.get("cache-control"), "no-store");
  const b = JSON.parse(await res.text());
  assert.deepEqual(Object.keys(b), ["accounts", "history"]);
  assert.deepEqual(b.accounts.map((a) => [a.last4, a.as_of_utc]), [["0001", "2026-12-14T21:30:00Z"], ["0002", "2026-12-14T21:31:00Z"]]);
  assert.deepEqual(Object.keys(b.accounts[0]).sort(),
    ["account_label", "as_of_utc", "cash", "crypto_value", "equity_value", "last4", "positions", "total_value"]);
  assert.deepEqual(b.accounts[0].positions, [{ symbol: "AAA", quantity: 2, value: 90.25 }]);
  assert.equal(b.history.length, 3);
  assert.ok(b.history.every((h) => !("positions" in h) && !("positions_json" in h) && !("rn" in h)));
  assert.equal(b.history[1].cash, 9);
});

test("real: one fixed statement, no bind, no query key accepted, no fetch", async () => {
  const db = fakeDb([]);
  const f = fakeFetch();
  await handle(req("/api/real"), { DB: db }, deps(f));
  assert.equal(db.sqls.length, 1);
  assert.equal(db.binds, 0);
  assert.match(db.sqls[0], /^SELECT .* FROM real_money\)/);
  assert.doesNotMatch(db.sqls[0], /INSERT|UPDATE|DELETE|DROP|CREATE|ALTER/i);
  assert.equal(f.calls.length, 0);
  const res = await handle(req("/api/real?after=2026-12-01T00:00:00Z"), { DB: db }, deps(f));
  assert.equal(res.status, 400);
  assert.equal(db.sqls.length, 1);
});

test("real: an empty table is 200 with no accounts", async () => {
  const res = await realGet(fakeDb([]));
  assert.equal(res.status, 200);
  assert.deepEqual(JSON.parse(await res.text()), { accounts: [], history: [] });
});

test("real: no binding, a D1 error and a malformed row are errors with the route's name, never an empty success", async () => {
  const noDb = await realGet(null, ENV);
  assert.equal(noDb.status, 503);
  assert.deepEqual(JSON.parse(await noDb.text()), { error: "database not bound", route: "real" });
  const thrown = await realGet(fakeDb([], { throws: true }));
  assert.equal(thrown.status, 502);
  const t = await thrown.text();
  assert.deepEqual(JSON.parse(t), { error: "database failed", route: "real" });
  assert.doesNotMatch(t, /secret-detail/);
  const bad = [
    rrow("0001", "2026-12-14T21:30:00Z", { last4: "12" }), rrow("0001", "2026-12-14T21:30:00Z", { cash: "10" }),
    rrow("0001", "2026-12-14T21:30:00Z", { positions_json: "{not json" }), rrow("0001", "2026-12-14T21:30:00Z", { positions_json: "{}" }),
    rrow("0001", "not a time"), null,
  ];
  for (const r of bad) {
    const res = await realGet(fakeDb([r]));
    assert.equal(res.status, 500, JSON.stringify(r));
    assert.deepEqual(JSON.parse(await res.text()), { error: "malformed row", route: "real" });
  }
  const notRows = await handle(req("/api/real"), { DB: { prepare: () => ({ all: async () => ({}) }) } }, deps(fakeFetch()));
  assert.equal(notRows.status, 502);
});

test("real: only the eight columns' data is passed on, never a column it was not told about", async () => {
  const sneaky = rrow("0001", "2026-12-14T21:30:00Z", { account_number: "FAKE-NOT-A-REAL-NUMBER", owner_email: "x@example.test" });
  const res = await realGet(fakeDb([sneaky]));
  const t = await res.text();
  assert.doesNotMatch(t, /account_number|FAKE-NOT-A-REAL|owner_email|x@example|"rn"/);
  const b = JSON.parse(t);
  assert.equal(b.accounts[0].last4, "0001");
});

test("real: a method but GET is still 405 and never touches the database", async () => {
  const db = fakeDb([]);
  for (const m of ["POST", "PUT", "DELETE", "PATCH"]) {
    const res = await handle(req("/api/real", m), { DB: db }, deps(fakeFetch()));
    assert.equal(res.status, 405, m);
  }
  assert.equal(db.sqls.length, 0);
});

// ---- the cache ----

test("the cache serves a second call inside 10 s with one upstream call, and refetches after it", async () => {
  const c = clock();
  const cache = makeCache();
  const f = fakeFetch();
  const d = deps(f, c, cache);
  const first = await handle(req("/api/live"), ENV, d);
  assert.equal(f.calls.length, 4);
  c.tick(TTL_MS - 1);
  const second = await handle(req("/api/live"), ENV, d);
  assert.equal(f.calls.length, 4);
  assert.equal(await second.text(), await first.text());
  assert.equal(second.headers.get("cache-control"), "no-store");
  c.tick(1);
  await handle(req("/api/live"), ENV, d);
  assert.equal(f.calls.length, 8);
});

test("the cache is keyed by route and checked query, and holds no failure", async () => {
  const c = clock();
  const f = fakeFetch();
  const d = deps(f, c);
  await handle(req("/api/orders?after=2026-12-01T00:00:00Z"), ENV, d);
  await handle(req("/api/orders?after=2026-12-02T00:00:00Z"), ENV, d);
  await handle(req("/api/orders"), ENV, d);
  assert.equal(f.calls.length, 3);
  await handle(req("/api/orders?after=2026-12-01T00:00:00Z"), ENV, d);
  assert.equal(f.calls.length, 3);
  let n = 0;
  const g = fakeFetch(() => (n++ === 0 ? new Response("x", { status: 500 }) : null));
  const d2 = deps(g, c);
  assert.equal((await handle(req("/api/fees"), ENV, d2)).status, 500);
  assert.equal((await handle(req("/api/fees"), ENV, d2)).status, 200);
  assert.equal(g.calls.length, 2);
});

test("the cache is bounded and drops its oldest entry first", () => {
  const cache = makeCache({ ttlMs: 10_000, max: 3 });
  for (let i = 0; i < 6; i++) cache.set("k" + i, i, 1000 + i);
  assert.equal(cache.size, 3);
  assert.equal(cache.get("k0", 1006), undefined);
  assert.equal(cache.get("k5", 1006), 5);
  assert.equal(cache.get("k5", 1006 + 10_000), undefined);
});

test("two requests at once each get a whole answer", async () => {
  const f = fakeFetch();
  const d = deps(f);
  const [a, b] = await Promise.all([handle(req("/api/live"), ENV, d), handle(req("/api/live"), ENV, d)]);
  assert.equal(a.status, 200);
  assert.equal(await a.text(), await b.text());
});

// ---- the files ----

test("wrangler.jsonc: the shape, and no secret, key or account id in it", () => {
  const raw = readFileSync(new URL("../wrangler.jsonc", import.meta.url), "utf8");
  const cfg = JSON.parse(raw.replace(/^\s*\/\/.*$/gm, ""));
  assert.equal(cfg.name, "fin-tech-cockpit");
  assert.equal(cfg.main, "src/worker.js");
  assert.match(cfg.compatibility_date, /^\d{4}-\d{2}-\d{2}$/);
  assert.equal(cfg.workers_dev, true);
  assert.equal(cfg.preview_urls, false);
  assert.equal(cfg.assets.directory, "./public");
  assert.deepEqual(cfg.assets.run_worker_first, ["/api/*"]);
  assert.ok(cfg.assets.binding);
  assert.ok(cfg.version_metadata.binding);
  assert.equal(cfg.observability.enabled, false);
  assert.deepEqual(cfg.d1_databases, [{ binding: "DB", database_name: "fin-tech-cockpit", database_id: "8a57104c-f2d2-4b16-a650-aafb7480930a" }]);
  assert.equal(cfg.account_id, undefined);
  assert.doesNotMatch(raw, /APCA[-_]API[-_](KEY|SECRET)\s*["']?\s*[:=]\s*["'][^"']/i);
  assert.doesNotMatch(raw, /\b(PK|AK|CK)[A-Z0-9]{18}\b|[0-9a-f]{32}/);
});

test("worker.js: no log line, no Cache API, no import beyond routes.js and commit.js, no write method", () => {
  const src = readFileSync(new URL("../src/worker.js", import.meta.url), "utf8");
  assert.doesNotMatch(src, /console\./);
  assert.doesNotMatch(src, /caches\./);
  assert.deepEqual([...src.matchAll(/^import .* from "(.*)";/gm)].map((m) => m[1]), ["./routes.js", "./commit.js"]);
  assert.doesNotMatch(src, /method:\s*"(POST|PUT|DELETE|PATCH)"/);
  assert.ok(REPO);
});
