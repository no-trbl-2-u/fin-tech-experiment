// The analytics routes (plan 41, A?analytics-route): the last ten UTC days of the day files, read by the Worker's own clock.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { handle, makeCache, ANALYTICS_TTL_MS } from "../src/worker.js";
import { REPO } from "../src/routes.js";

const ENV = { APCA_API_KEY_ID: "TESTKEYID-9f3a1c55", APCA_API_SECRET_KEY: "TESTSECRET-77b2e0d4aa" };
const NOW = Date.parse("2026-12-15T10:00:00Z");
const DATES = ["2026-12-15", "2026-12-14", "2026-12-13", "2026-12-12", "2026-12-11", "2026-12-10", "2026-12-09", "2026-12-08", "2026-12-07", "2026-12-06"];
const fx = (n) => readFileSync(new URL(`./fixtures/${n}`, import.meta.url), "utf8");
const DIR = { stock: "daytrade", crypto: "cryptotrade" };
const urlFor = (track, d) => `https://raw.githubusercontent.com/${REPO}/main/results/${DIR[track]}/analytics/${d}.json`;

// reply(url) -> Response or undefined; default: the three real days present, the rest 404
function fake(reply) {
  const calls = [];
  const f = async (url, init = {}) => {
    calls.push({ url, init });
    if (reply) { const r = await reply(url, init); if (r) return r; }
    const m = url.match(/\/(daytrade|cryptotrade)\/analytics\/(\d{4}-\d{2}-\d{2})\.json$/);
    const name = m && `analytics-${m[1] === "daytrade" ? "stock" : "crypto"}-${m[2]}.json`;
    try { return new Response(fx(name), { status: 200 }); } catch { return new Response("404: Not Found", { status: 404 }); }
  };
  f.calls = calls;
  return f;
}
const get = (path, f, now = NOW, cache = makeCache()) => handle(new Request(`https://cockpit.test${path}`), ENV, { fetch: f, now: () => now, cache });

test("exactly the ten expected URLs are fetched, newest first, and nothing else", async () => {
  for (const track of ["stock", "crypto"]) {
    const f = fake();
    const res = await get(`/api/analytics/${track}`, f);
    assert.equal(res.status, 200);
    assert.deepEqual(f.calls.map((c) => c.url).sort(), DATES.map((d) => urlFor(track, d)).sort());
    assert.equal(f.calls.length, 10);
  }
});

test("three present days and seven 404s answer the three, newest first, each file intact", async () => {
  const res = await get("/api/analytics/crypto", fake());
  assert.match(res.headers.get("content-type"), /^application\/json/);
  const body = await res.json();
  assert.deepEqual(body.days.map((d) => d.date), ["2026-12-14", "2026-12-12"]);
  assert.deepEqual(body.days[0].file, JSON.parse(fx("analytics-crypto-2026-12-14.json")));
  assert.deepEqual(body.days[1].file, JSON.parse(fx("analytics-crypto-2026-12-12.json")));
  const stock = await (await get("/api/analytics/stock", fake())).json();
  assert.deepEqual(stock, { days: [{ date: "2026-12-14", file: JSON.parse(fx("analytics-stock-2026-12-14.json")) }] });
});

test("the dates follow the Worker's clock, across midnight UTC", async () => {
  const f = fake();
  await get("/api/analytics/stock", f, Date.parse("2026-03-01T00:00:00Z"));
  assert.ok(f.calls.some((c) => c.url.endsWith("/2026-03-01.json")));
  assert.ok(f.calls.some((c) => c.url.endsWith("/2026-02-20.json")));
  assert.ok(!f.calls.some((c) => c.url.endsWith("/2026-02-19.json")));
});

test("all ten 404 answers 200 with no days", async () => {
  const res = await get("/api/analytics/stock", fake(() => new Response("nope", { status: 404 })));
  assert.equal(res.status, 200);
  assert.deepEqual(await res.json(), { days: [] });
});

test("one 500 among them fails the route with the Worker's own words and no upstream text", async () => {
  const f = fake((url) => (url.endsWith("2026-12-10.json") ? new Response("SECRET-UPSTREAM-TEXT", { status: 500 }) : undefined));
  const res = await get("/api/analytics/stock", f);
  assert.equal(res.status, 500);
  const text = await res.text();
  assert.deepEqual(JSON.parse(text), { error: "upstream failed", route: "analytics-stock", upstream: "days", status: 500 });
  assert.doesNotMatch(text, /SECRET-UPSTREAM-TEXT/);
});

test("a network error and a redirect fail the route", async () => {
  let res = await get("/api/analytics/stock", fake((url) => { if (url.endsWith("2026-12-13.json")) throw new Error("boom"); }));
  assert.equal(res.status, 502);
  res = await get("/api/analytics/stock", fake((url) => (url.endsWith("2026-12-13.json") ? new Response("", { status: 302, headers: { location: "https://evil.test/" } }) : undefined)));
  assert.equal(res.status, 502);
});

test("a body that is not JSON answers 502 and is not passed on", async () => {
  const res = await get("/api/analytics/crypto", fake((url) => (url.endsWith("2026-12-14.json") ? new Response("<html>not json</html>", { status: 200 }) : undefined)));
  assert.equal(res.status, 502);
  const text = await res.text();
  assert.doesNotMatch(text, /html/);
  assert.equal(JSON.parse(text).error, "upstream failed");
});

test("a query key answers 400 and no upstream is called", async () => {
  for (const q of ["?from=2026-12-01", "?day=2026-12-01", "?x=1", "?after=2026-12-01T00:00:00Z"]) {
    const f = fake();
    const res = await get(`/api/analytics/stock${q}`, f);
    assert.equal(res.status, 400, q);
    assert.equal(f.calls.length, 0, q);
  }
});

test("a method but GET answers 405", async () => {
  for (const method of ["POST", "PUT", "DELETE", "PATCH"]) {
    const f = fake();
    const res = await handle(new Request("https://cockpit.test/api/analytics/stock", { method, body: method === "DELETE" ? undefined : "{}" }), ENV, { fetch: f, now: () => NOW, cache: makeCache() });
    assert.equal(res.status, 405, method);
    assert.equal(f.calls.length, 0);
  }
});

test("the broker key is not sent on these reads, and the Worker needs no secret for them", async () => {
  const f = fake();
  const res = await handle(new Request("https://cockpit.test/api/analytics/stock"), {}, { fetch: f, now: () => NOW, cache: makeCache() });
  assert.equal(res.status, 200);
  for (const c of f.calls) {
    const names = Object.keys(c.init.headers || {}).map((n) => n.toLowerCase());
    assert.ok(!names.some((n) => n.startsWith("apca-")), c.url);
    assert.equal(c.init.method, "GET");
    assert.equal(c.init.redirect, "manual");
  }
  const f2 = fake();
  await get("/api/analytics/stock", f2);
  assert.doesNotMatch(JSON.stringify(f2.calls), /TESTKEYID|TESTSECRET/);
});

test("a second call inside the cache time does not fetch again; after it, it does", async () => {
  const cache = makeCache();
  const f = fake();
  await get("/api/analytics/stock", f, NOW, cache);
  assert.equal(f.calls.length, 10);
  const again = await get("/api/analytics/stock", f, NOW + ANALYTICS_TTL_MS - 1, cache);
  assert.equal(again.status, 200);
  assert.equal(f.calls.length, 10);
  assert.equal((await again.json()).days.length, 1);
  await get("/api/analytics/stock", f, NOW + ANALYTICS_TTL_MS, cache);
  assert.equal(f.calls.length, 20);
  // the other tracks keep their short time
  assert.equal(ANALYTICS_TTL_MS, 300_000);
});

test("a failure is not cached", async () => {
  const cache = makeCache();
  let bad = true;
  const f = fake((url) => (bad && url.endsWith("2026-12-10.json") ? new Response("x", { status: 503 }) : undefined));
  assert.equal((await get("/api/analytics/stock", f, NOW, cache)).status, 503);
  bad = false;
  assert.equal((await get("/api/analytics/stock", f, NOW + 1000, cache)).status, 200);
});

test("the options route reads results/spreadtrade/analytics, ten days, and answers the day file as it is", async () => {
  const f = fake((url) => {
    const m = url.match(/\/spreadtrade\/analytics\/(\d{4}-\d{2}-\d{2})\.json$/);
    return m && m[1] === "2026-12-11" ? new Response(fx("analytics-options-2026-12-11.json"), { status: 200 }) : undefined;
  });
  const res = await get("/api/analytics/options", f);
  assert.equal(res.status, 200);
  assert.equal(f.calls.length, 10);
  assert.deepEqual(f.calls.map((c) => c.url).sort(), DATES.map((d) => `https://raw.githubusercontent.com/${REPO}/main/results/spreadtrade/analytics/${d}.json`).sort());
  const body = await res.json();
  assert.deepEqual(body, { days: [{ date: "2026-12-11", file: JSON.parse(fx("analytics-options-2026-12-11.json")) }] });
  assert.equal((await get("/api/analytics/options?day=2026-12-11", fake())).status, 400);
});
