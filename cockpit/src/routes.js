// The cockpit Worker's route table (spec 41, chunk 41.1, Contracts, A9, A10).
//
// A plain ES module with no import and no Node or Worker API, so the same file loads in a Cloudflare Worker and in
// the Node tests. Chunk 41.4 builds the Worker on top of it. Nothing in the Worker may choose an upstream host or
// path from anything a browser sends: the only upstream a request can reach is one entry of ROUTES, and the only
// browser values that reach it are the three query keys of QUERY, each checked against its pattern.
// Four tracks have a ledger route: etf, stock and crypto, and options (the options spread pot, branch spread-ledger).
//
// Every route is GET. Every upstream host is one of ALLOWED_HOSTS. validateRoutes() says what is wrong with a table;
// the node test refuses a table with a non-GET method or a host outside the three.

export const REPO = "no-trbl-2-u/fin-tech-experiment";

export const ALLOWED_HOSTS = Object.freeze([
  "paper-api.alpaca.markets",
  "data.alpaca.markets",
  "raw.githubusercontent.com",
]);

// Hosts that take the broker key (a Worker secret, sent as headers by the Worker, never to the browser).
export const KEYED_HOSTS = Object.freeze(["paper-api.alpaca.markets", "data.alpaca.markets"]);

// The query values a browser may send. Any other key, or a value outside its pattern, is answered 400.
export const QUERY = Object.freeze({
  after: /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,9})?(Z|[+-]\d{2}:\d{2})$/, // an ISO time
  symbols: /^[A-Za-z0-9/,]{1,200}$/, // letters, digits, "/" and ","
  from: /^\d{4}-\d{2}-\d{2}$/, // a date
});

export const ANALYTICS_DAYS = 10;

const ledger = (branch) => `/${REPO}/${branch}/ledger.jsonl`;

// One route:
//   name      the route's name (an upstream failure is passed on with it, A11)
//   path      the path the Worker answers
//   method    "GET"
//   query     the browser query keys this route accepts (keys of QUERY); empty means none
//   pollSec   how often the page asks (documentation for the page; the Worker does not use it)
//   upstreams the upstream calls behind it, [] for a route with none. One upstream:
//     key       the name of its part in the answer (a route with several upstreams answers {key: body, ...})
//     method    "GET"
//     host      one of ALLOWED_HOSTS
//     path      the fixed upstream path
//     fixed     fixed upstream query parameters, as written here
//     pass      browser query key -> upstream query key, for the keys the browser may send
//     symbols   "stock" or "crypto": which of the browser's symbols this upstream is asked for
//     keyed     true when the broker key goes with the request
//     days      only on a day-file upstream (the analytics routes): a whole number from 1 to 31. The path is then a fixed
//               prefix that ends in "/analytics/", and the Worker asks for the last `days` UTC days, one file each
//               (prefix + YYYY-MM-DD + ".json"). The date is the Worker's own clock, never the browser's: the route
//               accepts no query key, so A10 holds unchanged. A day with no file (404) is left out of the answer.
export const ROUTES = Object.freeze([
  {
    name: "live", path: "/api/live", method: "GET", query: [], pollSec: 30,
    upstreams: [
      { key: "account", method: "GET", host: "paper-api.alpaca.markets", path: "/v2/account", fixed: {}, pass: {}, keyed: true },
      { key: "positions", method: "GET", host: "paper-api.alpaca.markets", path: "/v2/positions", fixed: {}, pass: {}, keyed: true },
      { key: "openOrders", method: "GET", host: "paper-api.alpaca.markets", path: "/v2/orders", fixed: { status: "open", nested: "true", limit: "500", direction: "asc" }, pass: {}, keyed: true },
      { key: "clock", method: "GET", host: "paper-api.alpaca.markets", path: "/v2/clock", fixed: {}, pass: {}, keyed: true },
    ],
  },
  {
    name: "orders", path: "/api/orders", method: "GET", query: ["after"], pollSec: 30,
    upstreams: [
      { key: "orders", method: "GET", host: "paper-api.alpaca.markets", path: "/v2/orders", fixed: { status: "all", nested: "true", limit: "500", direction: "asc" }, pass: { after: "after" }, keyed: true },
    ],
  },
  {
    name: "fees", path: "/api/fees", method: "GET", query: ["after"], pollSec: 300,
    upstreams: [
      { key: "fees", method: "GET", host: "paper-api.alpaca.markets", path: "/v2/account/activities", fixed: { activity_types: "FEE,CFEE", direction: "asc", page_size: "100" }, pass: { after: "after" }, keyed: true },
    ],
  },
  {
    name: "account-history", path: "/api/account-history", method: "GET", query: [], pollSec: 300,
    upstreams: [
      { key: "history", method: "GET", host: "paper-api.alpaca.markets", path: "/v2/account/portfolio/history", fixed: { timeframe: "1D", period: "1A" }, pass: {}, keyed: true },
    ],
  },
  {
    name: "bars", path: "/api/bars", method: "GET", query: ["symbols", "from"], pollSec: 300,
    upstreams: [
      { key: "stock", method: "GET", host: "data.alpaca.markets", path: "/v2/stocks/bars", fixed: { timeframe: "1Day", feed: "iex", adjustment: "raw", limit: "1000" }, pass: { symbols: "symbols", from: "start" }, symbols: "stock", keyed: true },
      { key: "crypto", method: "GET", host: "data.alpaca.markets", path: "/v1beta3/crypto/us/bars", fixed: { timeframe: "1Hour", limit: "1000" }, pass: { symbols: "symbols", from: "start" }, symbols: "crypto", keyed: true },
    ],
  },
  {
    // 5-minute bars for the session chart (the marks chunk): the same two upstreams and the same query keys as bars, only
    // the timeframe differs. Read-only, like every route.
    name: "bars-intraday", path: "/api/bars-intraday", method: "GET", query: ["symbols", "from"], pollSec: 300,
    upstreams: [
      { key: "stock", method: "GET", host: "data.alpaca.markets", path: "/v2/stocks/bars", fixed: { timeframe: "5Min", feed: "iex", adjustment: "raw", limit: "1000" }, pass: { symbols: "symbols", from: "start" }, symbols: "stock", keyed: true },
      { key: "crypto", method: "GET", host: "data.alpaca.markets", path: "/v1beta3/crypto/us/bars", fixed: { timeframe: "5Min", limit: "1000" }, pass: { symbols: "symbols", from: "start" }, symbols: "crypto", keyed: true },
    ],
  },
  ...[["etf", "paper-ledger"], ["stock", "daytrade-ledger"], ["crypto", "crypto-ledger"], ["options", "spread-ledger"]].map(([track, branch]) => ({
    name: `ledger-${track}`, path: `/api/ledger/${track}`, method: "GET", query: [], pollSec: 60,
    upstreams: [{ key: "ledger", method: "GET", host: "raw.githubusercontent.com", path: ledger(branch), fixed: {}, pass: {}, keyed: false }],
  })),
  {
    name: "loop-decisions", path: "/api/loop-decisions", method: "GET", query: [], pollSec: 300,
    upstreams: [{ key: "decisions", method: "GET", host: "raw.githubusercontent.com", path: `/${REPO}/paper-config/log/decisions.jsonl`, fixed: {}, pass: {}, keyed: false }],
  },
  ...[["stock", "daytrade"], ["crypto", "cryptotrade"], ["options", "spreadtrade"]].map(([track, dir]) => ({
    name: `analytics-${track}`, path: `/api/analytics/${track}`, method: "GET", query: [], pollSec: 300,
    upstreams: [{ key: "days", method: "GET", host: "raw.githubusercontent.com", path: `/${REPO}/main/results/${dir}/analytics/`, days: ANALYTICS_DAYS, fixed: {}, pass: {}, keyed: false }],
  })),
  {
    // 404 from upstream means the flag is not set (the Worker passes the status on; the page reads it as "not set")
    name: "stop-flag", path: "/api/stop-flag", method: "GET", query: [], pollSec: 60,
    upstreams: [{ key: "flag", method: "GET", host: "raw.githubusercontent.com", path: `/${REPO}/main/config/STOP`, fixed: {}, pass: {}, keyed: false }],
  },
  // No upstream: /api/real reads the D1 table real_money (chunk 41.9); /api/health names the deployed commit and the time.
  { name: "real", path: "/api/real", method: "GET", query: [], pollSec: 0, upstreams: [] },
  { name: "health", path: "/api/health", method: "GET", query: [], pollSec: 0, upstreams: [] },
]);

// What is wrong with a route table, as a list of text (empty when it is sound). The node test calls it on the real
// table (must be empty) and on bad tables (must not be).
export function validateRoutes(routes = ROUTES) {
  const bad = [];
  const seen = new Set();
  for (const r of routes) {
    const where = `route ${r && r.name}`;
    if (!r || typeof r.path !== "string" || !r.path.startsWith("/api/")) bad.push(`${where}: path must start with /api/`);
    if (r && seen.has(r.path)) bad.push(`${where}: path ${r.path} is listed twice`);
    if (r) seen.add(r.path);
    if (!r || r.method !== "GET") bad.push(`${where}: method must be GET, not ${r && r.method}`);
    for (const k of (r && r.query) || []) if (!Object.hasOwn(QUERY, k)) bad.push(`${where}: query key ${k} is not one of ${Object.keys(QUERY)}`);
    for (const u of (r && r.upstreams) || []) {
      const at = `${where} upstream ${u && u.key}`;
      if (!u || u.method !== "GET") bad.push(`${at}: method must be GET, not ${u && u.method}`);
      if (!u || !ALLOWED_HOSTS.includes(u.host)) bad.push(`${at}: host ${u && u.host} is not one of ${ALLOWED_HOSTS.join(", ")}`);
      if (!u || typeof u.path !== "string" || !u.path.startsWith("/")) bad.push(`${at}: path must start with /`);
      if (u && u.days !== undefined) {
        if (!Number.isInteger(u.days) || u.days < 1 || u.days > 31) bad.push(`${at}: days must be a whole number from 1 to 31`);
        if (typeof u.path !== "string" || !u.path.endsWith("/analytics/")) bad.push(`${at}: a days upstream path must end in /analytics/`);
      }
      for (const [from] of Object.entries((u && u.pass) || {})) {
        if (!(r.query || []).includes(from)) bad.push(`${at}: passes ${from}, which the route does not accept`);
      }
      if (u && u.keyed && !KEYED_HOSTS.includes(u.host)) bad.push(`${at}: only the broker hosts take the key`);
      if (u && !u.keyed && KEYED_HOSTS.includes(u.host)) bad.push(`${at}: a broker host needs the key`);
    }
  }
  return bad;
}

// The route for a path, or undefined.
export function routeFor(pathname, routes = ROUTES) {
  return routes.find((r) => r.path === pathname);
}

// A browser query checked against a route: {ok: true, params} or {ok: false, error}. A key the route does not accept,
// or a value outside its pattern, is an error (the Worker answers 400).
export function checkQuery(route, search) {
  const params = {};
  const entries = typeof search === "string" ? [...new URLSearchParams(search).entries()] : [...search.entries()];
  for (const [k, v] of entries) {
    if (!route.query.includes(k) || !Object.hasOwn(QUERY, k)) return { ok: false, error: `query key ${k} is not accepted` };
    if (Object.hasOwn(params, k)) return { ok: false, error: `query key ${k} is repeated` };
    if (!QUERY[k].test(v)) return { ok: false, error: `query value of ${k} is not in its pattern` };
    params[k] = v;
  }
  return { ok: true, params };
}
