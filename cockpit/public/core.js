/* Cockpit core (spec 41, chunk 41.2): the sums of the page, as pure functions.
 *
 * No network, no DOM, no clock of its own, no dependency, no build step. One file that loads two ways:
 *   - in a browser as a classic script (<script src="core.js">): one global, `CockpitCore`;
 *   - in Node as a CommonJS module (require / createRequire): module.exports is the same object.
 * (public/ has no package.json and the repo root has no "type", so Node reads this .js as CommonJS.)
 *
 * MONEY. Quantities and prices are JS numbers (IEEE doubles), parsed from the broker's decimal strings. Every running
 * sum (cash, cost) is rounded to 8 decimals after each fill, as engine/daytrade/pot.py does (cash = round(cash, 8)),
 * so float drift never builds up. Nothing is rounded to cents until it is shown or compared: `cents()` rounds half
 * away from zero after a 6-decimal clean-up, so 0.125 -> 0.13 and a binary 1.0049999999 is not read as 1.00. The
 * Python pots use Decimal (crypto) or floats (stock, slice); on the fixtures both agree with these sums to < 1e-6.
 *
 * TRACKS. 'etf' (daily loop; client_order_id is a bare UUID), 'stock' ('dt-' prefix), 'crypto' ('cdt-' prefix; its
 * resting stop is '<parent>-stop'). A bracket leg belongs to its parent's track. Anything else is 'unknown'.
 *
 * FEES (rule, one place). The broker bills a fee as an account activity row (fees.json), not on the order. A row is
 * attached to the filled order(s) it can only be about, by `attributeFees`:
 *   - FEE  (stock/ETF regulatory fee on a SALE): symbol = the sold symbol, date = the New York trading date. It goes
 *          to the filled us_equity SELL fills of that symbol on that date (UTC date also accepted when no sell is
 *          found that way).
 *   - CFEE with a coin as symbol (BTC/USD, BTCUSD or BTC): the fee on a BUY, taken in the coin. It goes to the filled
 *          crypto BUY fills of that coin on that UTC date.
 *   - CFEE with symbol USD: the fee on a SELL, taken in dollars. It goes to the filled crypto SELL fills of that
 *          UTC date (any coin; the row does not say which).
 *   When several fills match one row, the fee is split by fill notional (qty * price), rounded to 8 decimals, the
 *   last fill taking the remainder, so the parts add to the row exactly. A row that matches no fill is returned in
 *   `unmatched` (the page shows it); it is never dropped silently and never spread over a track.
 *   Because two tracks might sell one symbol on one day, attribution runs once over ALL orders; each track's replay
 *   then reads the result (`replay` also accepts the raw rows and matches inside the orders it is given).
 *   How a fee enters the pot sums (as the pots do): stock/ETF fee = dollars, in the lot's cost on a buy and off the
 *   proceeds on a sell; crypto buy fee = coins lost (fee / price), the cost stays q*p so the fee is in the average
 *   cost; crypto sell fee = dollars off the proceeds. A crypto fill with no fee row yet is estimated at
 *   opts.takerBps (limits.json crypto.fee_taker_bps) when given, and counted in `estimatedFees`.
 *
 * SLIPPAGE. The fill price against a reference price, in dollars, positive = it cost money: buy (fill - ref) * qty,
 * sell (ref - fill) * qty. Reference, first found: a stop/limit trigger on the order itself for an exit (a bracket
 * leg, or a stop order: stop_price, else limit_price); the ledger `order` record's est_price; the ledger `decision`'s
 * entry; none (then 0, counted in `missing`). Slippage is ALREADY INSIDE the fill prices, so it is already inside
 * realized and unrealized. It is never subtracted again from the total.
 *
 * FOUR PARTS (A5), `pnlParts`. total = equity - start = realized + unrealized (the pots' own figures, which are net of
 * fees and slippage). To show fees and slippage as parts without counting them twice, realized and unrealized are
 * stated BEFORE fees and BEFORE slippage, and the two costs are shown on their own, negative:
 *   realized   = pot realized  + fees and slippage that sit in the realized figure (closed lots)
 *   unrealized = pot unrealized + fees and slippage that sit in the open lots' cost
 *   fees       = - every fee billed on the track        slippage = - every dollar of slippage on the track
 * so realized + unrealized + fees + slippage = total with nothing counted twice. Each lot carries its own buy fee and
 * buy slippage (feeIn, slipIn) and gives them up pro rata when sold. The `cents` object rounds the first three and
 * takes the fourth as the remainder, so the four cent figures add to the total's cents exactly.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.CockpitCore = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var TRACKS = ["etf", "stock", "crypto"];
  var UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
  var EPS = 1e-9;

  function num(x) { return x === null || x === undefined || x === "" ? NaN : Number(x); }
  function r8(x) { return Math.round(x * 1e8) / 1e8; }
  function cents(x) {
    var v = Number(Math.abs(x).toFixed(6));
    var c = Math.round(v * 100) / 100;
    return (x < 0 && c !== 0 ? -c : c) + 0;
  }

  // ---------- attribute ----------

  function trackOfClientOrderId(id) {
    if (typeof id !== "string") return "unknown";
    if (id.indexOf("cdt-") === 0) return "crypto";
    if (id.indexOf("dt-") === 0) return "stock";
    if (UUID.test(id)) return "etf";
    return "unknown";
  }

  /** Each top-level order to a track. Returns {etf: [], stock: [], crypto: [], unknown: []} of the orders given
   *  (a parent keeps its nested `legs`). A leg listed on its own is placed through `parent_order_id`; a flat bracket
   *  leg with no resolvable parent is `unknown`, never the daily loop's, because its id is a bare UUID too. */
  function attribute(orders) {
    var out = { etf: [], stock: [], crypto: [], unknown: [] };
    var list = orders || [];
    var byId = {}, legIds = {};
    list.forEach(function (o) {
      byId[o.id] = o;
      (o.legs || []).forEach(function (l) { byId[l.id] = o; legIds[l.id] = true; });
    });
    var seen = {};
    list.forEach(function (o) {
      if (legIds[o.id] || seen[o.id]) return;          // already carried by its parent
      seen[o.id] = true;
      var parent = o.parent_order_id ? byId[o.parent_order_id] : null;
      var track;
      if (parent && parent !== o) track = trackOfClientOrderId(parent.client_order_id);
      else if (o.parent_order_id) track = "unknown";
      else {
        track = trackOfClientOrderId(o.client_order_id);
        var isLegShape = ["bracket", "oco", "oto"].indexOf(o.order_class) >= 0 && !(o.legs && o.legs.length);
        if (track === "etf" && isLegShape) track = "unknown";
      }
      out[track].push(o);
    });
    return out;
  }

  // ---------- fills ----------

  /** The fills of some orders: the order and each nested leg with filled_qty > 0, oldest first.
   *  Each: {key, coid, parentKey, symbol, side, qty, price, filledAt, assetClass, ref, trigger}. */
  function fillsOf(orders) {
    var out = [];
    function add(o, parent) {
      var q = num(o.filled_qty), px = num(o.filled_avg_price);
      if (!(q > 0) || !(px > 0)) return;
      var isExit = !!parent || o.type === "stop" || o.type === "stop_limit" || o.order_type === "stop" || o.order_type === "stop_limit";
      var trig = null;
      if (isExit) {
        var t = num(o.stop_price); if (!(t > 0)) t = num(o.limit_price);
        if (t > 0) trig = t;
      }
      out.push({
        key: o.id, coid: parent ? parent.client_order_id : o.client_order_id, parentKey: parent ? parent.id : null,
        symbol: o.symbol, side: o.side, qty: q, price: px, filledAt: o.filled_at || o.updated_at || o.created_at,
        assetClass: o.asset_class, trigger: trig, seq: out.length
      });
    }
    (orders || []).forEach(function (o) {
      add(o, null);
      (o.legs || []).forEach(function (l) { add(l, o); });
    });
    out.sort(function (a, b) {
      var d = Date.parse(a.filledAt) - Date.parse(b.filledAt);
      return d || a.seq - b.seq;
    });
    return out;
  }

  function isCrypto(f) { return f.assetClass === "crypto"; }
  function utcDate(iso) { return String(iso).slice(0, 10); }
  var nyFmt = null;
  function nyDate(iso) {
    nyFmt = nyFmt || new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York", year: "numeric", month: "2-digit", day: "2-digit" });
    return nyFmt.format(new Date(iso));
  }
  function coinOf(sym) {
    var s = String(sym || "").toUpperCase().replace("/", "");
    return s.length > 3 && s.slice(-3) === "USD" ? s.slice(0, -3) : s;
  }

  // ---------- fees ----------

  /** Attach broker fee rows to fills (rule in the header). Returns {byFill: {fillKey: usd}, unmatched: [rows],
   *  totalUsd, matchedUsd}. */
  function attributeFees(orders, fees) {
    var fills = fillsOf(orders);
    var byFill = {}, unmatched = [], total = 0, matched = 0;
    (fees || []).forEach(function (row) {
      var usd = Math.abs(num(row.net_amount));
      if (!(usd > 0)) return;
      total += usd;
      var type = row.activity_type, cands = [];
      if (type === "FEE") {
        var sym = String(row.symbol);
        var sells = fills.filter(function (f) { return !isCrypto(f) && f.side === "sell" && f.symbol === sym; });
        cands = sells.filter(function (f) { return nyDate(f.filledAt) === row.date; });
        if (!cands.length) cands = sells.filter(function (f) { return utcDate(f.filledAt) === row.date; });
      } else if (type === "CFEE") {
        var crypto = fills.filter(function (f) { return isCrypto(f) && utcDate(f.filledAt) === row.date; });
        if (String(row.symbol).toUpperCase() === "USD") cands = crypto.filter(function (f) { return f.side === "sell"; });
        else cands = crypto.filter(function (f) { return f.side === "buy" && coinOf(f.symbol) === coinOf(row.symbol); });
      }
      if (!cands.length) { unmatched.push(row); return; }
      var w = cands.map(function (f) { return f.qty * f.price; });
      var sum = w.reduce(function (a, b) { return a + b; }, 0), left = usd;
      cands.forEach(function (f, i) {
        var part = i === cands.length - 1 ? r8(left) : r8(usd * w[i] / sum);
        left = r8(left - part);
        byFill[f.key] = r8((byFill[f.key] || 0) + part);
      });
      matched += usd;
    });
    return { byFill: byFill, unmatched: unmatched, totalUsd: r8(total), matchedUsd: r8(matched) };
  }

  // ---------- slippage ----------

  function ledgerRefs(ledger) {
    var est = {}, entry = {};
    (ledger || []).forEach(function (r) {
      var p = r && r.payload; if (!p || !p.client_order_id) return;
      if (r.kind === "order" && p.order && num(p.order.est_price) > 0) est[p.client_order_id] = num(p.order.est_price);
      if (r.kind === "decision" && p.decision && num(p.decision.entry) > 0) entry[p.client_order_id] = num(p.decision.entry);
    });
    return { est: est, entry: entry };
  }

  /** Fill price against its reference, in dollars, positive = cost. `fills` come from fillsOf (or are the orders'
   *  fills); `ledger` is the track's ledger records (or none).
   *  Returns {perFill: [{key, symbol, side, qty, price, ref, source, usd}], totalUsd, byKey, missing}. */
  function slippage(fills, ledger) {
    var refs = ledgerRefs(ledger), perFill = [], byKey = {}, total = 0, missing = 0;
    (fills || []).forEach(function (f) {
      var ref = null, source = null;
      if (f.trigger > 0) { ref = f.trigger; source = "trigger"; }
      else if (refs.est[f.coid] > 0) { ref = refs.est[f.coid]; source = "est_price"; }
      else if (refs.entry[f.coid] > 0) { ref = refs.entry[f.coid]; source = "decision"; }
      var usd = 0;
      if (ref === null) missing++;
      else usd = r8((f.side === "buy" ? f.price - ref : ref - f.price) * f.qty);
      total += usd; byKey[f.key] = usd;
      perFill.push({ key: f.key, symbol: f.symbol, side: f.side, qty: f.qty, price: f.price, ref: ref, source: source, usd: usd });
    });
    return { perFill: perFill, totalUsd: r8(total), byKey: byKey, missing: missing };
  }

  // ---------- replay and mark ----------

  /** One track's money from its orders. `fees`: the result of attributeFees over all orders, or raw fee rows.
   *  opts: {ledger: records of this track (slippage references), takerBps: crypto fee when no row is there}.
   *  Returns the state: {startUsd, cash, realized, feesUsd, slippageUsd, feeInRealized, slipInRealized, positions:
   *  [{symbol, qty, cost, avg, last, feeIn, slipIn}], closed: [...], problems: [...], estimatedFees, fills}.
   *  `realized` is net of fees and slippage (the pots' figure). A sell of more than is held is a problem and is
   *  clamped to what is held (the pots fail closed there). */
  function replay(orders, fees, startUsd, opts) {
    opts = opts || {};
    var fl = fillsOf(orders);
    var fee = fees && fees.byFill ? fees : attributeFees(orders, fees);
    var slip = slippage(fl, opts.ledger);
    var cash = Number(startUsd), realized = 0, feesUsd = 0, slipUsd = 0, feeInReal = 0, slipInReal = 0;
    var lots = {}, closed = [], problems = [], estimated = 0;
    if (!(cash >= 0)) throw new Error("replay: startUsd must be a number >= 0");
    fl.forEach(function (f) {
      var lot = lots[f.symbol] || { qty: 0, cost: 0, feeIn: 0, slipIn: 0, last: f.price };
      var billed = fee.byFill[f.key];
      var haveFee = billed !== undefined;
      var feeUsd = haveFee ? billed : 0;
      if (!haveFee && isCrypto(f) && opts.takerBps > 0) { feeUsd = r8(f.qty * f.price * opts.takerBps / 10000); estimated++; }
      var s = slip.byKey[f.key] || 0;
      feesUsd += feeUsd; slipUsd += s;
      if (f.side === "buy") {
        var got = f.qty, cost = f.qty * f.price;
        if (isCrypto(f)) { got = f.qty - feeUsd / f.price; if (got <= 0) { problems.push("buy fee leaves no coins: " + f.key); got = f.qty; } }
        else cost += feeUsd;
        lot.qty = r8(lot.qty + got); lot.cost = r8(lot.cost + cost);
        lot.feeIn = r8(lot.feeIn + feeUsd); lot.slipIn = r8(lot.slipIn + s);
        cash = r8(cash - (f.qty * f.price + (isCrypto(f) ? 0 : feeUsd)));
      } else {
        var q = f.qty;
        if (q > lot.qty + 1e-9) { problems.push("sell of " + q + " " + f.symbol + " but " + lot.qty + " held: " + f.key); q = lot.qty; }
        if (!(q > 0)) { lots[f.symbol] = lot; return; }
        var avg = lot.cost / lot.qty, frac = q / lot.qty;
        var proceeds = q * f.price - feeUsd;
        var pnl = proceeds - avg * q;
        var outFee = lot.feeIn * frac, outSlip = lot.slipIn * frac;
        realized = r8(realized + pnl); feeInReal += outFee + feeUsd; slipInReal += outSlip + s;
        cash = r8(cash + proceeds);
        closed.push({ key: f.key, symbol: f.symbol, qty: q, entry: avg, exit: f.price, pnl: r8(pnl), filledAt: f.filledAt, coid: f.coid });
        var left = lot.qty - q;
        if (left <= EPS) { lot.qty = 0; lot.cost = 0; lot.feeIn = 0; lot.slipIn = 0; }
        else { lot.qty = r8(left); lot.cost = r8(lot.cost - avg * q); lot.feeIn = r8(lot.feeIn - outFee); lot.slipIn = r8(lot.slipIn - outSlip); }
      }
      lot.last = f.price; lots[f.symbol] = lot;
    });
    var positions = Object.keys(lots).sort().filter(function (k) { return lots[k].qty > EPS; }).map(function (k) {
      var l = lots[k];
      return { symbol: k, qty: l.qty, cost: l.cost, avg: l.cost / l.qty, last: l.last, feeIn: l.feeIn, slipIn: l.slipIn };
    });
    return {
      startUsd: Number(startUsd), cash: cash, realized: realized, feesUsd: r8(feesUsd), slippageUsd: r8(slipUsd),
      feeInRealized: r8(feeInReal), slipInRealized: r8(slipInReal), positions: positions, closed: closed,
      problems: problems, estimatedFees: estimated, fills: fl.length, unmatchedFees: fee.unmatched, slippageMissing: slip.missing
    };
  }

  function priceFor(prices, symbol) {
    if (!prices) return undefined;
    var alt = symbol.indexOf("/") >= 0 ? symbol.replace("/", "") : symbol.length > 3 && symbol.slice(-3) === "USD" ? symbol.slice(0, -3) + "/USD" : symbol;
    var v = prices[symbol] !== undefined ? prices[symbol] : prices[alt];
    v = num(v);
    return v > 0 ? v : undefined;
  }

  /** Unrealized P&L and equity at `prices` ({symbol: price}; a crypto symbol with or without the slash). A position
   *  with no price is valued at its last fill price and flagged `marked: false`. */
  function mark(state, prices) {
    var value = 0, unreal = 0, feeOpen = 0, slipOpen = 0;
    var positions = state.positions.map(function (p) {
      var px = priceFor(prices, p.symbol), marked = px !== undefined;
      if (!marked) px = p.last;
      var v = p.qty * px, u = v - p.cost;
      value += v; unreal += u; feeOpen += p.feeIn; slipOpen += p.slipIn;
      return { symbol: p.symbol, qty: p.qty, avg: p.avg, cost: p.cost, price: px, value: v, unrealized: u, marked: marked };
    });
    var equity = state.cash + value;
    return {
      cash: state.cash, value: value, equity: equity, realized: state.realized, unrealized: unreal,
      pnl: equity - state.startUsd, startUsd: state.startUsd, positions: positions,
      feesUsd: state.feesUsd, slippageUsd: state.slippageUsd,
      feeInRealized: state.feeInRealized, slipInRealized: state.slipInRealized, feeInOpen: feeOpen, slipInOpen: slipOpen
    };
  }

  /** The four parts of a track's P&L and its total (rule in the header). `m` is the result of mark().
   *  {realized, unrealized, fees, slippage, total, cents: {realized, unrealized, fees, slippage, total}}.
   *  realized + unrealized + fees + slippage = total (to float precision); the cents figures add exactly. */
  function pnlParts(m) {
    var realized = m.realized + m.feeInRealized + m.slipInRealized;
    var unrealized = m.unrealized + m.feeInOpen + m.slipInOpen;
    var fees = 0 - (m.feeInRealized + m.feeInOpen);
    var slip = 0 - (m.slipInRealized + m.slipInOpen);
    var total = m.realized + m.unrealized;
    var c = { realized: cents(realized), fees: cents(fees), slippage: cents(slip), total: cents(total) };
    c.unrealized = cents(c.total - c.realized - c.fees - c.slippage);
    return { realized: realized, unrealized: unrealized, fees: fees, slippage: slip, total: total, cents: c };
  }

  return {
    TRACKS: TRACKS, cents: cents, trackOfClientOrderId: trackOfClientOrderId, attribute: attribute, fillsOf: fillsOf,
    attributeFees: attributeFees, slippage: slippage, replay: replay, mark: mark, pnlParts: pnlParts
  };
});
