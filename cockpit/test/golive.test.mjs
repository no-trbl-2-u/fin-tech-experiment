// Spec 41, chunk 41.10 (A21): what the repo can guard about the login. The login itself (Cloudflare Access) is set in
// the dashboard and only the owner can check it: docs/specs/cockpit.md, runbook step 6.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";

const root = new URL("../", import.meta.url);

// JSONC to JSON: drop // and /* */ comments outside strings, then trailing commas.
export function parseJsonc(text) {
  let out = "", i = 0, str = false;
  while (i < text.length) {
    const c = text[i], n = text[i + 1];
    if (str) { out += c; if (c === "\\") { out += n; i += 2; continue; } if (c === '"') str = false; i++; continue; }
    if (c === '"') { str = true; out += c; i++; continue; }
    if (c === "/" && n === "/") { while (i < text.length && text[i] !== "\n") i++; continue; }
    if (c === "/" && n === "*") { i = text.indexOf("*/", i + 2) + 2; continue; }
    out += c; i++;
  }
  return JSON.parse(out.replace(/,(\s*[}\]])/g, "$1"));
}

const cfg = parseJsonc(readFileSync(new URL("wrangler.jsonc", root), "utf8"));

test("wrangler.jsonc: the worker is fin-tech-cockpit on workers.dev, previews off, no route, no custom domain", () => {
  assert.equal(cfg.name, "fin-tech-cockpit");
  assert.equal(cfg.workers_dev, true);
  assert.equal(cfg.preview_urls, false);
  for (const k of ["routes", "route", "custom_domains", "zone_id", "account_id"]) assert.equal(k in cfg, false, k);
  assert.equal(JSON.stringify(cfg).includes("custom_domain"), false);
});

test("wrangler.jsonc: no build command of its own (Workers Builds does not honour it) and no plain variable holds a key", () => {
  assert.equal("build" in cfg, false);
  assert.equal("vars" in cfg && JSON.stringify(cfg.vars).match(/APCA|secret|key/i) !== null, false);
});

// Static files are served by Cloudflare behind the same Access gate as the Worker, so a data file would be gated too.
// This guards the one thing a code change could break: a number-bearing data file appearing in public/.
const ALLOWED_DATA = new Set(["limits.json", "architecture.json"]);
const DATA_EXT = /\.(json|jsonl|ndjson|csv|tsv|txt|xml|ya?ml|parquet|xlsx?|sqlite3?|db)$/i;

test("public/: no data file but limits.json and architecture.json", () => {
  const files = readdirSync(new URL("public/", root), { recursive: true });
  const data = files.filter((f) => DATA_EXT.test(f)).map((f) => f.split(/[\\/]/).pop());
  for (const f of data) assert.ok(ALLOWED_DATA.has(f), `public/${f} is a data file: it would be served as a static file`);
});

test("the guard itself: a comment stripper that keeps // inside strings", () => {
  assert.deepEqual(parseJsonc('{"a": "x//y", /* c */ "b": [1,],\n // d\n}'), { a: "x//y", b: [1] });
});
