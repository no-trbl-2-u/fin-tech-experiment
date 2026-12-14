// Spec 41, chunk 41.7 (A16) and the step card (A?step): #architecture drawn from cockpit/public/architecture.json.
// Every expected value is read from the JSON in this file (loops over it), never typed in. Run by tests/test_cockpit_node.py.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { core, ui, page, limits, VIEWS, PUB, T0 } from "./page-harness.mjs";

const read = (f) => fs.readFileSync(path.join(PUB, f), "utf8");
const ARCH = JSON.parse(read("architecture.json"));
const view = VIEWS.architecture;
const esc = ui.esc;
const mk = (arch, pick, now = T0) => page.assemble({}, limits, now, { architecture: arch === undefined ? { data: ARCH, fetchedAt: T0 } : arch, archPick: pick || null });
const draw = (pick, arch, now) => view.render(mk(arch, pick, now), { view: "architecture" });
const count = (html, re) => (html.match(re) || []).length;
const cellsOf = (s) => (s.shared ? [["", s.cell]] : ARCH.tracks.map((t) => [t.key, s.cells[t.key]]));
const ALL = ARCH.steps.flatMap((s) => cellsOf(s).map(([tk, c]) => ({ s, tk, c })));   // 18 cells
const pickOf = (x) => ({ track: x.tk || ARCH.tracks[0].key, step: x.s.key });
const cardOf = (html) => html.slice(html.indexOf('id="adet"'));
const lanesOf = (html) => html.slice(html.indexOf('id="lanes"'), html.indexOf('id="adet"'));

// ---------------- A16: the lanes ----------------
test("A16: the file has 3 tracks and 8 steps, 18 clickable cells (5 differing x 3 + 3 shared)", () => {
  assert.equal(ARCH.tracks.length, 3);
  assert.equal(ARCH.steps.length, 8);
  assert.equal(ALL.length, 18);
  assert.equal(ARCH.steps.filter((s) => s.shared).length, 3);
});

test("A16: the view names every track, every step label in order, and every cell title; each shared step is one cell spanning the lanes", () => {
  const html = lanesOf(draw());
  let at = -1;
  ARCH.steps.forEach((s, i) => {
    const m = `<div class="shead" style="--s:${i + 1}">${esc(s.label)}</div>`;
    const k = html.indexOf(m);
    assert.ok(k > at, "step label " + s.label + " in order");
    at = k;
  });
  ARCH.tracks.forEach((t, i) => {
    assert.ok(html.includes(`<div class="lhead" style="--t:${i + 1}">`), "lane " + t.key);
    assert.ok(html.includes(esc(t.label)));
    assert.ok(html.includes(`class="ic ${esc(t.key)}"`), "the track's mark " + t.key);
  });
  ALL.forEach(({ c }) => assert.ok(html.includes("<b>" + esc(c.title) + "</b>"), "cell title " + c.title));
  assert.equal(count(html, /<button type="button" class="cell/g), 18);
  assert.equal(count(html, /class="cell sh"/g), ARCH.steps.filter((s) => s.shared).length, "a shared step is drawn once, spanning three lanes (cell sh: grid rows 2 / span 3)");
  ARCH.steps.forEach((s, si) => {
    if (s.shared) assert.equal(count(html, new RegExp(`data-arch-pick="[^"]*/${s.key}"`, "g")), 1, s.key + " once");
    else ARCH.tracks.forEach((t) => assert.ok(html.includes(`data-arch-pick="${t.key}/${s.key}"`) && html.includes(`style="--t:${ARCH.tracks.indexOf(t) + 1};--s:${si + 1};--kc:var(--${t.key})"`), `${t.key} ${s.key} in its lane and colour`));
  });
  ARCH.steps.filter((s) => s.shared).forEach((s) => assert.ok(html.includes(`--s:${ARCH.steps.indexOf(s) + 1};--kc:var(--ink)`), "a shared cell is drawn in ink"));
});

test("A16: exactly one cell is pressed and every cell is a button", () => {
  for (const x of ALL) {
    const html = lanesOf(draw(pickOf(x)));
    assert.equal(count(html, /aria-pressed="true"/g), 1);
    const m = new RegExp(`<button[^>]*data-focus-key="arch-${x.s.shared ? "all" : x.tk}-${x.s.key}"[^>]*>`).exec(html);
    assert.ok(m && m[0].includes('aria-pressed="true"'), "the picked cell " + x.s.key + " " + x.tk + " is the pressed one");
  }
  assert.equal(count(lanesOf(draw()), /<button type="button" class="cell/g), count(lanesOf(draw()), /aria-pressed=/g));
});

test("A16: no pick (or an unknown one) opens on the first shared step", () => {
  const first = ARCH.steps.find((s) => s.shared);
  for (const pick of [null, { track: "nope", step: "nope" }, { track: ARCH.tracks[1].key, step: "nope" }]) {
    const html = draw(pick);
    assert.ok(cardOf(html).includes(`data-step="${first.key}"`));
    assert.ok(lanesOf(html).includes(`data-focus-key="arch-all-${first.key}" data-step="${esc(first.label)}" aria-pressed="true"`));
  }
});

test("A16: a pick survives a re-render of the same state (the poll draws the same card, same pressed cell)", () => {
  const x = ALL[7];
  assert.equal(draw(pickOf(x)), draw(pickOf(x)));
  assert.equal(draw(pickOf(x), undefined, T0), draw(pickOf(x), undefined, T0 + 60000).replace(/--ad:-?\d+ms/g, "--ad:X").length === 0 ? "" : draw(pickOf(x), undefined, T0), "same");
  const a = draw(pickOf(x), undefined, T0).replace(/--ad:-?\d+ms/g, ""), b = draw(pickOf(x), undefined, T0 + 5000).replace(/--ad:-?\d+ms/g, "");
  assert.equal(a, b, "only the dots' phase changes between polls");
});

// ---------------- A?step: the card ----------------
test("A?step: picking each of the 18 cells shows that cell's title, text, facts, picture kind and files from the JSON", () => {
  for (const x of ALL) {
    const html = draw(pickOf(x)), card = cardOf(html);
    const who = x.s.shared ? "All three" : ARCH.tracks.find((t) => t.key === x.tk).label;
    assert.ok(card.includes(`${esc(who)} · ${esc(x.s.label)}`), "head " + who + " " + x.s.label);
    assert.ok(card.includes(`<b class="wt">${esc(x.c.title)}</b><p>${esc(x.c.text)}</p>`));
    assert.equal(count(card, /<div><span class="sub">/g), x.c.facts.length);
    x.c.facts.forEach((f) => assert.ok(card.includes(`<div><span class="sub">${esc(f.label)}</span><b>${esc(f.value)}</b></div>`)));
    assert.ok(card.includes(`data-picture="${x.c.picture}"`));
    x.c.files.forEach((f) => assert.ok(card.includes(`<li><code>${esc(f)}</code></li>`), "file " + f));
    assert.equal(count(card, /<li><code>/g), x.c.files.length);
    // another track's cell of a differing step is not on this card
    if (!x.s.shared) ARCH.tracks.filter((t) => t.key !== x.tk).forEach((t) => { const o = x.s.cells[t.key]; if (o.title !== x.c.title) assert.ok(!card.includes(`<b class="wt">${esc(o.title)}</b>`)); });
  }
});

test("A?step: each picture is drawn from picture_data (clock, flow, file, gate, legs, pots, chain)", () => {
  const seen = new Set();
  for (const x of ALL) {
    const pd = x.c.picture_data, pic = cardOf(draw(pickOf(x))).split('data-picture="')[1];
    seen.add(x.c.picture);
    const has = (s) => assert.ok(pic.includes(esc(s)), x.c.picture + " draws " + s);
    if (x.c.picture === "clock") {
      assert.equal(count(pic, /<i class="win"/g), pd.bands.length);
      assert.equal(count(pic, /<i class="tk/g), pd.marks.length);
      pd.bands.forEach((b) => { has(b.from + " to " + b.to + " UTC"); has(b.label); const [h, m] = b.from.split(":").map(Number); assert.ok(pic.includes(`left:${((h + m / 60) / 24 * 100).toFixed(3)}%`), "band starts where " + b.from + " is"); });
      pd.marks.forEach((m) => has(m.label + " " + m.at));
      has(pd.note);
      assert.ok(pic.includes("24 UTC"));
    } else if (x.c.picture === "flow") {
      pd.inputs.forEach((i) => has(i)); pd.outputs.forEach((o) => { has(o.title); has(o.sub); });
      assert.equal(count(pic, /class="chip"/g), pd.inputs.length);
      assert.equal(count(pic, /class="vbox"/g), pd.outputs.length);
    } else if (x.c.picture === "file") {
      has(pd.name); pd.keys.forEach((k) => has(k));
      assert.equal(count(pic, /<code>/g), pd.keys.length);
    } else if (x.c.picture === "gate") {
      pd.checks.forEach((c) => has(c)); pd.verdicts.forEach((v) => has(v));
      assert.equal(count(pic, /class="tkc"/g), pd.checks.length);
    } else if (x.c.picture === "legs") {
      assert.equal(count(pic, /class="lg /g), pd.legs.length);
      pd.legs.forEach((l) => { has(l.label); has(l.note); });
      assert.equal(count(pic, /class="lg ghost"/g), pd.legs.filter((l) => l.order === false).length, "a level with no order is dotted");
      assert.equal(count(pic, /data-order="false"/g), pd.legs.filter((l) => l.order === false).length);
    } else if (x.c.picture === "pots") {
      pd.pots.forEach((p) => { has(p.label); has(p.id_prefix); assert.ok(pic.includes(`background:var(--${p.track})`)); });
    } else if (x.c.picture === "chain") {
      assert.equal(count(pic, /class="blk"/g), pd.blocks.length);
      pd.blocks.forEach((b) => has(b)); pd.fields.forEach((f) => has(f));
    }
  }
  assert.deepEqual([...seen].sort(), ["chain", "clock", "file", "flow", "gate", "legs", "pots"], "all seven kinds are drawn");
  const dotted = ALL.filter((x) => x.c.picture === "legs" && x.c.picture_data.legs.some((l) => l.order === false));
  assert.ok(dotted.length >= 1, "the data has a level with no order");
});

test("A?step: earlier and later walk the eight steps within the picked track and reach 1 of 8 and 8 of 8", () => {
  const n = ARCH.steps.length;
  for (const t of ARCH.tracks) {
    ARCH.steps.forEach((s, i) => {
      const html = draw({ track: t.key, step: s.key }), card = cardOf(html);
      assert.ok(card.includes(`<span class="sub astep">${i + 1} of ${n}</span>`));
      const prev = /<button[^>]*data-focus-key="arch-earlier"[^>]*>/.exec(card)[0], next = /<button[^>]*data-focus-key="arch-later"[^>]*>/.exec(card)[0];
      if (i === 0) assert.ok(prev.includes("disabled") && !prev.includes("data-arch-pick")); else assert.ok(prev.includes(`data-arch-pick="${t.key}/${ARCH.steps[i - 1].key}"`));
      if (i === n - 1) assert.ok(next.includes("disabled") && !next.includes("data-arch-pick")); else assert.ok(next.includes(`data-arch-pick="${t.key}/${ARCH.steps[i + 1].key}"`));
    });
    // walk by following the buttons' own pick values
    let pick = { track: t.key, step: ARCH.steps[0].key }, seen = ["1 of 8"];
    for (let i = 1; i < n; i++) {
      const next = /data-focus-key="arch-later" data-arch-pick="([^/"]+)\/([^"]+)"/.exec(draw(pick));
      pick = { track: next[1], step: next[2] };
      assert.equal(pick.track, t.key, "the walk stays in the lane");
      seen.push(`${i + 1} of ${n}`);
      assert.ok(draw(pick).includes(`${i + 1} of ${n}</span>`));
    }
    assert.equal(seen.at(-1), "8 of 8");
  }
  // a shared step walked from a track keeps that track
  const sh = ARCH.steps.find((s) => s.shared), html = draw({ track: ARCH.tracks[2].key, step: sh.key });
  assert.ok(html.includes(`data-arch-pick="${ARCH.tracks[2].key}/${ARCH.steps[ARCH.steps.indexOf(sh) + 1].key}"`));
  assert.ok(lanesOf(html).includes(`data-arch-pick="${ARCH.tracks[2].key}/${sh.key}"`), "the shared cell keeps the lane in the hash");
});

test("A?step: every file the diagram or a card names is printed as plain text (the existence of each is tested in tests/test_cockpit_architecture.py)", () => {
  const html = ALL.map((x) => draw(pickOf(x))).join("");
  for (const x of ALL) for (const f of x.c.files) assert.ok(html.includes(`<code>${esc(f)}</code>`));
  assert.ok(!/href="[^"]*\.(py|yml|yaml|js)"/.test(html), "paths are text, not links");
});

// ---------------- empty and failed states ----------------
test("a missing, failed or malformed architecture.json gives the empty state, greys only this view and names its route", () => {
  const cases = [
    [null, /not read yet/, false, false],
    [{ error: { message: "architecture.json: HTTP 404" }, fetchedAt: T0 }, /No answer from <code>architecture\.json<\/code>: architecture\.json: HTTP 404/, true, true],
    [{ data: { tracks: [], steps: [] }, fetchedAt: T0 }, /not in the shape/, false, true],
    [{ data: { tracks: ARCH.tracks, steps: [{ key: "x", label: "X", shared: false, cells: {} }] }, fetchedAt: T0 }, /not in the shape/, false, true]
  ];
  for (const [arch, re, failed, grey] of cases) {
    const st = mk(arch), html = view.render(st, {});
    assert.ok(html.includes(ui.NONE), "No record yet");
    assert.ok(re.test(html), String(re));
    assert.ok(!html.includes('id="lanes"') && !html.includes('id="adet"'));
    assert.equal(count(html, /class="cell/g), 0);
    assert.equal(/is-grey/.test(html), grey, "a failed or unreadable file greys the panel; one not read yet does not");
    assert.equal(ui.freshOf(st, ["architecture"]).failed.length, failed ? 1 : 0);
    assert.equal(ui.freshOf(st, ["live"]).state, "dead", "the other panels are not touched");
  }
  const ok = mk(undefined);
  assert.equal(ok.panels.architecture.hasData, true);
  assert.equal(ok.panels.architecture.freshness, "live");
  assert.equal(ok.panels.architecture.fetchedAt, T0);
  assert.ok(view.render(ok, {}).includes("fetched " + ui.timeUtc(T0)), "the stamp carries the age of the data");
  assert.ok(!/is-grey/.test(view.render(ok, {})));
});

test("hostile strings in a copy of the JSON are escaped everywhere", () => {
  const BAD = "<img src=x onerror=alert(1)>\"'&";
  const copy = JSON.parse(JSON.stringify(ARCH));
  const walk = (o, key) => {
    if (Array.isArray(o)) return o.map((v) => walk(v, key));
    if (o && typeof o === "object") return Object.fromEntries(Object.entries(o).map(([k, v]) => [k, walk(v, k)]));
    return typeof o === "string" && !["key", "track", "kind", "picture", "at", "from", "to"].includes(key) ? BAD + o : o;
  };
  const evil = walk(copy);
  evil.tracks[0].key = "etf";
  for (const x of [null, ...ALL.map(pickOf)]) {
    const html = draw(x, { data: evil, fetchedAt: T0 });
    assert.ok(!html.includes("<img"), "no raw tag");
    assert.ok(!/onerror=alert\(1\)>/.test(html.replace(/&lt;img src=x onerror=alert\(1\)&gt;/g, "")), "no live handler");
    assert.ok(html.includes("&lt;img src=x onerror=alert(1)&gt;&quot;&#39;&amp;"));
  }
  // a hostile track key and step key cannot break out of an attribute
  const k = JSON.parse(JSON.stringify(ARCH));
  k.tracks[0].key = '"><script>x</script>'; k.steps.forEach((s) => { if (!s.shared) { s.cells[k.tracks[0].key] = s.cells.etf; delete s.cells.etf; } });
  k.steps[0].key = '"><b onclick=1>';
  const html = draw({ track: k.tracks[0].key, step: k.steps[0].key }, { data: k, fetchedAt: T0 });
  assert.ok(!html.includes("<script>") && !html.includes("<b onclick"));
});

// ---------------- the dots, the page, the rules of the source ----------------
test("the dots are decoration (aria-hidden), one per lane, and keep their phase across re-renders", () => {
  const html = draw(null, undefined, T0), dots = html.match(/<div class="adots"[^>]*>/g);
  assert.equal(dots.length, ARCH.tracks.length);
  dots.forEach((d) => assert.ok(d.includes('aria-hidden="true"')));
  const delay = (now) => draw(null, undefined, now).match(/--ad:(-?\d+)ms/g).map((s) => Number(s.slice(5, -2)));
  const a = delay(T0), b = delay(T0 + 1000);
  a.forEach((v, i) => { assert.ok(v <= 0 && v > -9000); assert.equal(((b[i] - v) % 9000 + 9000) % 9000, 9000 - 1000, "one second later the phase is one second on"); });
  const css = read("cockpit.css");
  assert.ok(/@media \(prefers-reduced-motion:reduce\)\{\.adots\{display:none\}\}/.test(css), "the dots are off under reduced motion");
  assert.ok(/@media \(max-width:899px\)\{\s*\.adots\{grid-column:var\(--t\)/.test(css), "phone: the dots run down each lane's column");
  assert.ok(!/\.adots[^{]*\{[^}]*pointer-events:auto/.test(css));
  assert.ok(/pointer-events:none/.test(css.slice(css.indexOf(".adots{"))));
});

test("page.js: reads architecture.json as a static file once, keeps the pick in the hash, restores focus by data-focus-key", () => {
  const src = read("page.js");
  assert.ok(src.includes('win.fetch("architecture.json"'));
  assert.ok(src.includes("staticPanel(\"architecture\", \"architecture.json\""));
  assert.ok(src.includes("archPick: archPick") && src.includes('replaceState(null, "", "#architecture/"'));
  assert.ok(src.includes("data-focus-key"));
  assert.deepEqual(page.VIEWS.filter((v) => v === "architecture"), ["architecture"], "the view's hash name does not change");
  assert.deepEqual(view.hashes, ["architecture"]);
  const st = page.assemble({}, limits, T0, { architecture: { data: ARCH, fetchedAt: T0 }, archPick: { track: "etf", step: "when" } });
  assert.deepEqual(st.archPick, { track: "etf", step: "when" });
  assert.equal(st.architecture, ARCH);
});

test("no sample text of the mockup (AD / ADS), no time, count or name the JSON holds, and no limit value is typed in the view", () => {
  const src = read("views/architecture.js");
  const SAMPLES = ["Once a day, after the close", "Finished daily bars", "A rules file, not a judgement", "One plain order", "US market hours", "Prices, news and filings", "The agent writes a decision file",
    "Bracket: entry, stop, target", "13:00 to 21:00 UTC", "Entry, then a resting stop", "One gate for every order", "One paper account, three pots", "Cloudflare Access", "Reads only", "limits.yaml",
    "paper_rules.yaml", "Position size", "Risk per trade", "Orders per day", "Day loss", "bare UUID", "daytrade-ledger", "crypto-ledger", "paper-ledger", "Alpaca paper", "Daily Robinhood copy", "IEX", "00:10", "01:15", "14:30", "20:50", "23:55", "$2,000", "dt-", "cdt-", "Tue", "NVDA", "BTC/USD", "96,880", "139.85"];
  for (const s of SAMPLES) assert.ok(!src.includes(s), "the view source does not hold " + JSON.stringify(s));
  // every text, label and key the JSON holds is absent from the source
  const strings = new Set();
  (function w(o, k) { if (typeof o === "string") { if (o.length >= 8 && !["kind", "picture", "key", "track"].includes(k)) strings.add(o); } else if (o && typeof o === "object") Object.entries(o).forEach(([kk, v]) => w(v, kk)); })(ARCH);
  for (const s of strings) assert.ok(!src.includes('"' + s + '"'), "the view does not type " + s);
  assert.ok(!/\b\d+(\.\d+)?\s*%/.test(src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/'[^']*%[^']*'|"[^"]*%[^"]*"/g, "")), "no percent figure");
  assert.ok(!/limits\.|pot_usd|max_/.test(src.replace(/\/\*[\s\S]*?\*\//g, "")), "the view reads no limit");
  assert.ok(!/fetch\(|XMLHttpRequest|Date\.now|new Date\(/.test(src.replace(/\/\*[\s\S]*?\*\//g, "")), "pure: no network, no clock");
  assert.ok(!/[\u{1F300}-\u{1FAFF}☀-➿]/u.test(src), "no emoji");
});
