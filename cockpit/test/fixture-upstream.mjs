// A fake upstream for the real Worker (cockpit/src/worker.js `handle`): each broker or GitHub URL the Worker asks for
// is answered from cockpit/test/fixtures/, so the page's tests and the dev fixture server get the Worker's own answer
// shapes and cannot drift from them. Node built-ins only. Development and tests only: never under public/.
import { readFileSync } from "node:fs";

const fx = (name) => readFileSync(new URL(`./fixtures/${name}`, import.meta.url), "utf8");

// Not keys: the Worker refuses to run without the two secret names set, and these strings are what it sends upstream
// to this fake, which never looks at them.
export const FAKE_ENV = Object.freeze({ APCA_API_KEY_ID: "fixture-not-a-key", APCA_API_SECRET_KEY: "fixture-not-a-secret" });

/** The name a fake failure is keyed by: the route's upstream, e.g. "account", "orders", "ledger-stock", "bars-stock". */
export function upstreamName(u) {
  if (u.host === "raw.githubusercontent.com") {
    if (u.pathname.endsWith("/paper-ledger/ledger.jsonl")) return "ledger-etf";
    if (u.pathname.endsWith("/daytrade-ledger/ledger.jsonl")) return "ledger-stock";
    if (u.pathname.endsWith("/crypto-ledger/ledger.jsonl")) return "ledger-crypto";
    if (u.pathname.endsWith("/spread-ledger/ledger.jsonl")) return "ledger-options";
    if (u.pathname.endsWith("/decisions.jsonl")) return "loop-decisions";
    if (u.pathname.endsWith("/config/STOP")) return "stop-flag";
    const day = u.pathname.match(/\/results\/(daytrade|cryptotrade|spreadtrade)\/analytics\/(\d{4}-\d{2}-\d{2})\.json$/);
    if (day) return `analytics-${day[1] === "daytrade" ? "stock" : day[1] === "cryptotrade" ? "crypto" : "options"}-${day[2]}`; // only the days with a fixture file are in FILES
    return "raw";
  }
  switch (u.pathname) {
    case "/v2/account": return "account";
    case "/v2/positions": return "positions";
    case "/v2/clock": return "clock";
    case "/v2/orders": return u.searchParams.get("status") === "open" ? "open-orders" : "orders";
    case "/v2/account/activities": return "fees";
    case "/v2/account/portfolio/history": return "history";
    case "/v2/stocks/bars": return u.searchParams.get("timeframe") === "5Min" ? "bars-intraday-stock" : "bars-stock";
    case "/v1beta3/crypto/us/bars": return u.searchParams.get("timeframe") === "5Min" ? "bars-intraday-crypto" : "bars-crypto";
    default: return "other";
  }
}

const FILES = {
  "ledger-etf": "ledger-etf.jsonl", "ledger-stock": "ledger-stock.jsonl", "ledger-crypto": "ledger-crypto.jsonl",
  // the options pot of the fixture world is flat: its ledger is empty (fixtures/ledger-options.jsonl and orders-options.json are the pot with history, used by the tests that add it)
  "ledger-options": "ledger-options-empty.jsonl", "loop-decisions": "loop-decisions.jsonl",
  account: "account.json", positions: "positions.json", clock: "clock.json", "open-orders": "orders-open.json", orders: "orders.json",
  fees: "fees.json", history: "account-history.json", "bars-stock": "bars-stock.json", "bars-crypto": "bars-crypto.json",
  "bars-intraday-stock": "bars-intraday-stock.json", "bars-intraday-crypto": "bars-intraday-crypto.json",
  // the day files of the two day-trading tracks (copies of results/*/analytics/); every other day answers 404
  "analytics-stock-2026-12-14": "analytics-stock-2026-12-14.json",
  "analytics-crypto-2026-12-12": "analytics-crypto-2026-12-12.json", "analytics-crypto-2026-12-14": "analytics-crypto-2026-12-14.json",
  "analytics-options-2026-12-11": "analytics-options-2026-12-11.json",   // the options pot (results/spreadtrade/analytics/)
};

/** The body for an upstream URL, with the broker's `after` honoured on orders and fees (rows after that time). */
export function fixtureFor(u, mutate) {
  const name = upstreamName(u);
  if (!FILES[name]) return null;
  let body = fx(FILES[name]);
  const after = u.searchParams.get("after");
  if (after && (name === "orders" || name === "fees")) {
    const t = Date.parse(after);
    const rows = JSON.parse(body).filter((r) => Date.parse(name === "orders" ? r.submitted_at : r.date + "T00:00:00Z") > t);
    body = JSON.stringify(rows);
  }
  return mutate ? mutate(name, body) : body;
}

/** A fetch for the Worker's `deps.fetch`. opts.fail: {upstreamName: status} answers that upstream with the status (e.g.
 *  {"ledger-stock": 502, account: 401}); opts.mutate(name, body) -> body changes a fixture on the way out. */
export function upstreamFetch(opts = {}) {
  return async (url) => {
    const u = new URL(url);
    const name = upstreamName(u);
    if (opts.fail && opts.fail[name]) return new Response(JSON.stringify({ message: "fixture failure" }), { status: opts.fail[name] });
    const body = fixtureFor(u, opts.mutate);
    if (body === null) return new Response("404: Not Found", { status: 404 });
    return new Response(body, { status: 200 });
  };
}

// ---- /api/real: a fake D1 binding fed from fixtures/real-money.json (chunk 41.9) ----
// The Worker's `real()` only calls env.DB.prepare(sql).all(). This answers that one statement the way D1 would for the
// table real_money: the newest 30 rows of each last4, ordered by last4 then newest first, with `rn` and `positions_json`.
const REAL_NOW = Date.parse("2026-12-12T23:30:00Z");   // the fixtures' "now"; rows are written as hours before it

/** A fake DB. opts: {rows (default: the fixture's), shiftMs (move every as_of_utc later by this much, for the dev server,
 *  whose clock is the real one), throws (the statement fails), results (answer this instead of rows, as D1's `results`)}. */
export function fakeRealDb(opts = {}) {
  const rows = (opts.rows || JSON.parse(fx("real-money.json")).rows).map((r) => ({ ...r }));
  const calls = [];
  return {
    calls,
    prepare(sql) {
      calls.push(sql);
      return {
        all: async () => {
          if (opts.throws) throw new Error("fixture D1 failure");
          if (opts.results !== undefined) return { results: opts.results };
          const by = {};
          for (const r of rows) (by[r.last4] ||= []).push(r);
          const out = [];
          for (const k of Object.keys(by).sort()) {
            by[k].sort((a, b) => (a.as_of_utc < b.as_of_utc ? 1 : -1)).forEach((r, i) => {
              const { positions, ...cols } = r;
              if (i < 30) out.push({ ...cols, as_of_utc: opts.shiftMs ? new Date(Date.parse(r.as_of_utc) + opts.shiftMs).toISOString().replace(".000", "") : r.as_of_utc,
                                     positions_json: typeof positions === "string" ? positions : JSON.stringify(positions), rn: i + 1 });
            });
          }
          return { results: out };
        },
      };
    },
  };
}

/** The Worker's env for the fixtures: the two fake secret names and, unless opts.db === "none", a fake DB.
 *  opts.db: "none" (no binding: /api/real answers 503), a fakeRealDb opts object, or omitted (the fixture rows). */
export function fixtureEnv(opts = {}) {
  if (opts.db === "none") return FAKE_ENV;
  return { ...FAKE_ENV, DB: fakeRealDb(opts.db || {}) };
}
export { REAL_NOW };
