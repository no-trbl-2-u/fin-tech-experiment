// The page's state from the fixtures, built exactly as the page builds it: the real poller reads every route from the
// real Worker (`handle`), whose upstream is the fixture fake; page.js `assemble` turns the panels into the state; the
// view modules draw it. Fake clock and timers, no network. Used by page.test.mjs.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import path from "node:path";
import { handle, makeCache } from "../src/worker.js";
import { fixtureEnv, upstreamFetch } from "./fixture-upstream.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
export const PUB = path.join(here, "..", "public");
const require = createRequire(import.meta.url);
export const core = require(path.join(PUB, "core.js"));
export const ui = require(path.join(PUB, "ui.js"));
export const chart = require(path.join(PUB, "chart.js"));
export const marks = require(path.join(PUB, "marks.js"));
export const page = require(path.join(PUB, "page.js"));
const { createPoller } = require(path.join(PUB, "poller.js"));
export const limits = JSON.parse(readFileSync(path.join(PUB, "limits.json"), "utf8"));
export const VIEWS = Object.fromEntries(["overview", "track", "options", "trends", "architecture", "real", "checks-strip", "real-strip", "why"].map((n) => {
  const v = require(path.join(PUB, "views", n + ".js"));
  return [v.name, v];
}));

export const T0 = Date.parse("2026-12-12T23:30:00Z");   // the fixtures' "now" (cockpit/test/fixtures/README.md)
const flush = async () => { for (let i = 0; i < 12; i++) await new Promise((r) => setImmediate(r)); };

export class Clock {
  constructor(t0 = T0) { this.t = t0; this.timers = []; this.seq = 0; }
  now = () => this.t;
  setTimeout = (fn, ms) => { const id = ++this.seq; this.timers.push({ id, at: this.t + ms, fn }); return id; };
  clearTimeout = (id) => { this.timers = this.timers.filter((x) => x.id !== id); };
}

/** Run the poller against the Worker until every panel has answered, set the bars query as the page does, and return
 *  {state, poller, clock, render(hash)}. opts: {fail, mutate (see fixture-upstream), extraOrders, ageMs (clock moved on
 *  after the reads), now, limits, db ("none" = no DB binding, as the dev server without one; or a fakeRealDb opts object)}. */
export async function load(opts = {}) {
  const clock = new Clock(opts.t0 || T0);
  const cache = makeCache();
  const worker = (url) => handle(new Request("https://cockpit.test" + url), fixtureEnv({ db: opts.db }), { fetch: upstreamFetch(opts), now: clock.now, cache });
  const poller = createPoller({ fetch: worker, now: clock.now, setTimeout: clock.setTimeout, clearTimeout: clock.clearTimeout });
  poller.start();
  await flush();
  const lim = opts.limits === undefined ? limits : opts.limits;
  const first = page.assemble(poller.all(), lim, clock.now(), { extraOrders: opts.extraOrders });
  if (first.wantBars) poller.setParams("bars", first.wantBars);
  if (first.wantIntraday) poller.setParams("bars-intraday", first.wantIntraday);
  await flush();
  clock.t += opts.ageMs === undefined ? 5000 : opts.ageMs;
  const state = page.assemble(poller.all(), lim, clock.now(), { extraOrders: opts.extraOrders, limitsError: lim ? null : { message: "limits.json: HTTP 404" } });
  const render = (hash, width = 1100, ui) => {
    const out = page.renderView(VIEWS, hash, state, { width, ui });
    return { ...out, page: out.checks + out.html };
  };
  return { state, poller, clock, render, wantBars: first.wantBars };
}
