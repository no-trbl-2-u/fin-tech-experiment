// Spec 41, chunk 41.1: the route table (Contracts, A9, A10). Run by tests/test_cockpit_node.py, or: node --test cockpit/test/
import test from "node:test";
import assert from "node:assert/strict";
import { ROUTES, ALLOWED_HOSTS, QUERY, REPO, validateRoutes, routeFor, checkQuery } from "../src/routes.js";

test("the table is sound", () => {
  assert.deepEqual(validateRoutes(), []);
});

test("every route and upstream is GET, on one of the three hosts", () => {
  assert.deepEqual([...ALLOWED_HOSTS].sort(), ["data.alpaca.markets", "paper-api.alpaca.markets", "raw.githubusercontent.com"]);
  for (const r of ROUTES) {
    assert.equal(r.method, "GET", r.name);
    for (const u of r.upstreams) {
      assert.equal(u.method, "GET", `${r.name}/${u.key}`);
      assert.ok(ALLOWED_HOSTS.includes(u.host), `${r.name}/${u.key} host ${u.host}`);
    }
  }
});

test("the routes of the design table are all there", () => {
  const paths = ROUTES.map((r) => r.path).sort();
  assert.deepEqual(paths, [
    "/api/account-history", "/api/analytics/crypto", "/api/analytics/options", "/api/analytics/stock", "/api/bars", "/api/bars-intraday", "/api/fees", "/api/health", "/api/ledger/crypto", "/api/ledger/etf",
    "/api/ledger/options", "/api/ledger/stock", "/api/live", "/api/loop-decisions", "/api/orders", "/api/real", "/api/stop-flag",
  ]);
});

test("/api/real and /api/health have no upstream", () => {
  assert.deepEqual(routeFor("/api/real").upstreams, []);
  assert.deepEqual(routeFor("/api/health").upstreams, []);
});

test("the ledger routes read ledger.jsonl on the four ledger branches of the repository", () => {
  const want = { etf: "paper-ledger", stock: "daytrade-ledger", crypto: "crypto-ledger", options: "spread-ledger" };
  for (const [track, branch] of Object.entries(want)) {
    const [u] = routeFor(`/api/ledger/${track}`).upstreams;
    assert.equal(u.host, "raw.githubusercontent.com");
    assert.equal(u.path, `/${REPO}/${branch}/ledger.jsonl`);
  }
  assert.equal(routeFor("/api/loop-decisions").upstreams[0].path, `/${REPO}/paper-config/log/decisions.jsonl`);
  assert.equal(routeFor("/api/stop-flag").upstreams[0].path, `/${REPO}/main/config/STOP`);
});

test("no secret is written in the table", () => {
  const text = JSON.stringify(ROUTES);
  assert.doesNotMatch(text, /\b(PK|AK|CK)[A-Z0-9]{18}\b/);
  assert.doesNotMatch(text, /secret|apikey|api_key|authorization|bearer/i);
});

test("a table with a non-GET route is refused", () => {
  for (const method of ["POST", "PUT", "DELETE", "PATCH", "get", undefined]) {
    const bad = ROUTES.map((r) => (r.name === "orders" ? { ...r, method } : r));
    assert.notDeepEqual(validateRoutes(bad), [], String(method));
  }
});

test("a table with a non-GET upstream is refused", () => {
  const bad = ROUTES.map((r) => (r.name === "live" ? { ...r, upstreams: r.upstreams.map((u) => ({ ...u, method: "POST" })) } : r));
  assert.match(validateRoutes(bad).join("\n"), /must be GET/);
});

test("a table with a host outside the three is refused", () => {
  for (const host of ["example.com", "api.alpaca.markets", "paper-api.alpaca.markets.evil.test", "raw.githubusercontent.com:8443", "", undefined]) {
    const bad = ROUTES.map((r) => (r.name === "fees" ? { ...r, upstreams: r.upstreams.map((u) => ({ ...u, host })) } : r));
    assert.match(validateRoutes(bad).join("\n"), /host/, String(host));
  }
});

test("the broker key goes only to the two broker hosts", () => {
  const bad = ROUTES.map((r) => (r.name === "ledger-etf" ? { ...r, upstreams: r.upstreams.map((u) => ({ ...u, keyed: true })) } : r));
  assert.match(validateRoutes(bad).join("\n"), /only the broker hosts/);
  const bad2 = ROUTES.map((r) => (r.name === "live" ? { ...r, upstreams: r.upstreams.map((u) => ({ ...u, keyed: false })) } : r));
  assert.match(validateRoutes(bad2).join("\n"), /needs the key/);
});

test("a path outside the table has no route", () => {
  for (const p of ["/", "/api", "/api/unknown", "/api/live/", "/api/ledger/other", "/api/ledger/../live", "/v2/account"]) {
    assert.equal(routeFor(p), undefined, p);
  }
});

test("the three query values are checked against their patterns", () => {
  const orders = routeFor("/api/orders");
  assert.deepEqual(checkQuery(orders, "after=2026-12-11T15:00:00Z"), { ok: true, params: { after: "2026-12-11T15:00:00Z" } });
  assert.deepEqual(checkQuery(orders, "after=2026-12-11T15:00:00.123456Z").ok, true);
  assert.deepEqual(checkQuery(orders, "after=2026-12-11T15:00:00%2B01:00").ok, true);
  for (const bad of ["after=yesterday", "after=2026-12-11", "after=2026-12-11T15:00:00Z%0d%0aX:1", "after=../../v2/account"]) {
    assert.equal(checkQuery(orders, bad).ok, false, bad);
  }
  const bars = routeFor("/api/bars");
  assert.equal(checkQuery(bars, "symbols=SPY,QQQ,BTC/USD&from=2026-12-10").ok, true);
  for (const bad of ["symbols=SPY%20QQQ", "symbols=SPY;rm", "symbols=", "from=2026-12-10T00:00:00Z", "from=10-12-2026", "symbols=" + "A".repeat(201)]) {
    assert.equal(checkQuery(bars, bad).ok, false, bad);
  }
});

test("any other query key, or a key the route does not take, is refused", () => {
  assert.equal(checkQuery(routeFor("/api/orders"), "limit=5").ok, false);
  assert.equal(checkQuery(routeFor("/api/orders"), "symbols=SPY").ok, false);
  assert.equal(checkQuery(routeFor("/api/live"), "after=2026-12-11T15:00:00Z").ok, false);
  assert.equal(checkQuery(routeFor("/api/orders"), "after=2026-12-11T15:00:00Z&after=2026-12-11T16:00:00Z").ok, false);
  assert.deepEqual(checkQuery(routeFor("/api/live"), ""), { ok: true, params: {} });
});

test("the patterns are anchored", () => {
  for (const [k, re] of Object.entries(QUERY)) assert.ok(re.source.startsWith("^") && re.source.endsWith("$"), k);
});

test("the analytics routes accept no query key and read the day files of main, ten days", () => {
  const want = { stock: "daytrade", crypto: "cryptotrade", options: "spreadtrade" };
  for (const [track, dir] of Object.entries(want)) {
    const r = routeFor(`/api/analytics/${track}`);
    assert.deepEqual(r.query, []);
    assert.equal(r.pollSec, 300);
    assert.equal(r.upstreams.length, 1);
    const [u] = r.upstreams;
    assert.equal(u.host, "raw.githubusercontent.com");
    assert.equal(u.path, `/${REPO}/main/results/${dir}/analytics/`);
    assert.equal(u.days, 10);
    assert.equal(u.keyed, false);
    assert.equal(checkQuery(r, "from=2026-12-01").ok, false);
    assert.equal(checkQuery(r, "day=2026-12-01").ok, false);
  }
});

test("a days value that is not a small positive whole number is refused", () => {
  for (const days of [0, -1, 1.5, 32, "10", NaN, null]) {
    const bad = ROUTES.map((r) => (r.name === "analytics-stock" ? { ...r, upstreams: r.upstreams.map((u) => ({ ...u, days })) } : r));
    assert.match(validateRoutes(bad).join("\n"), /days must be/, String(days));
  }
  const bad = ROUTES.map((r) => (r.name === "analytics-stock" ? { ...r, upstreams: r.upstreams.map((u) => ({ ...u, path: "/x/y.json" })) } : r));
  assert.match(validateRoutes(bad).join("\n"), /analytics/);
});
