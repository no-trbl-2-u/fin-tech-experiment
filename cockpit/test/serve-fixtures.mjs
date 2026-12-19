// A dev-only server for looking at the page with the fixtures: serves cockpit/public/ and answers every /api/* route
// through the real Worker (`handle` of cockpit/src/worker.js) with a fake upstream that returns cockpit/test/fixtures/,
// so the answer shapes are the Worker's own. Node built-ins only. Listens on 127.0.0.1 only.
//
//   node cockpit/test/serve-fixtures.mjs <port> [--fail <upstream>=<status> ...] [--no-db] [--options [--halt]]
//   e.g. --fail ledger-stock=502 --fail account=401   (upstream names: see fixture-upstream.mjs upstreamName)
// /api/real reads a fake DB binding fed from fixtures/real-money.json, its times moved to the real clock so one copy is 2 hours old
// and one 40 hours old when you look; --no-db leaves the binding out (503, as the Worker answers without it).
//
// --options adds the options spread pot's history (orders-options.json, positions-options.json, ledger-options.jsonl, analytics-options-2026-12-11.json) to the
// fixture world; --halt reads ledger-options-halt.jsonl, the same ledger with an assignment and the halt it set. The page's clock is then the fixtures' "now"
// only when the browser's is set to it (a screenshot script sets 2026-12-12T23:31Z).
//
// It is for development only: nothing in wrangler.jsonc points at it and it is not under public/, so it never ships.
import http from "node:http";
import { readFile } from "node:fs/promises";
import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { handle, makeCache } from "../src/worker.js";
import { fixtureEnv, upstreamFetch, REAL_NOW } from "./fixture-upstream.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const PUB = path.resolve(here, "..", "public");
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8" };

const args = process.argv.slice(2);
const port = Number(args[0]);
if (!(port > 0 && port < 65536)) { process.stderr.write("usage: node cockpit/test/serve-fixtures.mjs <port> [--fail <upstream>=<status>]\n"); process.exit(2); }
const fail = {};
let noDb = false, withOptions = false, halt = false;
for (let i = 1; i < args.length; i++) {
  if (args[i] === "--no-db") noDb = true;
  else if (args[i] === "--options") withOptions = true;
  else if (args[i] === "--halt") halt = true;
  else if (args[i] === "--fail" && args[i + 1]) { const [k, v] = args[++i].split("="); fail[k] = Number(v) || 502; }
}
const env = fixtureEnv(noDb ? { db: "none" } : { db: { shiftMs: Date.now() - REAL_NOW } });
const cache = makeCache();
const fx = (f) => readFileSync(path.join(here, "fixtures", f), "utf8");
const mutate = !withOptions ? undefined : (name, body) => name === "ledger-options" ? fx(halt ? "ledger-options-halt.jsonl" : "ledger-options.jsonl")
  : name === "positions" ? JSON.stringify(JSON.parse(body).concat(JSON.parse(fx("positions-options.json"))))
  : name === "orders" ? JSON.stringify(JSON.parse(body).concat(JSON.parse(fx("orders-options.json"))).sort((a, b) => Date.parse(a.created_at) - Date.parse(b.created_at))) : body;
const deps = { fetch: upstreamFetch({ fail, mutate }), now: () => Date.now(), cache };

const server = http.createServer(async (req, res) => {
  try {
    const url = new URL(req.url, `http://127.0.0.1:${port}`);
    if (url.pathname.startsWith("/api/")) {
      const answer = await handle(new Request(url, { method: req.method }), env, deps);
      res.writeHead(answer.status, Object.fromEntries(answer.headers.entries()));
      res.end(Buffer.from(await answer.arrayBuffer()));
      return;
    }
    let rel = decodeURIComponent(url.pathname);
    if (rel.endsWith("/")) rel += "index.html";
    const file = path.resolve(PUB, "." + rel);
    if (!file.startsWith(PUB + path.sep)) { res.writeHead(404); res.end("not found"); return; }
    const body = await readFile(file);
    res.writeHead(200, { "content-type": TYPES[path.extname(file)] || "application/octet-stream", "cache-control": "no-store" });
    res.end(body);
  } catch {
    res.writeHead(404, { "content-type": "text/plain" });
    res.end("not found");
  }
});
server.listen(port, "127.0.0.1", () => process.stdout.write(`cockpit fixtures on http://127.0.0.1:${port}/\n`));
