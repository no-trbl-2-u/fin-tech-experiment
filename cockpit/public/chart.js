/* Cockpit chart (spec 41, chunk 41.5): a line chart as an SVG string, from real points. Pure: no DOM, no clock.
 *
 * Loads as a classic script (global `CockpitChart`) or as a Node module, as core.js does.
 *
 *   CockpitChart.render(spec) -> '<svg ...>...</svg>'
 *   spec = {
 *     width, height        viewBox size in px (the page passes the card's measured width, so text stays 11px)
 *     series: [{key, cls ('etf'|'stock'|'crypto'|'all'|'spy'), points: [{x: epoch ms, y: number}], area: bool, label}]
 *     x: {from, to}        ms; default: the points' extent
 *     zero: bool           keep 0 inside the y range and draw the zero line (money axes always do)
 *     xTicks: [{x, label}] ticks under the axis
 *     yFmt(v) -> string    the y labels (default: whole numbers)
 *     ariaLabel, mini (no axis text), id
 *     layers: {spans: [...], levels: [...], marks: [...]}   data for the layer hooks below
 *   }
 *   CockpitChart.dayTicks(points) -> xTicks for a day-by-day series (MM-DD at each boundary, "now" at the end).
 *   CockpitChart.scale(spec) -> {x(ms), y(v), W, H, L, R, T, B, x0, x1, lo, hi}: the same scale render() used.
 *
 * LAYERS (for the marks chunk). render() draws, in this order: grid, zero line, spans, series areas and lines, levels,
 * marks. Spans, levels and marks are drawn by the functions in CockpitChart.layers, each (items, scale, spec) -> svg
 * string; they are null now, so nothing is drawn for them. A chunk that adds marks sets e.g.
 *   CockpitChart.layers.marks = function (items, s) { return items.map(...).join(""); };
 * and passes spec.layers.marks from its view; nothing else here needs to change. The svg carries data-l, data-r, data-t,
 * data-b, data-vw, data-vh, data-x0, data-x1, data-lo, data-hi so a crosshair can turn a pointer position back into a time
 * and a value.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.CockpitChart = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var layers = { spans: null, levels: null, marks: null };

  function esc(s) {
    return String(s === null || s === undefined ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  function f1(v) { return (Math.round(v * 10) / 10).toString(); }

  function scale(spec) {
    var W = Math.max(160, Math.round(spec.width || 640)), H = Math.round(spec.height || 190), mini = !!spec.mini;
    var L = mini ? 6 : 50, R = mini ? 8 : 14, T = mini ? 8 : 12, B = mini ? 8 : (spec.xTicks && spec.xTicks.length ? 24 : 10);
    var xs = [], ys = [];
    (spec.series || []).forEach(function (s) { (s.points || []).forEach(function (p) { if (isFinite(p.x) && isFinite(p.y)) { xs.push(p.x); ys.push(p.y); } }); });
    var x0 = spec.x && isFinite(spec.x.from) ? spec.x.from : Math.min.apply(null, xs.length ? xs : [0]);
    var x1 = spec.x && isFinite(spec.x.to) ? spec.x.to : Math.max.apply(null, xs.length ? xs : [1]);
    if (spec.zero) ys.push(0);
    ((spec.layers && spec.layers.levels) || []).forEach(function (l) { if (isFinite(l.v)) ys.push(l.v); });   // level lines (marks chunk) keep their value inside the axis
    var lo = Math.min.apply(null, ys.length ? ys : [0]), hi = Math.max.apply(null, ys.length ? ys : [1]);
    var pad = (hi - lo || Math.abs(hi) || 1) * 0.14;
    lo -= pad; hi += pad;
    return {
      W: W, H: H, L: L, R: R, T: T, B: B, x0: x0, x1: x1, lo: lo, hi: hi, pad: pad, mini: mini,
      x: function (ms) { return L + (ms - x0) * (W - L - R) / ((x1 - x0) || 1); },
      y: function (v) { return T + (hi - v) / ((hi - lo) || 1) * (H - T - B); }
    };
  }

  function path(s, sc) {
    return (s.points || []).filter(function (p) { return isFinite(p.x) && isFinite(p.y); })
      .map(function (p, i) { return (i ? "L" : "M") + f1(sc.x(p.x)) + " " + f1(sc.y(p.y)); }).join(" ");
  }

  function render(spec) {
    var sc = scale(spec), W = sc.W, H = sc.H, L = sc.L, R = sc.R, B = sc.B;
    var fmt = spec.yFmt || function (v) { return String(Math.round(v)); };
    var top = sc.hi - sc.pad, bot = sc.lo + sc.pad, out = [];
    var zin = sc.lo < 0 && sc.hi > 0;
    if (!sc.mini) {
      out.push('<line class="gl" x1="' + L + '" x2="' + (W - R) + '" y1="' + f1(sc.y(top)) + '" y2="' + f1(sc.y(top)) + '"/>');
      out.push('<line class="gl" x1="' + L + '" x2="' + (W - R) + '" y1="' + f1(sc.y(bot)) + '" y2="' + f1(sc.y(bot)) + '"/>');
      out.push('<text x="' + (L - 6) + '" y="' + f1(sc.y(top) + 4) + '" text-anchor="end">' + esc(fmt(top)) + "</text>");
      if (Math.abs(sc.y(top) - sc.y(bot)) > 14) out.push('<text x="' + (L - 6) + '" y="' + f1(sc.y(bot) + 4) + '" text-anchor="end">' + esc(fmt(bot)) + "</text>");
    }
    if (zin && spec.zero) {
      out.push('<line class="zero" x1="' + L + '" x2="' + (W - R) + '" y1="' + f1(sc.y(0)) + '" y2="' + f1(sc.y(0)) + '"/>');
      if (!sc.mini && Math.abs(sc.y(0) - sc.y(top)) > 14 && Math.abs(sc.y(0) - sc.y(bot)) > 14) out.push('<text x="' + (L - 6) + '" y="' + f1(sc.y(0) + 4) + '" text-anchor="end">0</text>');
    }
    // ticks closer than 56px to the one before are left out (the last one, "now", is always kept)
    var ticks = [], lastX = -Infinity, all = spec.xTicks || [];
    all.forEach(function (t, i) {
      var xx = sc.x(t.x);
      if (i === all.length - 1) { while (ticks.length && xx - sc.x(ticks[ticks.length - 1].x) < 56) ticks.pop(); ticks.push(t); }
      else if (xx - lastX >= 56) { ticks.push(t); lastX = xx; }
    });
    if (!sc.mini) ticks.forEach(function (t, i, a) {
      var xx = sc.x(t.x), anchor = i === a.length - 1 && a.length > 1 ? "end" : i === 0 ? "start" : "middle";
      out.push('<line class="gl" x1="' + f1(xx) + '" x2="' + f1(xx) + '" y1="' + (H - B) + '" y2="' + (H - B + 4) + '"/>' +
        '<text x="' + f1(xx) + '" y="' + (H - 6) + '" text-anchor="' + anchor + '">' + esc(t.label) + "</text>");
    });
    var L8 = spec.layers || {};
    if (layers.spans && L8.spans) out.push('<g data-layer="spans">' + layers.spans(L8.spans, sc, spec) + "</g>");
    var zc = sc.y(Math.max(sc.lo, Math.min(sc.hi, 0)));
    (spec.series || []).forEach(function (s) {
      var d = path(s, sc);
      if (!d) return;
      var pts = s.points.filter(function (p) { return isFinite(p.x) && isFinite(p.y); });
      var last = pts[pts.length - 1], first = pts[0];
      if (s.area) out.push('<path class="ar k-' + esc(s.cls) + '" d="' + d + " L" + f1(sc.x(last.x)) + " " + f1(zc) + " L" + f1(sc.x(first.x)) + " " + f1(zc) + 'Z"/>');
      out.push('<path class="ln k-' + esc(s.cls) + '" data-series="' + esc(s.key) + '" d="' + d + '"/>');
      out.push('<circle class="k-' + esc(s.cls) + '" cx="' + f1(sc.x(last.x)) + '" cy="' + f1(sc.y(last.y)) + '" r="' + (sc.mini ? 3.5 : 4.5) + '"/>');
    });
    if (layers.levels && L8.levels) out.push('<g data-layer="levels">' + layers.levels(L8.levels, sc, spec) + "</g>");
    if (layers.marks && L8.marks) out.push('<g data-layer="marks">' + layers.marks(L8.marks, sc, spec) + "</g>");
    var attrs = ' data-l="' + L + '" data-r="' + R + '" data-t="' + sc.T + '" data-b="' + B + '" data-vw="' + W + '" data-vh="' + H +
      '" data-x0="' + sc.x0 + '" data-x1="' + sc.x1 + '" data-lo="' + sc.lo + '" data-hi="' + sc.hi + '"';
    return '<svg class="ch ck-chart' + (sc.mini ? " mini" : "") + '"' + (spec.id ? ' data-chart="' + esc(spec.id) + '"' : "") + attrs +
      ' viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + esc(spec.ariaLabel || "Line chart") + '">' + out.join("") + "</svg>";
  }

  /** Ticks for a day-by-day series: each 00:00 UTC boundary as MM-DD, the last point as "now"; at most about 7. */
  function dayTicks(points) {
    var pts = points || [], out = [];
    pts.forEach(function (p, i) { out.push({ x: p.x, label: i === pts.length - 1 ? "now" : new Date(p.x).toISOString().slice(5, 10) }); });
    if (out.length > 8) { var step = Math.ceil(out.length / 7); out = out.filter(function (t, i) { return i % step === 0 || i === out.length - 1; }); }
    return out;
  }

  return { render: render, scale: scale, layers: layers, dayTicks: dayTicks };
});
