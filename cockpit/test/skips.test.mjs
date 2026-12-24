// Spec 41, chunk "skips-view": the "Passed over" panel of the stock and crypto track views, and core.passedOver, the pure
// function behind its header. The day files are the real ones (fixtures/analytics-*.json) and small hand-made ones.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { load, core, ui, PUB } from "./page-harness.mjs";

const FIX = path.join(PUB, "..", "test", "fixtures");
const fixture = (f) => JSON.parse(fs.readFileSync(path.join(FIX, f), "utf8"));
const NOW = Date.parse("2026-12-15T10:00:00Z");   // the Worker then asks for 2026-12-15 back to 2026-12-06
const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} is ${b}`);

// ---- the pure function ----

test("passedOver: the real stock file, which has none of the four new keys", () => {
  const file = fixture("analytics-stock-2026-12-14.json");
  const r = core.passedOver(file);
  assert.equal(r.date, "2026-12-14");
  assert.equal(r.count, 21);
  assert.equal(r.rows.length, 21);
  const rs = file.passed_over.map((x) => x.result_r);
  assert.equal(r.withResult, rs.filter((x) => x !== null).length);
  near(r.sumR, rs.filter((x) => x !== null).reduce((a, b) => a + b, 0));
  near(r.sumR, -10.8109);
  assert.equal(r.gained, 2, "two records have a result above zero");
  assert.equal(r.gained, rs.filter((x) => x !== null && x > 0).length);
  assert.equal(r.forCash, null, "an old file holds no reasons: null, not 0");
  assert.deepEqual(r.rows[0], { symbol: "CRWV", seenUtc: null, outcome: null, why: "No reason on record", resultR: -1, resultPct: -4.5388, exitKind: "stop", missing: null });
  assert.deepEqual(r.rows.map((x) => x.symbol), file.passed_over.map((x) => x.symbol), "the file's own order");
});

const made = {
  date: "2026-12-15",
  passed_over: [
    { symbol: "AAA", hypothetical: true, exit_kind: "stop", result_r: -1, result_pct: -2.5, outcome: "skipped", reason: "cap", refusal_code: null, seen_utc: "2026-12-15T14:41:07Z" },
    { symbol: "BBB", hypothetical: true, exit_kind: "target", result_r: 2.5, result_pct: 5, outcome: "refused", reason: null, refusal_code: "cash_short", seen_utc: "2026-12-15T15:00:00Z" },
    { symbol: "CCC", hypothetical: true, exit_kind: "flatten", result_r: 0.5, result_pct: 1, outcome: "skipped", reason: "no_setup", refusal_code: null, seen_utc: "2026-12-15T15:30:00Z" },
    { symbol: "DDD", hypothetical: true, exit_kind: "other", result_r: null, result_pct: null, outcome: "skipped", reason: "time", refusal_code: null, seen_utc: "2026-12-15T21:30:00Z" },
    { symbol: "EEE", hypothetical: true, exit_kind: "open", result_r: 0, result_pct: 0, outcome: "skipped", reason: "", refusal_code: "", seen_utc: null },
    { symbol: "DDD", hypothetical: true, exit_kind: "other", result_r: null, result_pct: null, outcome: "skipped", reason: "halt", refusal_code: null, seen_utc: "2026-12-15T22:00:00Z" }
  ],
  missing: [
    { field: "result_pct", where: "passed_over DDD", why: "a percent sentence" },
    { field: "result_r", where: "passed_over DDD", why: "no bars after the entry window" },
    { field: "result_r", where: "passed_over DDD", why: "a second sentence for the same coin" },
    { field: "result_r", where: "day", why: "not for a coin" }
  ]
};

test("passedOver: a file with the four keys", () => {
  const r = core.passedOver(made);
  assert.equal(r.count, 6);
  assert.equal(r.withResult, 4);
  near(r.sumR, 2);
  assert.equal(r.gained, 2, "2.5 and 0.5 gained; the zero and the nulls did not");
  assert.equal(r.forCash, 2, "AAA for cap and BBB refused cash_short");
  assert.deepEqual(r.rows.map((x) => x.why), ["cap", "cash_short", "no_setup", "time", "No reason on record", "halt"]);
  assert.deepEqual(r.rows.map((x) => x.outcome), ["skipped", "refused", "skipped", "skipped", "skipped", "skipped"]);
  assert.equal(r.rows[0].seenUtc, "2026-12-15T14:41:07Z");
  assert.equal(r.rows[4].seenUtc, null);
  assert.equal(r.rows[3].resultR, null);
  assert.equal(r.rows[3].missing, "no bars after the entry window", "the missing entry of the symbol, preferring field result_r");
  assert.equal(r.rows[5].missing, "no bars after the entry window", "the first matching sentence for each record of that symbol");
  assert.equal(r.rows[0].missing, null, "a record with a result has no sentence");
});

test("passedOver: a null result is never counted as a loss or a gain, a zero is a result", () => {
  const r = core.passedOver({ date: "d", passed_over: [{ symbol: "X", result_r: null, result_pct: null }, { symbol: "Y", result_r: 0, result_pct: 0 }, { symbol: "Z", result_r: 1, result_pct: 2, outcome: "skipped", reason: "spread" }] });
  assert.equal(r.withResult, 2);
  assert.equal(r.gained, 1);
  assert.equal(r.sumR, 1);
  assert.equal(r.forCash, 0, "one record carries the outcome key, so a count of 0 is true");
});

test("passedOver: an empty passed_over, and no file", () => {
  const r = core.passedOver({ date: "2026-12-15", passed_over: [] });
  assert.deepEqual(r, { date: "2026-12-15", rows: [], count: 0, gained: 0, sumR: 0, withResult: 0, forCash: null });
  assert.equal(core.passedOver({ date: "2026-12-15" }).count, 0);
  assert.equal(core.passedOver(null).count, 0);
});

// ---- the page ----

const panelOf = (html, t) => {
  const i = html.indexOf('data-skips="' + t + '"');
  return i < 0 ? null : html.slice(html.lastIndexOf("<section", i), html.indexOf("</section>", i));
};
const figOf = (p, k) => { const m = p.match(new RegExp('data-k="' + k + '"[^>]*><span class="sub">[^<]*</span><b>([\\s\\S]*?)</b>')); assert.ok(m, "figure " + k); return m[1].replace(/<[^>]+>/g, "").trim(); };
const Rfmt = (v) => (v < 0 ? ui.MINUS : "+") + Math.abs(v).toFixed(2) + " R";

const L = await load({ t0: NOW });

test("the panel is on the stock and crypto views, after Money at work, and not on the ETF view", () => {
  for (const t of ["stock", "crypto"]) {
    const html = L.render(t).page;
    assert.ok(panelOf(html, t), t + ": there is a Passed over panel");
    assert.ok(panelOf(html, t).includes("Passed over"));
    assert.ok(html.indexOf('data-atwork="' + t + '"') < html.indexOf('data-skips="' + t + '"'), "after Money at work");
  }
  assert.ok(!L.render("etf").page.includes("data-skips"), "the ETF track has no skip log");
  assert.ok(!L.render("etf").page.includes("Passed over"));
});

test("#stock: the header figures are the pure function's and each line is a candidate", () => {
  const file = fixture("analytics-stock-2026-12-14.json"), r = core.passedOver(file), p = panelOf(L.render("stock").page, "stock");
  assert.ok(p.includes("2026-12-14"));
  assert.equal(figOf(p, "count"), "21");
  assert.equal(figOf(p, "gained"), String(r.gained));
  assert.equal(figOf(p, "sumr"), Rfmt(r.sumR));
  assert.ok(figOf(p, "cash").includes("no reasons"), "an old file: the header says the file holds no reasons, not 0");
  assert.equal((p.match(/<tr class="sk"/g) || []).length, 21);
  assert.ok(p.includes("hypothetical"));
  assert.ok(p.includes("No reason on record"));
  assert.ok(p.includes(Rfmt(-1)) && p.includes(ui.pct(-4.5388, 2)));
  const syms = [...p.matchAll(/<tr class="sk" data-symbol="([^"]*)"/g)].map((m) => m[1]);
  assert.deepEqual(syms, file.passed_over.map((x) => x.symbol));
});

test("#crypto: the latest day first, the missing sentence for a record with no result", () => {
  const p = panelOf(L.render("crypto").page, "crypto");
  assert.ok(p.includes("2026-12-14"));
  const file = fixture("analytics-crypto-2026-12-14.json");
  assert.equal(figOf(p, "count"), String(file.passed_over.length));
  assert.ok(p.includes("the coin was seen outside the entry window, where the rule enters nothing"));
  assert.ok(p.includes(">BTC/USD<") || p.includes("BTC/USD"));
});

test("the day control: an earlier day with a file, a day without one, today with none", () => {
  let p = panelOf(L.render("crypto", 1100, { mode: {}, sym: {}, skipDay: { crypto: "2026-12-12" } }).page, "crypto");
  const old = core.passedOver(fixture("analytics-crypto-2026-12-12.json"));
  assert.ok(p.includes("2026-12-12"));
  assert.equal(figOf(p, "count"), String(old.count));
  assert.ok(p.includes("the bars could not be read (ConnectionError)"));
  assert.match(p, /data-skip-day="2026-12-14"[^>]*aria-pressed="false"/);
  assert.match(p, /data-skip-day="2026-12-12"[^>]*aria-pressed="true"/);
  assert.match(p, /data-skip-day="2026-12-13"/, "a day with no file is on the control too");
  assert.equal((p.match(/data-skip-day="/g) || []).length, 10, "the last ten UTC days");
  p = panelOf(L.render("crypto", 1100, { mode: {}, sym: {}, skipDay: { crypto: "2026-12-13" } }).page, "crypto");
  assert.ok(p.includes("No skip log for this day"));
  assert.ok(!p.includes('class="sk"'));
  p = panelOf(L.render("crypto", 1100, { mode: {}, sym: {}, skipDay: { crypto: "2020-01-01" } }).page, "crypto");
  assert.ok(p.includes("2026-12-14") && !p.includes("No skip log for this day"), "a day outside the ten falls back to the latest");
});

test("an answer with no day at all says No skip log for today", async () => {
  const E = await load({ t0: Date.parse("2026-12-12T23:30:00Z") });
  const p = panelOf(E.render("stock").page, "stock");
  assert.ok(p.includes("No skip log for this day"));
  assert.ok(p.includes("2026-12-12"), "the day is today");
  assert.ok(!p.includes('class="sk"'));
});

test("a string of the file with markup in it is escaped", async () => {
  const bad = "<script>alert(1)</script>";
  const E = await load({
    t0: NOW,
    mutate: (name, body) => {
      if (name !== "analytics-crypto-2026-12-14") return body;
      const f = JSON.parse(body);
      f.passed_over[0].reason = bad; f.passed_over[0].outcome = "<b>x</b>"; f.passed_over[1].refusal_code = "<img src=x>";
      f.passed_over[2].symbol = "<i>S</i>"; f.missing.push({ field: "result_r", where: "passed_over " + f.passed_over[2].symbol, why: "<u onclick=1>why</u>" });
      return JSON.stringify(f);
    }
  });
  const p = panelOf(E.render("crypto").page, "crypto");
  assert.ok(!p.includes("<script>") && !p.includes("<img src=x>") && !p.includes("<i>S</i>") && !p.includes("<u onclick") && !p.includes("<b>x</b>"));
  assert.ok(p.includes("&lt;script&gt;alert(1)&lt;/script&gt;"));
  assert.ok(p.includes("&lt;u onclick=1&gt;why&lt;/u&gt;"));
});

test("with the new keys the header counts cap and cash_short", async () => {
  const E = await load({
    t0: NOW,
    mutate: (name, body) => {
      if (name !== "analytics-stock-2026-12-14") return body;
      const f = JSON.parse(body);
      f.passed_over[0].outcome = "skipped"; f.passed_over[0].reason = "cap"; f.passed_over[0].seen_utc = "2026-12-14T14:41:07Z";
      f.passed_over[1].outcome = "refused"; f.passed_over[1].refusal_code = "cash_short";
      return JSON.stringify(f);
    }
  });
  const p = panelOf(E.render("stock").page, "stock");
  assert.equal(figOf(p, "cash"), "2");
  assert.ok(p.includes("cap") && p.includes("cash_short"));
  assert.ok(p.includes("14:41:07"), "the seen time");
});

test("the panel follows the page's marks: stale when the answer is old, dead when the route fails", async () => {
  // the skip log is read every 5 minutes: 2 minutes old is live, past 6 minutes (due, plus 60 s) it is stale
  assert.match(panelOf((await load({ t0: NOW, ageMs: 120000 })).render("stock").page, "stock"), /data-fresh="live"/);
  const S = await load({ t0: NOW, ageMs: 400000 });
  assert.match(panelOf(S.render("stock").page, "stock"), /data-fresh="stale"/);
  assert.match(panelOf(L.render("stock").page, "stock"), /data-fresh="live"/);
  const D = await load({ t0: NOW, fail: { "analytics-stock-2026-12-14": 500 } });
  const p = panelOf(D.render("stock").page, "stock");
  assert.match(p, /data-panels="analytics-stock"/);
  assert.match(p, /data-fresh="(failed|dead)"/);
  assert.ok(p.includes("No answer from") && p.includes("/api/analytics/stock"));
  assert.ok(!p.includes("No skip log"), "a failed route is not an empty day");
  assert.ok(p.includes(ui.NONE));
  assert.ok(panelOf(D.render("crypto").page, "crypto").includes('class="sk"'), "the other track is untouched");
});
