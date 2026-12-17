/* Cockpit session chart (spec 41, chunk 41.?marks, A?marks): a track's day on the session clock in UTC, one mark for each
 * event of core.events, the time a position was open, session marks, level lines and a crosshair readout. Two views:
 * dollars won and lost, and the price of one symbol.
 *
 * Pure except wire(): model(state, track, opt) -> data, card(state, track, ctx) -> html. Loads as a classic script (global
 * `CockpitMarks`, after core.js, ui.js and chart.js) or as a Node module, as core.js does. Loading it installs the three
 * layer drawers of chart.js (CockpitChart.layers.spans / levels / marks); the daily chart passes no layers and is unchanged.
 *
 * THE DAY AND THE CLOCK. The chart shows the UTC day of the track's latest event (today when it has one today: page.js
 * chartDayOf). Its axis runs on the session clock in UTC and comes from limits.json, nothing is typed here:
 *   crypto  session_start .. session_end (UTC), marks: session_start (open), last_entry, flat_from (drawn only when inside);
 *   stock   entry_open .. flat_by (New York wall-clock times, put on the UTC clock for that day by the same zone core.js
 *           uses for the stock day), marks: entry_open, the last entry (flat_by less entry_stops_minutes_before_flat), flat_by;
 *   etf     the daily loop has no session: the UTC day, 00:00 to 24:00.
 * The axis is widened, never narrowed, to hold every event of the day, so no mark is lost.
 *
 * THE LINE. Won / lost: the track's dollars today (equity less equity at 00:00 UTC) at each fill and at each 5-minute bar
 * end, built with core.replay + core.mark: between fills a position is marked by the 5-minute bar that has closed, else the
 * hour bar (coin) or the previous day's close (stock), else the last fill price; at a fill's own time the fill price marks
 * that symbol. Price: the close of each 5-minute bar of one symbol, and the symbol's fills. With no 5-minute bars the line
 * runs fill to fill and the card says prices between fills are not on record.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("./core.js"), require("./ui.js"), require("./chart.js"));
  else root.CockpitMarks = factory(root.CockpitCore, root.CockpitUI, root.CockpitChart);
})(typeof self !== "undefined" ? self : this, function (core, ui, chart) {
  "use strict";

  var esc = ui.esc, DAY = 86400000, STEP = 300000, HOUR = 3600000;
  var ROUTE = "/api/bars-intraday";
  function isNum(x) { return typeof x === "number" && x === x && isFinite(x); }
  function num(x) { return x === null || x === undefined || x === "" ? NaN : Number(x); }
  function dayMs(day) { return Date.parse(day + "T00:00:00Z"); }
  function hhmm(ms) { return new Date(ms).toISOString().slice(11, 16); }

  // ---------- the session clock ----------

  var nyFmt = null;
  /** What New York's wall clock reads at `ms`, as ms: wall minus the true instant is the zone's offset. */
  function nyOffset(ms) {
    nyFmt = nyFmt || new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" });
    var p = {};
    nyFmt.formatToParts(new Date(ms)).forEach(function (x) { p[x.type] = Number(x.value); });
    return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second) - Math.floor(ms / 1000) * 1000;
  }
  /** New York wall-clock "HH:MM" on `day`, as a UTC instant (ms). */
  function nyToUtc(day, hm) {
    var wall = Date.parse(day + "T" + hm + ":00Z"), t = wall;
    for (var i = 0; i < 3; i++) t = wall - nyOffset(t);
    return t;
  }
  function hmOk(s) { return typeof s === "string" && /^\d{2}:\d{2}$/.test(s); }

  /** The axis of one track's chart on `day`: {from, to (ms), marks: [{key, label, at (ms)|null, drawn}], source}. */
  function windowFor(track, day, limits) {
    var d0 = dayMs(day), w = { from: d0, to: d0 + DAY, marks: [], source: "the UTC day (the daily loop has no session)" };
    if (!limits) return w;
    if (track === "crypto" && limits.crypto && hmOk(limits.crypto.session_start) && hmOk(limits.crypto.session_end)) {
      var c = limits.crypto, at = function (hm) { return hmOk(hm) ? Date.parse(day + "T" + hm + ":00Z") : null; };
      w.from = at(c.session_start); w.to = at(c.session_end);
      w.marks = [{ key: "open", label: "session open", at: at(c.session_start) }, { key: "last_entry", label: "last entry", at: at(c.last_entry) }, { key: "flat_by", label: "flat from", at: at(c.flat_from) }];
      w.source = "the session, " + c.session_start + " to " + c.session_end + " UTC";
    } else if (track === "stock" && limits.stock && hmOk(limits.stock.entry_open) && hmOk(limits.stock.flat_by)) {
      var s = limits.stock, flat = nyToUtc(day, s.flat_by), mins = num(s.entry_stops_minutes_before_flat);
      w.from = nyToUtc(day, s.entry_open); w.to = flat;
      w.marks = [{ key: "open", label: "entries open", at: w.from }, { key: "last_entry", label: "last entry", at: isNum(mins) ? flat - mins * 60000 : null }, { key: "flat_by", label: "flat by", at: flat }];
      w.source = "entries open " + s.entry_open + " to flat by " + s.flat_by + " New York, shown on the UTC clock";
    }
    w.marks.forEach(function (m) { m.drawn = isNum(m.at) && m.at >= w.from && m.at <= w.to; });
    return w;
  }

  // ---------- the bars ----------

  function barsFor(idx, symbol) {
    if (!idx) return null;
    var alt = symbol.indexOf("/") >= 0 ? symbol.replace("/", "") : symbol.length > 3 && symbol.slice(-3) === "USD" ? symbol.slice(0, -3) + "/USD" : symbol;
    return idx[symbol] || idx[alt] || null;
  }
  /** The close of the last bar of `list` that has ended by `ms` (a bar of `len` ms), or null. */
  function closeBy(list, len, ms) {
    var hit = null;
    for (var i = 0; i < list.length; i++) { if (list[i].ms + len <= ms) hit = list[i]; else break; }
    return hit ? hit.c : null;
  }

  // ---------- the model ----------

  /** The model of one track's session chart. opt: {mode: 'pnl'|'price', symbol}. Never throws on missing data:
   *  {ready: false} when the track cannot be replayed, {empty: true} when it has no event on its chart day. */
  function model(state, track, opt) {
    opt = opt || {};
    var T = state.tracks[track], day = T.chartDay || state.today;
    var M = { track: track, day: day, isToday: day === state.today, mode: opt.mode === "price" ? "price" : "pnl", ready: false, empty: false, symbols: [], symbol: null,
              window: null, events: [], all: [], points: [], spans: [], levels: [], sessionMarks: [], intraday: { have: false, failed: false, route: ROUTE, symbolsMissing: [], truncated: false }, notes: [] };
    var all = (T.events || []).filter(function (e) { return e.at && e.at.slice(0, 10) === day; });
    M.all = all;
    if (!all.length) { M.empty = true; return M; }
    if (!T.ready || !state.attributed || !state.limits || !state.limits[track]) return M;
    M.ready = true;

    // the axis, widened to hold every event of the day
    var W = windowFor(track, day, state.limits);
    all.forEach(function (e) { var ms = Date.parse(e.at); if (ms < W.from) W.from = Math.floor(ms / STEP) * STEP; if (ms + STEP > W.to) W.to = Math.ceil((ms + STEP) / STEP) * STEP; });
    M.window = W; M.sessionMarks = W.marks;
    var end = M.isToday ? Math.max(W.from, Math.min(state.now, W.to)) : W.to;
    M.end = end;

    // the bars: 5-minute from /api/bars-intraday, the hour and day bars of /api/bars as the fallbacks
    var panel = state.panels && state.panels["bars-intraday"], bi = state.raw.barsIntraday;
    var idx5 = bi ? core.barIndex(bi) : {}, idxDay = state.raw.bars ? core.barIndex(state.raw.bars) : {};
    M.intraday.have = !!bi; M.intraday.failed = !!(panel && panel.error);
    if (bi) { if ((bi.stock && bi.stock.next_page_token) || (bi.crypto && bi.crypto.next_page_token)) M.intraday.truncated = true; }
    function priceAt(sym, ms) {
      var l5 = barsFor(idx5, sym), p = l5 && l5.length ? closeBy(l5, STEP, ms) : null;
      if (p !== null) return p;
      var ld = barsFor(idxDay, sym);
      if (!ld || !ld.length) return null;
      if (sym.indexOf("/") >= 0) return closeBy(ld, HOUR, ms);   // a coin: the hour bar that has ended
      var d = new Date(ms).toISOString().slice(0, 10), hit = null;   // a stock: the close of the last day bar before this day
      ld.forEach(function (b) { if (b.t.slice(0, 10) < d) hit = b; });
      return hit ? hit.c : null;
    }

    // the replays: one state after each fill of the track
    var own = state.attributed[track], start = Number(state.limits[track].pot_usd), taker = state.limits.crypto ? state.limits.crypto.fee_taker_bps : undefined;
    var fills = core.fillsOf(own), fillMs = fills.map(function (f) { return Date.parse(f.filledAt); }), cache = {};
    function stateFor(ms) {
      var k = 0;
      while (k < fillMs.length && fillMs[k] <= ms) k++;
      if (!cache[k]) cache[k] = core.replay(own, state.fees, start, { ledger: state.raw.ledgers[track] || [], takerBps: taker, until: k === 0 ? 0 : fillMs[k - 1] + 1 });
      return cache[k];
    }
    function equityAt(ms, ov) {
      var st = stateFor(ms), prices = {};
      st.positions.forEach(function (p) { var v = ov && ov[p.symbol] !== undefined ? ov[p.symbol] : priceAt(p.symbol, ms); if (isNum(v)) prices[p.symbol] = v; });
      return core.mark(st, prices).equity;
    }
    var d0 = dayMs(day), base = equityAt(d0, null);

    // the symbols of the day: what was traded, and what is held now when the day is today
    var fillEvs = all.filter(function (e) { return e.kind === "buy" || e.kind === "sell" || e.kind === "stop_out"; });
    fillEvs.forEach(function (e) { if (M.symbols.indexOf(e.symbol) < 0) M.symbols.push(e.symbol); });
    if (M.isToday) T.marked.positions.forEach(function (p) { if (M.symbols.indexOf(p.symbol) < 0) M.symbols.push(p.symbol); });
    M.symbol = M.symbols.indexOf(opt.symbol) >= 0 ? opt.symbol : M.symbols[0] || null;
    if (M.mode === "price" && !M.symbol) M.mode = "pnl";

    // intraday bars present for the symbols of the day, inside the axis
    var bars5 = {};
    M.symbols.forEach(function (s) {
      var l = barsFor(idx5, s), inside = l ? l.filter(function (b) { return b.ms + STEP > M.window.from && b.ms + STEP <= end; }) : [];
      if (inside.length) bars5[s] = inside; else M.intraday.symbolsMissing.push(s);
    });

    // the line
    var pts = [], seen = {};
    function put(ms, v) { if (!isNum(v)) return; if (seen[ms] !== undefined) pts[seen[ms]].y = v; else { seen[ms] = pts.length; pts.push({ x: ms, y: v }); } }
    if (M.mode === "pnl") {
      var times = [M.window.from], ov = {};
      Object.keys(bars5).forEach(function (s) { bars5[s].forEach(function (b) { times.push(b.ms + STEP); }); });
      var fillOv = {};
      fills.forEach(function (f, i) { var ms = fillMs[i]; if (ms >= M.window.from && ms <= end) { times.push(ms); fillOv[ms] = fillOv[ms] || {}; fillOv[ms][f.symbol] = f.price; } });
      times.push(end);
      times.filter(function (t, i, a) { return a.indexOf(t) === i && t >= M.window.from && t <= end; }).sort(function (a, b) { return a - b; })
        .forEach(function (t) { put(t, equityAt(t, fillOv[t] || ov) - base); });
      pts.sort(function (a, b) { return a.x - b.x; });
    } else {
      var sym = M.symbol;
      (bars5[sym] || []).forEach(function (b) { put(b.ms + STEP, b.c); });
      fills.forEach(function (f, i) { if (f.symbol === sym && fillMs[i] >= M.window.from && fillMs[i] <= end) put(fillMs[i], f.price); });
      pts.sort(function (a, b) { return a.x - b.x; });
    }
    M.points = pts;
    M.base = base;
    M.noPrices = M.mode === "price" ? !(bars5[M.symbol] && bars5[M.symbol].length) : M.symbols.some(function (s) { return !bars5[s]; });

    // the time a position was open, from the replayed positions after each fill
    var open = {}, spans = [];
    stateFor(M.window.from - 1).positions.forEach(function (p) { open[p.symbol] = M.window.from; });
    fills.forEach(function (f, i) {
      var ms = fillMs[i];
      if (ms < M.window.from || ms > end + STEP) return;
      var held = stateFor(ms).positions.some(function (p) { return p.symbol === f.symbol; });
      if (held && open[f.symbol] === undefined) open[f.symbol] = ms;
      else if (!held && open[f.symbol] !== undefined) { spans.push({ symbol: f.symbol, x0: open[f.symbol], x1: ms }); delete open[f.symbol]; }
    });
    Object.keys(open).forEach(function (s) { spans.push({ symbol: s, x0: open[s], x1: end }); });
    M.spans = M.mode === "price" ? spans.filter(function (s) { return s.symbol === M.symbol; }) : spans;

    // marks: every event of the day (the price view: the events of its symbol)
    M.events = all.filter(function (e) { return M.mode === "pnl" || e.symbol === M.symbol; });

    // level lines
    if (M.mode === "price") {
      M.events.forEach(function (e) {
        if (e.kind !== "buy" || !e.records.decision) return;
        var p = e.records.decision.payload || {}, dd = p.decision || {}, io = p.intended_orders && p.intended_orders[0] || {}, ms = Date.parse(e.at);
        var sp = M.spans.filter(function (s) { return s.x0 <= ms && ms <= s.x1; })[0], x1 = sp ? sp.x1 : end;
        var entry = num(dd.entry !== undefined ? dd.entry : io.est_price), stop = num(dd.stop), target = num(dd.target);
        if (entry > 0) M.levels.push({ v: entry, cls: "entry", kind: "entry", label: "in " + ui.price(entry), x0: ms, x1: x1 });
        if (track !== "etf" && stop > 0) M.levels.push({ v: stop, cls: "stop", kind: "stop", label: "stop " + ui.price(stop), x0: ms, x1: x1 });
        if (track === "stock" && target > 0) M.levels.push({ v: target, cls: "tgt", kind: "target", label: "target " + ui.price(target), x0: ms, x1: x1 });
      });
    } else if (pts.length > 1) {
      var hi = pts.reduce(function (a, p) { return p.y > a ? p.y : a; }, -Infinity), lo = pts.reduce(function (a, p) { return p.y < a ? p.y : a; }, Infinity);
      if (hi > 0) M.levels.push({ v: hi, cls: "", kind: "high", label: "high " + ui.usd(hi), x0: M.window.from, x1: end, left: true });
      if (lo < 0) M.levels.push({ v: lo, cls: "", kind: "low", label: "low " + ui.usd(lo), x0: M.window.from, x1: end, left: true });
    }
    return M;
  }

  // ---------- readout ----------

  /** The value of a line at `ms`: straight between its two neighbouring points, the end values beyond them; null with no points. */
  function valueAt(points, ms) {
    if (!points || !points.length) return null;
    if (ms <= points[0].x) return points[0].y;
    for (var i = 1; i < points.length; i++) {
      if (ms <= points[i].x) { var a = points[i - 1], b = points[i]; return b.x === a.x ? b.y : a.y + (b.y - a.y) * (ms - a.x) / (b.x - a.x); }
    }
    return points[points.length - 1].y;
  }
  /** The words of the readout at `ms`: "15:01 UTC · +$0.00" (won / lost) or "15:01 UTC · 12.67" (price). */
  function readout(M, ms) {
    var v = valueAt(M.points, ms);
    return { ms: ms, v: v, text: hhmm(ms) + " UTC · " + (v === null ? ui.NONE : M.mode === "price" ? ui.price(v) : ui.usd(v)) };
  }
  /** A pointer position turned into the chart's time and value. g = the svg's data attributes (numbers) and its on-screen
   *  box; pts the line. Returns {ms, v, x, y} in the svg's own units. */
  function crosshair(g, pts, clientX, rect) {
    var vx = (clientX - rect.left) * g.vw / (rect.width || g.vw);
    vx = Math.max(g.l, Math.min(g.vw - g.r, vx));
    var ms = g.x0 + (vx - g.l) / ((g.vw - g.l - g.r) || 1) * (g.x1 - g.x0), v = valueAt(pts, ms);
    return { ms: ms, v: v, x: vx, y: v === null ? null : g.t + (g.hi - v) / ((g.hi - g.lo) || 1) * (g.vh - g.t - g.b) };
  }

  // ---------- marks, spans and levels (the chart.js layers) ----------

  var KIND = { buy: ["Buy", "B", "BUY"], sell: ["Sell", "S", "SELL"], stop_out: ["Stop-out", "×", "STOP"], refusal: ["Refusal", "!", "REFUSED"], note: ["Note", "•", "NOTE"], decision: ["Decision", "D", "NOTE"] };
  function markName(e) {
    var k = KIND[e.kind] || [e.kind, "?", ""], t = hhmm(Date.parse(e.at));
    return k[0] + " " + (e.symbol || "") + " " + t + " UTC" + (isNum(e.pnl) ? ", " + ui.usd(e.pnl) : "");
  }
  function shapeOf(track, cls) {
    if (track === "stock") return '<rect class="m" x="-9" y="-9" width="18" height="18" rx="4"/>';
    if (track === "crypto") return '<path class="m" d="M0 -12.5L12.5 0L0 12.5L-12.5 0Z"/>';
    return '<circle class="m" r="9.5"/>';
  }
  function markCls(e) { var k = KIND[e.kind] || ["", "", ""]; return "mk " + k[2] + (isNum(e.pnl) && e.pnl > 0 ? " up" : isNum(e.pnl) && e.pnl < 0 ? " dn" : "") + " t-" + e.track; }

  function f1(v) { return (Math.round(v * 10) / 10).toString(); }
  function layerMarks(items, sc) {
    return items.map(function (m) {
      var x = Math.max(sc.L, Math.min(sc.W - sc.R, sc.x(m.ms))), y = sc.y(m.v === null || m.v === undefined ? 0 : m.v);
      return '<g class="' + esc(m.cls) + '" data-event-id="' + esc(m.id) + '" data-event-kind="' + esc(m.kind) + '" data-track="' + esc(m.track) + '" data-ms="' + m.ms + '" tabindex="0" role="button" aria-label="' + esc(m.name + ". Open the reason.") +
        '" transform="translate(' + f1(x) + " " + f1(y) + ')"><g><circle class="hit" r="17"/>' + shapeOf(m.track) + '<text y="4" aria-hidden="true">' + esc(m.letter) + "</text></g></g>";
    }).join("");
  }
  function layerSpans(items, sc) {
    var top = sc.T, h = sc.H - sc.T - sc.B;
    return items.map(function (s) {
      if (s.type === "session") {
        var x = f1(sc.x(s.at));
        return '<line class="vm" data-session-mark="' + esc(s.key) + '" x1="' + x + '" x2="' + x + '" y1="' + top + '" y2="' + (top + h) + '"/><text class="vl" x="' + x + '" y="' + (top - 4) + '" text-anchor="middle">' + esc(s.label) + "</text>";
      }
      var xa = sc.x(s.x0), xb = sc.x(s.x1);
      return '<rect class="span" data-span="' + esc(s.symbol) + '" x="' + f1(xa) + '" y="' + top + '" width="' + f1(Math.max(2, xb - xa)) + '" height="' + h + '" rx="4"/>';
    }).join("");
  }
  function layerLevels(items, sc) {
    return items.map(function (l) {
      var xa = sc.x(l.x0), xb = sc.x(l.x1), yy = f1(sc.y(l.v)), nar = !l.left && xb - xa < 110, rt = xb + 120 < sc.W - sc.R;
      return '<line class="lv ' + esc(l.cls) + '" data-level="' + esc(l.kind) + '" x1="' + f1(xa) + '" x2="' + f1(xb) + '" y1="' + yy + '" y2="' + yy + '"/><text class="ll" x="' +
        f1(l.left ? xa + 4 : nar ? (rt ? xb + 14 : xa - 14) : xb - 16) + '" y="' + (nar ? Number(yy) + 4 : yy - 5) + '" text-anchor="' + (l.left || (nar && rt) ? "start" : "end") + '">' + esc(l.label) + "</text>";
    }).join("");
  }
  chart.layers.marks = layerMarks; chart.layers.spans = layerSpans; chart.layers.levels = layerLevels;

  // ---------- the card ----------

  function ticksFor(W) {
    var step = W.to - W.from > 12 * HOUR ? 3 * HOUR : HOUR, out = [];
    for (var t = Math.ceil(W.from / step) * step; t <= W.to; t += step) out.push({ x: t, label: hhmm(t) });
    return out;
  }

  /** The chart's data as the chart.js spec (also what the tests read the layers from). */
  function specOf(M, state, width) {
    var lay = {
      spans: M.sessionMarks.filter(function (m) { return m.drawn; }).map(function (m) { return { type: "session", key: m.key, label: m.label, at: m.at }; }).concat(M.spans.map(function (s) { return { type: "span", symbol: s.symbol, x0: s.x0, x1: s.x1 }; })),
      levels: M.levels,
      marks: M.events.map(function (e) {
        var ms = Date.parse(e.at), v = M.mode === "price" && isNum(e.price) ? e.price : valueAt(M.points, ms), k = KIND[e.kind] || ["", "?", ""];
        return { id: e.id, kind: e.kind, track: e.track, ms: ms, v: v, letter: k[1], cls: markCls(e), name: markName(e) };
      })
    };
    return {
      id: "session." + M.track, width: width, height: 250, zero: M.mode === "pnl",
      series: [{ key: M.track, cls: M.track, points: M.points, area: M.mode === "pnl" }],
      x: { from: M.window.from, to: M.window.to }, xTicks: ticksFor(M.window), layers: lay,
      yFmt: M.mode === "price" ? function (v) { return ui.price(v); } : function (v) { return ui.usd(v).replace(".00", ""); },
      ariaLabel: ui.NAME[M.track] + ", " + M.day + " UTC: " + (M.mode === "price" ? "the price of " + M.symbol : "dollars won and lost") + ", with " + lay.marks.length + " marks. Each mark opens its reason."
    };
  }

  function legend() {
    var items = [["buy", "B", "buy"], ["sell", "S", "sell"], ["stop_out", "×", "stop-out"], ["refusal", "!", "refused"], ["note", "•", "note"]];
    return '<div class="mleg" aria-hidden="true">' + items.map(function (m) {
      return '<span><svg viewBox="-13 -13 26 26"><g class="mk ' + KIND[m[0]][2] + '"><circle class="m" r="9.5"/><text y="4">' + esc(m[1]) + "</text></g></svg>" + esc(m[2]) + "</span>";
    }).join("") + '<span class="sub">tap a mark: why</span></div>';
  }

  function chips(M, t) {
    var h = '<div class="chips ctl" role="group" aria-label="Chart view">' +
      '<button type="button" class="chip tap" data-mode="pnl" data-fk="mode-pnl-' + t + '" aria-pressed="' + (M.mode === "pnl") + '">Won / lost</button>' +
      '<button type="button" class="chip tap" data-mode="price" data-fk="mode-price-' + t + '" aria-pressed="' + (M.mode === "price") + '"' + (M.symbols.length ? "" : " disabled") + ">Price</button>";
    if (M.mode === "price") M.symbols.forEach(function (s) {
      h += M.symbols.length > 1 ? '<button type="button" class="chip tap" data-sym="' + esc(s) + '" data-fk="sym-' + esc(s) + "-" + t + '" aria-pressed="' + (M.symbol === s) + '"><b>' + esc(s) + "</b></button>" : '<span class="chip"><b>' + esc(s) + "</b></span>";
    });
    return h + "</div>";
  }

  /** The session chart card of one track (a pure function of the state and the page's chip choices ctx.ui). */
  function card(state, t, ctx) {
    var uiState = (ctx && ctx.ui) || { mode: {}, sym: {} };
    var names = ["live", "orders", "ledger-" + t].concat(state.wantIntraday ? ["bars-intraday"] : []);
    var M = model(state, t, { mode: uiState.mode[t], symbol: uiState.sym[t] }), body = "";
    var title = "Session chart · " + (M.day || state.today) + " UTC";
    if (M.empty) body = "<p>" + ui.none() + "</p>";
    else if (!M.ready) body = "<p>" + ui.none() + "</p>";
    else {
      var width = Math.max(280, ((ctx && ctx.width) || 1100) - 32), spec = specOf(M, state, width), sc = chart.scale(spec);
      var svg = chart.render(spec).replace(' role="img"', ' role="group" tabindex="0"').replace(/<\/svg>$/,
        '<line class="xh" data-xh y1="' + sc.T + '" y2="' + (sc.H - sc.B) + '" style="display:none"/><circle class="k-' + t + '" data-xd r="5" style="display:none"/></svg>');
      var pts = M.points.map(function (p) { return [p.x, Math.round(p.y * 10000) / 10000]; });
      body = chips(M, t) + '<div class="chw" data-session-chart="' + t + '" data-mode="' + M.mode + '" data-pts="' + esc(JSON.stringify(pts)) + '">' + svg +
        '<div class="tip" aria-hidden="true"></div></div><p class="sr" role="status" aria-live="polite" data-readout></p>' + legend();
      var notes = [];
      if (M.intraday.failed) notes.push("Prices between fills are not on record: " + ROUTE + " gave no answer, so the line runs from fill to fill.");
      else if (M.noPrices) notes.push("Prices between fills are not on record" + (M.intraday.have ? " for " + (M.mode === "price" ? M.symbol : M.intraday.symbolsMissing.join(", ")) : ": the 5-minute bars are not read yet") + "; the line runs from fill to fill there.");
      if (M.intraday.truncated) notes.push("The 5-minute bars stop at the broker's page size: later bars are missing.");
      if (!M.isToday) notes.push("No event yet today: this is the last session with an event.");
      notes.push("Axis: " + M.window.source + ".");
      body += '<ul class="notes sub">' + notes.map(function (n) { return "<li>" + esc(n) + "</li>"; }).join("") + "</ul>";
    }
    return ui.card(state, { names: names, title: title, label: "Alpaca and the " + ui.NAME[t] + " ledger", body: body, cls: "session", attrs: ' data-session="' + t + '"' });
  }

  // ---------- the pointer and the keyboard (browser only) ----------

  function wire(win) {
    var doc = win.document, last = null;
    function parts(el) {
      var w = el.closest(".chw[data-session-chart]");
      if (!w) return null;
      var svg = w.querySelector("svg.ck-chart"), pts;
      try { pts = JSON.parse(w.getAttribute("data-pts") || "[]").map(function (p) { return { x: p[0], y: p[1] }; }); } catch (e) { pts = []; }
      var a = function (n) { return Number(svg.getAttribute("data-" + n)); };
      return { w: w, svg: svg, pts: pts, mode: w.getAttribute("data-mode"), g: { l: a("l"), r: a("r"), t: a("t"), b: a("b"), vw: a("vw"), vh: a("vh"), x0: a("x0"), x1: a("x1"), lo: a("lo"), hi: a("hi") } };
    }
    function show(p, c) {
      var line = p.svg.querySelector("[data-xh]"), dot = p.svg.querySelector("[data-xd]"), tip = p.w.querySelector(".tip");
      var M = { points: p.pts, mode: p.mode }, r = readout(M, c.ms);
      if (line && c.y !== null) { line.setAttribute("x1", c.x); line.setAttribute("x2", c.x); line.style.display = ""; dot.setAttribute("cx", c.x); dot.setAttribute("cy", c.y); dot.style.display = ""; }
      var rect = p.svg.getBoundingClientRect();
      tip.textContent = r.text; tip.style.left = Math.max(90, Math.min(rect.width - 90, c.x * rect.width / p.g.vw)) + "px"; tip.classList.add("on");
      var live = p.w.parentNode.querySelector("[data-readout]"); if (live) live.textContent = r.text;
    }
    function hide(p) {
      var line = p.svg.querySelector("[data-xh]"), dot = p.svg.querySelector("[data-xd]");
      if (line) line.style.display = "none"; if (dot) dot.style.display = "none";
      p.w.querySelector(".tip").classList.remove("on");
    }
    function at(p, ms) { var v = valueAt(p.pts, ms); return { ms: ms, v: v, x: p.g.l + (ms - p.g.x0) / ((p.g.x1 - p.g.x0) || 1) * (p.g.vw - p.g.l - p.g.r), y: v === null ? null : p.g.t + (p.g.hi - v) / ((p.g.hi - p.g.lo) || 1) * (p.g.vh - p.g.t - p.g.b) }; }
    function move(e) { var p = e.target.closest && parts(e.target); if (!p) return; last = p; show(p, crosshair(p.g, p.pts, e.clientX, p.svg.getBoundingClientRect())); }
    doc.addEventListener("pointermove", move);
    doc.addEventListener("pointerdown", move);
    doc.addEventListener("pointerout", function (e) {
      var p = e.target.closest && parts(e.target);
      if (p && e.pointerType !== "touch" && !(e.relatedTarget && p.w.contains(e.relatedTarget))) hide(p);
    });
    doc.addEventListener("focusin", function (e) {
      var m = e.target.closest && e.target.closest(".mk[data-ms]");
      if (m) { var p = parts(m); if (p) show(p, at(p, Number(m.getAttribute("data-ms")))); }
    });
    doc.addEventListener("focusout", function (e) { var m = e.target.closest && e.target.closest(".mk[data-ms]"); if (m) { var p = parts(m); if (p) hide(p); } });
    doc.addEventListener("keydown", function (e) {
      if (!e.target.matches || !e.target.matches("svg.ck-chart")) return;
      var p = parts(e.target);
      if (!p || !p.pts.length) return;
      var i = p.svg.hasAttribute("data-ci") ? Number(p.svg.getAttribute("data-ci")) : -1;
      if (e.key === "ArrowRight") i = Math.min(p.pts.length - 1, i + 1);
      else if (e.key === "ArrowLeft") i = Math.max(0, i < 0 ? 0 : i - 1);
      else if (e.key === "Home") i = 0;
      else if (e.key === "End") i = p.pts.length - 1;
      else if (e.key === "Escape") { hide(p); p.svg.removeAttribute("data-ci"); return; }
      else return;
      e.preventDefault(); p.svg.setAttribute("data-ci", i); show(p, at(p, p.pts[i].x));
    });
  }

  return {
    model: model, card: card, specOf: specOf, windowFor: windowFor, valueAt: valueAt, readout: readout, crosshair: crosshair, markName: markName,
    nyToUtc: nyToUtc, wire: wire, ROUTE: ROUTE, KIND: KIND
  };
});
