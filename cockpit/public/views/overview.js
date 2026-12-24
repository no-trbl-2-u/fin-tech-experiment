/* View #overview (spec 41, chunk 41.5, A12): the four pots as one. Today's P&L of all four, the equity, the P&L
 * since the start beside SPY held over the same days, the split of today by track, one tile for each track, the
 * day-by-day line, orders no track can place (A3), the real-money strip and the tape of all four.
 *
 * Pure: render(state, ctx) -> html string (state from CockpitPage.assemble). Loads as a classic script (it adds itself
 * to the global CockpitViews) or as a Node module (the tests).
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("../ui.js"), require("../chart.js"), require("../core.js"));
  else { var v = factory(root.CockpitUI, root.CockpitChart, root.CockpitCore); (root.CockpitViews = root.CockpitViews || {})[v.name] = v; }
})(typeof self !== "undefined" ? self : this, function (ui, chart, core) {
  "use strict";

  var T4 = ui.TRACKS, ALPACA = ["live", "orders", "fees", "bars"];
  var esc = ui.esc;

  function mostUsed(T) {
    if (!T.limits) return null;
    var best = null;
    T.limits.rows.forEach(function (r) {
      if (!(typeof r.value === "number") || !(r.limit > 0)) return;
      var f = r.value / r.limit;
      if (!best || f > best.f) best = { f: f, row: r };
    });
    return best;
  }

  /** [{track, text}] of every replay problem of every track (the money of that pot cannot be trusted). */
  function problemsOf(state) {
    var out = [];
    T4.forEach(function (t) { var T = state.tracks[t]; if (T) T.problems.forEach(function (x) { out.push({ track: t, text: x }); }); });
    return out;
  }

  function hero(state) {
    var C = state.combined, f = ui.freshOf(state, ALPACA), probs = problemsOf(state);
    var spy = C.spy && C.spy.ready ? ui.signed(C.spy.pnl, { key: "spy.all" }) + ' <span class="sub">' + esc(ui.pct(C.spy.pct)) + "</span>" : ui.none();
    return ui.problemsBlock("all", probs, "The combined figures cannot be trusted") +
      '<section class="hero' + (f.grey || probs.length ? " is-grey" : "") + '" data-panels="' + ALPACA.join(" ") + '" data-fresh="' + f.state + '"' + (probs.length ? ' data-unreliable="1"' : "") + ">" +
      '<div><h2 class="vt">' + ui.icon("overview") + "All four, today</h2>" +
      (C.ready ? ui.signed(C.today, { key: "today.all", cls: "big", none: C.today === null ? ui.NONE : null }) : ui.none()) +
      '<div class="sub">today, since 00:00 UTC</div></div>' +
      '<div class="chips">' +
      '<span class="chip">equity <b>' + (C.ready ? ui.plain(ui.money(C.equity)) : ui.none()) + "</b></span>" +
      '<span class="chip">since start <b>' + (C.ready ? ui.signed(C.pnl, { key: "since.all" }) + ' <span class="sub">' + esc(ui.pct(C.sincePct)) + "</span>" : ui.none()) + "</b></span>" +
      '<span class="chip">SPY, same days <b>' + spy + "</b></span>" +
      '<span class="chip">vs SPY <b>' + (C.vsSpyPts !== null && C.vsSpyPts !== undefined ? ui.signed(C.vsSpyPts, { fmt: "pts", key: "vs.spy" }) : ui.none()) + "</b></span>" +
      ui.stamp(state, ALPACA, { label: "Alpaca" }) + "</div>" +
      (C.spy && !C.spy.ready && C.spy.note ? '<p class="sub note">SPY: ' + esc(C.spy.note) + "</p>" : C.spy && C.spy.ready ? '<p class="sub note">SPY bought with ' + esc(ui.money(C.start)) + " at the open of " + esc(C.spy.boughtOn) + " and held, marked at the close before " + esc(C.spy.lastDay) + " 00:00 UTC.</p>" : "") +
      ui.failLines(state, ALPACA) + "</section>";
  }

  function split(state) {
    var vals = T4.map(function (t) { var T = state.tracks[t]; return T && T.ready ? T.today : null; });
    var pos = vals.map(function (v) { return v !== null && v > 0 ? v : 0; }), neg = vals.map(function (v) { return v !== null && v < 0 ? -v : 0; });
    var mx = Math.max(pos.reduce(function (a, b) { return a + b; }, 0), neg.reduce(function (a, b) { return a + b; }, 0));
    var seg = function (side, arr) { return T4.map(function (t, i) { return arr[i] > 0 ? '<div class="seg ' + t + '" data-w="' + (arr[i] / mx * 100).toFixed(2) + '" title="' + esc(ui.NAME[t]) + '"></div>' : ""; }).join(""); };
    var sum = state.combined.today;
    var key = T4.map(function (t, i) { return '<span>' + ui.dot(t) + " " + esc(ui.SHORT[t]) + " <b>" + (vals[i] === null ? ui.none() : ui.signed(vals[i])) + "</b></span>"; }).join("") +
      "<span>all four <b>" + (sum === null || sum === undefined ? ui.none() : ui.signed(sum)) + "</b></span>";
    var body = '<div class="ends"><span>lost</span><span>won</span></div>' +
      '<div class="split" role="img" aria-label="Today by track, losses left of zero, wins right">' + '<div class="neg">' + (mx > 0 ? seg("n", neg) : "") + '</div><div class="pos">' + (mx > 0 ? seg("p", pos) : "") + "</div></div>" +
      '<div class="key">' + key + "</div>";
    return ui.card(state, { names: ALPACA, title: "Today, by track", label: "Alpaca", body: body, unreliable: problemsOf(state).length > 0 });
  }

  function tile(state, t, ctx) {
    var T = state.tracks[t], mu = T && T.ready ? mostUsed(T) : null;
    var w = ctx.width > 899 ? Math.round((ctx.width - 36) / 4) - 30 : ctx.width > 599 ? Math.round((ctx.width - 12) / 2) - 30 : ctx.width - 30;
    var mini = T && T.ready && T.series.length > 1 ? chart.render({ width: w, height: 70, mini: true, zero: true, series: [{ key: t, cls: t, points: T.series, area: true }], ariaLabel: ui.NAME[t] + ": P&L since the start, by day" }) : "";
    var open = T && T.ready ? (T.positions.length ? "open: " + T.positions.map(function (p) { return p.symbol + " " + ui.qty(p.qty); }).join(", ") : "flat") : ui.NONE;
    var f = ui.freshOf(state, ALPACA), bad = T && T.problems.length > 0;
    return '<a class="card tcard tap' + (f.grey || bad ? " is-grey" : "") + '" href="#' + t + '" data-track="' + t + '"' + (bad ? ' data-unreliable="1"' : "") + ' aria-label="Open ' + esc(ui.NAME[t]) + (bad ? ": the money figures cannot be trusted" : "") + '">' +
      (bad ? '<div class="warn" data-problems="' + t + '"><b>Cannot be trusted.</b> The replay said: ' + T.problems.map(function (x) { return "<span>" + esc(x) + "</span>"; }).join("; ") + "</div>" : "") +
      '<div class="row"><span class="tname">' + ui.icon(t, t) + esc(ui.NAME[t]) + "</span>" + (mu ? '<span class="tring" title="The limit nearest its cap: ' + esc(mu.row.label) + '">' + ui.ring(mu.row.label, mu.f, "", true) + '<span class="tring-l">' + esc(mu.row.label) + "</span></span>" : "") + "</div>" +
      '<div class="row">' + (T && T.ready ? ui.signed(T.today, { key: "today." + t, cls: "mid" }) : ui.none()) +
      '<span class="sub">since ' + (T && T.ready ? ui.signed(T.pnl, { key: "since." + t }) : ui.none()) + "</span></div>" +
      '<div class="sub">' + esc(open) + "</div>" + mini +
      '<div class="tfoot">' + ui.stamp(state, ALPACA, { label: "Alpaca" }) + "</div></a>";
  }

  function lines(state, ctx) {
    var C = state.combined;
    if (!C.ready) return ui.card(state, { names: ALPACA, title: "Since the start, by day", label: "Alpaca", body: '<p>' + ui.none() + "</p>" });
    var unrel = problemsOf(state).length > 0;
    var series = T4.map(function (t) { return { key: t, cls: t, points: state.tracks[t].series, label: ui.SHORT[t] }; });
    series.push({ key: "all", cls: "all", points: C.series, label: "All four" });
    if (C.spySeries.length) series.push({ key: "spy", cls: "spy", points: C.spySeries, label: "SPY" });
    var svg = chart.render({ id: "overview.days", width: Math.max(280, ctx.width - 32), height: 210, zero: true, series: series, xTicks: chart.dayTicks(C.series),
      x: { from: C.series[0].x, to: C.series[C.series.length - 1].x }, yFmt: function (v) { return ui.usd(v).replace(".00", ""); },
      ariaLabel: "P&L since the start at each 00:00 UTC and now, for each track, all four and SPY held" });
    var legend = '<div class="chips legend">' + series.map(function (s) {
      var last = s.points.length ? s.points[s.points.length - 1].y : null;
      var mark = s.key === "spy" ? '<span class="dot spy" aria-hidden="true"></span>' : s.key === "all" ? '<span class="dot all" aria-hidden="true"></span>' : ui.dot(s.key);
      return '<span class="chip">' + mark + esc(s.label) + " <b>" + (last === null ? ui.none() : ui.signed(last)) + "</b></span>";
    }).join("") + "</div>";
    var cap = C.spySeries.length && C.spy && C.spy.ready ? '<p class="sub spycap" data-spycap>The SPY line (dashed) ends at the last UTC day on record, ' + esc(C.spy.lastDay) + ", the close of the day before it; the track lines run to now.</p>" : "";
    return ui.card(state, { names: ALPACA, title: "Since the start, by day (UTC)", label: "Alpaca", body: legend + svg + cap, unreliable: unrel });
  }

  function unknown(state) {
    var U = state.unknown, fe = state.fees, unmatched = fe ? fe.unmatched : [];
    if (!U.orders.length && !unmatched.length) return "";
    var body = "";
    if (U.orders.length) body += '<p class="sub">Orders whose client_order_id names no track. They are in no pot and in no sum above.</p><div class="tape">' +
      U.rows.map(function (r) { return ui.tapeRow(r) + '<div class="coid sub">client_order_id <code>' + esc(r.coid === undefined || r.coid === null ? ui.NONE : r.coid) + "</code></div>"; }).join("") + "</div>";
    if (unmatched.length) body += '<p class="sub">Fee rows that match no fill, in no pot: ' + unmatched.map(function (r) {
      return esc((r.activity_type || "") + " " + (r.symbol || "") + " " + (r.date || "") + " " + ui.money(core.feeUsdOf(r)));
    }).join("; ") + "</p>";
    return ui.card(state, { names: ["orders", "fees"], title: "Unknown", label: "Alpaca", cls: "unknown", body: body, attrs: ' data-unknown="' + U.orders.length + '"' });
  }

  function tape(state) {
    var rows = state.combined.tape.slice(0, 12);
    var body = rows.length ? '<div class="tape">' + rows.map(function (r) { return ui.tapeRow(r, { showTrack: true }); }).join("") + "</div>" : "<p>" + ui.none() + "</p>";
    return ui.card(state, { names: ["orders"], title: "Tape, all four · times UTC", label: "Alpaca", body: body });
  }

  function render(state, ctx) {
    return hero(state) + split(state) +
      '<section class="grid g4">' + T4.map(function (t) { return tile(state, t, ctx); }).join("") + "</section>" +
      unknown(state) + lines(state, ctx) + ctx.part("real-strip") + tape(state);
  }

  return { name: "overview", hashes: ["overview"], tab: "overview", title: "Traders", render: render };
});
