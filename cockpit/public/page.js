/* Cockpit page (spec 41, chunk 41.5): the shell. State assembly, the view registry, the router, the poller wiring.
 *
 * One file that loads two ways, as core.js does:
 *   - in a browser as a classic script, after core.js, poller.js, ui.js, chart.js and the view files: one global,
 *     `CockpitPage`, and the page boots itself on DOMContentLoaded;
 *   - in Node as a CommonJS module (the tests): the pure parts only, `assemble` and `renderView`. No DOM is touched.
 *
 * STATE. `assemble(panels, limits, nowMs, opts)` turns the poller's panels (poller.all()) and the parsed limits.json
 * into ONE state object, with every sum done through CockpitCore. Every view and strip is a pure function of it. Its
 * shape is documented at `assemble` below; a later chunk reads what it needs from it (state.raw holds every route's
 * last good data, so a strip can work out more without this file changing).
 *
 * REGISTRY. Each file in views/ adds one entry to the global `CockpitViews` (in Node it is the module's export):
 *   { name, hashes: [hash...] (views only), tab: 'overview'|'trends'|'architecture'|'real' (which desktop tab is
 *     current), badge? (header badge text, default "Paper"), render(state, ctx) -> html string }
 * Strips have no hashes: `checks-strip` is drawn above every view, `real-strip` is drawn by the overview through
 * ctx.part('real-strip'). `why` (the reason sheet) is opened from any [data-event-id] element when its render is a
 * function: render(state, {eventId, kind, track}) -> html for the dialog.
 * ctx = {view (the hash), track ('etf'|'stock'|'crypto'|'options'|null), width (px of the view's box), ui ({mode: {track: 'pnl'|'price'}, sym: {track: symbol}}, the session chart's chips), part(name) -> html}.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("./core.js"), require("./ui.js"));
  else {
    root.CockpitPage = factory(root.CockpitCore, root.CockpitUI);
    if (root.document) {
      if (root.document.readyState === "loading") root.document.addEventListener("DOMContentLoaded", function () { root.CockpitPage.boot(root); });
      else root.CockpitPage.boot(root);
    }
  }
})(typeof self !== "undefined" ? self : this, function (core, ui) {
  "use strict";

  var TRACKS = ["etf", "stock", "crypto", "options"];
  var VIEWS = ["overview", "etf", "stock", "crypto", "options", "trends", "architecture", "real"];
  var FINAL = { filled: 1, canceled: 1, expired: 1, rejected: 1, replaced: 1, done_for_day: 1 };
  var DAY = 86400000;

  function num(x) { return x === null || x === undefined || x === "" ? NaN : Number(x); }
  function addDays(day, k) { return new Date(Date.parse(day + "T00:00:00Z") + k * DAY).toISOString().slice(0, 10); }
  function dataOf(p) { return p && p.hasData ? p.data : null; }

  // ---------- the tape: one row per order or bracket leg ----------

  function isStopType(o) { var t = o.type || o.order_type; return t === "stop" || t === "stop_limit" || t === "trailing_stop"; }
  /** Rows newest first: {id, at, track, kind (BUY|SELL|STOP-OUT|STOP|...), result (won|lost|null), symbol, detail, status,
   *  pnl, isLeg, parentId, coid, eventId}. A filled order is its fill; one not filled is shown at its submit time with its state.
   *  eventIds: {id: true} of the track's events (core.events); a row with no event is not a button. */
  function tapeRows(orders, track, closedByKey, eventIds) {
    var rows = [];
    function add(o, parent) {
      var fq = num(o.filled_qty), fp = num(o.filled_avg_price), filled = fq > 0 && fp > 0;
      var stopish = isStopType(o) || (parent && isStopType(o));
      var kind = o.side === "buy" ? "BUY" : filled ? (stopish ? "STOP-OUT" : "SELL") : (stopish ? "STOP" : "SELL");
      var pnl = closedByKey && closedByKey[o.id] !== undefined ? closedByKey[o.id] : null;
      var detail;
      if (filled) detail = { qty: fq, price: fp };
      else if (num(o.stop_price) > 0) detail = { stop: num(o.stop_price), qty: num(o.qty) };
      else if (num(o.limit_price) > 0) detail = { limit: num(o.limit_price), qty: num(o.qty) };
      else if (num(o.notional) > 0) detail = { notional: num(o.notional) };
      else detail = { qty: num(o.qty) };
      rows.push({
        id: String(o.id), eventId: eventIds && eventIds[String(o.id)] ? String(o.id) : null,   // the id of the event this row opens (core.events), or null: only a fill is an event
        at: filled ? (o.filled_at || o.updated_at || o.submitted_at) : (o.submitted_at || o.created_at),
        track: track, kind: kind, result: pnl === null ? null : pnl < 0 ? "lost" : "won", symbol: o.symbol, detail: detail,
        status: o.status || null, pnl: pnl, isLeg: !!parent, parentId: parent ? String(parent.id) : null,
        coid: parent ? parent.client_order_id : o.client_order_id, type: o.type || o.order_type || null
      });
    }
    (orders || []).forEach(function (o) { add(o, null); (o.legs || []).forEach(function (l) { add(l, o); }); });
    rows.sort(function (a, b) { return (Date.parse(b.at) || 0) - (Date.parse(a.at) || 0) || (a.id < b.id ? 1 : -1); });
    return rows;
  }

  // ---------- the order behind a decision ----------

  function orderView(o) {
    if (!o) return null;
    var legs = (o.legs || []).map(function (l) {
      return { id: String(l.id), side: l.side, type: l.type || l.order_type || null, status: l.status || null, role: isStopType(l) ? "stop" : num(l.limit_price) > 0 ? "target" : "leg",
               qty: num(l.qty), filledQty: num(l.filled_qty), avg: num(l.filled_avg_price), stop: num(l.stop_price), limit: num(l.limit_price), filledAt: l.filled_at || null };
    });
    return { id: String(o.id), coid: o.client_order_id, side: o.side, type: o.type || o.order_type || null, status: o.status || null,
             qty: num(o.qty), notional: num(o.notional), filledQty: num(o.filled_qty), avg: num(o.filled_avg_price), filledAt: o.filled_at || null,
             submittedAt: o.submitted_at || null, stop: num(o.stop_price), limit: num(o.limit_price), legs: legs };
  }

  /** Decisions and refusals of one track from its ledger, each decision joined to its broker order by client_order_id.
   *  The daily ETF track's decision lines carry no client_order_id: its order is the ledger `order` line that follows it
   *  with the same symbol and signal date, and that line's client_order_id finds the broker order. */
  function feedOf(track, ledger, orders, events) {
    var byCoid = {};
    (orders || []).forEach(function (o) { if (o.client_order_id) byCoid[o.client_order_id] = o; });
    var out = [], recs = ledger || [];
    recs.forEach(function (r, i) {
      if (!r || !r.payload) return;
      var p = r.payload, seq = r.seq === undefined ? i + 1 : r.seq;
      var base = { id: track + "-seq-" + seq, seq: seq, at: r.ts_utc || null, track: track };
      // the card opens the same event as the chart's mark and the tape row: the entry fill (buy) of this decision, or the
      // "decision" event when nothing filled; a refusal is its own event (core.events)
      (events || []).some(function (e) {
        if ((r.kind === "decision" && e.records.decision === r && (e.kind === "buy" || e.kind === "decision")) || (r.kind === "refusal" && e.records.refusal === r)) { base.id = e.id; return true; }
        return false;
      });
      if (r.kind === "decision") {
        var d = p.decision || {}, coid = p.client_order_id || null, rule = null, side = "buy", q = num(p.qty), entry = num(d.entry);
        var sym = d.symbol || p.symbol || null, ledgerOrder = false;
        if (track === "etf") {
          var io = (p.intended_orders || [])[0] || {};
          sym = sym || io.symbol || null; side = io.side || side; q = num(io.qty); entry = num(io.est_price);
          rule = [p.strategy, p.targets ? Object.keys(p.targets).map(function (k) { return k + " " + Math.round(num(p.targets[k]) * 10000) / 100 + "%"; }).join(", ") : null]
            .filter(Boolean).join(", ") || null;
          if (!coid) {
            for (var j = i + 1; j < recs.length; j++) {
              var rj = recs[j];
              if (!rj || rj.kind === "decision") break;
              var oj = rj.kind === "order" && rj.payload && rj.payload.order;
              if (oj && oj.symbol === sym && (oj.signal_date || null) === (p.signal_date || null)) { coid = rj.payload.client_order_id || null; break; }
            }
          }
        }
        recs.forEach(function (x) { if (x && x.kind === "order" && x.payload && x.payload.client_order_id === coid && coid) ledgerOrder = true; });
        var o = coid ? byCoid[coid] : null;
        var stopOrder = coid && byCoid[coid + "-stop"] ? orderView(byCoid[coid + "-stop"]) : null;
        out.push(Object.assign(base, {
          kind: "decision", symbol: sym, side: side, qty: q, entry: entry, stop: num(d.stop), target: num(d.target),
          reason: typeof d.reason === "string" && d.reason.trim() ? d.reason : typeof p.reason === "string" && p.reason.trim() ? p.reason : null,
          rule: rule, coid: coid, noOrder: core.noOrderOf(p), order: orderView(o), stopOrder: stopOrder, ledgerOrder: ledgerOrder
        }));
      } else if (r.kind === "refusal") {
        var dd = p.decision || {};
        out.push(Object.assign(base, {
          kind: "refusal", symbol: dd.symbol || p.symbol || null, command: p.command || null,
          codes: ui.recStrings(p.codes), reasons: ui.recStrings(p.reasons),
          entry: num(dd.entry), stop: num(dd.stop), target: num(dd.target),
          reason: typeof dd.reason === "string" && dd.reason.trim() ? dd.reason : null, dry: !!p.dry
        }));
      }
    });
    out.sort(function (a, b) { return (Date.parse(b.at) || 0) - (Date.parse(a.at) || 0) || b.seq - a.seq; });
    return out;
  }

  /** The prices to mark positions at: the broker's own mark (live positions' current_price), else the latest bar close. */
  function pricesOf(live, bars) {
    var prices = {}, source = {};
    if (bars) {
      var idx = core.barIndex(bars);
      Object.keys(idx).forEach(function (sym) { var l = idx[sym]; if (l && l.length && l[l.length - 1].c > 0) { prices[sym] = l[l.length - 1].c; source[sym] = "bar"; } });
    }
    ((live && live.positions) || []).forEach(function (p) {
      var px = num(p.current_price);
      if (px > 0) {
        prices[p.symbol] = px; source[p.symbol] = "broker";
        if (p.asset_class === "crypto" && p.symbol.indexOf("/") < 0 && /USD$/.test(p.symbol)) { prices[p.symbol.slice(0, -3) + "/USD"] = px; source[p.symbol.slice(0, -3) + "/USD"] = "broker"; }
      }
    });
    return { prices: prices, source: source };
  }

  // ---------- the options pot (spec 43 beside spec 41): rebuilt from the broker's spread orders and its own ledger ----------

  /** A unit's words: "SPY call 717/722 2027-01-15" (bought strike first). */
  function unitLabel(u) { return u.underlying + " " + u.right + " " + core.spreadKey("", "", "", u.longStrike, u.shortStrike).split("|").slice(3).join("/") + " " + u.expiry; }

  /** One row for each spread order, newest first: the tape of the options pot. A close shows what the unit earned (core.replaySpreads closed). */
  function spreadTape(own, closedBy) {
    var rows = core.spreadOrders(own || []).orders.map(function (x) {
      var pnl = closedBy && closedBy[x.id] !== undefined ? closedBy[x.id] : null;
      return {
        id: String(x.id), eventId: null, at: x.filled > 0 ? x.filledAt : x.createdAt, track: "options", kind: x.intent === "open" ? "OPEN" : "CLOSE",
        result: pnl === null ? null : pnl < 0 ? "lost" : "won", symbol: x.underlying + " " + x.right + " " + core.spreadKey("", "", "", x.longStrike, x.shortStrike).split("|").slice(3).join("/") + " " + x.expiry,
        detail: x.filled > 0 ? { qty: x.filled, price: x.netPrice } : { limit: x.limitNet, qty: x.qty }, status: x.status || null, pnl: pnl, isLeg: false, parentId: null,
        coid: x.coid, type: "mleg"
      };
    });
    rows.sort(function (a, b) { return (Date.parse(b.at) || 0) - (Date.parse(a.at) || 0) || (a.id < b.id ? 1 : -1); });
    return rows;
  }

  /** The pot's own ledger as a feed, newest first, from core.spreadRecords: one row for each `order` record (what was sent: the unit, the net limit,
   *  the target and stop nets, the day to be out by, whether the broker's fill is written), each `refusal` (the codes and reasons it was turned down),
   *  each close request no order followed, each agent hold and each assignment. Every row's `id` is its event's id (the reason sheet opens it). */
  function recStr(x) { return typeof x === "string" && x.trim() ? x : null; }
  function optionsFeed(recs) {
    var out = [];
    recs.events.forEach(function (e) {
      if (e.kind === "guard") return;   // a guard run has its own card
      var base = { id: e.id, seq: e.seq, at: e.at, track: "options", unit: e.unit, coid: e.coid };
      var o = e.records.order && e.records.order.payload, p;
      if (o) {
        var filled = 0;
        e.records.fills.forEach(function (f) { filled += num(f.payload.qty) || 0; });
        out.push(Object.assign(base, {
          kind: "order", unit: o.unit || null, underlying: o.underlying || null, intent: o.intent || null, netSide: o.net_side || null,
          right: o.right || null, longStrike: num(o.long_strike), shortStrike: num(o.short_strike), expiry: o.expiry || null, qty: num(o.qty), limitNet: num(o.limit_net),
          target: num(o.target_net) > 0 ? num(o.target_net) : null, stop: num(o.stop_net) > 0 ? num(o.stop_net) : null, exitBy: o.exit_by || null, maxLossUsd: num(o.max_loss_usd),
          filled: filled, final: e.records.final ? e.records.final.payload.status || null : null,
          reason: recStr(o.intent === "close" ? e.records.closeRequest && e.records.closeRequest.payload.reason : e.records.decision && e.records.decision.payload.decision && e.records.decision.payload.decision.reason),
          whyKind: e.records.closeRequest && e.records.closeRequest.payload.why ? e.records.closeRequest.payload.why.kind || null : null,
          source: e.records.closeRequest && e.records.closeRequest.payload.why ? e.records.closeRequest.payload.why.source || null : null
        }));
      } else if (e.records.refusal) {
        p = e.records.refusal.payload;
        var dd = p.decision || {};
        out.push(Object.assign(base, { kind: "refusal", unit: p.unit || null, underlying: dd.underlying || p.underlying || null, command: p.command || null,
          codes: ui.recStrings(p.codes), reasons: ui.recStrings(p.reasons), dry: !!p.dry }));
      } else if (e.kind === "close" && e.records.closeRequest) {
        p = e.records.closeRequest.payload;
        out.push(Object.assign(base, { kind: "close_request", reason: typeof p.reason === "string" && p.reason.trim() ? p.reason : null, qty: num(p.qty), limitNet: num(p.limit_net),
          source: p.why && p.why.source ? p.why.source : null, whyKind: p.why && p.why.kind ? p.why.kind : null }));
      } else if (e.kind === "hold") {
        p = e.records.note.payload;
        out.push(Object.assign(base, { kind: "hold", reason: typeof p.reason === "string" && p.reason.trim() ? p.reason : null, qtyHeld: num(p.qty_held) }));
      } else if (e.kind === "assignment") {
        p = e.records.note.payload;
        out.push(Object.assign(base, { kind: "assignment", activityType: p.activity_type || null, symbol: p.symbol || null }));
      }
    });
    out.sort(function (a, b) { return (Date.parse(b.at) || 0) - (Date.parse(a.at) || 0) || b.seq - a.seq; });
    return out;
  }

  /** The options track, built apart from the three share pots: T is the track object assemble made, `own` the pot's spread orders. */
  function buildOptions(state, T, own, ledger, nowMs, today, limits, live, bars) {
    var recs = core.spreadRecords(ledger || []);
    T.records = recs; T.feed = optionsFeed(recs);
    T.events = recs.events; T.chartDay = today; T.units = []; T.pending = []; T.rooms = null; T.markAt = null;
    T.tape = spreadTape(own, null);
    if (!own || T.start === null) return;
    var st = core.replaySpreads(own, T.start);
    var lm = core.latestMarks(ledger || []), fromLedger = core.marksFor(st, lm), marks = {}, source = {};
    st.units.forEach(function (u) {
      var m = core.spreadMarkOf(u, state.prices);
      if (m !== undefined) { marks[u.key] = m; source[u.key] = "account"; }
      else if (fromLedger[u.key] !== undefined) { marks[u.key] = fromLedger[u.key]; source[u.key] = lm.units[u.key].stale ? "ledger (stale)" : "ledger"; }
    });
    var m = core.markSpreads(st, marks);
    var closedBy = {};
    st.closed.forEach(function (c) { closedBy[c.key] = (closedBy[c.key] || 0) + c.pnl; });
    T.tape = spreadTape(own, closedBy);
    T.ready = true; T.marked = m; T.equity = m.equity; T.pnl = m.pnl; T.parts = core.pnlParts(m);
    T.problems = st.problems.slice();
    T.unmarked = m.units.filter(function (u) { return !u.marked; }).map(function (u) { return u.key; });
    T.markAt = lm.at;
    var decided = {};
    (ledger || []).forEach(function (r) {   // the open order's target, stop and exit date, from the ledger's `order` record of the unit's first open
      if (r && r.kind === "order" && r.payload && r.payload.intent === "open" && r.payload.unit && !decided[r.payload.unit]) decided[r.payload.unit] = r.payload;
    });
    T.units = st.units.map(function (u, i) {
      var mu = m.units[i], d = decided[u.key] || {};
      return { key: u.key, label: unitLabel(u), underlying: u.underlying, right: u.right, expiry: u.expiry, longStrike: u.longStrike, shortStrike: u.shortStrike, width: u.width,
               qty: u.qty, netSide: u.netSide, entry: u.entry, mark: mu.price, marked: mu.marked, markSource: source[u.key] || null, value: mu.signedValue, riskUsd: u.riskUsd,
               unrealized: mu.unrealized, target: num(d.target_net) > 0 ? num(d.target_net) : null, stop: num(d.stop_net) > 0 ? num(d.stop_net) : null, exitBy: d.exit_by || null,
               longSymbol: u.longSymbol, shortSymbol: u.shortSymbol };
    });
    T.pending = st.pending;
    T.positions = T.units.map(function (u) { return { symbol: u.label, qty: u.qty, avg: u.entry, cost: u.riskUsd, price: u.mark, value: u.value, unrealized: u.unrealized, marked: u.marked }; });
    T.rooms = { cash: m.cash, freeCash: m.freeCash, creditWidthUsd: st.creditWidthUsd, heldBackUsd: st.heldBackUsd, openRiskUsd: m.openRiskUsd };
    var days = core.spreadDays(own, ledger || [], T.start, { from: state.range.from, to: today });
    T.days = days;
    T.risk = core.spreadRisk(own, T.start, days);
    T.risk.push({ day: "now", ms: nowMs, riskUsd: st.units.reduce(function (a, u) { return a + u.riskUsd; }, 0), potUsd: m.equity, share: m.equity > 0 ? st.units.reduce(function (a, u) { return a + u.riskUsd; }, 0) / m.equity : null, units: st.units.length });
    var row = null;
    days.forEach(function (r) { if (r.day === today) row = r; });
    if (row && (row.marked || !row.positions.length)) { T.dayStart = row.equity; T.today = m.equity - row.equity; }
    else T.todayNote = "a held spread has no mark yet from before the start of the day";
    var pts = days.map(function (r) { return { x: r.ms, y: r.equity - T.start }; });
    pts.push({ x: nowMs, y: m.equity - T.start });
    T.series = pts;
    var withNow = days.concat([{ day: "now", equity: m.equity }]), dd = core.drawdown(withNow);
    T.drawdown = { currentPct: dd.currentPct, currentUsd: dd.currentUsd, maxPct: dd.maxPct, maxUsd: dd.maxUsd, peak: dd.peak };
    var tw = core.twr(withNow, []);
    T.sincePct = tw.pct;
    (tw.problems || []).forEach(function (x) { T.problems.push("time-weighted return: " + x); });
    if (limits) {
      try { T.limits = core.limitsView({ track: "options", now: nowMs, orders: own, days: days, marked: m }, limits, ledger || []); }
      catch (e) { T.limitsError = "limits: " + (e && e.message); }
    }
  }

  /** The UTC day a track's session chart shows: today when the track has an event today, else the day of its latest event
   *  (so a quiet morning still shows the last session, and says which day), else today. */
  function chartDayOf(events, today) {
    var last = null;
    (events || []).forEach(function (e) { var d = e.at ? e.at.slice(0, 10) : null; if (d && d <= today && (last === null || d > last)) last = d; });
    return last === null ? today : last;
  }

  // The shape each panel's data must have before anything reads it. A panel that answered something else is treated as unreadable:
  // its data is dropped and its error says why, so it greys and names its route (the stamp's fail line) and the rest of the page draws.
  var SHAPE = { live: "object", orders: "array", fees: "array", "account-history": "object", bars: "object", "bars-intraday": "object",
                "ledger-etf": "array", "ledger-stock": "array", "ledger-crypto": "array", "ledger-options": "array", "loop-decisions": "array",
                "analytics-stock": "object", "analytics-crypto": "object", "analytics-options": "object" };
  function isObj(x) { return x !== null && typeof x === "object" && !Array.isArray(x); }
  function shapeProblem(name, data) {
    var want = SHAPE[name];
    if (!want) return null;
    if (want === "array" && !Array.isArray(data)) return "expected a list";
    if (want === "object" && !isObj(data)) return "expected an object";
    if (name === "analytics-stock" || name === "analytics-crypto" || name === "analytics-options") {
      if (!Array.isArray(data.days)) return "days is not a list";
      for (var i = 0; i < data.days.length; i++) if (!isObj(data.days[i]) || typeof data.days[i].date !== "string" || !isObj(data.days[i].file)) return "a day is not {date, file}";
      return null;
    }
    if (name === "live") {
      if (data.positions !== undefined && !Array.isArray(data.positions)) return "positions is not a list";
      if (data.openOrders !== undefined && !Array.isArray(data.openOrders)) return "openOrders is not a list";
    }
    return null;
  }
  /** One place where raw panel data is first read: a copy of the panels with every wrongly shaped one marked unreadable. */
  function guardShapes(panels) {
    var out = Object.assign({}, panels);
    Object.keys(SHAPE).forEach(function (n) {
      var p = out[n], why = p && p.hasData ? shapeProblem(n, p.data) : null;
      if (why) out[n] = Object.assign({}, p, { data: null, hasData: false, grey: true, error: { message: "unexpected shape: " + why } });
    });
    return out;
  }

  function emptyPanel(name) { return { name: name, path: "/api/" + name, kind: "json", data: null, hasData: false, meta: {}, fetchedAt: null, fetchedAtIso: null, freshness: "dead", grey: true, error: null, waiting: false }; }

  /** A static file as a panel: {data, fetchedAt (ms), error ({message})} from boot, or null while it is not read yet. */
  function staticPanel(name, path, a) {
    var p = emptyPanel(name);
    p.path = path; p.kind = "static";
    if (!a) { p.waiting = true; return p; }
    if (a.error) { p.error = { message: a.error.message || "unreadable" }; p.fetchedAt = a.fetchedAt || null; return p; }
    p.data = a.data; p.hasData = true; p.fetchedAt = a.fetchedAt; p.fetchedAtIso = new Date(a.fetchedAt).toISOString(); p.freshness = "live"; p.grey = false;
    return p;
  }

  /** The state every view is drawn from.
   *  panels: poller.all() ({name: panel view}); limits: parsed limits.json or null; nowMs: the page's clock.
   *  opts: {liveSec, limitsError ({message}), extraOrders (tests)}.
   *  Returns {
   *    now, nowIso, today ('YYYY-MM-DD', the 00:00 UTC day), liveSec, limits, limitsError,
   *    panels: {name: panel view (freshness, fetchedAt, error, grey, meta, path, hasData, waiting)},
   *    raw: {live, orders, fees, accountHistory, bars, ledgers: {etf, stock, crypto, options}, loopDecisions, stopFlag, real, health},
   *    range: {from, to} (the day boundaries every track uses), prices: {symbol: price}, priceSource,
   *    attributed: core.attribute(orders) | null, fees: core.attributeFees(...) | null,
   *    unknown: {orders: [broker orders no track can place], rows: tape rows of them},
   *    tracks: {etf|stock|crypto|options: TRACK}, combined: COMBINED, wantBars: {symbols, from} | null, wantIntraday: {symbols, from} | null,
   *    checks: core.reconcile(...) (41.8), real: core.realView(raw.real, now) (41.9) }
   *  The options track is built by buildOptions (core.replaySpreads/markSpreads/spreadDays, one row for each spread order on the tape, a unit table in
   *  `units`, the rooms in `rooms`, the pot's ledger decisions and refusals in `feed`); it has no exposure, skips, events or chart day.
   *  TRACK = {key, ready, start, equity, pnl, sincePct (time-weighted), today, todayNote, dayStart, marked (core.mark),
   *    parts (core.pnlParts), estimatedFees, slippageMissing, problems, days, series [{x, y = equity - start}],
   *    drawdown {currentPct, currentUsd, maxPct, maxUsd}, exposure (core.exposure rows, last 14 days | null; exposureError), skips ({ready, panel, days: [{date, file}] newest first}; stock and crypto only), limits (core.limitsView | null), positions [...],
   *    tape [rows], feed [decisions and refusals, newest first], events (core.events), chartDay ('YYYY-MM-DD'), ledger {ready, panel, lastRecordAt, lines},
   *    loop (etf only) {ready, last: the last line of /api/loop-decisions | null} }
   *  COMBINED = {ready, start, equity, today, pnl, sincePct, spy {ready, pnl, pct, rows, boughtOn, lastDay} , vsSpyPts,
   *    series [{x, y}], spySeries [{x, y}], tape [rows of all four tracks]} */
  function assemble(panels, limits, nowMs, opts) {
    opts = opts || {};
    panels = guardShapes(panels || {});
    ["live", "orders", "fees", "account-history", "bars", "bars-intraday", "ledger-etf", "ledger-stock", "ledger-crypto", "ledger-options", "loop-decisions", "analytics-stock", "analytics-crypto", "analytics-options", "stop-flag", "real", "health"]
      .forEach(function (n) { if (!panels[n]) panels[n] = emptyPanel(n); });
    var today = new Date(nowMs).toISOString().slice(0, 10);
    var live = dataOf(panels.live), orders = dataOf(panels.orders), feeRows = dataOf(panels.fees), bars = dataOf(panels.bars);
    if (orders && opts.extraOrders) orders = orders.concat(opts.extraOrders);
    var ledgers = { etf: dataOf(panels["ledger-etf"]), stock: dataOf(panels["ledger-stock"]), crypto: dataOf(panels["ledger-crypto"]), options: dataOf(panels["ledger-options"]) };
    var loop = dataOf(panels["loop-decisions"]);
    var state = {
      now: nowMs, nowIso: new Date(nowMs).toISOString(), today: today, liveSec: opts.liveSec || 30, limits: limits || null,
      limitsError: limits ? null : (opts.limitsError || { message: "limits.json not read yet" }),
      panels: panels,
      raw: { live: live, orders: orders, fees: feeRows, accountHistory: dataOf(panels["account-history"]), bars: bars, barsIntraday: dataOf(panels["bars-intraday"]), ledgers: ledgers,
             loopDecisions: loop, stopFlag: dataOf(panels["stop-flag"]), real: dataOf(panels.real), health: dataOf(panels.health) },
      range: null, prices: {}, priceSource: {}, attributed: null, fees: null, unknown: { orders: [], rows: [] },
      tracks: {}, combined: null, wantBars: null, wantIntraday: null
    };
    // 41.7 architecture.json: a static file read once by boot, with its own panel (a failed read greys only #architecture)
    state.panels.architecture = staticPanel("architecture", "architecture.json", opts.architecture);
    state.architecture = dataOf(state.panels.architecture);
    state.archPick = opts.archPick || null;
    var by = orders ? core.attribute(orders) : null;
    var fe = orders ? core.attributeFees(orders, feeRows || []) : null;
    state.attributed = by; state.fees = fe;
    var from = today;
    if (orders) {
      var fl = core.fillsOf(orders);
      if (fl.length) from = String(fl[0].filledAt).slice(0, 10) < today ? String(fl[0].filledAt).slice(0, 10) : today;
      var syms = { SPY: 1 };
      fl.forEach(function (f) { syms[f.symbol] = 1; });
      orders.forEach(function (o) { if (o.symbol) syms[o.symbol] = 1; });
      state.wantBars = { symbols: Object.keys(syms).sort().join(","), from: addDays(from, -4) };
      state.unknown.orders = by.unknown;
      state.unknown.rows = tapeRows(by.unknown, "unknown", null);
    }
    state.range = { from: from, to: today };
    var px = pricesOf(live, bars);
    state.prices = px.prices; state.priceSource = px.source;
    var taker = limits && limits.crypto ? limits.crypto.fee_taker_bps : undefined;

    TRACKS.forEach(function (t) {
      var T = { key: t, ready: false, start: null, equity: null, pnl: null, sincePct: null, today: null, todayNote: null, dayStart: null,
                marked: null, parts: null, estimatedFees: 0, slippageMissing: 0, problems: [], limitsError: null, days: [], series: [], drawdown: null, limits: null,
                positions: [], tape: [], feed: [], ledger: { ready: ledgers[t] !== null, panel: "ledger-" + t, lastRecordAt: panels["ledger-" + t].meta ? panels["ledger-" + t].meta.lastRecordAt || null : null, lines: ledgers[t] ? ledgers[t].length : 0 } };
      if (t === "etf") {
        var last = loop && loop.length ? loop[loop.length - 1] : null;
        T.loop = { ready: loop !== null, last: last };
      }
      var start = limits && limits[t] ? num(limits[t].pot_usd) : NaN;
      T.start = start > 0 ? start : null;
      var own = by ? by[t] : null;
      if (t === "options") { var so = dataOf(panels["analytics-options"]); T.skips = { ready: so !== null, panel: "analytics-options", days: so ? so.days : [] }; buildOptions(state, T, own, ledgers.options, nowMs, today, limits, live, bars); state.tracks[t] = T; return; }
      // the events of the track (core.events): the chart's marks, the tape rows and the decision cards open these ids
      var idSet = function (list) { var o = {}; list.forEach(function (e) { o[e.id] = true; }); return o; };
      T.events = core.events(own || [], ledgers[t] || [], { track: t });
      T.chartDay = chartDayOf(T.events, today);
      // passed over: the day files of the last ten UTC days, newest first (the stock and crypto tracks only; the ETF track has no skip log)
      if (t !== "etf") { var sk = dataOf(panels["analytics-" + t]); T.skips = { ready: sk !== null, panel: "analytics-" + t, days: sk ? sk.days : [] }; }
      if (own) T.tape = tapeRows(own, t, null, idSet(T.events));
      T.feed = ledgers[t] ? feedOf(t, ledgers[t], orders || [], T.events) : [];
      if (!own || T.start === null) { state.tracks[t] = T; return; }
      var st = core.replay(own, fe, T.start, { ledger: ledgers[t] || [], takerBps: taker });
      var m = core.mark(st, state.prices);
      var closedBy = {};
      st.closed.forEach(function (c) { closedBy[c.key] = (closedBy[c.key] || 0) + c.pnl; });
      T.events = core.events(own, ledgers[t] || [], { track: t, closed: st.closed });
      T.tape = tapeRows(own, t, closedBy, idSet(T.events));
      T.ready = true;
      T.marked = m; T.equity = m.equity; T.pnl = m.pnl; T.parts = core.pnlParts(m);
      T.estimatedFees = st.estimatedFees; T.slippageMissing = st.slippageMissing; T.problems = st.problems.slice();
      T.unmarked = m.positions.filter(function (p) { return !p.marked; }).map(function (p) { return p.symbol; });
      var days = core.days(own, fe, bars || {}, T.start, { from: state.range.from, to: today, ledger: ledgers[t] || [], takerBps: taker });
      T.days = days;
      // money at work: the last 14 UTC days of core.exposure (a bad replay leaves the panel with a word, not a figure)
      try {
        var xs = limits && limits.crypto && limits.crypto.session_start && limits.crypto.session_end ? { start: limits.crypto.session_start, end: limits.crypto.session_end } : undefined;
        var xFrom = addDays(today, -13) > state.range.from ? addDays(today, -13) : state.range.from;
        T.exposure = core.exposure(own, fe, T.start, { track: t, from: xFrom, to: today, now: nowMs, ledger: ledgers[t] || [], takerBps: taker, session: xs });
      } catch (e) { T.exposure = null; T.exposureError = "exposure: " + (e && e.message); }
      var row = null;
      days.forEach(function (r) { if (r.day === today) row = r; });
      if (row && (row.marked || !row.positions.length)) { T.dayStart = row.equity; T.today = m.equity - row.equity; }
      else T.todayNote = "no price bar for the start of the day";
      var pts = days.map(function (r) { return { x: r.ms, y: r.equity - T.start }; });
      pts.push({ x: nowMs, y: m.equity - T.start });
      T.series = pts;
      var withNow = days.concat([{ day: "now", equity: m.equity }]);
      var dd = core.drawdown(withNow);
      T.drawdown = { currentPct: dd.currentPct, currentUsd: dd.currentUsd, maxPct: dd.maxPct, maxUsd: dd.maxUsd, peak: dd.peak };
      var tw = core.twr(withNow, []);
      T.sincePct = tw.pct;
      (tw.problems || []).forEach(function (x) { T.problems.push("time-weighted return: " + x); });
      if (limits) {
        try {
          T.limits = core.limitsView({
            track: t, now: nowMs, orders: own, days: days, marked: m,
            account: live && live.account ? { equity: live.account.equity, last_equity: live.account.last_equity, positions: live.positions || [] } : undefined
          }, limits, ledgers[t] || []);
        } catch (e) { T.limitsError = "limits: " + (e && e.message); }
      }
      // positions: the pot's lots at the marks, with the entry, stop and target of the decision that opened them
      var openStops = {};
      (orders || []).concat((live && live.openOrders) || []).forEach(function (o) {
        [o].concat(o.legs || []).forEach(function (x) {
          if (isStopType(x) && !FINAL[x.status] && num(x.stop_price) > 0 && x.side === "sell") openStops[x.symbol] = num(x.stop_price);
        });
      });
      T.positions = m.positions.map(function (p) {
        var dec = null;
        T.feed.forEach(function (f) { if (!dec && f.kind === "decision" && f.symbol === p.symbol && f.order && f.order.filledQty > 0) dec = f; });
        var rest = openStops[p.symbol];
        return { symbol: p.symbol, qty: p.qty, avg: p.avg, cost: p.cost, price: p.price, value: p.value, unrealized: p.unrealized, marked: p.marked,
                 priceSource: state.priceSource[p.symbol] || (state.priceSource[p.symbol.replace("/", "")] || null),
                 stop: rest > 0 ? rest : dec && dec.stop > 0 ? dec.stop : null, stopResting: rest > 0,
                 target: dec && dec.target > 0 ? dec.target : null, decisionId: dec ? dec.id : null };
      });
      state.tracks[t] = T;
    });

    // 5-minute bars for each track's chart day: the symbols traded that day, and held now when the day is today
    var iSyms = {}, iFrom = null;
    TRACKS.forEach(function (t) {
      var T = state.tracks[t], any = false;
      T.events.forEach(function (e) { if (e.symbol && e.at && e.at.slice(0, 10) === T.chartDay && e.kind !== "refusal" && e.kind !== "note" && e.kind !== "decision") { iSyms[e.symbol] = 1; any = true; } });
      if (t !== "options" && T.chartDay === today && T.marked) T.marked.positions.forEach(function (p) { iSyms[p.symbol] = 1; any = true; });
      if (any && (iFrom === null || T.chartDay < iFrom)) iFrom = T.chartDay;
    });
    if (iFrom !== null) state.wantIntraday = { symbols: Object.keys(iSyms).sort().join(","), from: iFrom };

    // the four pots as one, beside SPY held over the same days
    var C = { ready: false, start: null, equity: null, today: null, pnl: null, sincePct: null, spy: { ready: false }, vsSpyPts: null, series: [], spySeries: [], tape: [] };
    var all = TRACKS.map(function (t) { return state.tracks[t]; });
    C.tape = [].concat.apply([], all.map(function (T) { return T.tape; })).sort(function (a, b) { return (Date.parse(b.at) || 0) - (Date.parse(a.at) || 0); });
    if (all.every(function (T) { return T.ready; })) {
      C.ready = true;
      C.start = all.reduce(function (a, T) { return a + T.start; }, 0);
      C.equity = all.reduce(function (a, T) { return a + T.equity; }, 0);
      C.pnl = all.reduce(function (a, T) { return a + T.pnl; }, 0);
      C.today = all.every(function (T) { return T.today !== null; }) ? all.reduce(function (a, T) { return a + T.today; }, 0) : null;
      C.sincePct = C.pnl / C.start * 100;
      var n = all[0].days.length;
      for (var i = 0; i < n; i++) C.series.push({ x: all[0].days[i].ms, y: all.reduce(function (a, T) { return a + T.days[i].equity; }, 0) - C.start });
      C.series.push({ x: nowMs, y: C.pnl });
      if (bars) {
        var spy = core.spyHold(bars, C.start, state.range.from, { to: today });
        var held = spy.filter(function (r) { return r.held; });
        if (spy.length && held.length) {
          var lastS = held[held.length - 1];
          C.spy = { ready: true, pnl: lastS.equity - C.start, pct: (lastS.equity - C.start) / C.start * 100, boughtOn: lastS.boughtOn, lastDay: lastS.day, barAt: lastS.barAt, rows: spy };
          C.spySeries = spy.map(function (r) { return { x: r.ms, y: r.equity - C.start }; });
          C.vsSpyPts = C.sincePct - C.spy.pct;
        } else C.spy = { ready: false, note: spy.length ? "SPY not held yet: bought at the open of " + spy[0].boughtOn : "no SPY bar on record" };
      } else C.spy = { ready: false, note: "bars not read yet" };
    }
    state.combined = C;

    // ---- the strips (41.8 checks, 41.9 real money): the arguments of reconcile and realView, built once here ----
    // reconcile wants each track as mark() plus its fills array; a track that is not ready, or any failed read, is null
    // (the check then says unknown). The account base is the broker's own (portfolio history base_value), never typed.
    var rtracks = {};
    // A pot worked out without an input it needs (the fee rows, its own ledger, the price of a position) would differ from the
    // broker for that reason alone, so such a track is passed with its fills only and Positions and Money say unknown, not red.
    TRACKS.forEach(function (t) {
      var T = state.tracks[t], whole = T && T.ready && by && feeRows !== null && ledgers[t] !== null && !(T.unmarked && T.unmarked.length);
      var fl = !by ? null : t === "options" ? core.spreadFills(by[t]) : core.fillsOf(by[t]);
      rtracks[t] = whole ? Object.assign({}, T.marked, { fills: fl }) : by ? { fills: fl } : null;   // the fills alone still serve the ledgers check
    });
    var hist = state.raw.accountHistory, baseUsd = hist && typeof hist.base_value === "number" && isFinite(hist.base_value) ? hist.base_value : undefined;
    state.checks = core.reconcile(rtracks, live, ledgers, { accountBaseUsd: baseUsd, unplaced: by ? by.unknown : undefined, nowMs: nowMs,
                                                              etfRunCron: state.architecture && state.architecture.schedules ? state.architecture.schedules.etf_order_run : undefined });
    state.real = core.realView(state.raw.real, nowMs);
    return state;
  }

  // ---------- the registry and one view drawn ----------

  function trackOf(hash) { return TRACKS.indexOf(hash) >= 0 ? hash : null; }
  function viewFor(views, hash) {
    var names = Object.keys(views || {});
    for (var i = 0; i < names.length; i++) { var v = views[names[i]]; if (v && v.hashes && v.hashes.indexOf(hash) >= 0) return v; }
    return null;
  }
  /** Draw one view (pure). Returns {def, html, checks, hash}. An unknown hash draws #overview. */
  function renderView(views, hash, state, opts) {
    opts = opts || {};
    if (VIEWS.indexOf(hash) < 0) hash = "overview";
    var def = viewFor(views, hash);
    var fail = function (what, e) { return '<p class="fail" role="alert">' + what + " could not be drawn: " + ui.esc(e && e.message ? e.message : String(e)) + "</p>"; };
    var ctx = { view: hash, track: trackOf(hash), width: opts.width || 1100, range: opts.range, ui: opts.ui || { mode: {}, sym: {}, skipDay: {} } };   // range: 41.6, the trends chips
    ctx.part = function (name) {
      var p = views[name];
      if (!p || typeof p.render !== "function") return "";
      try { return p.render(state, ctx); } catch (e) { return fail("The " + name + " part", e); }   // one part's exception is an error line in its place
    };
    var html = "";
    try { html = def ? def.render(state, ctx) : ""; } catch (e) { html = fail("This view", e); }   // one view's exception is an error line in that view, not a dead page
    return { hash: hash, def: def, html: html, checks: ctx.part("checks-strip"), ctx: ctx };
  }

  // ---------- the DOM (browser only) ----------

  function boot(win) {
    var doc = win.document, views = win.CockpitViews || {}, Poller = win.CockpitPoller;
    var $ = function (s) { return doc.querySelector(s); };
    var limits = null, limitsError = null, arch = null, archPick = null, hash = "overview", lastBars = null, lastIntra = null, queued = false, prevView = null;
    var uiState = { mode: {}, sym: {}, skipDay: {} };   // the session chart's two views and symbol chip, and the "Passed over" day, per track
    var reduce = win.matchMedia && win.matchMedia("(prefers-reduced-motion: reduce)").matches;

    var poller = Poller.createPoller({
      fetch: function (u, i) { return win.fetch(u, i); }, now: function () { return Date.now(); },
      setTimeout: function (f, ms) { return win.setTimeout(f, ms); }, clearTimeout: function (h) { win.clearTimeout(h); },
      AbortController: win.AbortController, liveSec: 30,
      onChange: function (name, v) {
        // the stamp beats once when a live panel brings new data (the sign of a poll)
        if (name === "live" && v.fetchedAt !== null && v.fetchedAt !== lastLive) { lastLive = v.fetchedAt; beat(); }
        schedule();
      }
    });
    var lastLive = null;
    win.fetch("limits.json", { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    }).then(function (j) { limits = j; limitsError = null; schedule(); }, function (e) { limitsError = { message: "limits.json: " + (e && e.message || "unreadable") }; schedule(); });

    // 41.7: architecture.json, read once as a static file (its panel is state.panels.architecture)
    win.fetch("architecture.json", { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    }).then(function (j) { arch = { data: j, fetchedAt: Date.now() }; schedule(); },
      function (e) { arch = { error: { message: "architecture.json: " + (e && e.message || "unreadable") }, fetchedAt: Date.now() }; schedule(); });

    function beat() {
      var st = $("#stamp");
      if (!st || reduce) return;
      st.classList.remove("beat"); void st.offsetWidth; st.classList.add("beat");
    }
    function schedule() {
      if (queued) return;
      queued = true;
      win.setTimeout(function () { queued = false; draw(false); }, 60);
    }
    var trendsRange = null;   // 41.6: 10 or 30 days on #trends, from its [data-range-btn] chips
    function width() { var v = $("#view"); return v ? Math.max(280, Math.round(v.getBoundingClientRect().width)) : 1100; }

    function draw(changed) {
      var state;
      try { state = assemble(poller.all(), limits, Date.now(), { liveSec: poller.getLiveSec(), limitsError: limitsError, architecture: arch, archPick: archPick }); }
      catch (e) {   // no state: say so in the view instead of leaving a dead page
        $("#view").innerHTML = '<p class="fail" role="alert">The page could not be put together from the answers: ' + win.CockpitUI.esc(e && e.message ? e.message : String(e)) + "</p>";
        return;
      }
      win.__cockpitState = state;   // for looking at the page in a browser's console; nothing reads it
      if (state.wantBars) {
        var key = JSON.stringify(state.wantBars);
        if (key !== lastBars) { lastBars = key; poller.setParams("bars", state.wantBars); }
      }
      if (state.wantIntraday) {
        var ikey = JSON.stringify(state.wantIntraday);
        if (ikey !== lastIntra) { lastIntra = ikey; poller.setParams("bars-intraday", state.wantIntraday); }
      }
      var out = renderView(views, hash, state, { width: width(), range: trendsRange, ui: uiState });
      var view = $("#view"), focusId = doc.activeElement && doc.activeElement.getAttribute && (doc.activeElement.getAttribute("data-event-id") || doc.activeElement.getAttribute("data-focus-key") || doc.activeElement.getAttribute("data-fk") || doc.activeElement.id);
      var old = {}, oldRows = {};
      Array.prototype.forEach.call(view.querySelectorAll("[data-num]"), function (el) { old[el.getAttribute("data-num")] = el.getAttribute("data-v"); });
      Array.prototype.forEach.call(view.querySelectorAll(".tr[data-event-id]"), function (el) { oldRows[el.getAttribute("data-event-id")] = 1; });
      $("#checks").innerHTML = out.checks;
      var cm = chkOpen === null ? null : $("#checks .chkmore");   // 41.8: the checks strip is redrawn on every poll; keep the open or closed state the reader chose
      if (cm) cm.open = chkOpen;
      var hs = $("#stamp");
      if (hs) { var cls = hs.classList.contains("beat"); hs.outerHTML = win.CockpitUI.stamp(state, ["live"], { label: "Alpaca" }).replace('class="stamp', 'id="stamp" class="stamp' + (cls ? " beat" : "")); }
      view.innerHTML = out.html;
      if (changed) { view.classList.remove("in"); void view.offsetWidth; view.classList.add("in"); win.scrollTo(0, 0); }
      else {
        view.classList.remove("in");   // 41.7: a poll's re-render must not replay the view's rise (it would restart every card on each poll)
        // a changed number flashes; a new tape row slides in (the motion that says something changed)
        Array.prototype.forEach.call(view.querySelectorAll("[data-num]"), function (el) {
          var k = el.getAttribute("data-num"), was = old[k], now = el.getAttribute("data-v");
          if (was === undefined || was === now || reduce) return;
          el.classList.add(Number(now) > Number(was) ? "flash-up" : "flash-dn");
        });
        if (prevView === hash) Array.prototype.forEach.call(view.querySelectorAll(".tr[data-event-id]"), function (el) { if (!oldRows[el.getAttribute("data-event-id")]) el.classList.add("new"); });
      }
      prevView = hash;
      if (focusId) {
        var fk = String(focusId).replace(/["\\]/g, ""), f = view.querySelector('[data-event-id="' + fk + '"]') || view.querySelector('[data-focus-key="' + fk + '"],[data-fk="' + fk + '"]');
        if (f) f.focus({ preventScroll: true });
      }
      win.requestAnimationFrame(function () { win.requestAnimationFrame(function () {
        Array.prototype.forEach.call(view.querySelectorAll("[data-ring]"), function (c) { c.style.strokeDashoffset = (213.6 * (1 - Number(c.getAttribute("data-ring")))).toFixed(1); });
        Array.prototype.forEach.call(view.querySelectorAll("[data-w]"), function (b) { b.style.width = b.getAttribute("data-w") + "%"; });
      }); });
      // shell: the current tab, the close button, the phone bar and its centre button, the badge
      var def = out.def || {}, tab = def.tab || "overview";
      Array.prototype.forEach.call(doc.querySelectorAll("#tabs a"), function (a) { if (a.getAttribute("data-tab") === tab) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
      Array.prototype.forEach.call(doc.querySelectorAll("#pbar .bi"), function (a) { if (a.getAttribute("data-tab") === out.hash || (a.getAttribute("data-tab") === tab && !trackOf(out.hash))) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
      var t = trackOf(out.hash), fab = $("#fab");
      $("#px").hidden = !t;
      if (fab) {
        fab.setAttribute("data-t", t || "");
        fab.querySelector("path").setAttribute("d", (win.CockpitUI.ICON[t || "tracks"]));
        fab.setAttribute("aria-label", t ? "Pick a track (now: " + win.CockpitUI.NAME[t] + ")" : "Pick a track");
      }
      $("#badge").textContent = def.badge || "Paper";
      doc.title = (t ? win.CockpitUI.NAME[t] : def.title || "Cockpit") + " - Cockpit";
    }

    function route() {
      var parts = (win.location.hash || "").slice(1).split("/"), h = parts[0];
      hash = VIEWS.indexOf(h) >= 0 ? h : "overview";
      archPick = hash === "architecture" && parts.length > 2 ? { track: parts[1], step: parts[2] } : null;   // #architecture/<track>/<step>
      closeFan();
      draw(true);
    }
    function closeFan() { doc.body.classList.remove("open"); var f = $("#fab"); if (f) f.setAttribute("aria-expanded", "false"); }

    $("#fab").addEventListener("click", function () { var o = doc.body.classList.toggle("open"); $("#fab").setAttribute("aria-expanded", String(o)); });
    $("#scrim").addEventListener("click", closeFan);
    $("#poll").addEventListener("change", function (e) { poller.setLiveSec(Number(e.target.value)); });
    win.addEventListener("hashchange", route);
    doc.addEventListener("keydown", function (e) {
      if (e.key !== "Escape") return;
      if (doc.body.classList.contains("open")) { closeFan(); return; }
      var dlg = $("#why");
      if (dlg && dlg.open) return;
      if (trackOf(hash)) win.location.hash = "#overview";
    });
    // 41.?why: a chart mark, a tape row or a decision card opens the reason sheet for its event id (views/why.js draws it)
    var whyOpener = null;   // {id, tag, cls}: how to find the opener again after the view has been redrawn
    function whyHtml(id, kind, track) {
      var why = views.why;
      var state = assemble(poller.all(), limits, Date.now(), { liveSec: poller.getLiveSec(), limitsError: limitsError });
      $("#whyB").innerHTML = why.render(state, { id: id, eventId: id, kind: kind, track: track });
      var w = $("#whyB").querySelector("[data-title]");
      $("#why").setAttribute("aria-label", w ? w.getAttribute("data-title") : "Why");
    }
    function openWhy(el) {
      var why = views.why, dlg = $("#why");
      if (!why || typeof why.render !== "function" || !dlg) return;
      var id = el.getAttribute("data-event-id");
      whyOpener = { id: id, tag: el.tagName, cls: el.getAttribute("class") || "" };
      whyHtml(id, el.getAttribute("data-event-kind"), el.getAttribute("data-track"));
      if (!dlg.open) dlg.showModal();
      var c = dlg.querySelector("[data-close]");
      if (c) c.focus();
    }
    $("#why").addEventListener("close", function () {
      var o = whyOpener; whyOpener = null;
      if (!o) return;
      var cand = [].slice.call(doc.querySelectorAll("[data-event-id]")).filter(function (x) { return !x.closest("#why") && x.getAttribute("data-event-id") === o.id; });
      var same = cand.filter(function (x) { return x.tagName === o.tag && (x.getAttribute("class") || "") === o.cls; })[0] || cand[0];
      if (same && same.focus) same.focus();
    });
    $("#why").addEventListener("click", function (e) {
      var t = e.target;
      if (t === $("#why") || (t.closest && t.closest("[data-close]"))) { $("#why").close(); return; }   // the backdrop is the dialog itself
      var g = t.closest && t.closest("[data-go]");
      if (g && !g.disabled) {
        var dir = g.getAttribute("data-dir");
        whyHtml(g.getAttribute("data-go"), null, null);
        var nb = $("#whyB").querySelector('[data-dir="' + dir + '"]:not(:disabled)') || $("#whyB").querySelector("[data-close]");
        if (nb) nb.focus();
      }
    });
    doc.addEventListener("click", function (e) {
      var el = e.target.closest && e.target.closest("[data-event-id]");
      if (el && !el.closest("#why")) openWhy(el);
    });
    doc.addEventListener("keydown", function (e) {
      if ((e.key === "Enter" || e.key === " ") && e.target.matches && e.target.matches("[data-event-id]:not(button)")) { e.preventDefault(); openWhy(e.target); }
    });
    // 41.6: a range chip on #trends picks 10 or 30 days and redraws, keeping the focus on it
    doc.addEventListener("click", function (e) {
      var b = e.target.closest && e.target.closest("[data-range-btn]");
      if (!b) return;
      trendsRange = Number(b.getAttribute("data-range-btn"));
      draw(false);
      var nb = doc.querySelector('[data-range-btn="' + trendsRange + '"]');
      if (nb) nb.focus({ preventScroll: true });
    });
    // 41.7: a lane cell or the earlier/later buttons pick a step; the pick lives in the hash (#architecture/<track>/<step>), set without a route change
    doc.addEventListener("click", function (e) {
      var b = e.target.closest && e.target.closest("[data-arch-pick]");
      if (!b || b.disabled || hash !== "architecture") return;
      var v = b.getAttribute("data-arch-pick").split("/");
      archPick = { track: v[0], step: v[1] };
      win.history.replaceState(null, "", "#architecture/" + v[0] + "/" + v[1]);
      draw(false);
      var card = $("#adet");
      if (card && !reduce) { card.classList.remove("in"); void card.offsetWidth; card.classList.add("in"); }
    });
    var chkOpen = null;
    doc.addEventListener("click", function (e) {
      var s = e.target.closest && e.target.closest("#checks .chkmore > summary");
      if (s) chkOpen = !s.parentNode.open;
    });
    // the session chart's chips (Won / lost, Price, one symbol) and its crosshair (views/track.js, marks.js)
    doc.addEventListener("click", function (e) {
      var b = e.target.closest && e.target.closest("button[data-mode], button[data-sym]");
      if (!b || b.disabled || !b.closest("[data-session]")) return;
      var t = b.closest("[data-session]").getAttribute("data-session");
      if (b.hasAttribute("data-mode")) uiState.mode[t] = b.getAttribute("data-mode"); else uiState.sym[t] = b.getAttribute("data-sym");
      draw(false);
    });
    // "Passed over": a day button picks that day's skip log (kept in uiState, so a poll's redraw keeps it)
    doc.addEventListener("click", function (e) {
      var b = e.target.closest && e.target.closest("button[data-skip-day]");
      if (!b || b.disabled) return;
      uiState.skipDay[b.getAttribute("data-skip-track")] = b.getAttribute("data-skip-day");
      draw(false);
    });
    if (win.CockpitMarks) win.CockpitMarks.wire(win);
    var rz = null;
    win.addEventListener("resize", function () { win.clearTimeout(rz); rz = win.setTimeout(function () { draw(false); }, 150); });
    poller.start();
    route();
  }

  return { assemble: assemble, renderView: renderView, tapeRows: tapeRows, feedOf: feedOf, chartDayOf: chartDayOf, VIEWS: VIEWS, TRACKS: TRACKS, boot: boot };
});
