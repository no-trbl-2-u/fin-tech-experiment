/* The checks strip, drawn above every view (chunk 41.8, A17): Positions, Money, Ledgers, always in this order, each
 * ok, red, unknown or wait (a fill younger than a few minutes not yet in the ledger), from state.checks (CockpitCore.reconcile, built once in page.js assemble).
 *
 *  - ok: the check ran and every difference is zero (money: within the cent-rounding allowance of core.js, still shown). red: some difference is not zero (each is listed, signed, with its unit).
 *    unknown: an input is missing or failed, so the check could not run. Unknown is NOT green and NOT red: it says what is missing.
 *  - A difference is ours minus the broker's (tracks - broker, pots - account, ledger - broker); the sign is always printed,
 *    minus as U+2212. The strip is compact when all three are ok; a <details> holds the rows, the sums and the age of
 *    every input, and is open when a check is red or unknown.
 *  - Each check reads several panels: the oldest decides its freshness, and a failed read names its route.
 *
 * Pure: render(state, ctx) -> html string. Loads as a classic script (adds itself to CockpitViews) or a Node module.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("../ui.js"));
  else { var v = factory(root.CockpitUI); (root.CockpitViews = root.CockpitViews || {})[v.name] = v; }
})(typeof self !== "undefined" ? self : this, function (ui) {
  "use strict";
  var esc = ui.esc, MINUS = ui.MINUS;
  var KEYS = ["positions", "money", "ledgers"];
  var LABEL = { positions: "Positions", money: "Money", ledgers: "Ledgers" };
  // The panels each check is worked out from (the oldest decides its freshness).
  var INPUTS = {
    positions: ["live", "orders", "fees", "ledger-etf", "ledger-stock", "ledger-crypto", "ledger-options"],
    money: ["live", "orders", "fees", "bars", "account-history", "ledger-etf", "ledger-stock", "ledger-crypto", "ledger-options"],
    ledgers: ["orders", "ledger-etf", "ledger-stock", "ledger-crypto", "ledger-options"]
  };
  var WORD = { ok: "pass", red: "fail", unknown: "no data", wait: "waiting" };
  var KIND = {
    broker_only: "the broker holds it, no track does", tracks_only: "the tracks hold it, the broker does not", quantity: "the quantities differ",
    money: "the pots' P&L and the account's P&L differ", unplaced_order: "a filled order no track owns",
    missing_in_ledger: "a broker fill with no ledger fill, though the ledger has later lines", behind: "broker fills newer than the ledger's last line",
    missing_at_broker: "a ledger fill the broker does not have", ledger_duplicate: "a second ledger fill for one order", mismatch: "the ledger's fill differs from the broker's"
  };

  function signWord(v) { return v < 0 ? MINUS : "+"; }
  /** A signed value with its unit: +0.5 qty, −$4.75, −1 fill. Zero prints +. */
  function valueText(v, unit) {
    if (typeof v !== "number" || !isFinite(v)) return ui.NONE;
    if (unit === "usd") return ui.usd(v);
    var a = Math.abs(v);
    if (unit === "fills") return signWord(v) + a + (a === 1 ? " fill" : " fills");
    return signWord(v) + ui.qty(a) + " qty";
  }
  function sgn(v, unit, cls) {
    var z = typeof v === "number" && Math.abs(v) < (unit === "usd" ? 0.005 : 1e-8);
    var c = cls === undefined ? (z ? "" : "dn") : cls;
    return '<b class="num' + (c ? " " + c : "") + '" data-value="' + esc(v) + '" data-unit="' + esc(unit) + '">' + esc(valueText(v, unit)) + "</b>";
  }
  function trackName(t) { return ui.SHORT[t] || t; }
  function sideWord(s) { return s ? String(s).toUpperCase() : ""; }

  function ageWord(sec) {
    if (!(sec >= 0)) return "0 s";
    if (sec < 120) return Math.round(sec) + " s";
    if (sec < 7200) return Math.round(sec / 60) + " min";
    return (sec / 3600).toFixed(1) + " h";
  }

  // ---------- the inputs of a check and their ages ----------
  function inputs(state, names) {
    var f = ui.freshOf(state, names), now = state.now;
    var rows = f.parts.map(function (p) {
      var st = p.error ? "failed" : p.freshness || "dead", when = p.fetchedAt === null || p.fetchedAt === undefined ? null : p.fetchedAt;
      var text = when === null ? "not read yet" : "fetched " + ui.timeUtc(when) + ", " + ageWord((now - when) / 1000) + " ago";
      return '<li data-input="' + esc(p.name) + '" data-fresh="' + esc(st) + '"><code>' + esc(p.path) + "</code> " + esc(text) + ", <b>" + esc(st === "failed" ? "no answer" : st) + "</b>" +
        (p.error ? " (" + esc(p.error.message || p.error.kind || "failed") + ")" : "") + "</li>";
    }).join("");
    var oldest = f.fetchedAt === null ? "no input read yet" : "oldest input fetched " + ui.stampUtc(f.fetchedAt) + ", " + ageWord((now - f.fetchedAt) / 1000) + " ago";
    return '<div class="chkin" data-fresh="' + f.state + '"><p class="sub">Inputs, the oldest decides: ' + esc(oldest) + ", " + esc(f.state === "failed" ? "a read failed" : f.state) + ".</p><ul>" + rows + "</ul></div>";
  }

  // What is missing, by name, for an unknown check: the failed or unread routes, then the reasons core gives.
  function missing(state, key, c) {
    var out = [];
    INPUTS[key].forEach(function (nm) {
      var p = state.panels[nm];
      if (!p) { out.push("/api/" + nm + " is not on the page"); return; }
      if (p.error && !p.hasData) out.push(p.path + " answered: " + (p.error.message || p.error.kind || "failed"));
      else if (!p.hasData) out.push(p.path + " has not been read yet");
    });
    if (key === "money") {
      var h = state.raw.accountHistory;
      if (h && !(typeof h.base_value === "number" && isFinite(h.base_value))) out.push("/api/account-history has no base_value, so the account's base is not known");
    }
    (c.reasons || []).forEach(function (r) { out.push(r); });
    return out;
  }

  // ---------- one difference, in words ----------
  function diffLine(d) {
    var what = KIND[d.kind] || d.kind, txt;
    switch (d.kind) {
      case "broker_only": case "tracks_only": case "quantity":
        txt = "<b>" + esc(d.symbol) + "</b> tracks " + esc(ui.qty(d.trackSum)) + ", broker " + esc(ui.qty(d.broker)); break;
      case "money":
        txt = "pots' P&amp;L " + esc(ui.usd(d.potsPnl)) + " against the account's " + esc(ui.usd(d.accountPnl)); break;
      case "unplaced_order":
        txt = "<b>" + esc(d.symbol) + "</b> " + esc(sideWord(d.side)) + ", order <code>" + esc(d.id) + "</code>, client_order_id <code>" + esc(d.clientOrderId === null || d.clientOrderId === undefined ? ui.NONE : d.clientOrderId) + "</code>"; break;
      case "behind":
        txt = esc(trackName(d.track)) + ": " + esc(ui.usd(d.usd)) + " of fills since " + esc(ui.stampUtc(d.since)); break;
      case "mismatch":
        txt = esc(trackName(d.track)) + " <b>" + esc(d.symbol) + "</b> order <code>" + esc(d.orderId) + "</code>: ledger " + esc(ui.qty(d.ledger.qty)) + " at " + esc(ui.price(d.ledger.price)) +
          ", broker " + esc(ui.qty(d.broker.qty)) + " at " + esc(ui.price(d.broker.price)); break;
      default:
        txt = esc(trackName(d.track)) + " <b>" + esc(d.symbol || "") + "</b> " + esc(sideWord(d.side)) + " order <code>" + esc(d.orderId) + "</code>" + (d.usd !== undefined ? " (" + esc(ui.usd(d.usd)) + ")" : "");
    }
    return '<li class="chkdiff" data-diff="' + esc(d.kind) + '">' + sgn(d.value, d.unit) + ' <span class="sub">' + esc(what) + ":</span> " + txt + "</li>";
  }
  function diffList(c) {
    return c.differences.length ? '<ul class="chkdiffs">' + c.differences.map(diffLine).join("") + "</ul>" : "";
  }

  // ---------- the body of each check ----------
  function positionsBody(c) {
    if (!c.rows) return "";
    if (!c.rows.length) return c.status === "unknown" ? "" : '<p class="sub">The broker and the four pots are flat: no position on either side.</p>';
    return '<ul class="chkrows">' + c.rows.map(function (r) {
      var by = ["etf", "stock", "crypto", "options"].filter(function (t) { return r.tracks[t]; }).map(function (t) { return trackName(t) + " " + ui.qty(r.tracks[t]); }).join(", ");
      return '<li data-symbol="' + esc(r.symbol) + '" data-ok="' + (r.ok ? "1" : "0") + '"><b>' + esc(r.symbol) + '</b> <span class="sub">tracks</span> ' + esc(ui.qty(r.trackSum)) + (by ? ' <span class="sub">(' + esc(by) + ")</span>" : "") +
        ' <span class="sub">broker</span> ' + esc(ui.qty(r.broker)) + ' <span class="sub">difference</span> ' + sgn(r.diff, "qty", r.ok ? "" : "dn") + "</li>";
    }).join("") + "</ul>";
  }

  function moneyBody(c) {
    if (c.potsPnl === null || c.potsPnl === undefined) return "";
    var per = ["etf", "stock", "crypto", "options"].map(function (t) { return trackName(t) + " " + ui.usd(c.perTrack[t]); }).join(", ");
    return '<ul class="chkrows"><li data-row="pots"><span class="sub">pots sum</span> <b class="num">' + esc(ui.usd(c.potsPnl)) + '</b> <span class="sub">(' + esc(per) + ")</span></li>" +
      '<li data-row="account"><span class="sub">account P&amp;L</span> <b class="num">' + esc(ui.usd(c.accountPnl)) + '</b> <span class="sub">(equity ' + esc(ui.money(c.accountEquity)) + " less base " + esc(ui.money(c.accountBaseUsd)) + ")</span></li>" +
      '<li data-row="difference"><span class="sub">difference, pots less account</span> ' + sgn(c.diff, "usd", Math.abs(c.diff) <= c.tolerance ? "" : "dn") +
      ' <span class="sub">allowance for cent rounding ' + esc(ui.money(c.tolerance)) + "</span></li></ul>";
  }
  function unplacedBody(c) {
    if (!c.unplaced || !c.unplaced.length) return "";
    return '<p class="sub">Filled orders no track owns (in no pot), with their signed size:</p><ul class="chkrows">' + c.unplaced.map(function (u) {
      return '<li data-unplaced="' + esc(u.id) + '"><b>' + esc(u.symbol) + "</b> " + esc(sideWord(u.side)) + " " + esc(ui.qty(u.qty)) + " at " + esc(ui.price(u.price)) + ", " + esc(ui.stampUtc(u.filledAt) || ui.NONE) +
        ', client_order_id <code>' + esc(u.clientOrderId === null || u.clientOrderId === undefined ? ui.NONE : u.clientOrderId) + "</code> " + sgn(u.usd, "usd", "") + "</li>";
    }).join("") + "</ul>";
  }

  function ledgersBody(c) {
    return '<ul class="chkrows">' + (c.rows || []).map(function (r) {
      if (r.status === "unknown") return '<li data-track="' + esc(r.track) + '" data-status="unknown"><b>' + esc(trackName(r.track)) + '</b> <span class="sub">' + esc(r.reason) + "</span></li>";
      var s = '<li data-track="' + esc(r.track) + '" data-status="' + esc(r.status) + '"><b>' + esc(trackName(r.track)) + '</b> <span class="sub">ledger</span> ' + esc(r.ledgerCount) + " fills, " + esc(ui.money(r.ledgerUsd)) +
        ' <span class="sub">broker</span> ' + esc(r.brokerCount) + " fills, " + esc(ui.money(r.brokerUsd)) +
        ' <span class="sub">difference</span> ' + sgn(r.countDiff, "fills", r.countDiff === 0 ? "" : "dn") + ", " + sgn(r.usdDiff, "usd", r.usdDiff === 0 ? "" : "dn");
      if (r.behind) s += '<div class="chkbehind" data-behind="' + esc(r.track) + '">behind by ' + esc(r.behind.count) + (r.behind.count === 1 ? " fill" : " fills") + " since " + esc(ui.stampUtc(r.behind.since)) +
        ' <span class="sub">(' + esc(ui.usd(-r.behind.usd)) + "; the ledger's last line " + esc(ui.stampUtc(r.behind.ledgerLastLine) || ui.NONE) + ")</span></div>";
      if (r.waiting) s += '<div class="chkwait" data-waiting="' + esc(r.track) + '">waiting for ' + esc(r.waiting.count) + (r.waiting.count === 1 ? " fill" : " fills") + " from " + esc(ui.stampUtc(r.waiting.since)) +
        ' <span class="sub">(' + esc(ui.usd(r.waiting.usd)) + (r.waiting.why === "daily_run" ? "; the daily run writes a fill at its next run, not when the order fills" : "; the page reads the ledger through GitHub, a few minutes behind") +
        ". Red if still missing at " + esc(ui.stampUtc(r.waiting.until)) + ")</span></div>";
      if (r.engineReconcile) {
        var e = r.engineReconcile;
        s += '<div class="chkengine" data-engine-reconcile="' + esc(r.track) + '"><span class="sub">The ledger\'s own reconcile record (' + esc(ui.stampUtc(e.ts) || ui.NONE) + "), the engine's statement, not this page's check:</span> " +
          "<b>" + (e.ok ? "ok" : "not ok") + "</b>" + (e.reasons && e.reasons.length ? ' <span class="sub">' + esc(e.reasons.join("; ")) + "</span>" : "") + "</div>";
      }
      return s + "</li>";
    }).join("") + "</ul>";
  }

  var HEAD = {
    positions: "Positions: the four pots' holdings against the broker's (tracks less broker)",
    money: "Money: the pots' P&L added up against the account's (pots less account)",
    ledgers: "Ledgers: each track's ledger fills against the broker's fills (ledger less broker)"
  };

  function section(state, key, c) {
    var body = "";
    if (c.status === "unknown") {
      body += '<div class="chkmiss" role="status"><p><b>No data:</b> this check could not run, so it is neither passed nor failed. Missing:</p><ul>' +
        missing(state, key, c).map(function (m) { return "<li>" + esc(m) + "</li>"; }).join("") + "</ul></div>";
    }
    body += diffList(c);
    if (key === "positions") body += positionsBody(c);
    else if (key === "money") body += moneyBody(c) + unplacedBody(c);
    else body += ledgersBody(c);
    return '<section class="chkd ' + esc(c.status) + '" data-check-detail="' + key + '" data-status="' + esc(c.status) + '"><h3 class="eyebrow">' + esc(HEAD[key]) + "</h3>" + body + inputs(state, INPUTS[key]) + "</section>";
  }

  // ---------- the pill ----------
  function pill(state, key, c) {
    var f = ui.freshOf(state, INPUTS[key]);
    var icon = c.status === "ok" ? ui.ICON.ok : c.status === "red" ? ui.ICON.no : c.status === "wait" ? ui.ICON.wait : ui.ICON.skip;
    var cls = c.status === "ok" ? "ok" : c.status === "red" ? "red" : c.status === "wait" ? "wait" : "none";
    var sub = WORD[c.status];
    if (c.status === "red") {
      var first = c.differences.slice(0, 2).map(function (d) { return valueText(d.value, d.unit) + (d.symbol ? " " + d.symbol : ""); });
      sub += ": " + first.join(", ") + (c.differences.length > 2 ? " and " + (c.differences.length - 2) + " more" : "");
    } else if (c.status === "wait") {
      var w = c.waiting.reduce(function (a, x) { return a + x.count; }, 0);
      sub += ": " + w + (w === 1 ? " new fill" : " new fills") + " not in the ledger yet";
    } else if (c.status === "unknown") {
      sub += ": " + (missing(state, key, c)[0] || "an input is missing");
    } else if (f.state !== "live") sub += ", an input is " + (f.state === "failed" ? "not answering" : f.state);
    return '<span class="chk ' + cls + (f.grey && c.status === "ok" ? " is-grey" : "") + '" data-check="' + key + '" data-status="' + esc(c.status) + '" data-fresh="' + f.state + '" title="' + esc(HEAD[key]) + '">' +
      '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + icon + '"/></svg>' + LABEL[key] + ' <span class="sub">' + esc(sub) + "</span></span>";
  }

  function placeholder() {
    return KEYS.map(function (k) {
      return '<span class="chk none" data-check="' + k + '" data-status="unknown"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + ui.ICON.skip + '"/></svg>' + LABEL[k] + ' <span class="sub">' + esc(ui.NONE) + "</span></span>";
    }).join("");
  }

  function render(state) {
    var R = state && state.checks;
    if (!R || !R.byKey) return placeholder();
    var pills = KEYS.map(function (k) { return pill(state, k, R.byKey[k]); }).join("");
    var red = KEYS.filter(function (k) { return R.byKey[k].status === "red"; }).length;
    var unk = KEYS.filter(function (k) { return R.byKey[k].status === "unknown"; }).length;
    var wait = KEYS.filter(function (k) { return R.byKey[k].status === "wait"; }).length;
    var sum = R.status === "ok" ? "All three checks pass: the sums and the age of each input" :
      [red ? red + (red === 1 ? " check fails" : " checks fail") : "", unk ? unk + " without data" : "", wait ? wait + " waiting for the ledger" : ""].filter(Boolean).join(", ") + ": what differs, and the age of each input";
    return pills + '<details class="chkmore" data-status="' + R.status + '"' + (R.status === "ok" || R.status === "wait" ? "" : " open") + "><summary>" + esc(sum) + "</summary>" +
      '<div class="chkbody">' + KEYS.map(function (k) { return section(state, k, R.byKey[k]); }).join("") + "</div></details>";
  }
  return { name: "checks-strip", render: render, valueText: valueText };
});
