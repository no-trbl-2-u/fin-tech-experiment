/* The reason sheet (spec 41, chunk 41.?why, A?why): why one event happened, from what the three ledgers and the broker hold today.
 * It opens from a chart mark, a tape row or a decision card: they all carry data-event-id = the id of an event of core.events.
 *
 *   CockpitViews.why.render(state, {id, kind, track}) -> html of the dialog #why (page.js puts it there and opens it).
 *
 * WHAT IT SHOWS, for one event: who asked (the daily loop's rule with its rule line, or the agent with the decision's `reason` and
 * `inputs` as recorded, or the order set at entry, or what the id of the order says), what the governor said (allowed when the
 * ledger holds the order line, refused with the refusal's `codes` and `reasons`), what the broker did (state, quantity and price,
 * the time, the leg that filled), the realized result of a closing fill, and earlier / later buttons through the track's events
 * of that UTC day.
 *
 * WHAT IT NEVER DOES. The page writes no reason. Every piece of reason text (the decision's reason, each input, each code, each
 * reason sentence, the rule line's words) is one record string in its own element marked `data-from-record`, so a test can check
 * that the sheet shows nothing the records do not hold. Where a record holds no reason the sheet says "No reason on record". A
 * crypto stop fill and an end-of-day flatten carry only an id suffix: the sheet shows the id and says what the suffix is. There is
 * no over-limit bar, because a refusal written before spec 42 holds the limit, the value and the order's size only inside its sentences (shown whole);
 * one that carries `facts` and `order_size` shows them, each as a record string; no limit is recomputed from limits.json and no number is read out of a sentence.
 *
 * Pure: a function of the state. Loads as a classic script (adds itself to CockpitViews) or as a Node module.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory(require("../ui.js"));
  else { var v = factory(root.CockpitUI); (root.CockpitViews = root.CockpitViews || {})[v.name] = v; }
})(typeof self !== "undefined" ? self : this, function (ui) {
  "use strict";

  var esc = ui.esc, TRACKS = ["etf", "stock", "crypto"];
  var KIND_WORD = { buy: "Buy", sell: "Sell", stop_out: "Stop-out", refusal: "Refused", note: "Note", decision: "Decision" };
  var KD = { buy: "BUY", sell: "SELL", stop_out: "STOP", refusal: "REFUSED", note: "NOTE", decision: "NOTE" };
  // what an order id says by its shape, in fixed words (an id is all the record holds for these)
  var SUFFIX_WORD = { stop: "The id ends in -stop: the resting stop of its entry", flatten: "The id carries -f-: the end-of-day flatten", sell: "The id carries -sell-: a sell by the session" };
  function isNum(x) { return typeof x === "number" && x === x && isFinite(x); }
  function num(x) { return x === null || x === undefined || x === "" ? NaN : Number(x); }
  function str(x) { return typeof x === "string" && x.trim() ? x : null; }
  /** An element that holds exactly one record string, verbatim. */
  function rec(text, tag, cls) { tag = tag || "span"; return "<" + tag + (cls ? ' class="' + cls + '"' : "") + " data-from-record>" + esc(text) + "</" + tag + ">"; }
  /** A labelled figure whose value is one record string (a number is shown as its own text, as the record holds it). */
  function recFact(label, v, labelIsRecord) { return v === null || v === undefined || v === "" ? "" : "<div>" + (labelIsRecord ? rec(String(label), "span", "sub") : '<span class="sub">' + esc(label) + "</span>") + rec(String(v), "b") + "</div>"; }
  function recFacts(list) { var h = list.map(function (x) { return recFact(x[0], x[1], x[2]); }).join(""); return h ? '<div class="facts">' + h + "</div>" : ""; }
  function chainLi(cls, label, value) { return '<li class="' + cls + '"><span class="cv"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + ui.ICON[cls === "ok" ? "ok" : cls === "no" ? "no" : "skip"] + '"/></svg></span><span class="sub">' + esc(label) + "</span><b>" + esc(value) + "</b></li>"; }

  // ---------- finding the event ----------

  /** {e, T, track, list, i} for an event id (the track hint is tried first), or null. `list` = the track's events of that UTC day. */
  function find(state, id, track) {
    var order = track && TRACKS.indexOf(track) >= 0 ? [track].concat(TRACKS.filter(function (t) { return t !== track; })) : TRACKS;
    for (var k = 0; k < order.length; k++) {
      var T = state.tracks && state.tracks[order[k]];
      if (!T || !T.events) continue;
      for (var i = 0; i < T.events.length; i++) {
        var e = T.events[i];
        if (e.id === id) {
          var day = e.at ? e.at.slice(0, 10) : null, list = T.events.filter(function (x) { return x.at && x.at.slice(0, 10) === day; });
          return { e: e, T: T, track: order[k], list: list, i: list.indexOf(e) };
        }
      }
    }
    return null;
  }

  // ---------- the parts ----------

  function decisionOf(e) {
    var d = e.records.decision;
    if (!d) return null;
    var p = d.payload || {}, dd = p.decision || {}, io = p.intended_orders && p.intended_orders[0] || {};
    return { p: p, dd: dd, io: io, rule: !!p.strategy, reason: str(dd.reason) || str(p.reason), inputs: Array.isArray(dd.inputs) ? dd.inputs : [],
             entry: num(dd.entry !== undefined ? dd.entry : io.est_price), stop: num(dd.stop), target: num(dd.target) };
  }

  function inputsHtml(inputs) {
    if (!inputs.length) return "";
    return '<ul class="inputs">' + inputs.map(function (x) {
      x = x || {};
      return "<li>" + [x.kind, x.ref, x.time].filter(function (v) { return str(v); }).map(function (v) { return rec(v); }).join(" ") + "</li>";
    }).join("") + "</ul>";
  }

  /** The numbers a refusal measured (spec 42 `facts`) and the order's size (`order_size`), each shown only when the record holds it. */
  function refusalFacts(p) {
    var h = "";
    (Array.isArray(p && p.facts) ? p.facts : []).forEach(function (f) {
      if (!f || typeof f !== "object") return;
      h += '<h4 class="eyebrow">What the governor measured</h4>' + recFacts([["Check", f.code], ["Rule", f.rule], ["Limit", f.limit], ["Cap", f.cap], ["Measured", f.measured], ["Unit", f.unit]]);
    });
    var o = p && p.order_size;
    if (o && typeof o === "object") h += '<h4 class="eyebrow">The order’s size</h4>' + recFacts([["Symbol", o.symbol], ["Side", o.side], ["Quantity", o.qty], ["Price", o.est_price], ["Notional (USD)", o.notional_usd]]);
    return h;
  }

  /** The ETF rule's inputs (spec 42 `inputs` on the decision payload): the numbers its weight was made from. */
  function etfInputs(p) {
    var list = Array.isArray(p && p.inputs) ? p.inputs : [], h = "";
    list.forEach(function (x) {
      if (!x || typeof x !== "object") return;
      var sc = Object.keys(x).filter(function (k) { return x[k] !== null && typeof x[k] !== "object"; }).map(function (k) { return [k, x[k], true]; });   // rule, as_of, window, weight: the record's own keys
      var m = x.measured && typeof x.measured === "object" ? Object.keys(x.measured).map(function (k) { return [k, x.measured[k], true]; }) : [];
      var st = Array.isArray(x.steps) ? x.steps.map(function (t) { return t && typeof t === "object" ? [t.name, t.value, true] : null; }).filter(Boolean) : [];
      h += '<h4 class="eyebrow">What the weight was made from</h4>' + recFacts(sc.concat(m, st));
    });
    return h;
  }

  /** The exit's own `why` (spec 42, on the `order` ledger record of a sell): null when absent or without a rule. */
  function exitWhy(e) {
    var o = e.records.exitOrder, w = o && o.payload && o.payload.why;
    return w && typeof w === "object" && str(w.rule) ? w : null;
  }

  function bigLine(e) {
    var p = e.records.refusal && e.records.refusal.payload, n = e.records.note && e.records.note.payload;
    if (e.kind === "refusal") return esc(((p && p.command ? p.command.charAt(0).toUpperCase() + p.command.slice(1) + " " : "") + (e.symbol || "")).trim() || ui.NONE);
    if (e.hold) { var hp = n || {}; return esc("Hold " + (hp.qty_held !== undefined && hp.qty_held !== null ? String(hp.qty_held) + " " : "") + (e.symbol || "")).trim(); }
    if (e.kind === "note") return esc("Sell " + (isNum(num(n && n.qty)) ? ui.qty(num(n.qty)) + " " : "") + (e.symbol || "")) + (isNum(e.price) ? " @ " + esc(ui.price(e.price)) : "");
    if (e.noOrder) return esc("No trade: " + (e.symbol || ""));
    if (e.kind === "decision") return esc((e.side === "sell" ? "Sell " : "Buy ") + (e.symbol || "") + (isNum(e.qty) ? " · " + ui.qty(e.qty) : ""));
    return esc(ui.qty(e.qty)) + " @ " + esc(ui.price(e.price)) + (isNum(e.pnl) ? ' <span class="num" data-sign="' + (e.pnl < 0 ? "dn" : e.pnl > 0 ? "up" : "zero") + '">' + (e.pnl === 0 ? "" : '<span class="arr" aria-hidden="true">' + (e.pnl > 0 ? "↑" : "↓") + "</span>") + esc(ui.usd(e.pnl)) + "</span>" : "");
  }

  /** Who asked, what the governor said, what the broker did: three list items. */
  function chain(e, D) {
    var order = e.records.order, isExit = (e.kind === "sell" || e.kind === "stop_out"), who;
    var atEntry = isExit && (e.leg === "stop_loss" || e.leg === "take_profit" || e.suffix === "stop");
    var refD = e.records.refusal && e.records.refusal.payload && e.records.refusal.payload.decision;
    if (e.kind === "refusal") who = refD ? ["ok", "Asked by", "Agent"] : ["skip", "Asked by", ui.NONE];
    else if (e.kind === "note") who = ["ok", "Asked by", "Agent"];
    else if (atEntry) who = ["ok", "Set at entry", e.leg === "take_profit" ? "Target" : "Stop"];
    else if (isExit && e.suffix === "flatten") who = ["ok", "Asked by", "Flatten"];
    else if (D) who = ["ok", "Asked by", D.rule ? "Rule" : "Agent"];
    else who = ["skip", "Asked by", ui.NONE];
    var gov;
    if (e.kind === "refusal") gov = ["no", "Governor", "Refused"];
    else if (e.records.ledgerOrder && !atEntry) gov = ["ok", "Governor", "Allowed"];
    else gov = ["skip", "Governor", ui.NONE];
    var br;
    if (e.kind === "refusal") br = ["skip", "Broker", "Not sent"];
    else if (order) br = [order.status === "filled" || order.status === "partially_filled" ? "ok" : "skip", "Broker", order.status === "filled" ? (e.side === "sell" ? "Sold" : "Filled") : String(order.status || ui.NONE)];
    else if (e.from === "ledger" && e.records.fill) br = ["ok", "Broker", "Filled"];
    else br = ["skip", "Broker", e.kind === "note" ? "No order on record" : "Not sent"];
    return [who, gov, br].map(function (c) { return chainLi(c[0], c[1], c[2]); }).join("");
  }

  function fact(label, value) { return value === null || value === undefined ? "" : '<div><span class="sub">' + esc(label) + "</span><b>" + esc(value) + "</b></div>"; }
  function facts(list) { var h = list.map(function (x) { return fact(x[0], x[1]); }).join(""); return h ? '<div class="facts">' + h + "</div>" : ""; }
  function levelFacts(track, entry, stop, target) {
    var f = [];
    if (isNum(entry) && entry > 0) f.push(["Entry", ui.price(entry)]);
    if (isNum(stop) && stop > 0) f.push(["Stop", ui.price(stop)]);
    if (track === "crypto") f.push(["Target", "No target: the agent sells"]);
    else if (isNum(target) && target > 0) f.push(["Target", ui.price(target)]);
    return f;
  }

  function reasonCard(e, D) {
    var p = e.records.refusal && e.records.refusal.payload, n = e.records.note && e.records.note.payload, body = "", src, f = [];
    if (e.kind === "refusal") {
      src = "Governor";
      var codes = ui.recStrings(p && p.codes), reasons = ui.recStrings(p && p.reasons), dd = p && p.decision || {};
      body += '<div class="codes">' + (codes.length ? codes.map(function (c) { return rec(c, "code"); }).join(" ") : "<span>" + esc(ui.NONE) + "</span>") + "</div>";
      body += reasons.length ? reasons.map(function (r) { return rec(r, "p"); }).join("") : "<p>" + esc(ui.NO_REASON) + "</p>";
      body += '<h4 class="eyebrow">The decision that was refused</h4>' + (str(dd.reason) ? rec(dd.reason, "p") : "<p>" + esc(ui.NO_REASON) + "</p>") + inputsHtml(Array.isArray(dd.inputs) ? dd.inputs : []);
      var rf = refusalFacts(p);
      body += rf || '<p class="sub">The refusal holds its limit, the value and the order’s size only inside the sentences above, not as fields.</p>';
      f = levelFacts(e.track, num(dd.entry), num(dd.stop), num(dd.target));
    } else if (e.kind === "note") {
      src = "Agent";
      body += str(n && n.reason) ? rec(n.reason, "p") : "<p>" + esc(ui.NO_REASON) + "</p>";
      if (e.hold) {
        body += inputsHtml(Array.isArray(n && n.inputs) ? n.inputs : []);
        f = null; body += recFacts([["Held", n && n.qty_held], ["Logged at", n && n.at]]);
      } else if (n) {
        if (num(n.price) > 0) f.push(["Price", ui.price(num(n.price))]);
        if (num(n.target) > 0 && e.track !== "crypto") f.push(["Target", ui.price(num(n.target))]);
        if (num(n.qty) > 0) f.push(["Quantity", ui.qty(num(n.qty))]);
      }
    } else if ((e.kind === "buy" || e.kind === "decision") && D) {
      src = D.rule ? "Rule" : "Agent";
      if (D.rule) {
        body += "<p>" + esc(ui.NO_REASON) + "</p>";   // the daily decision line carries no reason, only its rule
        body += '<code class="rule">' + rec(D.p.strategy) + (D.p.targets ? " " + Object.keys(D.p.targets).map(function (k) { return rec(k); }).join(" ") : "") + "</code>";
        var tg = D.p.targets || {}, k0 = Object.keys(tg)[0];
        if (k0 !== undefined && isNum(num(tg[k0]))) f.push(["Target weight", ui.share(num(tg[k0]) * 100, 0)]);
        if (isNum(D.entry) && D.entry > 0) f.push(["Planned price", ui.price(D.entry)]);
        body += etfInputs(D.p);
      } else {
        body += D.reason ? rec(D.reason, "p") : "<p>" + esc(ui.NO_REASON) + "</p>";
        body += inputsHtml(D.inputs);
        f = levelFacts(e.track, D.entry, D.stop, D.target);
      }
    } else {
      // a sell or a stop-out: the fill carries no reason of its own. A stop or target leg, a crypto `-stop` order and a
      // flatten say only what their id or leg says.
      src = e.leg === "stop_loss" || e.leg === "take_profit" ? "Set at entry" : "Exit";
      var xw = exitWhy(e);
      if (xw) body += rec(xw.rule, "p") + recFacts([["Exit kind", xw.kind], ["At", xw.at], ["Stop price", xw.stop_price], ["Parent order", xw.parent_client_order_id], ["Written by", xw.source]]);
      else body += "<p>" + esc(ui.NO_REASON) + "</p>";
      if (e.suffix && SUFFIX_WORD[e.suffix]) body += '<p class="sub">' + esc(SUFFIX_WORD[e.suffix]) + "</p>";
      if (e.leg) body += '<p class="sub">Leg that filled: <code>' + esc(e.leg) + "</code></p>";
      if (e.clientOrderId) body += '<p class="sub">client_order_id <code>' + esc(e.clientOrderId) + "</code></p>";
      if (D && !D.rule) f = levelFacts(e.track, NaN, D.stop, D.target);
      if (isNum(e.price)) f.push(["Out", ui.price(e.price)]);
      if (isNum(e.pnl)) f.push(["Result", ui.usd(e.pnl)]);
    }
    return '<section class="card wcard"><h3 class="eyebrow">Why · ' + esc(src) + "</h3>" + body + (f ? facts(f) : "") + "</section>";
  }

  function brokerCard(e) {
    var o = e.records.order, parent = e.records.parentOrder, lf = e.records.fill && e.records.fill.payload, rows = [];
    if (e.kind === "refusal") return '<section class="card wcard"><h3 class="eyebrow">Broker</h3><p>Not sent: the governor refused it.</p></section>';
    function row(k, v) { if (v !== null && v !== undefined && v !== "") rows.push('<div class="row"><span class="sub">' + esc(k) + "</span><b>" + esc(v) + "</b></div>"); }
    if (o) {
      row("Order state", o.status);
      if (num(o.filled_qty) > 0) row("Filled", ui.qty(num(o.filled_qty)) + " @ " + ui.price(num(o.filled_avg_price)));
      row("At", ui.stampUtc(o.filled_at));
      row("Order type", o.type || o.order_type);
      row("Order id", o.id);
      if (parent) row("Parent order", parent.id);
    } else if (lf) {
      row("Ledger fill", ui.qty(num(lf.qty)) + " @ " + ui.price(num(lf.price)));
      row("At", ui.stampUtc(lf.filled_at || (e.records.fill && e.records.fill.ts_utc)));
      row("Order id", lf.order_id);
    } else rows.push('<div class="row"><span class="sub">Order</span><b>' + esc(e.kind === "note" ? "No order on record" : e.noOrder ? ui.noOrderText(e.noOrder) : ui.NONE) + "</b></div>");
    if (e.leg) row("Leg that filled", e.leg);
    if (e.clientOrderId) row("client_order_id", e.clientOrderId);
    return '<section class="card wcard"><h3 class="eyebrow">Broker</h3>' + rows.join("") + "</section>";
  }

  // ---------- the loop's own line (the daily loop card) ----------

  function closeBtn() { return '<button type="button" class="wx tap" data-close aria-label="Close">' + ui.icon("no") + "</button>"; }
  function stampLine(state, names, label) { return '<p class="sub wstamp">' + ui.stamp(state, names, { label: label }) + "</p>"; }

  function loopSheet(state, id) {
    var lines = state.raw && state.raw.loopDecisions || [], x = null;
    lines.forEach(function (l) { if ("loop-" + (l.date || "") + "-" + (l.attempt_count === undefined ? "" : l.attempt_count) === id) x = l; });
    if (!x) return null;
    var side = function (r) { return r && typeof r === "object" ? Object.keys(r).map(function (k) { return rec(k) + " " + rec(String(r[k])); }).join(", ") : esc(ui.NONE); };
    return '<div class="wh"><span class="dot etf" aria-hidden="true"></span><span class="kd NOTE">LOOP</span><b class="sym">' + esc(x.date || ui.NONE) + '</b><span class="sub">UTC day</span>' + closeBtn() + "</div>" +
      '<div class="wbig" id="whyT">' + (str(x.action) ? rec(x.action) : esc(ui.NONE)) + "</div>" +
      '<section class="card wcard"><h3 class="eyebrow">Why · Daily loop</h3>' + (str(x.reason) ? rec(x.reason, "p") : "<p>" + esc(ui.NO_REASON) + "</p>") +
      '<div class="row"><span class="sub">Rule before</span><code class="rule">' + side(x.rule_before) + '</code></div><div class="row"><span class="sub">Rule after</span><code class="rule">' + side(x.rule_after) + "</code></div></section>" +
      stampLine(state, ["loop-decisions"], "paper-config decisions");
  }

  // ---------- the sheet ----------

  /** The sheet for ctx = {id, kind, track} (ctx.eventId is read too). */
  function render(state, ctx) {
    ctx = ctx || {};
    var id = ctx.id !== undefined && ctx.id !== null ? ctx.id : ctx.eventId;
    if (id === undefined || id === null) id = "";
    id = String(id);
    if (ctx.kind === "loop" || id.indexOf("loop-") === 0) {
      var lh = loopSheet(state, id);
      if (lh) return '<div class="why-in" data-why-id="' + esc(id) + '" data-title="Daily loop">' + lh + "</div>";
    }
    var hit = find(state, id, ctx.track);
    if (!hit) return '<div class="why-in" data-why-id="' + esc(id) + '" data-title="Why"><div class="wh"><b>Why</b>' + closeBtn() + "</div><p>" + esc(ui.NONE) + '</p><p class="sub">No event with this id is on record.</p></div>';
    var e = hit.e, D = decisionOf(e), when = ui.stampUtc(e.at) || ui.NONE, T = e.track;
    var res = isNum(e.pnl) ? (e.pnl < 0 ? " dn" : e.pnl > 0 ? " up" : "") : "";
    var prev = hit.list[hit.i - 1], next = hit.list[hit.i + 1];
    return '<div class="why-in" data-why-id="' + esc(e.id) + '" data-why-kind="' + esc(e.kind) + '" data-title="' + esc(KIND_WORD[e.kind] + " " + (e.symbol || "")) + '">' +
      '<div class="wh">' + ui.dot(T) + '<span class="kd ' + KD[e.kind] + res + '">' + esc(KIND_WORD[e.kind].toUpperCase()) + '</span><b class="sym">' + esc(e.symbol || ui.NONE) + '</b><span class="sub">' + esc(when) + "</span>" + closeBtn() + "</div>" +
      '<div class="wbig" id="whyT">' + bigLine(e) + "</div>" +
      '<ol class="chain" aria-label="Who asked, what the governor said, what the broker did">' + chain(e, D) + "</ol>" +
      reasonCard(e, D) + brokerCard(e) +
      '<p class="sub">Ledger lines: ' + (e.ledgerSeqs.length ? esc(e.ledgerSeqs.join(", ")) : esc(ui.NONE)) + "</p>" +
      '<div class="wnav"><button type="button" class="wb tap" data-dir="prev" ' + (prev ? 'data-go="' + esc(prev.id) + '"' : "disabled") + ' aria-label="Earlier event">' + ui.icon("next", "flip") + '</button><span class="sub">' + (hit.i + 1) + " of " + hit.list.length +
      " on " + esc(e.at.slice(0, 10)) + ' UTC</span><button type="button" class="wb tap" data-dir="next" ' + (next ? 'data-go="' + esc(next.id) + '"' : "disabled") + ' aria-label="Later event">' + ui.icon("next") + "</button></div>" +
      stampLine(state, ["orders", "ledger-" + T], "Alpaca and the ledger") + "</div>";
  }

  return { name: "why", render: render, find: find, KIND_WORD: KIND_WORD };
});
