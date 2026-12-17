/* View #trends (spec 41, chunk 41.6, A15): day by day. One curve for each track and one for the four together (the
 * time-weighted return from the first shown day, SPY held beside the combined one), the drawdown under each, and the
 * daily P&L bars with a table that says the same in words.
 *
 * Everything is worked out here from state.tracks[t].days / state.combined / state.raw through core.js: core.twr,
 * core.drawdown and the SPY rows core.spyHold gave state.combined.spy.rows. Nothing is invented: fewer than two days
 * of a series read "No record yet", and a day on a carried price (a weekend, a holiday, a gap in the bars) says so.
 *
 * Pure: render(state, ctx) -> html string; trendsHtml(state, {range}) is the same with the range given. The range chips
 * (10 or 30 days) are drawn only when more than ten days exist; the choice is kept by page.js (ctx.range) and a click on
 * a [data-range-btn] redraws the page.
 * Loads as a classic script (adds itself to CockpitViews) or as a Node module.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("../core.js"), require("../ui.js"), require("../chart.js"));
  else { var v = factory(root.CockpitCore, root.CockpitUI, root.CockpitChart); (root.CockpitViews = root.CockpitViews || {})[v.name] = v; }
})(typeof self !== "undefined" ? self : this, function (core, ui, chart) {
  "use strict";

  var T4 = ui.TRACKS, ALPACA = ["live", "orders", "fees", "bars"], esc = ui.esc;
  var RANGES = [10, 30], DEFAULT_RANGE = 30;
  var KEYS = T4.concat(["all"]);
  var NAMES = { etf: "Daily ETF loop", stock: "Stock day trader", crypto: "Crypto day trader", options: "Options spread trader", all: "All four" };

  function isNum(x) { return typeof x === "number" && x === x && isFinite(x); }
  function pctAxis(v) { var a = Math.abs(v), r = Number(a.toFixed(a >= 0.095 ? 1 : 2)); return (r === 0 ? "" : v < 0 ? "\u2212" : "+") + r + "%"; }
  function usdAxis(v) { return ui.usd(v).replace(".00", ""); }

  /** The rows of one series (days() rows plus a last row "now" at the live equity), cut to the last `range` periods. */
  function sliceRows(rows, range) {
    var n = range > 0 ? range : DEFAULT_RANGE;
    return rows.length > n + 1 ? rows.slice(rows.length - (n + 1)) : rows;
  }

  function seriesModel(key, rows, range) {
    var all = rows;
    rows = sliceRows(rows, range);
    var days = rows.filter(function (r) { return r.day !== "now"; });
    if (rows.length < 2 || days.length < 2) return { key: key, name: NAMES[key], ready: false, periods: Math.max(0, all.length - 1) };
    var tw = core.twr(rows, []), dd = core.drawdown(rows);
    var pts = [{ x: rows[0].ms, y: 0 }].concat(tw.series.map(function (s, i) { return { x: rows[i + 1].ms, y: s.cum * 100 }; }));
    var bars = [];
    for (var i = 1; i < rows.length; i++) {
      bars.push({ day: rows[i - 1].day, usd: rows[i].equity - rows[i - 1].equity, partial: rows[i].day === "now",
                  carried: !!(rows[i].carried || rows[i - 1].carried), unmarked: rows[i].marked === false || rows[i - 1].marked === false });
    }
    return {
      key: key, name: NAMES[key], ready: true, rows: rows, twr: tw, pct: tw.pct, points: pts, dd: dd,
      ddPoints: dd.series.map(function (s, j) { return { x: rows[j].ms, y: -s.ddPct }; }),
      bars: bars, first: rows[0], last: rows[rows.length - 1], periods: rows.length - 1,
      carried: days.filter(function (r) { return r.carried; }).map(function (r) { return r.day; }),
      unmarked: days.filter(function (r) { return r.marked === false; }).map(function (r) { return r.day; })
    };
  }

  /** Everything the view shows, from the state: {S: {etf, stock, crypto, options, all}, spy, range, periods}. */
  function model(state, range) {
    var S = {}, rowsOf = {};
    T4.forEach(function (t) {
      var T = state.tracks && state.tracks[t];
      if (!T || !T.ready || !T.days || T.days.length < 2 || !isNum(T.equity)) { rowsOf[t] = null; return; }
      rowsOf[t] = T.days.concat([{ day: "now", ms: state.now, equity: T.equity, carried: false, marked: true }]);
    });
    T4.forEach(function (t) { S[t] = rowsOf[t] ? seriesModel(t, rowsOf[t], range) : { key: t, name: NAMES[t], ready: false, periods: 0 }; });
    var allRows = null;
    if (T4.every(function (t) { return rowsOf[t]; }) && T4.every(function (t) { return rowsOf[t].length === rowsOf.etf.length; })) {
      allRows = rowsOf.etf.map(function (r, i) {
        return { day: r.day, ms: r.ms, equity: T4.reduce(function (a, t) { return a + rowsOf[t][i].equity; }, 0),
                 carried: T4.some(function (t) { return rowsOf[t][i].carried; }), marked: T4.every(function (t) { return rowsOf[t][i].marked !== false; }) };
      });
    }
    S.all = allRows ? seriesModel("all", allRows, range) : { key: "all", name: NAMES.all, ready: false, periods: 0 };
    var out = { S: S, range: range, spy: { ready: false, note: null }, periods: S.all.ready ? S.all.periods : 0 };
    // SPY over the same days: the combined series at the day boundaries and SPY's rows for the same days
    var C = state.combined;
    if (!S.all.ready) out.spy.note = null;
    else if (!C || !C.spy || !C.spy.ready) out.spy.note = C && C.spy && C.spy.note ? C.spy.note : "no SPY bar on record";
    else {
      var by = {};
      C.spy.rows.forEach(function (r) { by[r.day] = r; });
      var dayRows = S.all.rows.filter(function (r) { return r.day !== "now"; });
      var sr = dayRows.map(function (r) { return by[r.day]; });
      if (sr.some(function (r) { return !r; })) out.spy.note = "SPY has no row for every shown day";
      else {
        var tw = core.twr(sr, []), ctw = core.twr(dayRows, []);
        out.spy = {
          ready: true, rows: sr, twr: tw, pct: tw.pct, boughtOn: C.spy.boughtOn, to: dayRows[dayRows.length - 1].day, combinedPct: ctw.pct,
          vsPts: ctw.pct - tw.pct,
          points: [{ x: sr[0].ms, y: 0 }].concat(tw.series.map(function (s, i) { return { x: sr[i + 1].ms, y: s.cum * 100 }; })),
          usd: sr.slice(1).map(function (r, i) { return { day: sr[i].day, usd: r.equity - sr[i].equity }; }),
          carried: sr.filter(function (r) { return r.carried; }).map(function (r) { return r.day; })
        };
      }
    }
    return out;
  }

  // ---------- parts ----------

  function dotOf(k) { return k === "all" ? '<span class="dot all" aria-hidden="true"></span>' : k === "spy" ? '<span class="dot spy" aria-hidden="true"></span>' : ui.dot(k); }

  function rangeChips(M, state) {
    if (M.allPeriods <= RANGES[0]) return "";
    return RANGES.map(function (n) {
      return '<button type="button" class="chip tap" data-range-btn="' + n + '" aria-pressed="' + (M.range === n) + '">' + n + " days</button>";
    }).join("");
  }

  function hero(state, M) {
    var f = ui.freshOf(state, ALPACA), A = M.S.all, spy = M.spy;
    var main = A.ready ? ui.signed(A.pct, { fmt: "pct", cls: "big", key: "trend.all" }) : ui.none();
    var chips = rangeChips(M, state) +
      '<span class="chip">SPY, same days <b>' + (spy.ready ? ui.signed(spy.pct, { fmt: "pct", key: "trend.spy" }) : ui.none()) + "</b></span>" +
      '<span class="chip">vs SPY <b>' + (spy.ready ? ui.signed(spy.vsPts, { fmt: "pts", key: "trend.vs" }) : ui.none()) + "</b></span>" + ui.stamp(state, ALPACA, { label: "Alpaca" });
    var note = A.ready
      ? '<p class="sub note">Time-weighted return of the four pots together, ' + esc(A.first.day) + " 00:00 UTC to now. No deposit or withdrawal is on record, so every flow is 0.</p>"
      : '<p class="sub note">Needs two days of equity from all four tracks.</p>';
    return '<section class="hero' + (f.grey ? " is-grey" : "") + '" data-panels="' + ALPACA.join(" ") + '" data-fresh="' + f.state + '">' +
      '<div><h2 class="vt">' + ui.icon("trends") + "Return, all four</h2>" + main + '<div class="sub">time-weighted, over the shown days</div></div>' +
      '<div class="chips">' + chips + "</div>" + note + ui.failLines(state, ALPACA) + "</section>";
  }

  function legend(items) {
    return '<div class="chips legend">' + items.map(function (it) {
      return '<span class="chip">' + dotOf(it.key) + esc(it.label) + " <b>" + (it.pct === null || it.pct === undefined ? ui.none() : ui.signed(it.pct, { fmt: "pct" })) + "</b></span>";
    }).join("") + "</div>";
  }

  function overlay(state, M, ctx) {
    var A = M.S.all;
    if (!A.ready) return ui.card(state, { names: ALPACA, title: "Return by day (UTC)", label: "Alpaca", body: "<p>" + ui.none() + "</p>", attrs: ' data-trend="overlay"' });
    var series = T4.filter(function (t) { return M.S[t].ready; }).map(function (t) { return { key: t, cls: t, points: M.S[t].points, label: NAMES[t] }; });
    series.push({ key: "all", cls: "all", points: A.points, label: NAMES.all });
    if (M.spy.ready) series.push({ key: "spy", cls: "spy", points: M.spy.points, label: "SPY" });
    var svg = chart.render({ id: "trends.all", width: Math.max(280, ctx.width - 32), height: 220, zero: true, series: series, xTicks: chart.dayTicks(A.points),
      x: { from: A.points[0].x, to: A.points[A.points.length - 1].x }, yFmt: pctAxis,
      ariaLabel: "Time-weighted return by day for each track, all four together and SPY held, in percent" });
    var items = series.map(function (s) {
      return { key: s.key, label: s.label, pct: s.key === "spy" ? M.spy.pct : s.key === "all" ? A.pct : M.S[s.key].pct };
    });
    var spyNote = M.spy.ready
      ? '<p class="sub note">SPY: bought with the four pots\' start money at the open of ' + esc(M.spy.boughtOn) + " and held, marked at each 00:00 UTC. The curves of the tracks and of all four end at now; SPY ends at " + esc(M.spy.to) + " 00:00 UTC.</p>"
      : '<p class="sub note">SPY: ' + esc(M.spy.note || ui.NONE) + "</p>";
    return ui.card(state, { names: ALPACA, title: "Return by day (UTC)", label: "Alpaca", body: legend(items) + svg + spyNote, attrs: ' data-trend="overlay"' });
  }

  function carriedNote(s) {
    var out = "";
    if (s.carried && s.carried.length) out += '<p class="sub note" data-carried="' + esc(s.carried.join(" ")) + '">Carried price on ' + esc(s.carried.join(", ")) + " 00:00 UTC: a position was valued at the last bar before it (a weekend, a holiday or a gap in the bars).</p>";
    if (s.unmarked && s.unmarked.length) out += '<p class="sub note" data-unmarked="' + esc(s.unmarked.join(" ")) + '">No price bar yet on ' + esc(s.unmarked.join(", ")) + " 00:00 UTC: a position was valued at its fill price.</p>";
    return out;
  }

  function seriesCard(state, M, key, ctx) {
    var s = M.S[key], title = '<span class="tname">' + dotOf(key) + esc(NAMES[key]) + "</span>";
    if (!s.ready) return ui.card(state, { names: ALPACA, title: title, label: "Alpaca", body: "<p>" + ui.none() + '</p><p class="sub">Fewer than two days of equity on record.</p>', attrs: ' data-trend="' + key + '" data-ready="0"' });
    var w = ctx.width > 899 ? Math.round((ctx.width - 24) / 2) - 30 : Math.max(250, ctx.width - 30);
    var dd = s.dd, worst = dd.maxPct > 0
      ? ui.share(dd.maxPct, 2) + " (" + esc(ui.money(dd.maxUsd)) + ") on " + esc(dd.maxDay === "now" ? "now" : dd.maxDay + " 00:00 UTC")
      : "none: never below the first peak";
    var stats = '<div class="chips">' +
      '<span class="chip">return <b>' + ui.signed(s.pct, { fmt: "pct", key: "trend." + key }) + "</b></span>" +
      '<span class="chip">equity <b>' + ui.plain(ui.money(s.first.equity)) + " → " + ui.plain(ui.money(s.last.equity)) + "</b></span>" +
      '<span class="chip" data-worst-dd="' + key + '">worst drawdown <b>' + (dd.maxPct > 0 ? '<span class="num" data-sign="dn"><span class="arr" aria-hidden="true">↓</span>−' + esc(ui.share(dd.maxPct, 2)) + "</span> " : "") +
      '<span class="sub">' + (dd.maxPct > 0 ? esc(ui.money(dd.maxUsd)) + " on " + esc(dd.maxDay === "now" ? "now" : dd.maxDay) : esc(worst)) + "</span></b></span></div>";
    var curveSeries = [{ key: key, cls: key, points: s.points, area: key !== "all", label: s.name }];
    if (key === "all" && M.spy.ready) curveSeries.push({ key: "spy", cls: "spy", points: M.spy.points, label: "SPY" });
    var opts = { width: w, zero: true, xTicks: chart.dayTicks(s.points), x: { from: s.points[0].x, to: s.points[s.points.length - 1].x } };
    var curve = chart.render(Object.assign({ id: "trends." + key, height: 150, series: curveSeries, yFmt: pctAxis,
      ariaLabel: s.name + ": time-weighted return by day" + (key === "all" && M.spy.ready ? ", with SPY held" : "") }, opts));
    var ddsvg = chart.render(Object.assign({ id: "trends.dd." + key, height: 90, series: [{ key: "dd-" + key, cls: key, points: s.ddPoints, area: true, label: "Drawdown" }], yFmt: pctAxis,
      ariaLabel: s.name + ": drawdown, percent below the running peak" }, opts, { xTicks: [] }));
    var body = stats + curve + '<h3 class="eyebrow ddh">Drawdown, below the peak</h3>' + ddsvg + carriedNote(s);
    return ui.card(state, { names: ALPACA, title: title, label: "Alpaca", body: body, attrs: ' data-trend="' + key + '" data-ready="1"' });
  }

  function barsSvg(bars, width) {
    var n = bars.length, W = Math.max(280, width), H = 150, L = 50, R = 10, T = 14, B = 22, ih = H - T - B, mid = T + ih / 2;
    var mx = bars.reduce(function (a, b) { return Math.max(a, Math.abs(b.usd)); }, 0) || 1;
    var cw = (W - L - R) / n, bw = Math.max(3, Math.min(34, cw * 0.7));
    var out = ['<line class="zero" x1="' + L + '" x2="' + (W - R) + '" y1="' + mid + '" y2="' + mid + '"/>',
      '<text x="' + (L - 6) + '" y="' + (T + 4) + '" text-anchor="end">' + esc(usdAxis(mx)) + "</text>",
      '<text x="' + (L - 6) + '" y="' + (T + ih + 4) + '" text-anchor="end">' + esc(usdAxis(-mx)) + "</text>",
      '<text x="' + (L - 6) + '" y="' + (mid + 4) + '" text-anchor="end">0</text>'];
    var step = Math.max(1, Math.ceil(n / Math.max(2, Math.floor((W - L - R) / 56))));
    bars.forEach(function (b, i) {
      var cx = L + cw * (i + 0.5), h = Math.abs(b.usd) / mx * (ih / 2), up = core.cents(b.usd) > 0, zero = core.cents(b.usd) === 0;
      var word = zero ? "flat" : up ? "won" : "lost", val = ui.usd(b.usd);
      var label = b.day + (b.partial ? " so far" : "") + ": " + (zero ? "" : up ? "↑ " : "↓ ") + val + ", " + word;
      var y = up ? mid - h : mid;
      out.push('<g class="bar ' + (zero ? "flat" : up ? "up" : "dn") + '" tabindex="0" role="img" data-day="' + esc(b.day) + '" data-usd="' + esc(core.cents(b.usd)) + '" aria-label="' + esc(label) + '">' +
        "<title>" + esc(label) + "</title>" +
        '<rect x="' + (cx - bw / 2).toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + Math.max(zero ? 1 : 2, h).toFixed(1) + '" rx="2"/>' +
        '<text class="bv" x="' + cx.toFixed(1) + '" y="' + (up ? Math.max(10, y - 3) : Math.min(H - B - 2, y + h + 11)).toFixed(1) + '" text-anchor="middle">' + esc((zero ? "" : up ? "↑" : "↓") + val) + "</text></g>");
      if (i % step === 0 && (n - 1 - i >= step || i === n - 1) || i === n - 1) out.push('<text x="' + cx.toFixed(1) + '" y="' + (H - 6) + '" text-anchor="' + (i === n - 1 && n > 1 ? "end" : "middle") + '">' + esc(b.day.slice(5)) + "</text>");
    });
    return '<svg class="ch bars-svg" data-chart="trends.bars" viewBox="0 0 ' + W + " " + H + '" role="group" aria-label="Won and lost by day, all four pots together. Each bar is one UTC day; the table below lists the same values.">' + out.join("") + "</svg>";
  }

  function barsCard(state, M, ctx) {
    var A = M.S.all;
    if (!A.ready) return ui.card(state, { names: ALPACA, title: "Won and lost by day", label: "Alpaca", body: "<p>" + ui.none() + "</p>", attrs: ' data-trend="bars"' });
    return ui.card(state, { names: ALPACA, title: "Won and lost by day (UTC), all four", label: "Alpaca",
      body: barsSvg(A.bars, Math.max(280, ctx.width - 32)) + '<p class="sub note">A bar is the change of the four pots\' equity from 00:00 UTC to the next 00:00 UTC; the last bar runs to now. Up and green is a win, down and red a loss.</p>',
      attrs: ' data-trend="bars"' });
  }

  function tableCard(state, M) {
    var A = M.S.all;
    if (!A.ready) return "";
    var cols = T4.concat(["all"]);
    var head = "<th scope=\"col\">Day (UTC)</th>" + cols.map(function (k) { return '<th scope="col">' + dotOf(k) + esc(k === "all" ? "All four" : ui.SHORT[k]) + "</th>"; }).join("") + '<th scope="col">' + dotOf("spy") + "SPY</th><th scope=\"col\">Prices</th>";
    var rows = A.bars.map(function (b, i) {
      var cells = cols.map(function (k) { var s = M.S[k]; return "<td>" + (s.ready && s.bars[i] ? ui.signed(s.bars[i].usd) : ui.none()) + "</td>"; }).join("");
      var sp = M.spy.ready && M.spy.usd[i] ? ui.signed(M.spy.usd[i].usd) : ui.none();
      var notes = [];
      T4.forEach(function (k) { var s = M.S[k]; if (s.ready && s.bars[i] && s.bars[i].carried) notes.push(ui.SHORT[k] + " carried"); if (s.ready && s.bars[i] && s.bars[i].unmarked) notes.push(ui.SHORT[k] + " at fill price"); });
      return '<tr data-day="' + esc(b.day) + '"><th scope="row">' + esc(b.day) + (b.partial ? ' <span class="sub">so far</span>' : "") + "</th>" + cells + "<td>" + sp + "</td><td>" + (notes.length ? esc(notes.join(", ")) : '<span class="sub">bar</span>') + "</td></tr>";
    }).reverse().join("");
    return ui.card(state, { names: ALPACA, title: "Daily P&amp;L, in dollars", label: "Alpaca", cls: "tw", attrs: ' data-trend="table"',
      body: '<table><caption class="sub">Each row is the UTC day that starts at 00:00. SPY is the same start money as all four, held; it has no value for the day that is still running.</caption><thead><tr>' + head + "</tr></thead><tbody>" + rows + "</tbody></table>" });
  }

  /** The whole view, with the range given: 10 or 30 (days). */
  function trendsHtml(state, o) {
    o = o || {};
    var range = RANGES.indexOf(o.range) >= 0 ? o.range : DEFAULT_RANGE, width = o.width || 1100;
    var M = model(state, range);
    M.allPeriods = M.S.all.ready ? (function () { var t = model(state, 1e9); return t.S.all.ready ? t.S.all.periods : 0; })() : 0;
    var ctx = { width: width };
    return hero(state, M) + overlay(state, M, ctx) + '<section class="grid g2">' + KEYS.map(function (k) { return seriesCard(state, M, k, ctx); }).join("") + "</section>" +
      barsCard(state, M, ctx) + tableCard(state, M);
  }

  function render(state, ctx) { return trendsHtml(state, { range: ctx && ctx.range, width: ctx && ctx.width }); }

  return { name: "trends", hashes: ["trends"], tab: "trends", title: "Trends", render: render, trendsHtml: trendsHtml, model: model, RANGES: RANGES };
});
