/* Cockpit UI helpers (spec 41, chunk 41.5): escaping, number and time words, the freshness stamp, the panel card.
 *
 * Pure: strings in, strings out. No DOM, no clock, no network. One file that loads two ways, as core.js does:
 *   - in a browser as a classic script (after core.js): one global, `CockpitUI`;
 *   - in Node as a CommonJS module: module.exports is the same object.
 *
 * RULES OF THE PAGE that live here, so every view keeps them the same way:
 *   - every value that comes from data goes through esc() before it is put in markup;
 *   - a signed amount always prints its sign, minus as U+2212, and carries an arrow and data-sign beside the colour;
 *   - missing data reads "No record yet" (NONE), never a zero;
 *   - times are UTC and say so;
 *   - a card that shows data carries a stamp: the time its data was fetched and live / stale / dead, a failed read
 *     greys that card only and names its route.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.CockpitUI = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var MINUS = "−";
  var NONE = "No record yet";
  var NO_REASON = "No reason on record";
  /** Why a daily decision sent nothing, from the trades it left out as too small (core.noOrderOf). */
  function noOrderText(skipped) {
    if (!skipped.length) return "none, the rule asked for no trade";
    return "none, too small to send: " + skipped.map(function (x) {
      return [x.side, x.symbol, isFinite(Number(x.qty)) ? qty(Number(x.qty)) : "", Number(x.notional) > 0 ? "(" + money(Number(x.notional)) + ")" : ""].filter(Boolean).join(" ");
    }).join("; ");
  }
  var TRACKS = ["etf", "stock", "crypto", "options"];
  var NAME = { etf: "Daily ETF loop", stock: "Stock day trader", crypto: "Crypto day trader", options: "Options spread trader" };
  var SHORT = { etf: "ETF", stock: "Stock", crypto: "Crypto", options: "Options" };
  // Where each panel's data comes from, in words (the stamp's source name).
  var SOURCE = {
    live: "Alpaca account", orders: "Alpaca orders", fees: "Alpaca fees", bars: "Alpaca bars", "bars-intraday": "Alpaca 5-minute bars", "account-history": "Alpaca history",
    "ledger-etf": "paper-ledger", "ledger-stock": "daytrade-ledger", "ledger-crypto": "crypto-ledger", "ledger-options": "spread-ledger",
    "loop-decisions": "paper-config decisions", "stop-flag": "STOP flag", real: "Real-money copy", health: "Site"
  };
  // Navigation icons, 24px line icons (the design system's Tabs and PhoneNav paths).
  var ICON = {
    overview: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z",
    etf: "M12 5a7 7 0 1 0 0 14a7 7 0 1 0 0-14z",
    stock: "M6 6h12v12H6z",
    crypto: "M12 4l8 8-8 8-8-8z",
    options: "M12 4l9 15H3z",
    trends: "M3 17l5-6 4 3 6-8 3 3",
    architecture: "M3 6h5M12 6h9M3 12h9M16 12h5M3 18h7M14 18h7",
    real: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18zM12 7v10M14.5 9.6c-.7-1.2-4.6-1.3-4.6 .9 0 2.3 4.7 1.1 4.7 3.3 0 2-4 2-4.9 .7",
    tracks: "M6.5 4.5a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5zM14 4.5h5v5h-5zM12 13l3.5 3.5-3.5 3.5-3.5-3.5z",
    ok: "M5 12.5l4.5 4.5L19 7.5",
    no: "M6 6l12 12M18 6L6 18",
    skip: "M6 12h12",
    wait: "M12 7v5l3 2M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18z",
    lock: "M7 11V8a5 5 0 0 1 10 0v3M5 11h14v9H5z",
    next: "M9 6l6 6-6 6"
  };

  function esc(s) {
    return String(s === null || s === undefined ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }
  function isNum(x) { return typeof x === "number" && x === x && isFinite(x); }
  function n(x) { return x === null || x === undefined || x === "" ? NaN : Number(x); }

  // Rounded to cents, half away from zero, never -0 (as core.cents).
  function c2(x) { var v = Math.round(Number(Math.abs(x).toFixed(6)) * 100) / 100; return (x < 0 && v !== 0 ? -v : v) + 0; }
  function group(s) {
    var parts = s.split("."), i = parts[0], out = "";
    while (i.length > 3) { out = "," + i.slice(-3) + out; i = i.slice(0, -3); }
    return i + out + (parts.length > 1 ? "." + parts[1] : "");
  }
  function signOf(x) { return x < 0 ? MINUS : "+"; }

  /** Signed dollars: +$1,234.56 or −$4.10 (U+2212). Not a number: null. */
  function usd(x) { x = n(x); if (!isNum(x)) return null; var c = c2(x); return signOf(c) + "$" + group(Math.abs(c).toFixed(2)); }
  /** Plain dollars for a level (equity, a pot, an order's size): $2,009.52. */
  function money(x) { x = n(x); if (!isNum(x)) return null; var c = c2(x); return (c < 0 ? MINUS : "") + "$" + group(Math.abs(c).toFixed(2)); }
  /** A price: 46,800.00; under 1, four decimals. */
  function price(x) { x = n(x); if (!isNum(x)) return null; var a = Math.abs(x); return (x < 0 ? MINUS : "") + group(a.toFixed(a < 1 ? 4 : 2)); }
  /** A quantity as recorded, at most 8 decimals, no trailing zeros. */
  function qty(x) { x = n(x); if (!isNum(x)) return null; var s = Math.abs(x).toFixed(8).replace(/0+$/, "").replace(/\.$/, ""); return (x < 0 ? MINUS : "") + group(s); }
  /** Signed percent: +0.52%, −1.20%. */
  function pct(x, d) { x = n(x); if (!isNum(x)) return null; var v = Number(x.toFixed(d === undefined ? 2 : d)); return (v < 0 ? MINUS : "+") + Math.abs(v).toFixed(d === undefined ? 2 : d) + "%"; }
  /** Plain percent (a share or a limit): 1.20%. */
  function share(x, d) { x = n(x); if (!isNum(x)) return null; return (x < 0 ? MINUS : "") + Math.abs(x).toFixed(d === undefined ? 1 : d) + "%"; }
  function pts(x) { x = n(x); if (!isNum(x)) return null; var v = Number(x.toFixed(2)); return (v < 0 ? MINUS : "+") + Math.abs(v).toFixed(2) + " pts"; }

  function toMs(t) { if (t === null || t === undefined || t === "") return NaN; return typeof t === "number" ? t : Date.parse(t); }
  /** 14:31:07 (UTC; the caller says "UTC" once nearby, or uses timeUtc). */
  function hms(t) { var ms = toMs(t); if (!(ms === ms)) return null; return new Date(ms).toISOString().slice(11, 19); }
  function timeUtc(t) { var s = hms(t); return s === null ? null : s + " UTC"; }
  /** 2026-12-11 17:42:10 UTC */
  function stampUtc(t) { var ms = toMs(t); if (!(ms === ms)) return null; var s = new Date(ms).toISOString(); return s.slice(0, 10) + " " + s.slice(11, 19) + " UTC"; }
  /** 12-11 17:42:10 on the tape; the tape's head says UTC. */
  function tapeTime(t) { var ms = toMs(t); if (!(ms === ms)) return null; var s = new Date(ms).toISOString(); return s.slice(5, 10) + " " + s.slice(11, 19); }

  function icon(k, cls) { return '<svg class="ic' + (cls ? " " + cls : "") + '" viewBox="0 0 24 24" aria-hidden="true"><path d="' + (ICON[k] || "") + '"/></svg>'; }
  function dot(t) { return '<span class="dot ' + esc(t) + '" aria-hidden="true"></span>'; }
  /** A list of record strings (codes, reasons) as text: strings and numbers as recorded, an object as its JSON, nothing for null; not an array: []. */
  function recStrings(list) {
    if (!Array.isArray(list)) return [];
    var out = [];
    list.forEach(function (x) {
      if (x === null || x === undefined) return;
      if (typeof x === "string") { if (x.trim()) out.push(x); return; }
      if (typeof x === "number" || typeof x === "boolean") { out.push(String(x)); return; }
      try { out.push(JSON.stringify(x)); } catch (e) { /* unprintable: left out */ }
    });
    return out;
  }
  /** A price, or "No record yet". */
  function priceOrNone(x) { var s = price(x); return s === null ? NONE : s; }
  function none(text) { return '<span class="unk">' + esc(text || NONE) + "</span>"; }

  /** A signed money figure with its arrow and sign colour, or "No record yet". key: data-num (the page counts it up). */
  function signed(x, opts) {
    opts = opts || {};
    var f = opts.fmt === "pct" ? pct(x) : opts.fmt === "pts" ? pts(x) : usd(x);
    if (f === null) return none(opts.none);
    // a gain prints + and an up arrow, a loss U+2212 and a down arrow; nothing won or lost (zero at the shown precision) prints + and no arrow, in ink
    var v = n(x), shown = opts.fmt === "pct" || opts.fmt === "pts" ? Number(v.toFixed(2)) : c2(v), up = shown > 0, zero = shown === 0;
    return '<span class="num' + (opts.cls ? " " + opts.cls : "") + '" data-sign="' + (zero ? "zero" : up ? "up" : "dn") + '"' +
      (opts.key ? ' data-num="' + esc(opts.key) + '" data-v="' + esc(c2(v)) + '" data-f="' + (opts.fmt || "usd") + '"' : "") + ">" +
      (zero ? "" : '<span class="arr" aria-hidden="true">' + (up ? "\u2191" : "\u2193") + "</span>") + esc(f) + "</span>";
  }
  /** A plain figure (a level), or "No record yet". */
  function plain(text, cls) { return text === null || text === undefined ? none() : '<span class="num' + (cls ? " " + cls : "") + '">' + esc(text) + "</span>"; }

  // ---------- freshness ----------

  var RANK = { live: 0, stale: 1, dead: 2, failed: 3 };
  /** The state of one or more panels as one stamp: {state: live|stale|dead|failed, fetchedAt (oldest), label, parts, failed: [panels]}.
   *  A panel that failed its last read is 'failed' (greyed, its route named), whatever the age of the data it keeps. */
  function freshOf(state, names) {
    var panels = state.panels || {}, worst = "live", oldest = null, parts = [], failed = [], waiting = false, grey = false;
    names.forEach(function (nm) {
      var p = panels[nm];
      if (!p) { p = { name: nm, path: "/api/" + nm, freshness: "dead", fetchedAt: null, error: null, grey: true, hasData: false }; }
      var st = p.error ? "failed" : p.freshness || "dead";
      if (p.waiting && !p.hasData && !p.error) { st = "live"; waiting = true; }
      if (RANK[st] > RANK[worst]) worst = st;
      if (p.grey && !(p.waiting && !p.error)) grey = true;
      if (p.error) failed.push(p);
      if (p.fetchedAt !== null && p.fetchedAt !== undefined && (oldest === null || p.fetchedAt < oldest)) oldest = p.fetchedAt;
      parts.push(p);
    });
    return { state: worst, fetchedAt: oldest, parts: parts, failed: failed, grey: grey || worst !== "live", waiting: waiting };
  }
  var WORD = { live: "live", stale: "stale", dead: "dead", failed: "no answer" };
  var STAMP_CLS = { live: "live", stale: "stale", dead: "down", failed: "down" };
  /** The stamp: source, the time the data was fetched (UTC), the state in words. opts: {label, lastLineAt}. */
  function stamp(state, names, opts) {
    opts = opts || {};
    var f = freshOf(state, names);
    var label = opts.label || SOURCE[names[0]] || names[0];
    var when = f.fetchedAt === null ? "not read yet" : "fetched " + timeUtc(f.fetchedAt);
    var title = f.parts.map(function (p) {
      return p.path + ": " + (p.fetchedAt === null || p.fetchedAt === undefined ? "not read yet" : "fetched " + stampUtc(p.fetchedAt)) + ", " +
        (p.error ? "failed" : p.freshness);
    }).join("; ");
    var last = opts.lastLineAt === undefined ? "" : '<span class="ll">last line ' + esc(!opts.lastLineAt ? "none" : /^\d{4}-\d{2}-\d{2}$/.test(opts.lastLineAt) ? "dated " + opts.lastLineAt : stampUtc(opts.lastLineAt) || opts.lastLineAt) + "</span>";
    return '<span class="stamp ck-stamp ' + STAMP_CLS[f.state] + '" data-fresh="' + f.state + '" data-fetched="' + esc(f.fetchedAt === null ? "" : new Date(f.fetchedAt).toISOString()) +
      '" title="' + esc(title) + '"><i aria-hidden="true"></i>' + esc(label) + " <span>" + esc(when) + "</span>" + last + " <b>" + WORD[f.state] + "</b></span>";
  }
  /** One line per failed route of a card: its path and what it answered. Never a login message, never a zero. */
  function failLines(state, names) {
    var f = freshOf(state, names);
    return f.failed.map(function (p) {
      var e = p.error || {};
      return '<p class="fail" role="status">No answer from <code>' + esc(p.path) + "</code>: " + esc(e.message || e.kind || "failed") + "</p>";
    }).join("");
  }
  /** A card that shows panel data: eyebrow, stamp, fail lines, body. Greyed when any of its panels is not live or failed.
   *  o: {names: [panel], title, label (stamp source), lastLineAt, cls, body, attrs, tag}. */
  function card(state, o) {
    var f = freshOf(state, o.names);
    var tag = o.tag || "section";
    return "<" + tag + ' class="card' + (o.cls ? " " + o.cls : "") + (f.grey || o.unreliable ? " is-grey" : "") + '" data-panels="' + esc(o.names.join(" ")) + '" data-fresh="' + f.state + '"' + (o.unreliable ? ' data-unreliable="1"' : "") + (o.attrs || "") + ">" +
      '<div class="cardhead">' + (o.title ? '<h2 class="eyebrow">' + o.title + "</h2>" : "") + stamp(state, o.names, { label: o.label, lastLineAt: o.lastLineAt }) + "</div>" +
      failLines(state, o.names) + o.body + "</" + tag + ">";
  }

  /** The warning for a pot whose orders the ledger replay could not make sense of (41.5 review): each problem text, escaped,
   *  and the plain statement that the money figures cannot be trusted. who: the track key, or "all". items: [{track, text}]. */
  function problemsBlock(who, items, lead) {
    if (!items || !items.length) return "";
    return '<div class="warn" role="alert" data-problems="' + esc(who) + '"><b>' + esc(lead || "These money figures cannot be trusted") + ".</b> " +
      "The replay of the orders could not make sense of them, so the equity, the P&amp;L and the four parts are not reliable. The replay said:" +
      "<ul>" + items.map(function (i) { return "<li>" + (i.track ? esc(SHORT[i.track] || i.track) + ": " : "") + "<span>" + esc(i.text) + "</span></li>"; }).join("") + "</ul></div>";
  }

  // ---------- shared pieces: a tape row, a ring, a gauge ----------

  var KIND_CLS = { BUY: "BUY", SELL: "SELL", "STOP-OUT": "STOP", STOP: "REST", REFUSED: "REFUSED", OPEN: "BUY", CLOSE: "SELL" };   // a spread order opens or closes a unit: coloured as a buy or a sell
  /** One order or leg on the tape (a page.js tapeRows row). A button with a stable data-event-id (the broker order id),
   *  so the reason sheet can be opened from it later; it does nothing yet. */
  var OFF = { canceled: true, expired: true, rejected: true };   // an order that never traded: drawn faint on the tape
  function tapeRow(r, opts) {
    opts = opts || {};
    var d = r.detail || {}, parts = [];
    if (d.price !== undefined) parts.push(qty(d.qty) + (r.track === "options" ? " contracts @ net " : " @ ") + price(d.price));
    else if (d.stop !== undefined) parts.push("stop " + price(d.stop) + (isNum(d.qty) ? " for " + qty(d.qty) : ""));
    else if (d.limit !== undefined) parts.push("limit " + price(d.limit) + (isNum(d.qty) ? " for " + qty(d.qty) : ""));
    else if (d.notional !== undefined) parts.push(money(d.notional));
    else if (isNum(d.qty)) parts.push(qty(d.qty));
    if (r.pnl !== null && r.pnl !== undefined) parts.push(usd(r.pnl));
    if (r.isLeg) parts.push("bracket leg");
    if (r.status) parts.push(r.status);
    var res = r.result === "won" ? " up" : r.result === "lost" ? " dn" : "";
    var trackWord = SHORT[r.track] || "Unknown";
    // a row is a button that opens the reason sheet only when it is an event (core.events: a fill); an order not filled is a plain row
    var isEvent = r.eventId !== null && r.eventId !== undefined;
    return (isEvent ? '<button type="button" class="tr tap" data-event-id="' + esc(r.eventId) + '" data-event-kind="order" data-track="' + esc(r.track) + '" aria-label="' +
      esc(r.kind + " " + r.symbol + ", " + (stampUtc(r.at) || "time not on record") + ", " + trackWord + ". Open the reason.") + '">' : '<div class="tr' + (OFF[r.status] ? " is-off" : "") + '">') +
      '<span class="t">' + esc(tapeTime(r.at) || NONE) + "</span>" + (r.track === "unknown" ? '<span class="dot unknown" aria-hidden="true"></span>' : dot(r.track)) +
      '<span class="kd ' + (KIND_CLS[r.kind] || "") + res + '">' + esc(r.kind) + "</span>" +
      '<span class="sy"><b>' + esc(r.symbol) + "</b>" + (opts.showTrack ? ' <span class="sub">' + esc(trackWord) + "</span>" : "") + "</span>" +
      '<span class="d">' + esc(parts.join(" · ")) + "</span>" + (isEvent ? "</button>" : "</div>");
  }

  /** A ring: share of a limit used (0..1+), with its words. Fills once on open (the page sets stroke-dashoffset). */
  function ring(label, frac, caption, sm) {
    var p = isNum(frac) ? Math.max(0, frac) : null, shown = p === null ? "?" : Math.round(p * 100) + "%";
    var cls = p === null ? "" : p >= 1 ? " hit" : p >= 0.75 ? " near" : "";
    return '<div class="ring' + (sm ? " sm" : "") + '"><svg viewBox="0 0 84 84" role="img" aria-label="' + esc(label + ": " + (p === null ? NONE : shown + " of the limit")) + '">' +
      '<circle class="bg" cx="42" cy="42" r="34"/><circle class="fg' + cls + '" data-ring="' + (p === null ? 0 : Math.min(1, p).toFixed(4)) + '" cx="42" cy="42" r="34" transform="rotate(-90 42 42)"/>' +
      '<text x="42" y="48" text-anchor="middle">' + esc(shown) + "</text></svg>" + (sm ? "" : "<span>" + esc(label) + '</span><span class="num">' + esc(caption || "") + "</span>") + "</div>";
  }

  function limitWord(unit, v) { return unit === "usd" ? money(v) : unit === "pct" ? share(v, 2) : unit === "count" ? String(Math.round(v)) : String(v); }
  /** A gauge for one limitsView row. The limit comes from limits.json through core.limitsView; nothing is typed here. */
  function gauge(row) {
    var hasV = isNum(row.value), hasL = isNum(row.limit);
    var frac = hasV && hasL && row.limit > 0 ? row.value / row.limit : null;
    var cls = row.status === "breached" ? " hit" : row.status === "near" ? " near" : row.status === "unknown" ? " g-unk" : "";
    var head = hasV ? limitWord(row.unit, row.value) + (hasL ? " of " + limitWord(row.unit, row.limit) : "") : NONE + (hasL ? " (limit " + limitWord(row.unit, row.limit) + ")" : "");
    if (hasV && !hasL && row.status !== "none") head += " (no limit on record)";
    var foot;
    if (row.status === "breached") foot = row.latched ? "latched: stands until cleared" : "at or over the limit";
    else if (row.status === "near") foot = isNum(row.distance) ? "near the limit, " + limitWord(row.unit, row.distance) + " left" : "near the limit";
    else if (row.status === "ok") foot = isNum(row.distance) ? limitWord(row.unit, row.distance) + " left" : NONE;
    else if (row.status === "none") foot = "no daily cap in the config";
    else foot = NONE;
    var extra = [];
    if (row.note) extra.push(row.note);
    if (row.symbol) extra.push(row.symbol);
    if (row.accountWide) extra.push("measured on the whole paper account");
    return '<div class="ck-gauge g' + cls + '" data-limit="' + esc(row.key) + '" data-status="' + esc(row.status) + '"><div class="head"><span>' + esc(row.label) + "</span><b>" + esc(head) + "</b></div>" +
      '<div class="gbar" role="img" aria-label="' + esc(row.label + ": " + head) + '"><span data-w="' + (frac === null ? 0 : Math.min(100, frac * 100).toFixed(2)) + '"></span><em></em></div>' +
      '<div class="foot">' + esc(foot) + (extra.length ? ' <span class="sub">' + esc(extra.join(" · ")) + "</span>" : "") + "</div></div>";
  }

  return {
    tapeRow: tapeRow, ring: ring, gauge: gauge,
    MINUS: MINUS, NONE: NONE, NO_REASON: NO_REASON, noOrderText: noOrderText, TRACKS: TRACKS, NAME: NAME, SHORT: SHORT, SOURCE: SOURCE, ICON: ICON,
    esc: esc, usd: usd, money: money, price: price, qty: qty, pct: pct, share: share, pts: pts, c2: c2,
    hms: hms, timeUtc: timeUtc, stampUtc: stampUtc, tapeTime: tapeTime,
    icon: icon, dot: dot, none: none, recStrings: recStrings, priceOrNone: priceOrNone, signed: signed, plain: plain,
    freshOf: freshOf, stamp: stamp, failLines: failLines, card: card, problemsBlock: problemsBlock
  };
});
