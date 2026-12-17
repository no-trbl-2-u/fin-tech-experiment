// Spec 41, chunk "idle-measure": the "Money at work" panel on each track view, drawn from the fixtures through the real
// Worker, poller and page.js. The expected figures are worked out here with core.exposure, not typed in.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { load, core, ui, limits, PUB, T0 } from "./page-harness.mjs";
const SHARE_TRACKS = core.TRACKS.filter((t) => t !== "options");   // the three pots of shares; the options pot has its own tests (options.test.mjs)

const FIX = path.join(PUB, "..", "test", "fixtures");
const json = (f) => JSON.parse(fs.readFileSync(path.join(FIX, f), "utf8"));
const jsonl = (f) => fs.readFileSync(path.join(FIX, f), "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
const orders = json("orders.json"), fees = json("fees.json");
const ledgers = { etf: jsonl("ledger-etf.jsonl"), stock: jsonl("ledger-stock.jsonl"), crypto: jsonl("ledger-crypto.jsonl") };
const by = core.attribute(orders), fe = core.attributeFees(orders, fees);
const L = await load();
const NOW = L.clock.now();
const TODAY = new Date(NOW).toISOString().slice(0, 10);

function expected(t) {
  const range = L.state.range;
  const back = new Date(Date.parse(TODAY + "T00:00:00Z") - 13 * 86400000).toISOString().slice(0, 10);
  return core.exposure(by[t], fe, limits[t].pot_usd, {
    track: t, from: back > range.from ? back : range.from, to: TODAY, now: NOW, ledger: ledgers[t], takerBps: limits.crypto.fee_taker_bps,
    session: { start: limits.crypto.session_start, end: limits.crypto.session_end }
  });
}
const panel = (t) => {
  const html = L.render(t).page, i = html.indexOf('data-atwork="' + t + '"');
  assert.ok(i > 0, t + ": the Money at work panel is there");
  return html.slice(i, html.indexOf("</section>", i));
};
const figs = (x) => [ui.money(x.avgInvestedUsd), ui.money(x.peakInvestedUsd), ui.share(x.inMarketShare * 100, 0), ui.money(x.avgIdleUsd)];

for (const t of SHARE_TRACKS) {
  test(`#${t}: the Money at work panel shows the latest day's four figures and a bar a day`, () => {
    const rows = expected(t), last = rows[rows.length - 1], html = panel(t);
    assert.ok(html.includes("Money at work"));
    assert.deepEqual(L.state.tracks[t].exposure, rows, "page.js builds the rows core.exposure gives");
    const shown = [...html.matchAll(/<div class="xf"><span class="sub">([^<]*)<\/span><b>([\s\S]*?)<\/b><\/div>/g)].map((m) => [m[1], m[2].replace(/<[^>]+>/g, " ").replace(/&amp;/g, "&")]);
    const day = shown.slice(0, 4);
    assert.deepEqual(day.map((x) => x[0]), ["Average invested", "Peak invested", "Time in market", "Average idle"]);
    const f = figs(last);
    assert.ok(day[0][1].startsWith(f[0]), `${day[0][1]} starts with ${f[0]}`);
    assert.equal(day[1][1], f[1]); assert.equal(day[2][1], f[2]); assert.equal(day[3][1], f[3]);
    assert.equal((html.match(/class="xbar/g) || []).length, rows.length, "one bar a day");
    assert.ok(html.includes('data-day="' + last.day + '"'));
    if (t === "crypto") {
      assert.equal(shown.length, 8, "the UTC day and the 13:00 to 21:00 session");
      const s = figs(last.session);
      assert.equal(shown[5][1], s[1]); assert.equal(shown[6][1], s[2]); assert.equal(shown[7][1], s[3]);
    } else assert.equal(shown.length, 4);
  });
}

test("the fixtures' busy days are in the strip with their figures", () => {
  const rows = expected("stock"), busy = rows.find((r) => r.day === "2026-12-11");
  assert.ok(busy.peakInvestedUsd > 0, "the stock trader held shares on 2026-12-11");
  const html = panel("stock");
  const m = html.match(/<div class="xbar[^"]*" data-day="2026-12-11" title="([^"]*)"><i class="stock" style="height:([\d.]+)%">/);
  assert.ok(m, "the bar of 2026-12-11");
  assert.equal(Number(m[2]), Number((busy.avgInvestedUsd / busy.potUsd * 100).toFixed(1)));
  assert.ok(m[1].includes(ui.money(busy.avgInvestedUsd)));
});

test("with no orders read the panel says so and draws no figure", async () => {
  const E = await load({ fail: { orders: 503 } });
  const html = E.render("stock").page, i = html.indexOf('data-atwork="stock"');
  assert.ok(i > 0);
  const p = html.slice(i, html.indexOf("</section>", i));
  assert.ok(p.includes(ui.NONE));
  assert.ok(!p.includes('class="xbar'));
});
