/* View #real (chunk 41.9, A18): each Robinhood account's last copied value, cash and positions with the copy's time
 * (UTC) and age, a clear mark when the copy is 36 hours old or more, a short history of the last copies, and the three
 * empty real-money track slots. It reads state.real (CockpitCore.realView of the /api/real answer, built in page.js
 * assemble), state.raw.real (for the history) and state.panels.real (freshness and error).
 *
 *  - An account shows only "····" and the last four digits it is GIVEN (the `last4` field), never more. A run of five or
 *    more digits inside a label is masked to its last four as well. No account number is ever drawn.
 *  - No rows yet reads "No record yet". A failed read (503 database not bound, 502, 500) greys the panel and names
 *    /api/real; it is never drawn as zeros.
 *  - The three slots hold no number: nothing real-money is live.
 *
 * Pure: render(state, ctx) -> html string. Loads as a classic script (adds itself to CockpitViews) or a Node module.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("../ui.js"));
  else { var v = factory(root.CockpitUI); (root.CockpitViews = root.CockpitViews || {})[v.name] = v; }
})(typeof self !== "undefined" ? self : this, function (ui) {
  "use strict";
  var esc = ui.esc;
  var HISTORY_SHOWN = 8;

  /** "····1234": the four digits given, never more. A missing or short last4 shows only the dots. */
  function tail(a) { var d = String((a && a.last4) === undefined || a.last4 === null ? "" : a.last4).replace(/\D/g, ""); return "····" + d.slice(-4); }
  /** The account's label as text, with any run of five or more digits cut to its last four. */
  function labelOf(a) { var s = a && typeof a.account_label === "string" ? a.account_label : ""; return s.replace(/\d{5,}/g, function (m) { return "····" + m.slice(-4); }) || "Account"; }
  function name(a) { return labelOf(a) + " " + tail(a); }
  function ageText(h) {
    if (h === null || h === undefined || !(h >= 0)) return "age not known";
    if (h < 1) return Math.round(h * 60) + " min";
    return h.toFixed(1) + " h";
  }
  function staleMark(a, hours) {
    return a.stale ? '<span class="kd REFUSED stale" data-stale="1">stale</span> <span class="sub">' + (a.ageHours === null ? "the copy's time cannot be read" : "older than " + esc(hours) + " h") + "</span>" : "";
  }

  function chips(state) {
    var R = state.real, f = ui.freshOf(state, ["real"]), out = '<span class="chip">Robinhood · copied once a day</span>';
    if (f.failed.length && !(R && !R.empty)) out += '<span class="chip" data-real-state="failed">no answer from <code>' + esc(f.failed[0].path) + "</code></span>";
    else if (!R || R.empty) out += '<span class="chip" data-real-state="empty">no copy yet</span>';
    else if (R.anyStale) out += '<span class="chip" data-real-state="stale"><span class="kd REFUSED">stale</span> a copy is ' + esc(R.staleAfterHours) + " h old or more</span>";
    else out += '<span class="chip" data-real-state="fresh">every copy is under ' + esc(R.staleAfterHours) + " h old</span>";
    return out;
  }

  function positions(a) {
    var ps = Array.isArray(a.positions) ? a.positions : [];
    if (!ps.length) return '<p class="sub" data-positions="0">No positions in this copy.</p>';
    return '<ul class="rl" data-positions="' + ps.length + '"><li class="rh"><span>Symbol</span><span>Quantity</span><span>Value</span></li>' + ps.map(function (p) {
      return '<li data-symbol="' + esc(p.symbol) + '"><b>' + esc(p.symbol) + '</b><span class="num">' + esc(ui.qty(p.quantity) === null ? ui.NONE : ui.qty(p.quantity)) + '</span><span class="num">' + esc(ui.money(p.value) === null ? ui.NONE : ui.money(p.value)) + "</span></li>";
    }).join("") + "</ul>";
  }

  function historyOf(state, a) {
    var h = state.raw.real && Array.isArray(state.raw.real.history) ? state.raw.real.history : [];
    var mine = h.filter(function (r) { return r && r.last4 === a.last4; }).sort(function (x, y) { return Date.parse(y.as_of_utc) - Date.parse(x.as_of_utc); });
    if (!mine.length) return "";
    return '<h3 class="eyebrow">Last copies, newest first (times UTC)</h3><ul class="rl rhist" data-history="' + mine.length + '">' + mine.slice(0, HISTORY_SHOWN).map(function (r, i) {
      var older = mine[i + 1];
      var ch = older ? ui.signed(r.total_value - older.total_value) : '<span class="sub">first copy on record</span>';
      return '<li data-copy="' + esc(r.as_of_utc) + '"><span class="sub">' + esc(ui.stampUtc(r.as_of_utc) || ui.NONE) + '</span><span class="num">' + esc(ui.money(r.total_value)) + "</span>" + ch + "</li>";
    }).join("") + "</ul>";
  }

  function account(state, a, hours) {
    var body = '<div class="row"><span class="mid num" data-field="total_value">' + esc(ui.money(a.total_value) === null ? ui.NONE : ui.money(a.total_value)) + "</span> " + staleMark(a, hours) + "</div>" +
      '<div class="sub" data-field="copied">copied <time datetime="' + esc(a.as_of_utc) + '">' + esc(ui.stampUtc(a.as_of_utc) || ui.NONE) + "</time>, " + esc(ageText(a.ageHours)) + " ago</div>" +
      '<ul class="rl rparts"><li data-field="cash"><span class="sub">Cash</span><span class="num">' + esc(ui.money(a.cash)) + "</span></li>" +
      '<li data-field="equity_value"><span class="sub">Equity value</span><span class="num">' + esc(ui.money(a.equity_value)) + "</span></li>" +
      '<li data-field="crypto_value"><span class="sub">Crypto value</span><span class="num">' + esc(ui.money(a.crypto_value)) + "</span></li></ul>" +
      positions(a) + historyOf(state, a);
    return ui.card(state, { names: ["real"], title: esc(name(a)), label: "Real-money copy", cls: "racct" + (a.stale ? " is-stale" : ""), body: body,
      attrs: ' data-account="' + esc(String(a.last4).replace(/\D/g, "").slice(-4)) + '" data-stale="' + (a.stale ? "1" : "0") + '"' });
  }

  function slots(R) {
    return '<section class="grid g3" data-slots="3">' + R.slots.map(function (s) {
      return '<div class="card slot" data-slot="' + esc(s.track) + '"><span class="tname">' + ui.icon(s.track, s.track) + esc(s.name) + '</span><span class="unk">' + ui.icon("lock") + esc(s.label) + '</span><span class="sub">No real money is in this track. Only the owner arms it.</span></div>';
    }).join("") + "</section>";
  }

  function render(state) {
    var R = state.real || { accounts: [], empty: true, anyStale: false, staleAfterHours: 36, slots: [] };
    var cards;
    if (R.empty) cards = ui.card(state, { names: ["real"], title: "Robinhood accounts", label: "Real-money copy", cls: "racct", body: "<p>" + ui.none() + '</p><div class="sub">Shows after the first daily copy</div>' });
    else cards = R.accounts.map(function (a) { return account(state, a, R.staleAfterHours); }).join("");
    return '<section class="hero"><h2 class="vt">' + ui.icon("real") + "Real money</h2><div class=\"chips\">" + chips(state) + "</div></section>" +
      '<section class="grid g2" data-accounts="' + R.accounts.length + '">' + cards + "</section>" + slots(R);
  }

  return { name: "real", hashes: ["real"], tab: "real", title: "Real money", badge: "Real money", render: render,
           helpers: { tail: tail, labelOf: labelOf, name: name, ageText: ageText, staleMark: staleMark } };
});
