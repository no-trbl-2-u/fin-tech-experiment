/* View #options (spec 41 and spec 43): the options pot as the fourth track. Its equity, today's P&L, drawdown, the day chart, the
 * four-part split, the spread units it holds (each with its entry, its mark, its target and stop nets and the day to be out by),
 * the cash it may still use, a gauge for each limit, the orders it has waiting, its own ledger's orders and refusals, and its
 * orders on the broker's tape. Everything is a paper figure.
 *
 * A pot of spreads is not a pot of shares, so this view does not use the stock tracks' chart marks: there is no decision file to join
 * to an order here, only the ledger's own records (core.spreadRecords), shown as they were written. Every card of the feed is a button
 * with data-event-id and opens the reason sheet (views/why.js), which reads the same records.
 *
 * Pure: render(state, ctx) -> html string. Loads as a classic script (it adds itself to the global CockpitViews) or as a Node module (the tests).
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("../ui.js"), require("../chart.js"), require("../core.js"));
  else { var v = factory(root.CockpitUI, root.CockpitChart, root.CockpitCore); (root.CockpitViews = root.CockpitViews || {})[v.name] = v; }
})(typeof self !== "undefined" ? self : this, function (ui, chart, core) {
  "use strict";

  var esc = ui.esc, T = "options", ALPACA = ["live", "orders", "bars"], LEDGER = "spread-ledger";
  function isNum(x) { return typeof x === "number" && x === x && isFinite(x); }
  function px(v) { return isNum(v) ? esc(ui.price(v)) : esc(ui.NONE); }

  function hero(state) {
    var X = state.tracks[T], f = ui.freshOf(state, ALPACA), bad = X.problems.length > 0;
    var dd = X.ready && X.drawdown ? '<span class="num">' + esc(ui.share(X.drawdown.currentPct, 2)) + '</span> <span class="sub">worst ' + esc(ui.share(X.drawdown.maxPct, 2)) + "</span>" : ui.none();
    return ui.problemsBlock(T, X.problems.map(function (x) { return { text: x }; })) +
      '<section class="hero' + (f.grey || bad ? " is-grey" : "") + '" data-panels="' + ALPACA.join(" ") + '" data-fresh="' + f.state + '"' + (bad ? ' data-unreliable="1"' : "") + ">" +
      '<div><h2 class="vt">' + ui.icon(T, T) + esc(ui.NAME[T]) + "</h2>" +
      (X.ready && X.today !== null ? ui.signed(X.today, { key: "today." + T, cls: "big" }) : ui.none()) +
      '<div class="sub">today, since 00:00 UTC, paper' + (X.todayNote ? ": " + esc(X.todayNote) : "") + "</div></div>" +
      '<div class="chips">' +
      '<span class="chip">since start <b>' + (X.ready ? ui.signed(X.pnl, { key: "since." + T }) + ' <span class="sub">' + esc(ui.pct(X.sincePct)) + " time-weighted</span>" : ui.none()) + "</b></span>" +
      '<span class="chip">equity <b>' + (X.ready ? ui.plain(ui.money(X.equity)) + ' <span class="sub">of ' + esc(ui.money(X.start)) + "</span>" : ui.none()) + "</b></span>" +
      '<span class="chip">drawdown <b>' + dd + "</b></span>" +
      ui.stamp(state, ALPACA, { label: "Alpaca" }) + "</div>" +
      (X.unmarked && X.unmarked.length ? '<p class="sub note">No mark yet for ' + esc(X.unmarked.length === 1 ? "one unit" : X.unmarked.length + " units") + ": valued at the net price it was opened at.</p>" : "") +
      ui.failLines(state, ALPACA) + "</section>";
  }

  function dayChart(state, ctx) {
    var X = state.tracks[T], body;
    if (!X.ready || X.series.length < 2) body = "<p>" + ui.none() + "</p>";
    else {
      var hi = null, lo = null;
      X.series.forEach(function (p) { if (hi === null || p.y > hi.y) hi = p; if (lo === null || p.y < lo.y) lo = p; });
      body = '<div class="chw" data-chart-track="' + T + '">' + chart.render({
        id: "track." + T, width: Math.max(280, ctx.width - 32), height: 230, zero: true,
        series: [{ key: T, cls: T, points: X.series, area: true }], xTicks: chart.dayTicks(X.series),
        x: { from: X.series[0].x, to: X.series[X.series.length - 1].x }, yFmt: function (v) { return ui.usd(v).replace(".00", ""); },
        ariaLabel: ui.NAME[T] + ": dollars won and lost since the start, at each 00:00 UTC and now", layers: {}
      }) + '<div class="tip" aria-hidden="true"></div></div>' +
        '<div class="key"><span>high <b>' + ui.signed(hi.y) + "</b></span><span>low <b>" + ui.signed(lo.y) + "</b></span><span>now <b>" + ui.signed(X.pnl) + "</b></span></div>" +
        '<p class="sub">Each day is the pot at 00:00 UTC with every held unit at the last mark the options trader wrote to its ledger before then; the broker keeps no option price history.</p>';
    }
    return ui.card(state, { names: ALPACA, title: "Won and lost since the start, by day · UTC", label: "Alpaca and " + LEDGER, body: body, cls: "daychart", unreliable: X.problems.length > 0, attrs: ' data-cc="' + T + '"' });
  }

  var PARTS = [["realized", "Realized"], ["unrealized", "Unrealized"], ["fees", "Fees"], ["slippage", "Slippage"]];
  function parts(state) {
    var X = state.tracks[T], body;
    if (!X.ready) body = "<p>" + ui.none() + "</p>";
    else {
      var c = X.parts.cents, pos = 0, neg = 0;
      PARTS.forEach(function (p) { if (c[p[0]] > 0) pos += c[p[0]]; else neg -= c[p[0]]; });
      var mx = Math.max(pos, neg);
      var seg = function (sign) {
        return PARTS.map(function (p) { var v = c[p[0]]; return (sign > 0 ? v > 0 : v < 0) && mx > 0 ? '<div class="seg p-' + p[0] + '" data-w="' + (Math.abs(v) / mx * 100).toFixed(2) + '" title="' + p[1] + '"></div>' : ""; }).join("");
      };
      var eq = PARTS.map(function (p, i) {
        return (i ? '<span class="op" aria-hidden="true">+</span>' : "") + '<span class="part" data-part="' + p[0] + '"><i class="psw p-' + p[0] + '" aria-hidden="true"></i>' + p[1] + " <b>" + ui.signed(c[p[0]]) + "</b></span>";
      }).join("") + '<span class="op" aria-hidden="true">=</span><span class="part total" data-part="total">Total <b>' + ui.signed(c.total, { key: "total." + T }) + "</b></span>";
      body = '<div class="ends"><span>cost</span><span>gain</span></div><div class="split parts" role="img" aria-label="The four parts of the P&amp;L, losses left of zero, gains right"><div class="neg">' + seg(-1) + '</div><div class="pos">' + seg(1) + "</div></div>" +
        '<div class="key eq">' + eq + "</div>" +
        '<p class="sub">The options trader’s spreads carry no fee in the ledger and the net price is the fill, so fees and slippage are zero here. Realized is what closed units made; unrealized is the open units at their marks.</p>';
    }
    return ui.card(state, { names: ALPACA, title: "P&L in four parts", label: "Alpaca", body: body, cls: "fourparts", unreliable: X.problems.length > 0, attrs: ' data-parts="' + T + '"' });
  }

  function unitRow(u) {
    var side = u.netSide === "credit" ? "credit" : "debit";
    var src = !u.marked ? "no mark: valued at entry" : u.markSource === "account" ? "the broker’s option prices" : u.markSource || "mark";
    return '<div class="card posn" data-unit="' + esc(u.key) + '"><div class="row"><span class="sym">' + esc(u.label) + "</span>" + ui.signed(u.unrealized, { cls: "mid", key: "unrl." + T + "." + u.key }) + "</div>" +
      '<div class="row sub"><span>' + esc(ui.qty(u.qty)) + " contract" + (u.qty === 1 ? "" : "s") + ", " + side + " spread, width " + esc(ui.price(u.width)) + "</span><span>at risk " + esc(ui.money(u.riskUsd)) + "</span></div>" +
      '<div class="row sub"><span>net in ' + px(u.entry) + "</span><span>mark " + px(u.mark) + " (" + esc(src) + ")</span></div>" +
      '<div class="row sub"><span>target ' + px(u.target) + " · stop " + px(u.stop) + "</span><span>out by " + (u.exitBy ? esc(u.exitBy) : esc(ui.NONE)) + "</span></div></div>";
  }
  function units(state) {
    var X = state.tracks[T];
    var inner = !X.ready ? '<div class="card"><span class="unk">' + esc(ui.NONE) + "</span></div>" :
      X.units.length ? X.units.map(unitRow).join("") : '<div class="card"><span class="unk">Flat</span><div class="sub">No open position</div></div>';
    var pend = X.ready && X.pending.length ? '<p class="sub" data-pending="' + X.pending.length + '">Waiting at the broker: ' + X.pending.map(function (p) {
      return esc(p.unit) + " " + esc(ui.qty(p.filled)) + " of " + esc(ui.qty(p.qty)) + " filled, " + esc(ui.money(p.holdUsd)) + " held back";
    }).join("; ") + ".</p>" : "";
    return ui.card(state, { names: ALPACA, title: "Open spreads", label: "Alpaca orders", body: '<div class="posns">' + inner + "</div>" + pend, cls: "bare", unreliable: X.problems.length > 0, attrs: ' data-positions="' + T + '"' });
  }

  function room(state) {
    var X = state.tracks[T], R = X.rooms, body;
    if (!X.ready || !R) body = "<p>" + ui.none() + "</p>";
    else {
      var cell = function (k, label, v) { return '<div class="xf" data-k="' + k + '"><span class="sub">' + esc(label) + "</span><b>" + esc(ui.money(v)) + "</b></div>"; };
      body = '<div class="xfigs">' + cell("cash", "Cash", R.cash) + cell("free", "Free cash", R.freeCash) + cell("risk", "Open risk", R.openRiskUsd) + cell("held", "Held back by waiting orders", R.heldBackUsd) +
        "</div>" + '<p class="sub">Free cash is cash less the full width of every credit spread held and the largest loss of any opening order not yet filled.</p>';
    }
    return ui.card(state, { names: ALPACA, title: "Cash and room", label: "Alpaca orders", body: body, cls: "atwork", unreliable: X.problems.length > 0, attrs: ' data-room="' + T + '"' });
  }

  function limitsCard(state) {
    var X = state.tracks[T], body = "";
    if (!state.limits) body = '<p class="fail" role="status">No answer from <code>limits.json</code>: ' + esc(state.limitsError ? state.limitsError.message : "not read") + "</p><p>" + ui.none() + "</p>";
    else if (!X.limits) body = "<p>" + ui.none() + "</p>";
    else {
      var used = X.limits.rows.filter(function (r) { return isNum(r.value) && r.limit > 0; })
        .map(function (r) { return { r: r, f: r.value / r.limit }; }).sort(function (a, b) { return b.f - a.f; }).slice(0, 3);
      var word = function (r, v) { return r.unit === "usd" ? ui.money(v) : r.unit === "pct" ? ui.share(v, 1) : String(Math.round(v)); };
      if (used.length) body += '<div class="rings">' + used.map(function (u) { return ui.ring(u.r.label, u.f, word(u.r, u.r.value) + " of " + word(u.r, u.r.limit)); }).join("") + "</div>";
      body += X.limits.rows.map(ui.gauge).join("");
      if (X.limitsError) body += '<p class="fail" role="status">' + esc(X.limitsError) + "</p>";
      if (X.limits.latches.length) body += '<p class="sub">Latched: ' + esc(X.limits.latches.map(function (l) { return l.kind + " since " + (ui.stampUtc(l.at) || ui.NONE); }).join(", ")) + "</p>";
      body += '<p class="sub">Limits read from limits.json (written from the config files).</p>';
    }
    return ui.card(state, { names: ALPACA.concat(["ledger-options"]), title: "Limits used", label: "Alpaca and " + LEDGER, body: body, cls: "limits", attrs: ' data-limits="' + T + '"' });
  }

  /** Every card of the feed is a button that opens the reason sheet (views/why.js) for its event id. */
  function cardOpen(d, kind, label) {
    return '<button type="button" class="card dec tap" data-event-id="' + esc(d.id) + '" data-event-kind="' + kind + '" data-track="' + T + '" data-feed-kind="' + d.kind + '" data-feed-id="' + esc(d.id) + '" aria-label="' + esc(label) + '">';
  }
  var CLOSE = "</span>" + ui.icon("next") + "</button>";
  /** A reason is one record string in its own element marked data-from-record (a test checks it against the records); none: the empty words. */
  function recText(t) { return "<span data-from-record>" + esc(t) + "</span>"; }
  function whyLine(reason) { return '<span class="why">' + (reason ? recText(reason) : esc(ui.NO_REASON)) + "</span>"; }
  function feedCard(d) {
    var when = ui.stampUtc(d.at) || ui.NONE, tick = '<span class="v"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + ui.ICON.ok + '"/></svg></span><span class="dx">';
    var unit = d.unit ? core.unitWords(d.unit) : ui.NONE;
    if (d.kind === "refusal") {
      var what = ((d.command || "") + " " + (d.unit ? unit : d.underlying || "")).trim() || ui.NONE;
      return cardOpen(d, "refusal", "Refused: " + what + ", " + when) + '<span class="v no"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + ui.ICON.no + '"/></svg></span><span class="dx">' +
        "<b>Refused: " + esc(what) + '</b><span class="sub">' + esc(when) + (d.dry ? " · dry run" : "") + "</span>" +
        '<span class="why">' + (d.reasons.length ? d.reasons.map(recText).join("; ") : esc(ui.NO_REASON)) + "</span>" +
        '<span class="sub">codes: ' + (d.codes.length ? d.codes.map(recText).join(", ") : esc(ui.NONE)) + "</span>" +
        '<span class="ord sub">Order: none sent</span>' + CLOSE;
    }
    if (d.kind === "hold") {
      return cardOpen(d, "hold", "Hold: " + unit + ", " + when) + '<span class="v none"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + ui.ICON.skip + '"/></svg></span><span class="dx">' +
        "<b>Hold " + (isNum(d.qtyHeld) ? esc(ui.qty(d.qtyHeld)) + " " : "") + esc(unit) + '</b><span class="sub">' + esc(when) + "</span>" + whyLine(d.reason) + '<span class="ord sub">Order: none, the agent kept it</span>' + CLOSE;
    }
    if (d.kind === "assignment") {
      return cardOpen(d, "assignment", "Assignment seen: " + unit + ", " + when) + '<span class="v no"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + ui.ICON.no + '"/></svg></span><span class="dx">' +
        "<b>Assignment seen: " + esc(unit) + '</b><span class="sub">' + esc(when) + "</span>" +
        '<span class="why">' + (d.activityType ? esc(d.activityType) : esc(ui.NONE)) + (d.symbol ? " on " + esc(d.symbol) : "") + "</span>" + '<span class="ord sub">The pot is halted until the owner clears it</span>' + CLOSE;
    }
    if (d.kind === "close_request") {
      return cardOpen(d, "close", "Close asked: " + unit + ", " + when) + tick + "<b>Close asked: " + esc(unit) + (isNum(d.qty) ? " · " + esc(ui.qty(d.qty)) : "") + '</b><span class="sub">' + esc(when) +
        (d.source ? " · by " + esc(d.source) : "") + (d.whyKind ? " · " + esc(d.whyKind) : "") + "</span>" + whyLine(d.reason) + '<span class="ord sub">Order: no order on record</span>' + CLOSE;
    }
    var head = (d.intent === "close" ? "Close " : "Open ") + (d.underlying || "") + (d.right ? " " + d.right : "") + (isNum(d.longStrike) ? " " + ui.price(d.longStrike) + "/" + ui.price(d.shortStrike) : "") + (isNum(d.qty) ? " · " + ui.qty(d.qty) : "");
    var status = d.final ? d.final + (d.filled > 0 ? ", " + ui.qty(d.filled) + " filled" : "") : d.filled > 0 ? ui.qty(d.filled) + " filled" : "no fill on record";
    return cardOpen(d, d.intent === "close" ? "close" : "open", head + ", " + when) + tick +
      "<b>" + esc(head) + '</b><span class="sub">' + esc(when) + " · " + esc(d.netSide || "") + (d.expiry ? " · expires " + esc(d.expiry) : "") + (d.source ? " · by " + esc(d.source) : "") + (d.whyKind ? " · " + esc(d.whyKind) : "") + "</span>" +
      whyLine(d.reason) +
      '<span class="lvls"><span class="lvl"><span class="sub">limit net</span> <b>' + px(d.limitNet) + '</b></span><span class="lvl"><span class="sub">target</span> <b>' + px(d.target) + '</b></span><span class="lvl"><span class="sub">stop</span> <b>' + px(d.stop) +
      "</b></span></span>" + '<span class="ord sub">Order: ' + esc(status) + (d.exitBy ? " · out by " + esc(d.exitBy) : "") + (isNum(d.maxLossUsd) ? " · most it can lose " + esc(ui.money(d.maxLossUsd)) : "") + "</span>" + CLOSE;
  }
  function feed(state) {
    var X = state.tracks[T], items = X.feed.slice(0, 12);
    var body = !X.ledger.ready ? "<p>" + ui.none() + "</p>" : items.length ? '<div class="grid g2 decs" data-decs="' + T + '">' + items.map(feedCard).join("") + "</div>" +
      (X.feed.length > items.length ? '<p class="sub">' + (X.feed.length - items.length) + " earlier on the ledger.</p>" : "") : "<p>" + ui.none() + "</p>";
    return ui.card(state, { names: ["ledger-options"], title: "Orders and refusals on the pot’s ledger · times UTC", label: LEDGER, lastLineAt: X.ledger.lastRecordAt, body: body, cls: "bare feed", attrs: ' data-feed="' + T + '"' });
  }

  /** "Unit value over time": the value a share of each held unit at each `marks` note of the ledger (a record value, the basis it was read on), one line for each
   *  unit; a shadow unit (a refusal kept for what it would have made) is drawn apart in the shadow line and marked hypothetical. */
  function marksHistory(state) {
    var X = state.tracks[T], R = X.records, body, held = {};
    (X.units || []).forEach(function (u) { held[u.key] = true; });
    var rows = [];
    if (R) {
      Object.keys(R.marks.units).sort().forEach(function (k) { rows.push({ key: k, shadow: false, pts: R.marks.units[k], held: !!held[k] }); });
      Object.keys(R.marks.shadow).sort().forEach(function (k) { rows.push({ key: k, shadow: true, pts: R.marks.shadow[k], held: false }); });
    }
    rows = rows.filter(function (r) { return r.pts.length; });
    if (!X.ledger.ready || !rows.length) body = "<p>" + ui.none() + "</p>";
    else {
      var series = rows.map(function (r, i) {
        return { key: (r.shadow ? "shadow:" : "unit:") + r.key, cls: r.shadow ? "shadow" : "options u" + (i % 4), points: r.pts.map(function (p) { return { x: p.ms, y: p.value }; }) };
      });
      var xs = [], days = {};
      rows.forEach(function (r) { r.pts.forEach(function (p) { xs.push(p.ms); }); });
      var x0 = Math.min.apply(null, xs), x1 = Math.max.apply(null, xs), ticks = [];
      xs.sort(function (a, b) { return a - b; }).forEach(function (x) { var d = new Date(x).toISOString().slice(5, 10); if (!days[d]) { days[d] = 1; ticks.push({ x: x, label: d }); } });
      body = '<div class="chw" data-chart-track="marks-history">' + chart.render({
        id: "marks." + T, width: Math.max(280, 1100 - 32), height: 200, zero: false, series: series, xTicks: ticks, x: { from: x0, to: x1 === x0 ? x0 + 1 : x1 },
        yFmt: function (v) { return ui.price(v); }, ariaLabel: "Value of each spread a share at each mark the options trader wrote, by time", layers: {}
      }) + "</div>" + '<div class="mh-key">' + rows.map(function (r, i) {
        var last = r.pts[r.pts.length - 1];
        return '<div class="mh-row" data-mh-unit="' + esc(r.key) + '" data-mh-shadow="' + r.shadow + '"><i class="mh-sw ' + (r.shadow ? "shadow" : "options u" + (i % 4)) + '" aria-hidden="true"></i><span>' + esc(core.unitWords(r.key)) +
          (r.shadow ? ' <span class="sub">hypothetical, no order</span>' : r.held ? "" : ' <span class="sub">closed</span>') + '</span><b>' + esc(ui.price(last.value)) + '</b><span class="sub">' +
          esc(last.basis || ui.NONE) + " · " + esc(ui.stampUtc(last.at) || ui.NONE) + " · " + r.pts.length + " mark" + (r.pts.length === 1 ? "" : "s") + "</span></div>";
      }).join("") + "</div>" +
        '<p class="sub">Each point is the value a share the options trader wrote to its ledger (basis quote, or stale when the quote was old); nothing is drawn between marks that was not on record.</p>';
    }
    return ui.card(state, { names: ["ledger-options"], title: "Unit value over time · UTC", label: LEDGER, lastLineAt: X.ledger.lastRecordAt, body: body, cls: "daychart markshist", attrs: ' data-marks-history="' + T + '"' });
  }

  /** "Guard runs and latches": each `guard_run` note (the close guard's pass: what was due, closed, left open, the codes and its outcome) as a button that opens
   *  the sheet, then each latch note (the halt that an assignment, exercise or expiry, or the drawdown, set, and the owner's clear). */
  function guardCard(state) {
    var X = state.tracks[T], R = X.records, body;
    if (!X.ledger.ready) body = "<p>" + ui.none() + "</p>";
    else {
      var runs = (R ? R.guardRuns : []).slice().reverse(), lat = R ? R.latches.slice().reverse() : [];
      body = runs.length ? '<div class="grid g2 decs" data-guard-runs="' + runs.length + '">' + runs.map(function (e) {
        var g = e.records.note.payload, n = function (a) { return Array.isArray(a) ? a.length : 0; }, bad = g.outcome !== "ok";
        return '<button type="button" class="card dec tap" data-event-id="' + esc(e.id) + '" data-event-kind="guard" data-track="' + T + '" data-guard-date="' + esc(g.date || "") + '" aria-label="' + esc("Guard run " + (g.date || "") + ", " + (ui.stampUtc(e.at) || "")) + '">' +
          '<span class="v' + (bad ? " no" : "") + '"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + (bad ? ui.ICON.no : ui.ICON.ok) + '"/></svg></span><span class="dx"><b>Guard run ' + esc(g.date || ui.NONE) + '</b><span class="sub">' + esc(ui.stampUtc(e.at) || ui.NONE) + "</span>" +
          '<span class="why">' + (g.outcome ? recText(g.outcome) : esc(ui.NONE)) + "</span>" +
          '<span class="sub">due ' + n(g.due) + " · closed " + n(g.closed) + " · left open " + (n(g.skipped) + n(g.pending)) + " · assignments " + n(g.assignments) + (g.activities_read === false ? " · activities not read" : "") + "</span>" +
          '<span class="sub">codes: ' + (Array.isArray(g.codes) && g.codes.length ? g.codes.map(recText).join(", ") : esc(ui.NONE)) + "</span></span>" + ui.icon("next") + "</button>";
      }).join("") + "</div>" : "<p>No guard run on record</p>";
      body += lat.length ? '<div class="latches" data-latches="' + lat.length + '">' + lat.map(function (l) {
        var asg = R.assignments.filter(function (a) { return a.seq < l.seq; }).slice(-1)[0];
        return '<p class="sub" data-latch="' + esc(l.latch || "") + '" data-state="' + (l.set ? "set" : "cleared") + '">' + (l.set ? "Latched" : "Cleared") + " " + (l.latch ? recText(l.latch) : esc(ui.NONE)) + " at " + esc(ui.stampUtc(l.at) || ui.NONE) + ": " +
          (l.why ? recText(l.why) : esc(ui.NO_REASON)) + (l.set && asg ? ' <button type="button" class="chip tap" data-event-id="' + esc(asg.id) + '" data-event-kind="assignment" data-track="' + T + '">the assignment seen</button>' : "") + "</p>";
      }).join("") + "</div>" : "";
    }
    return ui.card(state, { names: ["ledger-options"], title: "Guard runs and latches · times UTC", label: LEDGER, lastLineAt: X.ledger.lastRecordAt, body: body, cls: "bare feed guard", attrs: ' data-guard="' + T + '"' });
  }

  /** "Money at work": the dollars at risk in open spreads as a share of the pot at each 00:00 UTC and now (core.spreadRisk, from the broker's spread orders alone). */
  function atWork(state) {
    var X = state.tracks[T], rows = X.risk, body;
    if (!X.ready || !rows || !rows.length) body = "<p>" + ui.none() + "</p>";
    else {
      var last = rows[rows.length - 1], cell = function (k, label, v) { return '<div class="xf" data-k="' + k + '"><span class="sub">' + esc(label) + "</span><b>" + (v === null ? esc(ui.NONE) : v) + "</b></div>"; };
      var peak = rows.reduce(function (a, r) { return Math.max(a, r.riskUsd); }, 0);
      body = '<div class="xhead sub">now, the units held</div><div class="xfigs">' + cell("risk", "Open risk", esc(ui.money(last.riskUsd))) +
        cell("share", "Share of the pot", last.share === null ? null : esc(ui.share(last.share * 100, 0))) + cell("units", "Spreads held", esc(String(last.units))) + cell("peak", "Peak at a day’s start", esc(ui.money(peak))) + "</div>" +
        '<div class="xstrip" role="img" aria-label="Dollars at risk over the pot, one bar a day">' + rows.map(function (r, i) {
          var f = r.share === null ? null : Math.max(0, Math.min(1, r.share));
          var tip = r.day + (f === null ? ": " + ui.NONE : ": " + ui.money(r.riskUsd) + " at risk, " + ui.share(f * 100, 0) + " of the pot");
          return '<div class="xbar' + (i === rows.length - 1 ? " now" : "") + '" data-day="' + esc(r.day) + '" title="' + esc(tip) + '"><i class="options" style="height:' + (f === null ? 0 : (f * 100).toFixed(1)) + '%"></i></div>';
        }).join("") + "</div>" + '<div class="xaxis sub"><span>' + esc(rows[0].day) + "</span><span>" + esc(last.day) + "</span></div>" +
        '<p class="sub">Risk is what the held spreads can lose (a debit spread its net paid, a credit spread its width less the net) and has no mark in it; a bar is the share of the pot’s equity.</p>';
    }
    return ui.card(state, { names: ALPACA, title: "Money at work", label: "Alpaca orders", body: body, cls: "atwork", unreliable: X.problems.length > 0, attrs: ' data-atwork="' + T + '"' });
  }

  /** "Day report": one UTC day file of the pot's analytics (core.optionsDay), picked as the stock tracks' "Passed over" is (ctx.ui.skipDay.options, else the latest day with a file).
   *  The shadow units are what the refusals for a limit would have made: hypothetical, in no figure of the pot. */
  function addDays(day, n) { return new Date(Date.parse(day + "T00:00:00Z") + n * 86400000).toISOString().slice(0, 10); }
  function rFmt(v) { return (v < 0 ? ui.MINUS : "+") + Math.abs(Number(v.toFixed(2))).toFixed(2) + " R"; }
  function rCell(v) { return v === null ? '<span class="sub">' + esc(ui.NONE) + "</span>" : '<span class="num" data-r="' + (Number(v.toFixed(2)) === 0 ? "zero" : v > 0 ? "up" : "dn") + '">' + esc(rFmt(v)) + "</span>"; }
  function dur(sec) { if (sec === null) return esc(ui.NONE); var h = Math.floor(sec / 3600), m = Math.round(sec % 3600 / 60); return esc(h >= 24 ? Math.floor(h / 24) + " d " + (h % 24) + " h" : h + " h " + m + " min"); }
  function table(head, rows, cls) {
    return '<div class="skscroll"><table class="skt ' + cls + '"><thead><tr>' + head.map(function (h) { return '<th scope="col">' + esc(h) + "</th>"; }).join("") + "</tr></thead><tbody>" + rows.join("") + "</tbody></table></div>";
  }
  function dayReport(state, ctx) {
    var S = state.tracks[T].skips, body;
    if (!S || !S.ready) body = "<p>" + ui.none() + "</p>";
    else {
      var byDate = {}, dates = {};
      S.days.forEach(function (d) { if (!byDate[d.date]) byDate[d.date] = d.file; dates[d.date] = 1; });
      for (var i = 0; i < 10; i++) dates[addDays(state.today, -i)] = 1;
      var list = Object.keys(dates).sort().reverse(), withFile = list.filter(function (d) { return byDate[d]; });
      var pick = ctx && ctx.ui && ctx.ui.skipDay ? ctx.ui.skipDay[T] : null;
      var day = pick && dates[pick] ? pick : withFile.length ? withFile[0] : state.today, file = byDate[day] || null;
      body = '<div class="chips skdays" role="group" aria-label="Day, UTC">' + list.map(function (d) {
        return '<button type="button" class="chip tap' + (byDate[d] ? "" : " nofile") + '" data-skip-day="' + esc(d) + '" data-skip-track="' + T + '" data-fk="skip-' + T + "-" + esc(d) + '" aria-pressed="' + (d === day) + '" title="' + esc(d) + '">' + esc(d.slice(5)) + "</button>";
      }).join("") + '</div><div class="xhead sub">' + esc(day) + ", UTC (a New York session day)</div>";
      if (!file) body += "<p>No day report for this day</p>";
      else {
        var D = core.optionsDay(file), fig = function (k, label, v) { return '<div class="xf" data-k="' + k + '"><span class="sub">' + esc(label) + "</span><b>" + v + "</b></div>"; };
        body += '<div class="xfigs dayhead">' + fig("trades", "Units closed or open", D.trades.length ? esc(String(D.trades.length)) : esc("0")) +
          fig("ret", "Pot return", D.day.potReturnPct === null ? esc(ui.NONE) : esc(ui.pct(D.day.potReturnPct, 2))) + fig("shadow", "Shadow units", esc(String(D.shadow.length))) + fig("open", "Still open", esc(String(D.unitsOpen.length))) + "</div>";
        body += '<h4 class="eyebrow">Passed over for a limit (hypothetical)</h4>' + (D.shadow.length ? table(["Unit", "Refused for", "Entry net", "Marks", "Best R", "Worst R", "Last R"], D.shadow.map(function (x) {
          return '<tr class="sk" data-shadow="' + esc(x.id || "") + '"><th scope="row">' + esc(x.unit ? core.unitWords(x.unit) : ui.NONE) + (x.qty !== null ? ' <span class="sub">' + esc(ui.qty(x.qty)) + " contracts</span>" : "") + "</th><td>" +
            (x.refusedFor.length ? x.refusedFor.map(recText).join(", ") : esc(ui.NONE)) + "</td><td>" + px(x.entryNet) + "</td><td>" + x.marks + (x.ended ? ' <span class="sub">ended</span>' : "") + "</td><td>" + rCell(x.mfeR) + "</td><td>" + rCell(x.maeR) + "</td><td>" + rCell(x.lastR) + "</td></tr>";
        }), "shadowt") : "<p>No decision was kept as a shadow unit.</p>") +
          '<p class="sub">' + (D.passedOverWhy ? recText(D.passedOverWhy) : esc(ui.NO_REASON)) + "</p>";
        var all = D.trades.map(function (t) { return { r: t, open: t.exitKind === "open" }; });
        body += '<h4 class="eyebrow">Units closed this day and units still open</h4>' + (all.length ? table(["Unit", "Exit", "Time held", "Best R", "Worst R"], all.map(function (a) {
          var t = a.r;
          return '<tr class="sk" data-trade="' + esc(t.coid || "") + '"><th scope="row">' + esc(t.unit ? core.unitWords(t.unit) : ui.NONE) + "</th><td>" + (t.exitKind ? recText(t.exitKind) : esc(ui.NONE)) + "</td><td>" + dur(t.seconds) + "</td><td>" + rCell(t.mfeR) + "</td><td>" + rCell(t.maeR) + "</td></tr>";
        }), "tradest") : "<p>No unit closed or open on this day.</p>");
        body += '<h4 class="eyebrow">Departures from the skill</h4>' + (D.departures.length ? '<ul class="notes departures">' + D.departures.map(function (x) {
          return '<li data-departure>' + (x.time ? esc(ui.stampUtc(x.time) || ui.NONE) : esc(ui.NONE)) + " · " + (x.step ? recText(x.step) : esc(ui.NONE)) + ": " + (x.did ? recText(x.did) : esc(ui.NONE)) + ". " + (x.why ? recText(x.why) : esc(ui.NO_REASON)) + "</li>";
        }).join("") + "</ul>" : "<p>No departure was logged on this day.</p>");
        body += D.missing.length ? '<details class="missing"><summary>' + D.missing.length + " thing" + (D.missing.length === 1 ? "" : "s") + " the file says it could not work out</summary><ul class=\"notes\">" + D.missing.map(function (m) {
          return "<li>" + (m.where ? recText(m.where) : esc(ui.NONE)) + " · " + (m.field ? recText(m.field) : esc(ui.NONE)) + ": " + (m.why ? recText(m.why) : esc(ui.NO_REASON)) + "</li>";
        }).join("") + "</ul></details>" : "";
      }
    }
    return ui.card(state, { names: [S ? S.panel : "analytics-options"], title: "Day report", label: "analytics of " + ui.NAME[T], body: body, cls: "skips dayreport", attrs: ' data-dayreport="' + T + '"' });
  }

  function tape(state) {
    var rows = state.tracks[T].tape.slice(0, 20);
    var body = rows.length ? '<div class="tape" data-tape="' + T + '">' + rows.map(function (r) { return ui.tapeRow(r); }).join("") + "</div>" : "<p>" + ui.none() + "</p>";
    return ui.card(state, { names: ["orders"], title: "Spread orders and fills · times UTC", label: "Alpaca orders", body: body, attrs: ' data-tape-card="' + T + '"' });
  }

  function render(state, ctx) {
    return hero(state) + dayChart(state, ctx) + marksHistory(state) + parts(state) + atWork(state) +
      '<section class="grid g2">' + units(state) + room(state) + "</section>" +
      limitsCard(state) + dayReport(state, ctx) + guardCard(state) + feed(state) + tape(state);
  }

  return { name: "options", hashes: ["options"], tab: "overview", render: render };
});
