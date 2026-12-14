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
    if (u.pathname.endsWith("/decisions.jsonl")) return "loop-decisions";
    if (u.pathname.endsWith("/config/STOP")) return "stop-flag";
    return "raw";
  }
  switch (u.pathname) {
    case "/v2/account": return "account";
    case "/v2/positions": return "positions";
    case "/v2/clock": return "clock";
    case "/v2/orders": return u.searchParams.get("status") === "open" ? "open-orders" : "orders";
    case "/v2/account/activities": return "fees";
    case "/v2/account/portfolio/history": return "history";
    case "/v2/stocks/bars": return "bars-stock";
    case "/v1beta3/crypto/us/bars": return "bars-crypto";
    default: return "other";
  }
}

const FILES = {
  "ledger-etf": "ledger-etf.jsonl", "ledger-stock": "ledger-stock.jsonl", "ledger-crypto": "ledger-crypto.jsonl", "loop-decisions": "loop-decisions.jsonl",
  account: "account.json", positions: "positions.json", clock: "clock.json", "open-orders": "orders-open.json", orders: "orders.json",
  fees: "fees.json", history: "account-history.json", "bars-stock": "bars-stock.json", "bars-crypto": "bars-crypto.json"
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
