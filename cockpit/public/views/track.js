/* Views #etf, #stock, #crypto (spec 41, chunk 41.5, A13, A14): one track. Its equity, today's P&L, drawdown, the day
 * chart, the four-part split, its positions, a gauge for each limit, its decisions and refusals from its ledger (each
 * decision joined to its broker order), the daily loop's last kept-or-changed line (daily track) and its live tape.
 *
 * Pure: render(state, ctx) -> html string, ctx.track names the track. Loads as a classic script (it adds itself to the
 * global CockpitViews) or as a Node module (the tests).
 *
 * The session chart (marks.js) comes first: one mark for each event of core.events, drawn through the chart layers. Tape rows
 * (fills only), decision and refusal cards carry data-event-id = the id of that event (core.events: the broker order id of a
 * fill, '<track>-seq-<ledger seq>' for a refusal or a decision no order filled), so the chart, the tape and the cards agree;
 * all are focusable buttons that open the reason sheet (views/why.js).
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("../ui.js"), require("../chart.js"), require("../marks.js"), require("../core.js"));
  else { var v = factory(root.CockpitUI, root.CockpitChart, root.CockpitMarks, root.CockpitCore); (root.CockpitViews = root.CockpitViews || {})[v.name] = v; }
})(typeof self !== "undefined" ? self : this, function (ui, chart, marks, core) {
  "use strict";

  var esc = ui.esc, ALPACA = ["live", "orders", "fees", "bars"];
  var LEDGER = { etf: "paper-ledger", stock: "daytrade-ledger", crypto: "crypto-ledger" };
  function isNum(x) { return typeof x === "number" && x === x && isFinite(x); }

  function hero(state, t) {
    var T = state.tracks[t], f = ui.freshOf(state, ALPACA), bad = T.problems.length > 0;
    var dd = T.ready ? '<span class="num">' + esc(ui.share(T.drawdown.currentPct, 2)) + '</span> <span class="sub">' + "worst " + esc(ui.share(T.drawdown.maxPct, 2)) + "</span>" : ui.none();
    return ui.problemsBlock(t, T.problems.map(function (x) { return { text: x }; })) +
      '<section class="hero' + (f.grey || bad ? " is-grey" : "") + '" data-panels="' + ALPACA.join(" ") + '" data-fresh="' + f.state + '"' + (bad ? ' data-unreliable="1"' : "") + ">" +
      '<div><h2 class="vt">' + ui.icon(t, t) + esc(ui.NAME[t]) + "</h2>" +
      (T.ready ? ui.signed(T.today, { key: "today." + t, cls: "big" }) : ui.none()) +
      '<div class="sub">today, since 00:00 UTC' + (T.todayNote ? ": " + esc(T.todayNote) : "") + "</div></div>" +
      '<div class="chips">' +
      '<span class="chip">since start <b>' + (T.ready ? ui.signed(T.pnl, { key: "since." + t }) + ' <span class="sub">' + esc(ui.pct(T.sincePct)) + " time-weighted</span>" : ui.none()) + "</b></span>" +
      '<span class="chip">equity <b>' + (T.ready ? ui.plain(ui.money(T.equity)) + ' <span class="sub">of ' + esc(ui.money(T.start)) + "</span>" : ui.none()) + "</b></span>" +
      '<span class="chip">drawdown <b>' + dd + "</b></span>" +
      ui.stamp(state, ALPACA, { label: "Alpaca" }) + "</div>" +
      (T.unmarked && T.unmarked.length ? '<p class="sub note">Not marked (no price): ' + esc(T.unmarked.join(", ")) + ", valued at the last fill.</p>" : "") +
      ui.failLines(state, ALPACA) + "</section>";
  }

  function dayChart(state, t, ctx) {
    var T = state.tracks[t];
    var body;
    if (!T.ready || T.series.length < 2) body = "<p>" + ui.none() + "</p>";
    else {
      var hi = null, lo = null;
      T.series.forEach(function (p) { if (hi === null || p.y > hi.y) hi = p; if (lo === null || p.y < lo.y) lo = p; });
      body = '<div class="chw" data-chart-track="' + t + '">' + chart.render({
        id: "track." + t, width: Math.max(280, ctx.width - 32), height: 230, zero: true,
        series: [{ key: t, cls: t, points: T.series, area: true }], xTicks: chart.dayTicks(T.series),
        x: { from: T.series[0].x, to: T.series[T.series.length - 1].x }, yFmt: function (v) { return ui.usd(v).replace(".00", ""); },
        ariaLabel: ui.NAME[t] + ": dollars won and lost since the start, at each 00:00 UTC and now", layers: {}
      }) + '<div class="tip" aria-hidden="true"></div></div>' +
        '<div class="key"><span>high <b>' + ui.signed(hi.y) + "</b></span><span>low <b>" + ui.signed(lo.y) + "</b></span><span>now <b>" + ui.signed(T.pnl) + "</b></span></div>";
    }
    return ui.card(state, { names: ALPACA, title: "Won and lost since the start, by day · UTC", label: "Alpaca", body: body, cls: "daychart", unreliable: T.problems.length > 0, attrs: ' data-cc="' + t + '"' });
  }

  var PARTS = [["realized", "Realized"], ["unrealized", "Unrealized"], ["fees", "Fees"], ["slippage", "Slippage"]];
  function parts(state, t) {
    var T = state.tracks[t], body;
    if (!T.ready) body = "<p>" + ui.none() + "</p>";
    else {
      var c = T.parts.cents, pos = 0, neg = 0;
      PARTS.forEach(function (p) { if (c[p[0]] > 0) pos += c[p[0]]; else neg -= c[p[0]]; });
      var mx = Math.max(pos, neg);
      var seg = function (sign) {
        return PARTS.map(function (p) { var v = c[p[0]]; return (sign > 0 ? v > 0 : v < 0) && mx > 0 ? '<div class="seg p-' + p[0] + '" data-w="' + (Math.abs(v) / mx * 100).toFixed(2) + '" title="' + p[1] + '"></div>' : ""; }).join("");
      };
      var eq = PARTS.map(function (p, i) {
        return (i ? '<span class="op" aria-hidden="true">+</span>' : "") + '<span class="part" data-part="' + p[0] + '"><i class="psw p-' + p[0] + '" aria-hidden="true"></i>' + p[1] + " <b>" + ui.signed(c[p[0]]) + "</b></span>";
      }).join("") + '<span class="op" aria-hidden="true">=</span><span class="part total" data-part="total">Total <b>' + ui.signed(c.total, { key: "total." + t }) + "</b></span>";
      var notes = [];
      if (T.estimatedFees > 0) notes.push("Fees: " + T.estimatedFees + " fill" + (T.estimatedFees > 1 ? "s have" : " has") + " no fee row from the broker yet, so " + (T.estimatedFees > 1 ? "their fees are" : "its fee is") + " estimated at the taker rate in limits.json.");
      if (T.slippageMissing > 0) notes.push("Slippage: " + T.slippageMissing + " fill" + (T.slippageMissing > 1 ? "s have" : " has") + " no reference price (no trigger, no est_price, no decision entry), counted as 0.");
      if (state.raw.fees === null) notes.push("Fees: the broker's fee rows are not read yet, so no fee is counted.");
      if (state.fees && state.fees.unmatched.length) notes.push("Fees: " + state.fees.unmatched.length + " fee row(s) match no fill and are in no pot (see Traders, Unknown).");
      body = '<div class="ends"><span>cost</span><span>gain</span></div><div class="split parts" role="img" aria-label="The four parts of the P&L, losses left of zero, gains right"><div class="neg">' + seg(-1) + '</div><div class="pos">' + seg(1) + "</div></div>" +
        '<div class="key eq">' + eq + "</div>" + (notes.length ? '<ul class="notes sub">' + notes.map(function (n) { return "<li>" + esc(n) + "</li>"; }).join("") + "</ul>" : "") +
        '<p class="sub">Realized and unrealized are stated before fees and slippage; slippage is the fill price against the order’s reference price.</p>';
    }
    return ui.card(state, { names: ALPACA, title: "P&L in four parts", label: "Alpaca", body: body, cls: "fourparts", unreliable: T.problems.length > 0, attrs: ' data-parts="' + t + '"' });
  }

  /** "Money at work": the latest day's four figures of core.exposure and one bar a day (height = average invested over the pot). */
  function figs(x, t) {
    var has = x && isNum(x.avgInvestedUsd) && isNum(x.potUsd);
    var cell = function (label, v) { return '<div class="xf"><span class="sub">' + label + "</span><b>" + (v === null ? esc(ui.NONE) : v) + "</b></div>"; };
    if (!has) return '<div class="xfigs">' + cell("Average invested", null) + "</div>";
    var of = x.potUsd > 0 ? " <span class=\"sub\">" + esc(ui.share(x.avgInvestedUsd / x.potUsd * 100, 0)) + " of the pot</span>" : "";
    return '<div class="xfigs">' + cell("Average invested", esc(ui.money(x.avgInvestedUsd)) + of) + cell("Peak invested", esc(ui.money(x.peakInvestedUsd))) +
      cell("Time in market", esc(ui.share(x.inMarketShare * 100, 0))) + cell("Average idle", esc(ui.money(x.avgIdleUsd))) + "</div>";
  }
  var XWIN = { etf: "the UTC day", stock: "09:30 to 16:00 New York", crypto: "the UTC day" };
  function atWork(state, t) {
    var T = state.tracks[t], rows = T.exposure, body;
    if (!T.ready || !rows || !rows.length) body = "<p>" + ui.none() + "</p>" + (T.exposureError ? '<p class="fail" role="status">' + esc(T.exposureError) + "</p>" : "");
    else {
      var last = rows[rows.length - 1], sess = last.session;
      body = '<div class="xhead sub">' + esc(last.day) + ", " + esc(XWIN[t]) + (last.partial ? ", to now" : "") + "</div>" + figs(last, t) +
        (sess ? '<div class="xhead sub">the session, 13:00 to 21:00 UTC' + (sess.partial ? ", to now" : "") + "</div>" + figs(sess, t) : "") +
        '<div class="xstrip" role="img" aria-label="Average dollars invested over the pot, one bar a day">' + rows.map(function (r, i) {
          var f = isNum(r.avgInvestedUsd) && r.potUsd > 0 ? Math.max(0, Math.min(1, r.avgInvestedUsd / r.potUsd)) : null;
          var tip = r.day + (f === null ? ": " + ui.NONE : ": " + ui.money(r.avgInvestedUsd) + " on average, " + ui.share(f * 100, 0) + " of the pot");
          return '<div class="xbar' + (i === rows.length - 1 ? " now" : "") + '" data-day="' + esc(r.day) + '" title="' + esc(tip) + '"><i class="' + t + '" style="height:' + (f === null ? 0 : (f * 100).toFixed(1)) + '%"></i></div>';
        }).join("") + "</div>" +
        '<div class="xaxis sub"><span>' + esc(rows[0].day) + "</span><span>" + esc(last.day) + "</span></div>" +
        '<p class="sub">Dollars invested are the cost of the open positions; bars show the share of the pot.</p>';
    }
    return ui.card(state, { names: ALPACA, title: "Money at work", label: "Alpaca", body: body, cls: "atwork", unreliable: T.problems.length > 0, attrs: ' data-atwork="' + t + '"' });
  }

  /** "Passed over": what the session saw and did not trade, for one UTC day of the track's analytics route (core.passedOver).
   *  The day is the pick in ctx.ui.skipDay[track] (kept by page.js), else the latest day with a file, else today. Every reason and
   *  sentence is a string of the day file. The results are what the rule WOULD have made, so the column head says hypothetical. */
  function addDays(day, n) { return new Date(Date.parse(day + "T00:00:00Z") + n * 86400000).toISOString().slice(0, 10); }
  function rFmt(v) { return (v < 0 ? ui.MINUS : "+") + Math.abs(Number(v.toFixed(2))).toFixed(2) + " R"; }
  function sign(v) { return Number(v.toFixed(2)) === 0 ? "zero" : v > 0 ? "up" : "dn"; }
  function skipFig(k, label, v) { return '<div class="xf" data-k="' + k + '"><span class="sub">' + esc(label) + "</span><b>" + v + "</b></div>"; }
  function skipRow(r) {
    var res, none = '<span class="sub">' + esc(ui.NONE) + "</span>";   // in a table cell the empty word is small text, not the card's big one
    if (r.resultR === null && r.resultPct === null) res = '<span class="sub">' + (r.missing === null ? esc(ui.NONE) : esc(r.missing)) + "</span>";
    else res = (r.resultR === null ? none : '<span class="num" data-sign="' + sign(r.resultR) + '">' + esc(rFmt(r.resultR)) + "</span>") + " " +
      (r.resultPct === null ? none : '<span class="num" data-sign="' + sign(r.resultPct) + '">' + esc(ui.pct(r.resultPct, 2)) + "</span>");
    return '<tr class="sk" data-symbol="' + esc(r.symbol) + '"><th scope="row">' + esc(r.symbol) + "</th><td>" + (r.seenUtc === null || ui.hms(r.seenUtc) === null ? none : esc(ui.hms(r.seenUtc))) + "</td>" +
      "<td>" + esc(r.why) + (r.outcome ? ' <span class="sub">' + esc(r.outcome) + "</span>" : "") + '</td><td class="res">' + res + "</td></tr>";
  }
  function passed(state, t, ctx) {
    var S = state.tracks[t].skips, body;
    if (!S.ready) body = "<p>" + ui.none() + "</p>";
    else {
      var byDate = {}, dates = {};
      S.days.forEach(function (d) { if (!byDate[d.date]) byDate[d.date] = d.file; dates[d.date] = 1; });
      for (var i = 0; i < 10; i++) dates[addDays(state.today, -i)] = 1;
      var list = Object.keys(dates).sort().reverse();
      var withFile = list.filter(function (d) { return byDate[d]; });
      var pick = ctx && ctx.ui && ctx.ui.skipDay ? ctx.ui.skipDay[t] : null;
      var day = pick && dates[pick] ? pick : withFile.length ? withFile[0] : state.today;
      var file = byDate[day] || null;
      body = '<div class="chips skdays" role="group" aria-label="Day, UTC">' + list.map(function (d) {
        return '<button type="button" class="chip tap' + (byDate[d] ? "" : " nofile") + '" data-skip-day="' + esc(d) + '" data-skip-track="' + t + '" data-fk="skip-' + t + "-" + esc(d) + '" aria-pressed="' + (d === day) + '" title="' + esc(d) + '">' + esc(d.slice(5)) + "</button>";
      }).join("") + '</div><div class="xhead sub">' + esc(day) + ", UTC</div>";
      if (!file) body += "<p>No skip log for this day</p>";
      else {
        var P = core.passedOver(file);
        body += '<div class="xfigs skhead">' + skipFig("count", "Passed over", String(P.count)) + skipFig("gained", "Would have gained", String(P.gained)) +
          skipFig("sumr", "Sum of R", P.withResult ? esc(rFmt(P.sumR)) : esc(ui.NONE)) +
          skipFig("cash", "Passed for the cap or refused for cash", P.forCash === null ? '<span class="sub">This day’s file holds no reasons</span>' : String(P.forCash)) + "</div>";
        body += P.count ? '<div class="skscroll"><table class="skt"><thead><tr><th scope="col">Symbol</th><th scope="col">Seen, UTC</th><th scope="col">Why passed</th><th scope="col">Would have made (hypothetical)</th></tr></thead><tbody>' +
          P.rows.map(skipRow).join("") + "</tbody></table></div>" : "<p>Nothing was passed over.</p>";
      }
    }
    return ui.card(state, { names: [S.panel], title: "Passed over", label: "analytics of " + ui.NAME[t], body: body, cls: "skips", attrs: ' data-skips="' + t + '"' });
  }

  function posCard(t, p) {
    var marks = [p.price, p.avg];
    if (isNum(p.stop)) marks.push(p.stop);
    if (isNum(p.target)) marks.push(p.target);
    var lo = Math.min.apply(null, marks), hi = Math.max.apply(null, marks), pad = (hi - lo || hi * 0.01 || 1) * 0.12;
    lo -= pad; hi += pad;
    var pc = function (v) { return ((v - lo) / (hi - lo) * 100).toFixed(2); };
    var src = p.marked ? (p.priceSource === "broker" ? "broker's mark" : p.priceSource === "bar" ? "last bar" : "mark") : "last fill (no price)";
    return '<div class="card posn" data-symbol="' + esc(p.symbol) + '"><div class="row"><span class="sym">' + esc(p.symbol) + "</span>" + ui.signed(p.unrealized, { cls: "mid", key: "unrl." + t + "." + p.symbol }) + "</div>" +
      '<div class="range" aria-hidden="true"><div class="line"></div>' +
      (isNum(p.stop) ? '<div class="tk stop" style="left:' + pc(p.stop) + '%"><span>stop</span></div>' : "") +
      (isNum(p.target) ? '<div class="tk tgt" style="left:' + pc(p.target) + '%"><span>target</span></div>' : "") +
      '<div class="tk" style="left:' + pc(p.avg) + '%"><span>in ' + esc(ui.price(p.avg)) + "</span></div>" +
      '<div class="mk" style="left:' + pc(p.price) + "%;background:var(--" + t + ')"></div></div>' +
      '<div class="row sub"><span>' + esc(ui.qty(p.qty)) + " held, cost " + esc(ui.money(p.cost)) + "</span><span>mark " + esc(ui.price(p.price)) + " (" + esc(src) + ")</span></div>" +
      '<div class="row sub"><span>stop ' + (isNum(p.stop) ? esc(ui.price(p.stop)) + (p.stopResting ? " (resting order)" : " (from the decision)") : esc(ui.NONE)) + "</span><span>target " +
      (t === "crypto" ? (isNum(p.target) ? esc(ui.price(p.target)) + " watched: no order, the agent sells" : "No target: the agent sells") : isNum(p.target) ? esc(ui.price(p.target)) : esc(ui.NONE)) + "</span></div></div>";
  }

  function positions(state, t) {
    var T = state.tracks[t];
    var inner = !T.ready ? '<div class="card"><span class="unk">' + esc(ui.NONE) + "</span></div>" :
      T.positions.length ? T.positions.map(function (p) { return posCard(t, p); }).join("") :
      '<div class="card"><span class="unk">Flat</span><div class="sub">No open position</div></div>';
    return ui.card(state, { names: ALPACA, title: "Positions", label: "Alpaca", body: '<div class="posns">' + inner + "</div>", cls: "bare", unreliable: T.problems.length > 0, attrs: ' data-positions="' + t + '"' });
  }

  function limitsCard(state, t) {
    var T = state.tracks[t], body = "";
    if (!state.limits) body = '<p class="fail" role="status">No answer from <code>limits.json</code>: ' + esc(state.limitsError ? state.limitsError.message : "not read") + "</p><p>" + ui.none() + "</p>";
    else if (!T.limits) body = "<p>" + ui.none() + "</p>";
    else {
      if (T.limits.accountWide) body += '<p class="sub acct">The daily loop’s governor is handed the whole paper account, so these limits are measured on the account, not on the ' + esc(ui.money(T.start)) + " pot.</p>";
      // the at-a-glance rings (the mockup's three) for the most-used limits, then a gauge for every limit
      var used = T.limits.rows.filter(function (r) { return isNum(r.value) && r.limit > 0; })
        .map(function (r) { return { r: r, f: r.value / r.limit }; }).sort(function (a, b) { return b.f - a.f; }).slice(0, 3);
      var word = function (r, v) { return r.unit === "usd" ? ui.money(v) : r.unit === "pct" ? ui.share(v, 1) : String(Math.round(v)); };
      if (used.length) body += '<div class="rings">' + used.map(function (u) { return ui.ring(u.r.label, u.f, word(u.r, u.r.value) + " of " + word(u.r, u.r.limit)); }).join("") + "</div>";
      body += T.limits.rows.map(ui.gauge).join("");
      if (T.limitsError) body += '<p class="fail" role="status">' + esc(T.limitsError) + "</p>";
      if (T.limits.latches.length) body += '<p class="sub">Latched: ' + esc(T.limits.latches.map(function (l) { return l.kind + " since " + (ui.stampUtc(l.at) || ui.NONE); }).join(", ")) + "</p>";
      body += '<p class="sub">Limits read from limits.json (written from the config files).</p>';
    }
    return ui.card(state, { names: ALPACA.concat(["ledger-" + t]), title: "Limits used", label: "Alpaca and " + LEDGER[t], body: body, cls: "limits", attrs: ' data-limits="' + t + '"' });
  }

  function lv(label, v) { return '<span class="lvl"><span class="sub">' + label + "</span> <b>" + (isNum(v) ? esc(ui.price(v)) : esc(ui.NONE)) + "</b></span>"; }
  function orderLine(d) {
    var o = d.order;
    if (!o && d.noOrder) return '<span class="ord sub">Order: ' + esc(ui.noOrderText(d.noOrder)) + "</span>";
    if (!o) return '<span class="ord sub">Order: ' + esc(ui.NONE) + (d.coid ? " (no broker order with client_order_id " + esc(d.coid) + ")" : " (no client_order_id on record)") + "</span>";
    var bits = [(o.status || "status not on record") + (o.filledQty > 0 ? " " + ui.qty(o.filledQty) + " @ " + ui.priceOrNone(o.avg) : isNum(o.notional) ? " " + ui.money(o.notional) : "")];
    o.legs.forEach(function (l) {
      bits.push((l.role === "stop" ? "stop leg " : l.role === "target" ? "target leg " : "leg ") + (l.status || "") + (l.filledQty > 0 ? " " + ui.qty(l.filledQty) + " @ " + ui.priceOrNone(l.avg) : l.role === "stop" && isNum(l.stop) ? " at " + ui.price(l.stop) : l.role === "target" && isNum(l.limit) ? " at " + ui.price(l.limit) : ""));
    });
    if (d.stopOrder) { var s = d.stopOrder; bits.push("stop order " + (s.status || "") + (s.filledQty > 0 ? " " + ui.qty(s.filledQty) + " @ " + ui.priceOrNone(s.avg) : isNum(s.stop) ? " at " + ui.price(s.stop) : "")); }
    return '<span class="ord sub">Order: ' + esc(bits.join(" · ")) + "</span>";
  }

  function decCard(t, d) {
    var when = ui.stampUtc(d.at) || ui.NONE;
    if (d.kind === "refusal") {
      var what = (d.command ? d.command.charAt(0).toUpperCase() + d.command.slice(1) + " " : "") + (d.symbol || "");
      return '<button type="button" class="card dec tap" data-event-id="' + esc(d.id) + '" data-event-kind="refusal" data-track="' + t + '" aria-label="' + esc("Refused: " + what + ", " + when) + '">' +
        '<span class="v no"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + ui.ICON.no + '"/></svg></span><span class="dx">' +
        '<b>Refused: ' + esc(what.trim() || ui.NONE) + '</b><span class="sub">' + esc(when) + (d.dry ? " · dry run" : "") + "</span>" +
        '<span class="why">' + (d.reasons.length ? d.reasons.map(esc).join("; ") : esc(ui.NO_REASON)) + "</span>" +
        '<span class="sub">codes: ' + (d.codes.length ? esc(d.codes.join(", ")) : esc(ui.NONE)) + "</span>" +
        '<span class="sub">the decision: ' + (d.reason ? esc(d.reason) : esc(ui.NO_REASON)) + "</span>" +
        '<span class="lvls">' + lv("entry", d.entry) + lv("stop", d.stop) + (t === "crypto" ? '<span class="lvl"><span class="sub">target</span> <b>No target: the agent sells</b></span>' : lv("target", d.target)) + "</span>" +
        '<span class="ord sub">Order: none sent</span></span>' + ui.icon("next") + "</button>";
    }
    var head = d.noOrder ? "No trade: " + (d.symbol || "") : (d.side === "sell" ? "Sell " : "Buy ") + (d.symbol || "") + (isNum(d.qty) ? " · " + ui.qty(d.qty) : "");
    var tgt = t === "crypto" ? '<span class="lvl"><span class="sub">target</span> <b>No target: the agent sells</b>' + (isNum(d.target) ? ' <span class="sub">(watches ' + esc(ui.price(d.target)) + ")</span>" : "") + "</span>" : lv("target", d.target);
    return '<button type="button" class="card dec tap" data-event-id="' + esc(d.id) + '" data-event-kind="decision" data-track="' + t + '" aria-label="' + esc("Decision: " + head + ", " + when) + '">' +
      '<span class="v' + (d.order ? "" : " none") + '"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + (d.order ? ui.ICON.ok : ui.ICON.skip) + '"/></svg></span><span class="dx">' +
      "<b>" + esc(head) + '</b><span class="sub">' + esc(when) + "</span>" +
      '<span class="why">' + (d.reason ? esc(d.reason) : esc(ui.NO_REASON)) + "</span>" +
      (d.rule ? '<span class="sub">rule on record: ' + esc(d.rule) + "</span>" : "") +
      (d.noOrder ? "" : '<span class="lvls">' + lv("entry", d.entry) + lv("stop", d.stop) + tgt + "</span>") + orderLine(d) + "</span>" + ui.icon("next") + "</button>";
  }

  function feed(state, t) {
    var T = state.tracks[t], items = T.feed.slice(0, 12);
    var body = !T.ledger.ready ? "<p>" + ui.none() + "</p>" : items.length ? '<div class="grid g2 decs" data-decs="' + t + '">' + items.map(function (d) { return decCard(t, d); }).join("") + "</div>" +
      (T.feed.length > items.length ? '<p class="sub">' + (T.feed.length - items.length) + " earlier on the ledger.</p>" : "") : "<p>" + ui.none() + "</p>";
    return ui.card(state, { names: ["ledger-" + t, "orders"], title: "Decisions and refusals · times UTC", label: LEDGER[t], lastLineAt: T.ledger.lastRecordAt, body: body, cls: "bare feed", attrs: ' data-feed="' + t + '"' });
  }

  function loopLine(state) {
    var L = state.tracks.etf.loop || { ready: false, last: null }, x = L.last, body;
    if (!L.ready || !x) body = "<p>" + ui.none() + "</p>";
    else {
      var rule = function (r) { return r && typeof r === "object" ? Object.keys(r).map(function (k) { return k + " " + r[k]; }).join(", ") : null; };
      var before = rule(x.rule_before), after = rule(x.rule_after), changed = before !== after;
      body = '<button type="button" class="card dec loop tap" data-event-id="loop-' + esc(x.date || "") + "-" + esc(x.attempt_count === undefined ? "" : x.attempt_count) + '" data-event-kind="loop" data-track="etf">' +
        '<span class="v' + (changed ? " ch" : "") + '"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + (changed ? ui.ICON.next : ui.ICON.skip) + '"/></svg></span><span class="dx">' +
        "<b>" + esc(x.action ? x.action.charAt(0).toUpperCase() + x.action.slice(1) : ui.NONE) + '</b><span class="sub">' + esc(x.date ? x.date + " (UTC day)" : ui.NONE) + "</span>" +
        '<span class="why">' + (typeof x.reason === "string" && x.reason.trim() ? esc(x.reason) : esc(ui.NO_REASON)) + "</span>" +
        '<span class="sub">rule ' + (changed ? "before: " + esc(before || ui.NONE) + "; after: " + esc(after || ui.NONE) : "kept: " + esc(after || ui.NONE)) + "</span></span></button>";
    }
    return ui.card(state, { names: ["loop-decisions"], title: "The daily loop’s last line", label: "paper-config decisions", lastLineAt: x ? x.date || null : undefined, body: body, cls: "bare looped" });
  }

  function tape(state, t) {
    var rows = state.tracks[t].tape.slice(0, 20);
    var body = rows.length ? '<div class="tape" data-tape="' + t + '">' + rows.map(function (r) { return ui.tapeRow(r); }).join("") + "</div>" : "<p>" + ui.none() + "</p>";
    return ui.card(state, { names: ["orders"], title: "Orders and fills · times UTC", label: "Alpaca orders", body: body, attrs: ' data-tape-card="' + t + '"' });
  }

  function render(state, ctx) {
    var t = ctx.track;
    return hero(state, t) + marks.card(state, t, ctx) + dayChart(state, t, ctx) + parts(state, t) + atWork(state, t) + (t === "etf" ? "" : passed(state, t, ctx)) +
      '<section class="grid g2">' + positions(state, t) + limitsCard(state, t) + "</section>" +
      (t === "etf" ? loopLine(state) : "") + feed(state, t) + tape(state, t);
  }

  return { name: "track", hashes: ["etf", "stock", "crypto"], tab: "overview", render: render };
});
