// The cockpit Worker: it only reads (spec 41, chunk 41.4, A9, A10, A11).
//
// handle(request, env, deps) is the whole router and touches nothing global: deps = { fetch, now, cache }. The tests
// call it with a fake fetch, a fake clock and a fresh cache. The default export is the thin Worker wrapper.
//
// What a browser can do here:
//  - any method but GET is answered 405 before anything else runs;
//  - a path that is not a route of ROUTES is answered 404;
//  - a query key a route does not accept, a repeated key or a value outside its pattern is answered 400.
// Nothing a browser sends picks an upstream host or path: both come from ROUTES, and the only browser values that reach
// an upstream are the checked query values, as query parameters.
//
// The broker key (secrets APCA_API_KEY_ID and APCA_API_SECRET_KEY) goes only to the hosts of KEYED_HOSTS, as headers.
// It is never in an answer, never in a log (this file logs nothing) and never in an error body: an upstream error body
// is not passed on, the Worker answers its own small JSON with the status, the route's name and the upstream's key.
//
// Bodies are passed through as text and never parsed (free plan: 10 ms CPU a request). A route with several upstreams
// answers {key: body, ...}, built by joining the raw texts. The one exception is the analytics routes, which parse each
// day file once to check it is JSON (about 36 KB in all). Their dates come from the Worker's own clock, not the browser.

import { KEYED_HOSTS, ALLOWED_HOSTS, routeFor, checkQuery } from "./routes.js";
import { COMMIT } from "./commit.js";

export const TTL_MS = 10_000;
// A day-file answer (analytics) changes at most a few times a day, so it is kept as long as the page polls it.
export const ANALYTICS_TTL_MS = 300_000;
export const CACHE_MAX = 64;
export const SECRET_NAMES = Object.freeze(["APCA_API_KEY_ID", "APCA_API_SECRET_KEY"]);

// A best-effort cache in this isolate's memory: two tabs in the same isolate cost one broker call. Isolates are not
// shared, so a second isolate fetches again; that is accepted. The Cache API is not used because it has no effect on
// *.workers.dev, where this site lives. get/set take the time from the caller so a test drives it with a fake clock.
export function makeCache({ ttlMs = TTL_MS, max = CACHE_MAX } = {}) {
  const map = new Map();
  return {
    get(key, nowMs) {
      const e = map.get(key);
      if (!e) return undefined;
      if (nowMs - e.at >= (e.ttl ?? ttlMs) || nowMs < e.at) { map.delete(key); return undefined; }
      return e.value;
    },
    set(key, value, nowMs, ttl) { // ttl: this entry's own time to live (ms), else the cache's
      map.delete(key);
      map.set(key, { at: nowMs, value, ttl });
      for (const [k, e] of map) {
        if (map.size <= max) break;
        if (nowMs - e.at >= (e.ttl ?? ttlMs)) map.delete(k);
      }
      while (map.size > max) map.delete(map.keys().next().value); // oldest first
    },
    get size() { return map.size; },
  };
}

let isolateCache; // made on first use, one for the isolate

const BASE = { "cache-control": "no-store", "x-content-type-options": "nosniff" };

function json(status, obj, extra = {}) {
  return new Response(JSON.stringify(obj), { status, headers: { ...BASE, "content-type": "application/json; charset=utf-8", ...extra } });
}

// A failure the Worker words itself. detail never holds anything from an upstream body or the browser.
function fail(status, route, extra = {}) {
  return json(status, { error: extra.error || "failed", route: route && route.name, ...extra });
}

// The upstream URL: host and path come from the table; the only browser values are the checked query ones.
// A day-file upstream (up.days) also takes `date`, a YYYY-MM-DD the Worker formatted from its own clock, never from the
// browser (A10): the path is the table's fixed prefix plus that date.
export function upstreamUrl(up, params, date) {
  const u = new URL(`https://${up.host}${up.path}${date === undefined ? "" : `${date}.json`}`);
  for (const [k, v] of Object.entries(up.fixed)) u.searchParams.set(k, v);
  for (const [from, to] of Object.entries(up.pass)) {
    if (from === "symbols" && up.symbols) {
      const list = syms(params.symbols, up.symbols);
      if (list.length) u.searchParams.set(to, list.join(","));
    } else if (Object.hasOwn(params, from)) {
      u.searchParams.set(to, params[from]);
    }
  }
  return u;
}

// The browser's symbols that an upstream is asked for: a crypto pair has "/", a stock does not.
function syms(value, kind) {
  const all = (value || "").split(",").filter(Boolean);
  return all.filter((s) => s.includes("/") === (kind === "crypto"));
}

// An upstream that would be asked for no symbol is not called; its part of the answer is an empty bars page.
const EMPTY_BARS = '{"bars":{},"next_page_token":null}';
function skipped(up, params) {
  return Boolean(up.symbols) && up.pass.symbols !== undefined && syms(params.symbols, up.symbols).length === 0;
}

async function callUpstream(up, params, env, deps, date) {
  if (skipped(up, params)) return { ok: true, status: 200, text: EMPTY_BARS };
  const url = upstreamUrl(up, params, date);
  if (!ALLOWED_HOSTS.includes(url.hostname) || url.protocol !== "https:") return { ok: false, status: 502 }; // cannot happen
  const headers = { accept: "application/json, text/plain" };
  if (up.keyed && KEYED_HOSTS.includes(url.hostname)) {
    headers["APCA-API-KEY-ID"] = env.APCA_API_KEY_ID;
    headers["APCA-API-SECRET-KEY"] = env.APCA_API_SECRET_KEY;
  }
  let res;
  try {
    // "manual": a redirect is a failure here, so the key is never sent to wherever a redirect points
    res = await deps.fetch(url.toString(), { method: "GET", headers, redirect: "manual" });
  } catch {
    return { ok: false, status: 502 };
  }
  const status = res.status;
  if (status < 200 || status > 299) return { ok: false, status: status >= 400 && status <= 599 ? status : 502 };
  let text;
  try { text = await res.text(); } catch { return { ok: false, status: 502 }; }
  // belt and braces: an upstream (of any host) that echoed the key in a success body is a failure, never passed on
  if ((leaks(text, env.APCA_API_KEY_ID) || leaks(text, env.APCA_API_SECRET_KEY))) return { ok: false, status: 502 };
  return { ok: true, status, text };
}

function leaks(text, secret) {
  return typeof secret === "string" && secret.length > 0 && text.includes(secret);
}

function cacheKey(route, params) {
  return `${route.name}?${Object.keys(params).sort().map((k) => `${k}=${params[k]}`).join("&")}`;
}

export async function handle(request, env = {}, deps = {}) {
  if (request.method !== "GET") return json(405, { error: "method not allowed" }, { allow: "GET" });
  let url;
  try { url = new URL(request.url); } catch { return json(400, { error: "bad url" }); }
  const route = routeFor(url.pathname);
  if (!route) return json(404, { error: "not found" });
  try {
    const q = checkQuery(route, url.searchParams);
    if (!q.ok) return fail(400, route, { error: "query not accepted" });
    return await answer(route, q.params, env || {}, deps);
  } catch {
    return fail(500, route, { error: "internal error" });
  }
}

async function answer(route, params, env, deps) {
  const nowMs = () => (deps.now ? deps.now() : Date.now());
  if (route.name === "health") {
    const body = { commit: env.GIT_SHA || COMMIT, time: new Date(nowMs()).toISOString() };
    const v = env.CF_VERSION_METADATA && env.CF_VERSION_METADATA.id;
    if (v) body.version = String(v);
    return json(200, body);
  }
  if (route.name === "real") return real(route, env);

  const cache = deps.cache || (isolateCache ||= makeCache());
  const key = cacheKey(route, params);
  const hit = cache.get(key, nowMs());
  if (hit) return new Response(hit.body, { status: hit.status, headers: hit.headers });

  if (route.upstreams.length === 1 && route.upstreams[0].days) return analytics(route, env, cache, key, nowMs, deps);

  const needsKey = route.upstreams.some((u) => u.keyed);
  if (needsKey) {
    const missing = SECRET_NAMES.filter((n) => typeof env[n] !== "string" || env[n] === "");
    if (missing.length) return fail(503, route, { error: "missing secret", missing });
  }

  const parts = await Promise.all(route.upstreams.map((u) => callUpstream(u, params, env, deps)));

  if (route.name === "stop-flag") {
    const p = parts[0];
    if (p.ok) return remember(cache, key, nowMs(), json(200, { set: true }));
    if (p.status === 404) return remember(cache, key, nowMs(), json(200, { set: false }));
  }
  for (let i = 0; i < parts.length; i++) {
    if (!parts[i].ok) return fail(parts[i].status, route, { error: "upstream failed", upstream: route.upstreams[i].key, status: parts[i].status });
  }

  let body, type;
  if (route.upstreams.length === 1) {
    body = parts[0].text;
    type = route.upstreams[0].host === "raw.githubusercontent.com" ? "text/plain; charset=utf-8" : "application/json; charset=utf-8";
  } else {
    body = "{" + route.upstreams.map((u, i) => `${JSON.stringify(u.key)}:${parts[i].text.trim() || "null"}`).join(",") + "}";
    type = "application/json; charset=utf-8";
  }
  return remember(cache, key, nowMs(), new Response(body, { status: 200, headers: { ...BASE, "content-type": type } }));
}

// ---- /api/analytics/*: the last days' day files (A?analytics-route) ----
// The dates are the Worker's own clock: today (UTC) and the days before. The ten reads go out together, unkeyed. A 404 is
// a day without a session and is left out. Any other failure fails the route, worded by the Worker. A body that is not
// JSON is a 502. Each file is placed in the answer as the text the upstream sent (it was parsed once to check it).
function utcDays(nowMs, n) {
  return Array.from({ length: n }, (_, i) => new Date(nowMs - i * 86_400_000).toISOString().slice(0, 10));
}

async function analytics(route, env, cache, key, nowMs, deps) {
  const up = route.upstreams[0];
  const dates = utcDays(nowMs(), up.days);
  const parts = await Promise.all(dates.map((d) => callUpstream(up, {}, env, deps, d)));
  const days = [];
  for (let i = 0; i < parts.length; i++) {
    const p = parts[i];
    if (!p.ok && p.status === 404) continue;
    let status = p.status;
    if (p.ok) {
      try { JSON.parse(p.text); days.push(`{"date":"${dates[i]}","file":${p.text.trim()}}`); continue; } catch { status = 502; }
    }
    return fail(status, route, { error: "upstream failed", upstream: up.key, status });
  }
  const res = new Response(`{"days":[${days.join(",")}]}`, { status: 200, headers: { ...BASE, "content-type": "application/json; charset=utf-8" } });
  return remember(cache, key, nowMs(), res, ANALYTICS_TTL_MS);
}

// ---- /api/real: the D1 table real_money (chunk 41.9, A18) ----
// One fixed statement, no browser value in it (the route accepts no query key). Rows are copied by a scheduled Claude
// session (skill cockpit-real-money); the Worker only reads. The newest HISTORY_MAX copies of each account come back;
// the newest one of each also carries its positions. Only the eight columns of the contract are ever passed on.
export const HISTORY_MAX = 30;
export const REAL_SQL =
  "SELECT as_of_utc, account_label, last4, total_value, cash, equity_value, crypto_value, positions_json, rn FROM (" +
  "SELECT as_of_utc, account_label, last4, total_value, cash, equity_value, crypto_value, positions_json, " +
  "ROW_NUMBER() OVER (PARTITION BY last4 ORDER BY as_of_utc DESC) AS rn FROM real_money) " +
  `WHERE rn <= ${HISTORY_MAX} ORDER BY last4 ASC, as_of_utc DESC`;
const MONEY = ["total_value", "cash", "equity_value", "crypto_value"];

function realRow(r) {
  if (!r || typeof r !== "object") return null;
  if (typeof r.as_of_utc !== "string" || Number.isNaN(Date.parse(r.as_of_utc))) return null;
  if (typeof r.account_label !== "string" || typeof r.last4 !== "string" || !/^\d{4}$/.test(r.last4)) return null;
  const out = { account_label: r.account_label, last4: r.last4, as_of_utc: r.as_of_utc };
  for (const k of MONEY) {
    if (typeof r[k] !== "number" || !Number.isFinite(r[k])) return null;
    out[k] = r[k];
  }
  return out;
}

async function real(route, env) {
  if (!env.DB || typeof env.DB.prepare !== "function") return fail(503, route, { error: "database not bound" });
  let rows;
  try {
    const res = await env.DB.prepare(REAL_SQL).all();
    rows = res && res.results;
  } catch {
    return fail(502, route, { error: "database failed" });
  }
  if (!Array.isArray(rows)) return fail(502, route, { error: "database failed" });
  const accounts = [];
  const history = [];
  for (const r of rows) {
    const row = realRow(r);
    if (!row) return fail(500, route, { error: "malformed row" });
    if (r.rn === 1) {
      let positions;
      try { positions = JSON.parse(r.positions_json); } catch { positions = null; }
      if (!Array.isArray(positions)) return fail(500, route, { error: "malformed row" });
      accounts.push({ ...row, positions });
    }
    history.push(row);
  }
  return json(200, { accounts, history });
}

// Store a successful answer (as text and headers, so each hit is a new Response) and hand one back.
function remember(cache, key, nowMs, res, ttl) {
  return res.clone().text().then((body) => {
    const headers = Object.fromEntries(res.headers.entries());
    cache.set(key, { status: res.status, headers, body }, nowMs, ttl);
    return res;
  });
}

export default {
  async fetch(request, env) {
    return handle(request, env, { fetch: (u, i) => fetch(u, i), now: () => Date.now() });
  },
};
