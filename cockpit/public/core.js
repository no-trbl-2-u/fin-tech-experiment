/* Cockpit core (spec 41, chunks 41.2 and 41.3): the sums of the page, as pure functions.
 *
 * No network, no DOM, no clock of its own, no dependency, no build step. One file that loads two ways:
 *   - in a browser as a classic script (<script src="core.js">): one global, `CockpitCore`;
 *   - in Node as a CommonJS module (require / createRequire): module.exports is the same object.
 * (public/ has no package.json and the repo root has no "type", so Node reads this .js as CommonJS.)
 *
 * MONEY. Quantities and prices are JS numbers (IEEE doubles), parsed from the broker's decimal strings. Every running
 * dollar sum (cash, cost) is rounded to 8 decimals after each fill, as engine/daytrade/pot.py does (cash = round(cash, 8)),
 * so float drift never builds up. Nothing is rounded to cents until it is shown or compared: `cents()` rounds half
 * away from zero after a 6-decimal clean-up, so 0.125 -> 0.13 and a binary 1.0049999999 is not read as 1.00. The
 * Python pots use Decimal (crypto) or floats (stock, slice); on the fixtures both agree with these sums to < 1e-6.
 *
 * TRACKS. 'etf' (daily loop; client_order_id is a bare UUID), 'stock' ('dt-' prefix), 'crypto' ('cdt-' prefix; its
 * resting stop is '<parent>-stop'), 'options' ('osp-' prefix; a two-leg spread, see OPTIONS POT below). A bracket leg
 * belongs to its parent's track. Anything else is 'unknown'.
 *
 * FEES (rule, one place). The broker bills a fee as an account activity row (fees.json), not on the order. A row is
 * attached to the filled order(s) it can only be about, by `attributeFees`:
 *   The shapes are the broker's own, read live on 2026-12-17:
 *   - FEE  has no symbol: one row a day for the whole account, dated the New York trading date. Sub-type REG is charged on
 *          the day's sale proceeds and goes to every filled us_equity SELL of that date; any other sub-type (CAT) is
 *          charged on the day's trades and goes to every filled us_equity fill of that date. (A FEE that does name a
 *          symbol goes to the sells of that symbol only.)
 *   - CFEE with a coin as symbol (BTCUSD): the fee on a BUY, taken in the coin. `net_amount` is 0; the fee is `qty` coins
 *          at `price`. It goes to the BUY fill of that coin nearest in time to the row's `created_at`.
 *   - CFEE with no symbol (or USD): the fee on a SELL, in dollars in `net_amount`. It goes to the crypto SELL fill nearest
 *          in time. One sell can have several rows; they add up.
 *   A CFEE's `date` is a settlement date (a Saturday fill is dated Monday), so the time decides, within FEE_NEAR_MS. A CFEE
 *   without `created_at` falls back to the fills of its UTC date.
 *   When several fills match one row, the fee is split by fill notional (qty * price), rounded to 8 decimals, the
 *   last fill taking the remainder, so the parts add to the row exactly. A row that matches no fill is returned in
 *   `unmatched` (the page shows it); it is never dropped silently.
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

  var TRACKS = ["etf", "stock", "crypto", "options"];
  var SPREAD_PREFIX = "osp-";            // the options spread pot's client order ids (spec 43; config/options_spread.yaml prefix)
  var SPREAD_MULT = 100;                 // shares a contract
  var UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
  var EPS = 1e-9;

  function num(x) { return x === null || x === undefined || x === "" ? NaN : Number(x); }
  function r8(x) { return Math.round(x * 1e8) / 1e8; }
  function rq(x) { return Math.round(x * 1e12) / 1e12; }   // a held quantity: the broker counts coins to 9 decimals, so 8 would lose some
  function cents(x) {
    var v = Number(Math.abs(x).toFixed(6));
    var c = Math.round(v * 100) / 100;
    return (x < 0 && c !== 0 ? -c : c) + 0;
  }

  // ---------- attribute ----------

  function trackOfClientOrderId(id) {
    if (typeof id !== "string") return "unknown";
    if (id.indexOf(SPREAD_PREFIX) === 0) return "options";
    if (id.indexOf("cdt-") === 0) return "crypto";
    if (id.indexOf("dt-") === 0) return "stock";
    if (UUID.test(id)) return "etf";
    return "unknown";
  }

  /** Each top-level order to a track. Returns {etf: [], stock: [], crypto: [], options: [], unknown: []} of the orders given
   *  (a parent keeps its nested `legs`). A leg listed on its own is placed through `parent_order_id`; a flat bracket
   *  leg with no resolvable parent is `unknown`, never the daily loop's, because its id is a bare UUID too. */
  function attribute(orders) {
    var out = { etf: [], stock: [], crypto: [], options: [], unknown: [] };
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
   *  Each: {key, coid, parentKey, symbol, side, qty, price, filledAt, assetClass, ref, trigger}.
   *  A two-leg option spread order (isSpreadOrder) gives none: its legs are contracts at 100 shares, counted by
   *  spreadFills(), and a stock fee row must never attach to one. */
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
      if (isSpreadOrder(o)) return;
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

  var FEE_NEAR_MS = 10 * 60000;   // a crypto fee row is written seconds after its fill; further off it is not that fill's

  /** A fee row in dollars: its net_amount, or for a fee taken in the coin (net_amount 0) its coins at its price. */
  function feeUsdOf(row) {
    var usd = Math.abs(num(row.net_amount));
    if (usd > 0) return usd;
    return Math.abs(num(row.qty) * num(row.price !== undefined ? row.price : row.per_share_amount));
  }

  /** A daily decision that asked for no order (`intended_orders` is an empty list): what it left out as too small to send,
   *  [{side, qty, symbol, notional}], an empty list when the rule wanted nothing. null for any other decision. */
  function noOrderOf(p) {
    if (!p || !Array.isArray(p.intended_orders) || p.intended_orders.length) return null;
    return (Array.isArray(p.skipped_small) ? p.skipped_small : []).filter(function (x) { return x && typeof x === "object"; });
  }

  /** Attach broker fee rows to fills (rule in the header). Returns {byFill: {fillKey: usd}, unmatched: [rows],
   *  totalUsd, matchedUsd}. */
  function attributeFees(orders, fees) {
    var fills = fillsOf(orders);
    var byFill = {}, unmatched = [], total = 0, matched = 0;
    (fees || []).forEach(function (row) {
      var usd = feeUsdOf(row);
      if (!(usd > 0)) return;
      var type = row.activity_type, sym = row.symbol ? String(row.symbol).toUpperCase() : "", cands = [];
      if (type === "FEE") {
        var salesOnly = !!sym || row.activity_sub_type === "REG" || !row.activity_sub_type;
        var stock = fills.filter(function (f) { return !isCrypto(f) && (!salesOnly || f.side === "sell") && (!sym || f.symbol === sym); });
        cands = stock.filter(function (f) { return nyDate(f.filledAt) === row.date; });
        if (!cands.length) cands = stock.filter(function (f) { return utcDate(f.filledAt) === row.date; });
      } else if (type === "CFEE") {
        var onSell = !sym || sym === "USD";
        var crypto = fills.filter(function (f) { return isCrypto(f) && (onSell ? f.side === "sell" : f.side === "buy" && coinOf(f.symbol) === coinOf(sym)); });
        var at = Date.parse(row.created_at);
        if (at === at) {
          var best = null, gap = FEE_NEAR_MS;
          crypto.forEach(function (f) { var d = Math.abs(Date.parse(f.filledAt) - at); if (d <= gap) { gap = d; best = f; } });
          if (best) cands = [best];
          // a fee in coins: valued at the fill's own price, so the same coins come off the lot (the row's price is rounded)
          if (best && !onSell && !(Math.abs(num(row.net_amount)) > 0)) usd = Math.abs(num(row.qty)) * best.price;
        } else cands = crypto.filter(function (f) { return utcDate(f.filledAt) === row.date; });
      }
      total += usd;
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
   *  opts: {ledger: records of this track (slippage references), takerBps: crypto fee when no row is there,
   *  until: epoch ms, only fills before it count (days() uses it)}.
   *  Returns the state: {startUsd, cash, realized, feesUsd, slippageUsd, feeInRealized, slipInRealized, positions:
   *  [{symbol, qty, cost, avg, last, feeIn, slipIn}], closed: [...], problems: [...], estimatedFees, fills}.
   *  `realized` is net of fees and slippage (the pots' figure). A sell of more than is held is a problem and is
   *  clamped to what is held (the pots fail closed there). */
  function replay(orders, fees, startUsd, opts) {
    opts = opts || {};
    var fl = fillsOf(orders);
    if (opts.until !== undefined) fl = fl.filter(function (f) { return Date.parse(f.filledAt) < opts.until; }); // days(): the state just before a boundary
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
        lot.qty = rq(lot.qty + got); lot.cost = r8(lot.cost + cost);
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
        else { lot.qty = rq(left); lot.cost = r8(lot.cost - avg * q); lot.feeIn = r8(lot.feeIn - outFee); lot.slipIn = r8(lot.slipIn - outSlip); }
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

  // ---------- OPTIONS POT (spec 43 beside spec 41: A?options-pot) ----------
  //
  // The options spread pot's sums, rebuilt from the broker's order list alone and meant to equal engine/spreadtrade/pot.py
  // on the pot's own ledger to the cent (tests/test_cockpit_options_matches_engine.py runs both on one history).
  //   ORDER. A spread is ONE parent order, client_order_id 'osp-...', order_class 'mleg', qty in contracts, with two nested
  //   legs: each has an OCC symbol, a side, a position_intent (buy_to_open ... sell_to_close), its own filled_qty
  //   (contracts) and filled_avg_price (dollars a share). The parent's own filled_avg_price is a net price, not used: only
  //   the legs are priced (the ledger does the same), so a net price never counts twice.
  //   UNIT. The key is spreadKey(): UNDERLYING|expiry|right|bought strike|sold strike. The bought leg is the unit's
  //   `long` leg: bought on an open, sold on a close. Debit or credit is told from the strikes (a call is a debit when
  //   the bought strike is below the sold one, a put when it is above), the kind the decision file is held to.
  //   NET PRICE a share = bought leg's price less the sold leg's (debit), sold less bought (credit), never below 0.
  //   CASH. x100 a contract. An open debit and a close of a credit unit pay qty * 100 * net; an open credit and a close of
  //   a debit unit receive it. Fees are 0: the pot's ledger writes fees_usd 0 and the broker bills no option fee row
  //   the cockpit reads (attributeFees never sees a spread fill).
  //   FREE CASH = cash less width * 100 * contracts of every credit unit (held back until it closes) and less every
  //   unfinished opening order's most possible loss for the contracts not yet filled.
  //   EQUITY = cash + each debit unit's value - each credit unit's value, value = contracts * 100 * (mark, else entry
  //   net), the mark kept between 0 and the width. A mark comes from the caller (marks, unit key -> a share's value,
  //   or spreadMarkOf() from the account's option prices).
  //   A leg pair that filled unevenly, a close of more than is held, a close of a unit not held, a net price above the
  //   width, or an order with no consistent intent is a `problem` and is not counted (the pot fails closed on each).

  var FINAL_STATUSES = { filled: 1, canceled: 1, cancelled: 1, expired: 1, rejected: 1, replaced: 1, done_for_day: 1, stopped: 1, suspended: 1 };
  var OCC_RE = /^([A-Z.]{1,6})(\d{2})(\d{2})(\d{2})([CP])(\d{8})$/;

  /** A parent order of the options pot: its id starts 'osp-' or it is a multi-leg ('mleg') order. */
  function isSpreadOrder(o) {
    return !!o && (String(o.client_order_id || "").indexOf(SPREAD_PREFIX) === 0 || o.order_class === "mleg");
  }

  /** An OCC contract symbol (spaces ignored) as {root, expiry 'YYYY-MM-DD', right 'call'|'put', strike}, or null. */
  function parseOcc(sym) {
    var m = OCC_RE.exec(String(sym || "").replace(/\s+/g, "").toUpperCase());
    if (!m) return null;
    var strike = Number(m[6]) / 1000;
    if (!(strike > 0)) return null;
    return { root: m[1], expiry: "20" + m[2] + "-" + m[3] + "-" + m[4], right: m[5] === "C" ? "call" : "put", strike: strike };
  }

  /** A strike as engine.governor spread_key writes it: 3 decimals, trailing zeros and point dropped (717 and 717.0 agree). */
  function strikeText(x) { return Number(x).toFixed(3).replace(/0+$/, "").replace(/\.$/, ""); }
  function spreadKey(root, expiry, right, longStrike, shortStrike) {
    return [String(root).toUpperCase(), expiry, right, strikeText(longStrike), strikeText(shortStrike)].join("|");
  }

  /** One spread parent order read as a unit order, or {problem} when it cannot be read. Returns
   *  {id, coid, status, final, intent: 'open'|'close', key, underlying, expiry, right, longSymbol, shortSymbol, longStrike,
   *  shortStrike, width, netSide: 'debit'|'credit', qty (ordered), filled (contracts, both legs equal or 0), uneven, longPx,
   *  shortPx, netPrice (a share), limitNet (a share, from the limit price's size), maxLossUsd (ordered contracts), filledAt,
   *  createdAt}. */
  function readSpreadOrder(o) {
    var legs = (o.legs || []).filter(function (l) { return l && l.symbol; });
    var id = o.id, coid = o.client_order_id;
    if (legs.length !== 2) return { problem: "spread order " + coid + " has " + legs.length + " legs, not 2", id: id, coid: coid };
    var cs = legs.map(function (l) { return parseOcc(l.symbol); });
    if (!cs[0] || !cs[1]) return { problem: "spread order " + coid + ": a leg is not an OCC symbol", id: id, coid: coid };
    if (cs[0].root !== cs[1].root || cs[0].expiry !== cs[1].expiry || cs[0].right !== cs[1].right || cs[0].strike === cs[1].strike) {
      return { problem: "spread order " + coid + ": legs differ in underlying, expiry or right, or share a strike", id: id, coid: coid };
    }
    var ints = legs.map(function (l) { return String(l.position_intent || ""); });
    var opens = ints.every(function (i) { return /_to_open$/.test(i); }), closes = ints.every(function (i) { return /_to_close$/.test(i); });
    if (!opens && !closes) return { problem: "spread order " + coid + ": legs have no consistent open or close intent", id: id, coid: coid };
    var bought = opens ? "buy" : "sell";
    var li = legs.filter(function (l) { return String(l.side).toLowerCase() === bought; });
    if (li.length !== 1) return { problem: "spread order " + coid + ": legs are not one bought and one sold", id: id, coid: coid };
    var lg = li[0], sg = legs[0] === lg ? legs[1] : legs[0];
    var lc = parseOcc(lg.symbol), sc = parseOcc(sg.symbol);
    var netSide = lc.right === "call" ? (lc.strike < sc.strike ? "debit" : "credit") : (lc.strike > sc.strike ? "debit" : "credit");
    var lq = num(lg.filled_qty), sq = num(sg.filled_qty);
    lq = lq === lq ? lq : 0; sq = sq === sq ? sq : 0;
    var uneven = Math.abs(lq - sq) > 1e-9, filled = uneven ? 0 : lq;
    var lpx = num(lg.filled_avg_price), spx = num(sg.filled_avg_price), net = 0;
    if (filled > 0) {
      if (!(lpx >= 0) || !(spx >= 0)) return { problem: "spread order " + coid + ": a filled leg has no average price", id: id, coid: coid };
      net = Math.max(0, Math.round((netSide === "debit" ? lpx - spx : spx - lpx) * 1e6) / 1e6);
    }
    var width = Math.abs(lc.strike - sc.strike), qty = num(o.qty), limit = Math.abs(num(o.limit_price));
    var limitNet = limit === limit ? limit : 0;
    var perShare = netSide === "debit" ? limitNet : Math.max(0, width - limitNet);
    var at = [lg.filled_at, sg.filled_at].filter(Boolean).sort().pop() || o.filled_at || o.updated_at || o.created_at;
    return {
      id: id, coid: coid, status: String(o.status || ""), final: !!FINAL_STATUSES[String(o.status || "").toLowerCase()], intent: opens ? "open" : "close",
      key: spreadKey(lc.root, lc.expiry, lc.right, lc.strike, sc.strike), underlying: lc.root, expiry: lc.expiry, right: lc.right,
      longSymbol: String(lg.symbol), shortSymbol: String(sg.symbol), longStrike: lc.strike, shortStrike: sc.strike, width: width, netSide: netSide,
      qty: qty === qty ? qty : 0, filled: filled, uneven: uneven, longPx: lpx, shortPx: spx, netPrice: net, limitNet: limitNet,
      maxLossUsd: (qty === qty ? qty : 0) * SPREAD_MULT * perShare, filledAt: at, createdAt: o.created_at
    };
  }

  /** The spread orders among `orders` (top-level, legs nested), read; oldest fill first. {orders: [read], problems: [text]}. */
  function spreadOrders(orders) {
    var out = [], problems = [];
    (orders || []).forEach(function (o) {
      if (!isSpreadOrder(o)) return;
      var r = readSpreadOrder(o);
      if (r.problem) problems.push(r.problem); else out.push(r);
    });
    out.forEach(function (r, i) { r.seq = i; });
    out.sort(function (a, b) { return (Date.parse(a.filledAt || a.createdAt) - Date.parse(b.filledAt || b.createdAt)) || a.seq - b.seq; });
    return { orders: out, problems: problems };
  }

  function spreadFill(x) {
    return { key: x.id, coid: x.coid, unit: x.key, symbol: x.key, side: x.intent, qty: x.filled, price: x.netPrice, netSide: x.netSide, filledAt: x.filledAt,
             usd: r8(x.filled * SPREAD_MULT * x.netPrice) };
  }

  /** The fills of the spread orders, one for each order that filled: [{key (order id), coid, unit, symbol: unit key, side:
   *  'open'|'close', qty (contracts), price (net a share), netSide, filledAt, usd (qty * 100 * price)}]. The ledgers check
   *  (an order's whole fill against the ledger's fill records) reads these. */
  function spreadFills(orders) {
    return spreadOrders(orders).orders.filter(function (x) { return x.filled > 0; }).map(spreadFill);
  }

  /** The pot's money from the broker's spread orders. `orders`: this pot's orders (attribute().options, or any list: other
   *  orders are ignored). opts.until: epoch ms, only fills before it count (days() style). Returns
   *  {startUsd, cash, freeCash, units: [{key, underlying, expiry, right, longSymbol, shortSymbol, longStrike, shortStrike, width,
   *  qty, netSide, entry (a share, quantity weighted), riskUsd, openedAt}], pending: [{coid, unit, qty, filled, holdUsd}],
   *  creditWidthUsd, heldBackUsd, openRiskUsd, realized (closed units' result, no fee is billed), closed: [{key, unit, qty,
   *  entry, exit, pnl, filledAt, coid}], positions: [{symbol (OCC), qty (contracts, + bought, - sold)}], fills, problems}. */
  function replaySpreads(orders, startUsd, opts) {
    opts = opts || {};
    var read = spreadOrders(orders), problems = read.problems.slice();
    var cash = Number(startUsd);
    if (!(cash >= 0)) throw new Error("replaySpreads: startUsd must be a number >= 0");
    var units = {}, closed = [], realized = 0, fills = [], held = [];
    read.orders.forEach(function (x) {
      if (x.uneven) problems.push("spread order " + x.coid + " filled its two legs unevenly: not counted");
      var inWindow = opts.until === undefined || !(Date.parse(x.filledAt || x.createdAt) >= opts.until);
      if (x.filled > 0 && inWindow) {
        var q = x.filled, u = units[x.key];
        if (x.netPrice > x.width + 1e-9) { problems.push("net price above the width: " + x.coid); }
        else if (x.intent === "open") {
          if (!u) u = units[x.key] = { key: x.key, underlying: x.underlying, expiry: x.expiry, right: x.right, longSymbol: x.longSymbol, shortSymbol: x.shortSymbol,
                                       longStrike: x.longStrike, shortStrike: x.shortStrike, width: x.width, qty: 0, netSide: x.netSide, entry: 0, openedAt: x.filledAt };
          else if (u.netSide !== x.netSide) { problems.push("open's net side differs from its unit's: " + x.coid); return; }
          var total = u.qty + q;
          u.entry = (u.entry * u.qty + x.netPrice * q) / total; u.qty = total;
          cash = r8(cash + (x.netSide === "debit" ? -1 : 1) * q * SPREAD_MULT * x.netPrice);
          fills.push(spreadFill(x));
        } else {
          if (!u) { problems.push("close of a unit not held: " + x.key); return; }
          if (q > u.qty + 1e-9) { problems.push("close of " + q + " contracts of " + x.key + " but " + u.qty + " held: " + x.coid); return; }
          var pnl = (x.netSide === "debit" ? x.netPrice - u.entry : u.entry - x.netPrice) * q * SPREAD_MULT;
          cash = r8(cash + (x.netSide === "debit" ? 1 : -1) * q * SPREAD_MULT * x.netPrice);
          realized = r8(realized + pnl);
          closed.push({ key: x.id, unit: x.key, qty: q, entry: u.entry, exit: x.netPrice, pnl: r8(pnl), filledAt: x.filledAt, coid: x.coid });
          u.qty -= q;
          if (u.qty <= 1e-9) delete units[x.key];
          fills.push(spreadFill(x));
        }
      }
      if (x.intent === "open" && !x.final && x.filled < x.qty && inWindow) held.push(x);
    });
    var creditWidth = 0, risk = 0, heldBack = 0, pending = [];
    held.forEach(function (x) {
      var left = x.qty - x.filled, hold = x.qty > 0 ? x.maxLossUsd * left / x.qty : 0;
      pending.push({ coid: x.coid, unit: x.key, qty: x.qty, filled: x.filled, holdUsd: hold });
      heldBack += hold;
    });
    var list = Object.keys(units).sort().map(function (k) {
      var u = units[k];
      u.riskUsd = u.qty * SPREAD_MULT * (u.netSide === "debit" ? u.entry : u.width - u.entry);
      risk += u.riskUsd;
      if (u.netSide === "credit") creditWidth += u.width * SPREAD_MULT * u.qty;
      return u;
    });
    var positions = [];
    list.forEach(function (u) { positions.push({ symbol: u.longSymbol, qty: u.qty }); positions.push({ symbol: u.shortSymbol, qty: -u.qty }); });
    return {
      startUsd: Number(startUsd), cash: cash, freeCash: cash - creditWidth - heldBack, units: list, pending: pending, creditWidthUsd: creditWidth,
      heldBackUsd: heldBack, openRiskUsd: heldBack + risk, realized: realized, closed: closed, positions: positions, fills: fills, problems: problems
    };
  }

  /** A unit's value a share from the account's option prices ({OCC symbol: price a share}), kept between 0 and the width;
   *  undefined when either leg has no price. A debit unit is worth the bought leg less the sold leg. A credit unit is worth
   *  the sold leg less the bought leg, what buying it back costs: markSpreads takes that from the pot, and the engine marks
   *  it the same way (engine/spreadtrade/quotes.py). Bought less sold is below 0 for a credit unit, so it was kept at 0 and
   *  the pot read the whole credit as won (seen live 2026-12-28: the money check off by +$17.00). */
  function spreadMarkOf(u, prices) {
    function px(sym) {
      if (!prices) return NaN;
      var v = prices[sym] !== undefined ? prices[sym] : prices[String(sym).replace(/\s+/g, "")];
      return num(v);
    }
    var lp = px(u.longSymbol), sp = px(u.shortSymbol);
    if (!(lp >= 0) || !(sp >= 0)) return undefined;
    return Math.min(Math.max(u.netSide === "credit" ? sp - lp : lp - sp, 0), u.width);
  }

  /** Equity and the figures the page shows, at `marks` ({unit key: value a share}, kept between 0 and the width, a unit with
   *  none is valued at its entry net price: `marked: false`). `state` is replaySpreads(). `pnl` = equity - start; `unrealized`
   *  = pnl - realized. The shape follows mark(): cash, value, equity, pnl, startUsd, positions. */
  function markSpreads(state, marks) {
    var signed = 0;
    var units = state.units.map(function (u) {
      var m = marks && marks[u.key] !== undefined ? num(marks[u.key]) : NaN, marked = m === m;
      var px = marked ? Math.min(Math.max(m, 0), u.width) : u.entry;
      var v = u.qty * SPREAD_MULT * px, sv = u.netSide === "debit" ? v : -v;
      signed += sv;
      return { key: u.key, qty: u.qty, netSide: u.netSide, entry: u.entry, price: px, value: v, signedValue: sv, marked: marked, riskUsd: u.riskUsd, width: u.width,
               unrealized: (u.netSide === "debit" ? px - u.entry : u.entry - px) * u.qty * SPREAD_MULT };
    });
    var equity = state.cash + signed;
    return {
      cash: state.cash, freeCash: state.freeCash, value: signed, equity: equity, realized: state.realized, unrealized: equity - state.startUsd - state.realized,
      pnl: equity - state.startUsd, startUsd: state.startUsd, openRiskUsd: state.openRiskUsd, units: units, positions: state.positions,
      feesUsd: 0, slippageUsd: 0, feeInRealized: 0, slipInRealized: 0, feeInOpen: 0, slipInOpen: 0
    };
  }

  /** The units' last marks in the pot's ledger (`note` records with msg "marks": units {key: {value, basis}}), as the pot reads them:
   *  each record sets the value of the units it lists, the latest wins, a basis of "stale" says the quote was old. `beforeMs`: only
   *  records before it count. Returns {at (epoch ms of the last record, or null), units: {key: {value, at, stale}}}. */
  function latestMarks(ledger, beforeMs) {
    var out = { at: null, units: {} };
    (ledger || []).forEach(function (r) {
      if (!r || r.kind !== "note" || !r.payload || r.payload.msg !== "marks" || !r.payload.units || typeof r.payload.units !== "object") return;
      var t = Date.parse(r.payload.at || r.ts_utc);
      if (!(t === t) || (beforeMs !== undefined && !(t < beforeMs))) return;
      if (out.at === null || t > out.at) out.at = t;
      Object.keys(r.payload.units).forEach(function (k) {
        var m = r.payload.units[k], v = m && typeof m === "object" ? num(m.value) : num(m);
        if (v === v) out.units[k] = { value: v, at: t, stale: !!(m && typeof m === "object" && m.basis === "stale") };
      });
    });
    return out;
  }

  /** The marks to give markSpreads for the units of `state` (replaySpreads): a ledger mark counts for a unit only when it was written
   *  after the unit was opened. {key: value a share}. */
  function marksFor(state, lm) {
    var out = {};
    state.units.forEach(function (u) {
      var m = lm && lm.units[u.key];
      if (m && !(m.at < Date.parse(u.openedAt))) out[u.key] = m.value;
    });
    return out;
  }

  /** Equity of the options pot at each 00:00 UTC, like days(): the state just before the boundary, each held unit at its last
   *  ledger mark written before it (no option price history is read, so a unit with no mark is at its entry price: `marked`
   *  false). `opts`: {from, to ('YYYY-MM-DD')}. Rows as days(): {day, t, ms, equity, cash, value, carried: false, marked,
   *  positions: [{symbol: unit key, qty, price, source: 'mark'|'entry', carried: false, barAt: null}]}. */
  function spreadDays(orders, ledger, startUsd, opts) {
    opts = opts || {};
    var fl = spreadFills(orders), from = opts.from, to = opts.to;
    if (!from && fl.length) from = utcDate(fl[0].filledAt);
    if (!to && fl.length) to = addDays(utcDate(fl[fl.length - 1].filledAt), 1);
    if (!from || !to) return [];
    return dayList(from, to).map(function (day) {
      var ms = dayMs(day), st = replaySpreads(orders, startUsd, { until: ms });
      var m = markSpreads(st, marksFor(st, latestMarks(ledger, ms)));
      return { day: day, t: day + "T00:00:00Z", ms: ms, equity: m.equity, cash: st.cash, value: m.value, carried: false, marked: m.units.every(function (u) { return u.marked; }),
               positions: m.units.map(function (u) { return { symbol: u.key, qty: u.qty, price: u.price, source: u.marked ? "mark" : "entry", carried: false, barAt: null }; }) };
    });
  }

  // ---------- days, returns, drawdown, the SPY yardstick (41.3, A6) ----------
  //
  // ONE BOUNDARY. 00:00 UTC, for every track. The equity "at" the boundary of day D is the state just BEFORE it: every
  // fill with filledAt < D 00:00:00Z counted, nothing after.
  // WHICH BAR MARKS A POSITION AT A BOUNDARY (the broker's /api/bars gives stock DAY bars and crypto HOUR bars):
  //   - stock / ETF: the close of the latest day bar dated before D. A bar is dated by the first 10 characters of its
  //     `t` (the broker stamps a day bar at the New York midnight, always the same UTC date). Mark = the last session's
  //     close, which is right because the 00:00 UTC boundary falls after the New York close.
  //   - crypto: the close of the latest hour bar that has ended by the boundary (t + 1 h <= B), so the bar that starts
  //     at 23:00 the day before. Its close is the price at the boundary.
  //   - no bar yet: the position is valued at its last fill price (source "fill", the same rule as mark()).
  //   - A day with no bar of its own (a weekend or holiday for a stock, a gap in the hours for a coin) keeps the last
  //     known price; the position says so (`carried: true`, `barAt` = the bar used) and so does the day.
  // `to` defaults to the day after the last fill, so every fill sits inside some boundary.

  function dayMs(day) { return Date.parse(day + "T00:00:00Z"); }
  function addDays(day, n) { return new Date(dayMs(day) + n * 86400000).toISOString().slice(0, 10); }
  function dayList(from, to) {
    var out = [];
    if (!from || !to) return out;
    for (var d = from, n = 0; d <= to && n < 4000; d = addDays(d, 1), n++) out.push(d);
    return out;
  }

  // ---------- exposure (how much of the pot was at work) ----------

  var nyOffFmt = null;
  /** What New York's wall clock reads at `ms`, as ms, less the true instant: the zone's offset (daylight saving included). */
  function nyOffset(ms) {
    nyOffFmt = nyOffFmt || new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" });
    var p = {};
    nyOffFmt.formatToParts(new Date(ms)).forEach(function (x) { p[x.type] = Number(x.value); });
    return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second) - Math.floor(ms / 1000) * 1000;
  }
  /** New York wall-clock "HH:MM" on `day`, as a UTC instant (ms). */
  function nyToUtc(day, hm) {
    var wall = Date.parse(day + "T" + hm + ":00Z"), t = wall;
    for (var i = 0; i < 3; i++) t = wall - nyOffset(t);
    return t;
  }

  var EXPOSURE_STOCK = { open: "09:30", close: "16:00" };       // New York, the regular session (not the entry window)
  var EXPOSURE_CRYPTO_SESSION = { start: "13:00", end: "21:00" }; // UTC, shown beside the UTC day
  var DUST_USD = 0.01;     // a position whose cost basis is under one cent is fee dust, not a position (a coin's buy fee is taken in the coin)

  /** Dollars at work, one row a day, from the broker's orders of one track alone. `orders` are the track's own orders
   *  (core.attribute), `fees` as for replay. opts: {track: etf|stock|crypto (required), from, to (UTC days, "YYYY-MM-DD"; default
   *  the first fill's day to now's day), now (epoch ms; today's window ends there; days after now's day are left out),
   *  ledger, takerBps (as replay), stockWindow {open, close} New York, session {start, end} UTC (crypto)}.
   *  Window of a day: stock 09:30 to 16:00 New York, etf and crypto the UTC day; a crypto row also holds `session` (13:00 to
   *  21:00 UTC) with the same figures. "Invested" is the cost basis of the open positions (a position under one cent of cost,
   *  fee dust, is closed); no price is read. A figure holds from one fill to the next, so a fill at 10:00 counts from 10:00.
   *  Row: {day, windowStart, windowEnd (ms), windowMs, partial (the window was cut at now), potUsd (cash plus cost basis at
   *  the window's start), avgInvestedUsd, peakInvestedUsd, inMarketShare (0 to 1), avgIdleUsd, session?}. A window that has
   *  not started (or is empty) has windowMs 0 and null figures: test `!= null` before comparing, `null <= 0` is true. */
  function exposure(orders, fees, startUsd, opts) {
    opts = opts || {};
    var track = opts.track;
    if (TRACKS.indexOf(track) < 0) throw new Error("exposure: track must be etf, stock or crypto (the options pot holds spreads, not shares)");
    if (track === "options") throw new Error("exposure: the options pot has no share exposure");
    var now = opts.now;
    if (!(typeof now === "number" && isFinite(now))) throw new Error("exposure: now (epoch ms) is required");
    var sw = opts.stockWindow || EXPOSURE_STOCK, cs = opts.session || EXPOSURE_CRYPTO_SESSION;
    var fills = fillsOf(orders), fillMs = fills.map(function (f) { return Date.parse(f.filledAt); });
    var nowDay = new Date(now).toISOString().slice(0, 10);
    var from = opts.from || (fills.length ? utcDate(fills[0].filledAt) : nowDay);
    var to = opts.to && opts.to < nowDay ? opts.to : nowDay;
    var cache = {};
    function stateAt(k) {   // the state after the first k fills
      if (!cache[k]) cache[k] = replay(orders, fees, startUsd, { ledger: opts.ledger, takerBps: opts.takerBps, until: k === 0 ? 0 : fillMs[k - 1] + 1 });
      return cache[k];
    }
    function countAt(ms) { var k = 0; while (k < fillMs.length && fillMs[k] <= ms) k++; return k; }
    function invested(st) {
      var sum = 0;
      st.positions.forEach(function (p) { if (p.cost >= DUST_USD) sum += p.cost; });
      return sum;
    }
    function measure(ws, we) {
      var end = Math.min(we, now), partial = we > now;
      var out = { windowStart: ws, windowEnd: Math.max(ws, end), windowMs: 0, partial: partial, potUsd: null, avgInvestedUsd: null, peakInvestedUsd: null, inMarketShare: null, avgIdleUsd: null };
      if (!(end > ws)) return out;
      var k0 = countAt(ws), st0 = stateAt(k0);
      var pot = st0.cash + st0.positions.reduce(function (a, p) { return a + p.cost; }, 0);
      var cuts = [ws];
      fillMs.forEach(function (ms) { if (ms > ws && ms < end && cuts[cuts.length - 1] !== ms) cuts.push(ms); });
      cuts.push(end);
      var area = 0, peak = 0, open = 0;
      for (var i = 0; i + 1 < cuts.length; i++) {
        var len = cuts[i + 1] - cuts[i], inv = invested(stateAt(countAt(cuts[i])));
        area += inv * len; if (inv > peak) peak = inv; if (inv > 0) open += len;
      }
      var len = end - ws, avg = area / len;
      out.windowMs = len; out.potUsd = pot; out.avgInvestedUsd = avg; out.peakInvestedUsd = peak; out.inMarketShare = open / len; out.avgIdleUsd = pot - avg;
      return out;
    }
    return dayList(from, to).map(function (day) {
      var d0 = dayMs(day), row;
      if (track === "stock") row = measure(nyToUtc(day, sw.open), nyToUtc(day, sw.close));
      else row = measure(d0, d0 + 86400000);
      row.day = day;
      if (track === "crypto") row.session = measure(Date.parse(day + "T" + cs.start + ":00Z"), Date.parse(day + "T" + cs.end + ":00Z"));
      return row;
    });
  }

  /** Bars as {symbol: [{t, ms, c, o}]} oldest first, from the /api/bars answer ({stock: {bars}, crypto: {bars}}), one
   *  broker body ({bars}), or a plain {symbol: [bar]} map. */
  function barIndex(bars) {
    var out = {};
    function add(map) {
      Object.keys(map || {}).forEach(function (sym) {
        var list = map[sym];
        if (!Array.isArray(list)) return;
        out[sym] = (out[sym] || []).concat(list.map(function (b) {
          return { t: b.t, ms: Date.parse(b.t), c: num(b.c), o: num(b.o) };
        }).filter(function (b) { return b.ms === b.ms && b.c > 0; }));
        out[sym].sort(function (a, b) { return a.ms - b.ms; });
      });
    }
    if (!bars) return out;
    if (bars.stock || bars.crypto) { add(bars.stock && bars.stock.bars); add(bars.crypto && bars.crypto.bars); }
    else if (bars.bars) add(bars.bars);
    else add(bars);
    return out;
  }

  /** The bar series for a symbol: {key, list}. A key with a slash (BTC/USD) is a coin, with hour bars; any other key is a
   *  stock, with day bars. A position symbol is matched with or without the slash. */
  function seriesFor(idx, symbol) {
    var alt = symbol.indexOf("/") >= 0 ? symbol.replace("/", "") : symbol.length > 3 && symbol.slice(-3) === "USD" ? symbol.slice(0, -3) + "/USD" : symbol;
    var key = idx[symbol] ? symbol : idx[alt] ? alt : null;
    return key ? { key: key, list: idx[key] } : null;
  }

  /** The mark for `symbol` at boundary day D: {price, bar: bar t, carried} or null (no bar yet). */
  function barMark(idx, symbol, day) {
    var s = seriesFor(idx, symbol);
    if (!s || !s.list.length) return null;
    var b = dayMs(day), hit = null, i, list = s.list;
    if (s.key.indexOf("/") >= 0) {
      for (i = list.length - 1; i >= 0; i--) if (list[i].ms + 3600000 <= b) { hit = list[i]; break; }
      return hit ? { price: hit.c, bar: hit.t, carried: hit.ms + 3600000 !== b } : null;
    }
    for (i = list.length - 1; i >= 0; i--) if (list[i].t.slice(0, 10) < day) { hit = list[i]; break; }
    return hit ? { price: hit.c, bar: hit.t, carried: hit.t.slice(0, 10) !== addDays(day, -1) } : null;
  }

  /** Equity at each 00:00 UTC for ONE track. `orders`: that track's orders (attribute()), `fees`: attributeFees() over all
   *  orders, `bars`: the /api/bars answer, `startUsd`, `opts`: {from, to ('YYYY-MM-DD', inclusive boundaries; pass the
   *  same two for every track so the days line up), ledger, takerBps (as replay)}.
   *  Returns [{day, t (ISO of the boundary), ms, equity, cash, value, carried (any position on a carried price),
   *  marked (every position had a bar), positions: [{symbol, qty, price, source: 'bar'|'fill', carried, barAt}]}]. */
  function days(orders, fees, bars, startUsd, opts) {
    opts = opts || {};
    var fl = fillsOf(orders);
    var from = opts.from, to = opts.to;
    if (!from && fl.length) from = utcDate(fl[0].filledAt);
    if (!to && fl.length) to = addDays(utcDate(fl[fl.length - 1].filledAt), 1);
    if (!from || !to) return [];
    var idx = barIndex(bars), fee = fees && fees.byFill ? fees : attributeFees(orders, fees);
    return dayList(from, to).map(function (day) {
      var st = replay(orders, fee, startUsd, { ledger: opts.ledger, takerBps: opts.takerBps, until: dayMs(day) });
      var carried = false, allMarked = true, value = 0;
      var positions = st.positions.map(function (p) {
        var m = barMark(idx, p.symbol, day), px = m ? m.price : p.last;
        if (!m) allMarked = false;
        if (m && m.carried) carried = true;
        value += p.qty * px;
        return { symbol: p.symbol, qty: p.qty, price: px, source: m ? "bar" : "fill", carried: m ? m.carried : false, barAt: m ? m.bar : null };
      });
      return { day: day, t: day + "T00:00:00Z", ms: dayMs(day), equity: st.cash + value, cash: st.cash, value: value,
               carried: carried, marked: allMarked, positions: positions };
    });
  }

  /** SPY bought with `startUsd` at the open of the first SPY day bar dated on or after `firstDay`, and held: the
   *  yardstick (ADR-0018). Same boundaries and the same bar rule as days(). Before the buy the equity is `startUsd`.
   *  opts: {to (default the day after the last SPY bar), symbol (default 'SPY')}.
   *  Returns [{day, t, ms, equity, shares, price, held, carried, barAt}] ([] when there is no bar to buy at). */
  function spyHold(bars, startUsd, firstDay, opts) {
    opts = opts || {};
    var sym = opts.symbol || "SPY", idx = barIndex(bars), s = idx[sym] || [];
    var buy = null, i;
    for (i = 0; i < s.length; i++) if (s[i].t.slice(0, 10) >= firstDay) { buy = s[i]; break; }
    if (!buy || !(buy.o > 0)) return [];
    var buyDay = buy.t.slice(0, 10), shares = Number(startUsd) / buy.o;
    var to = opts.to || addDays(s[s.length - 1].t.slice(0, 10), 1);
    return dayList(firstDay, to).map(function (day) {
      var row = { day: day, t: day + "T00:00:00Z", ms: dayMs(day), equity: Number(startUsd), shares: shares, price: buy.o, held: false, carried: false, barAt: null, boughtOn: buyDay };
      if (day <= buyDay) return row;
      var m = barMark(idx, sym, day);
      if (m) { row.equity = shares * m.price; row.price = m.price; row.held = true; row.carried = m.carried; row.barAt = m.bar; }
      return row;
    });
  }

  function flowDay(f, dayRows) {
    if (f.day) return f.day;
    var ms = Date.parse(f.at);               // an instant: it belongs to the first boundary at or after it
    for (var i = 0; i < dayRows.length; i++) if (dayRows[i].ms >= ms) return dayRows[i].day;
    return null;
  }

  /** Time-weighted return over the rows of days(). `flows`: money put in (+) or taken out (-) by the owner,
   *  [{day: 'YYYY-MM-DD', usd}] or [{at: ISO, usd}]. A flow dated D is in the equity AT boundary D (it arrives at its
   *  start), so the period that ends at D is measured on (equity_D - flow) over equity_(D-1); the flow earns nothing in
   *  the period it arrives and is in the base of the next. Sub-period returns are chained: (1+r1)(1+r2)... - 1.
   *  A deposit therefore leaves the return of the same period unchanged. A period whose start equity is not above 0
   *  is skipped and listed in `problems`.
   *  Returns {value (fraction), pct, from, to, series: [{day, r, flow, cum}], problems}. */
  function twr(dayRows, flows) {
    var rows = dayRows || [], by = {}, problems = [];
    (flows || []).forEach(function (f) {
      var d = flowDay(f, rows);
      if (d === null) { problems.push("flow after the last day: " + (f.at || f.day)); return; }
      by[d] = (by[d] || 0) + Number(f.usd);
    });
    var cum = 1, series = [];
    for (var i = 1; i < rows.length; i++) {
      var prev = rows[i - 1].equity, flow = by[rows[i].day] || 0, r = 0;
      if (prev > 0) r = (rows[i].equity - flow) / prev - 1;
      else problems.push("equity at " + rows[i - 1].day + " is not above 0: period skipped");
      cum *= 1 + r;
      series.push({ day: rows[i].day, r: r, flow: flow, cum: cum - 1 });
    }
    return { value: cum - 1, pct: (cum - 1) * 100, from: rows.length ? rows[0].day : null, to: rows.length ? rows[rows.length - 1].day : null, series: series, problems: problems };
  }

  /** Drawdown of an equity series (rows with `equity`, `day`): the percent and dollars below the running peak.
   *  Returns {series: [{day, equity, peak, ddPct, ddUsd}], maxPct, maxUsd, maxDay, currentPct, currentUsd, peak, peakDay}.
   *  The first row is the first peak, so a series that only rises has a drawdown of 0. */
  function drawdown(dayRows) {
    var rows = dayRows || [], peak = -Infinity, peakDay = null, maxPct = 0, maxUsd = 0, maxDay = null, series = [];
    rows.forEach(function (r) {
      if (r.equity > peak) { peak = r.equity; peakDay = r.day; }
      var usd = Math.max(0, peak - r.equity), pct = peak > 0 ? usd / peak * 100 : 0;
      if (pct > maxPct) { maxPct = pct; maxDay = r.day; }
      if (usd > maxUsd) maxUsd = usd;
      series.push({ day: r.day, equity: r.equity, peak: peak, ddPct: pct, ddUsd: usd });
    });
    var last = series.length ? series[series.length - 1] : null;
    return { series: series, maxPct: maxPct, maxUsd: maxUsd, maxDay: maxDay, currentPct: last ? last.ddPct : 0,
             currentUsd: last ? last.ddUsd : 0, peak: series.length ? peak : null, peakDay: peakDay };
  }

  // ---------- freshness ----------

  var LIVE_UNDER_SEC = 60, DEAD_FROM_SEC = 300;   // the spec's three ages: live under 60 s, stale from 60 s, dead from 5 min

  function toMs(x) {
    if (x === null || x === undefined) return NaN;
    if (typeof x === "number") return x;
    if (x instanceof Object && typeof x.getTime === "function") return x.getTime();
    return Date.parse(x);
  }

  /** 'live' (under 60 s old), 'stale' (60 s up to 5 min), 'dead' (5 min and more, or never fetched, or a time that cannot
   *  be read). `now` and `fetchedAt` are epoch ms, ISO text or a Date; the caller supplies the clock. A fetchedAt in
   *  the future (a skewed clock) counts as age 0. */
  /** The ages at which a panel read every `everySec` turns stale and dead. A panel read every 5 minutes is not stale
   *  between its reads: its limits start from its own interval (stale 60 s after a read is due, dead 5 min after).
   *  With no interval, or one under 60 s, the spec's own ages hold. */
  function freshLimits(everySec) {
    var e = isNum(everySec) && everySec >= LIVE_UNDER_SEC ? everySec : 0;
    return { liveUnder: e + LIVE_UNDER_SEC, deadFrom: e + DEAD_FROM_SEC };
  }
  function freshness(now, fetchedAt, everySec) {
    var n = toMs(now), f = toMs(fetchedAt);
    if (!(n === n) || !(f === f)) return "dead";
    var age = Math.max(0, n - f) / 1000, L = freshLimits(everySec);
    return age < L.liveUnder ? "live" : age < L.deadFrom ? "stale" : "dead";
  }

  // ---------- limits (41.3, A7) ----------
  //
  // No limit value lives here: every limit is read from `limits` (cockpit/public/limits.json, written from the config
  // files). Only the way each is MEASURED is code, and it follows the engine:
  //
  // DAILY ETF TRACK ('etf'): engine/governor.py is handed the WHOLE PAPER ACCOUNT (engine/alpaca_adapter.py
  //   _account_state), not the $2,000 slice (chunk 24.8 is held on ADR-0046). So every row of this track is measured on
  //   the account (equity, last_equity, the account's positions) and says `accountWide: true, measuredOn: 'account'`.
  //   permanent_stop_usd   max(0, deposited - account equity) against limits.account.permanent_stop_usd. `deposited` is
  //                        the daily run's --deposited-usd, not in any config file: pass it as state.depositedUsd or
  //                        the row has no value (status 'unknown').
  //   daily_loss_stop_pct  max(0, last_equity - equity) in dollars against equity * pct / 100.
  //   derisk_/halt_drawdown_pct   percent below the equity peak (the largest `safety_peak` note of the ledger).
  //   max_position_pct     the account position with the least room (index ETFs and BTC/ETH have a 100% cap).
  //   max_order_pct        the largest order created today, as a percent of equity.
  //   max_orders_per_day   the track's orders created today (UTC).
  //   risk_per_trade_pct   needs an order stop; the daily loop's orders carry none, so no value.
  // STOCK and CRYPTO POTS: each limit is measured on the pot (the pot's own equity from mark()), as engine/daytrade/pot.py
  //   and engine/cryptotrade/pot.py do. Day-start equity = the days() row of today's 00:00 UTC (the crypto pot's own day;
  //   the stock pot's day is the New York day, so its figure is an approximation, `dayBasis: 'utc'`). The peak is the
  //   largest of the start, every days() equity and the equity now (the pots also look at every fill, so a peak between
  //   two boundaries can be missed: `peakBasis: 'days'`). The de-risk scaling of a cap applies while the percent below
  //   the peak is at or over derisk_drawdown_pct (the pots' hysteresis down to derisk_resume_pct is not replayed).
  //   stock: max_position_usd (scaled by equity / pot_usd and the de-risk factor, ADR-0051).
  //   crypto: max_position_pct of equity (scaled by the de-risk factor).
  //   both: daily_loss_stop_pct, derisk_/halt_drawdown_pct, risk_per_trade_pct (the largest planned loss, qty * (entry -
  //   stop), of today's ledger decisions, in dollars against equity * pct / 100), max_trades_per_day (null in the config
  //   = no cap, status 'none').
  // LATCHES come only from ledger notes (engine/safety.py): `safety_latch_set` / `safety_latch_cleared` with
  //   latch 'permanent_stop' or 'halt', and `safety_derisk_on` / `safety_derisk_off`. The last note of each kind wins;
  //   a note with a `broker` of another track is ignored (one with no broker counts, as in the pots). The pots read only
  //   the halt latch, so only a halt note counts on a pot. A latch is listed only when a note says it stands.
  // STATUS of a row: 'breached' at or over the limit (over, for per-order caps), 'near' from `nearFrac` (default 0.8,
  //   a display choice) of the limit, 'ok', 'none' (no cap), 'unknown' (no value to measure).

  var LATCH_KINDS = { permanent_stop: 1, halt: 1 };

  function symKey(sym) { return String(sym).replace("/", "").toUpperCase(); }

  /** The standing latches from a ledger's notes: {standing: [{kind, state, at, why}], log: [{kind, state, at}], peak}. */
  function latchesFrom(ledger, broker, onlyHalt) {
    var last = {}, log = [], peak = null;
    (ledger || []).forEach(function (r) {
      if (!r || r.kind !== "note" || !r.payload) return;
      var p = r.payload;
      if (p.broker !== undefined && broker && p.broker !== broker) return;
      var kind = null, state = null;
      if (p.msg === "safety_latch_set" && LATCH_KINDS[p.latch]) { kind = p.latch; state = "set"; }
      else if (p.msg === "safety_latch_cleared" && LATCH_KINDS[p.latch]) { kind = p.latch; state = "cleared"; }
      else if (p.msg === "safety_derisk_on") { kind = "derisk"; state = "on"; }
      else if (p.msg === "safety_derisk_off") { kind = "derisk"; state = "off"; }
      else if (p.msg === "safety_peak" && num(p.peak_equity) > 0) { if (peak === null || num(p.peak_equity) > peak) peak = num(p.peak_equity); return; }
      if (!kind || (onlyHalt && kind !== "halt")) return;
      last[kind] = { kind: kind, state: state, at: r.ts_utc || null, why: p.why || p.reason || null };
      log.push({ kind: kind, state: state, at: r.ts_utc || null });
    });
    var standing = Object.keys(last).map(function (k) { return last[k]; }).filter(function (x) { return x.state === "set" || x.state === "on"; });
    return { standing: standing, log: log, peak: peak };
  }

  function orderNotional(o) {
    var n = num(o.notional);
    if (n > 0) return n;
    var q = num(o.filled_qty), px = num(o.filled_avg_price);
    if (q > 0 && px > 0) return q * px;
    q = num(o.qty); px = num(o.limit_price);
    return q > 0 && px > 0 ? q * px : 0;
  }

  function mkRow(o, nearFrac) {
    var v = o.value === undefined ? null : o.value, l = o.limit === undefined ? null : o.limit;
    var r = { key: o.key, label: o.label, unit: o.unit, value: v, limit: l, distance: null, distanceUsd: null, distancePct: null,
              status: "unknown", measuredOn: o.measuredOn, accountWide: !!o.accountWide, symbol: o.symbol || null,
              latched: !!o.latched, note: o.note || null };
    if (l === null || l === undefined) { r.status = v === null ? "unknown" : "none"; r.limit = null; if (o.noCap) r.status = "none"; return r; }
    if (v === null) return r;
    r.distance = l - v;
    r.distancePct = l > 0 ? r.distance / l * 100 : null;
    r.distanceUsd = o.unit === "usd" ? r.distance : o.usdPerUnit !== undefined ? r.distance * o.usdPerUnit : null;
    var over = o.strict ? v > l + 1e-9 : v >= l - 1e-9;
    r.status = over || o.latched ? "breached" : l > 0 && v / l >= nearFrac ? "near" : "ok";
    return r;
  }

  /** The limits of one track beside their values now. `state`: {track: 'etf'|'stock'|'crypto', now (ms or ISO),
   *  orders (this track's orders), days (this track's days() rows), marked (mark() result: required for stock and crypto),
   *  account ({equity, last_equity, positions: [{symbol, market_value, asset_class}]} from /api/live: required for etf),
   *  depositedUsd (etf permanent stop)}. `limits`: the parsed limits.json. `ledger`: that track's ledger records.
   *  Returns {track, measuredOn: 'account'|'pot', accountWide, equity, peakEquity, peakBasis, drawdownPct, dayBasis,
   *  rows: [{key, label, unit: 'usd'|'pct'|'count', value, limit, distance (limit - value, same unit), distanceUsd,
   *  distancePct (room left as a percent of the limit), status, measuredOn, accountWide, symbol, latched, note}],
   *  latches: [{kind, state, at, why}] (standing only), latchLog, problems}. */
  function pctOf(v, rest) { return typeof v === "number" && isFinite(v) ? v + "% " + rest : "no limit on record"; }
  function limitsView(state, limits, ledger, opts) {
    opts = opts || {};
    var nearFrac = opts.nearFrac > 0 ? opts.nearFrac : 0.8;
    var track = state.track, isEtf = track === "etf", isOpt = track === "options", problems = [];
    if (TRACKS.indexOf(track) < 0) throw new Error("limitsView: track must be one of " + TRACKS.join(", "));
    var cfg = isEtf ? null : limits[track], acc = limits.account, ddl = isEtf || isOpt ? limits.drawdown : cfg;   // the options pot has no de-risk numbers of its own: the shared ADR-0038 ones
    var broker = isEtf ? (limits.etf && limits.etf.broker) : cfg.broker;
    var measuredOn = isEtf ? "account" : "pot";
    var nowMs = toMs(state.now), today = nowMs === nowMs ? new Date(nowMs).toISOString().slice(0, 10) : null;
    var lat = latchesFrom(ledger, broker, !isEtf);   // the pots write and read only the halt latch (engine/daytrade/pot.py)
    if (isOpt) {   // the options pot also halts on an assignment, exercise or expiry (a `note` of msg assignment_seen, plan 43 A10)
      (ledger || []).forEach(function (r) {
        if (r && r.kind === "note" && r.payload && r.payload.msg === "assignment_seen" && r.payload.broker === broker && !lat.standing.some(function (x) { return x.kind === "halt"; })) {
          lat.standing.push({ kind: "halt", state: "set", at: r.ts_utc || null, why: "an assignment, exercise or expiry was seen" });
        }
      });
    }
    var A = state.account || {}, M = state.marked || null;
    var equity = isEtf ? num(A.equity) : (M ? M.equity : NaN);
    if (!(equity === equity)) { problems.push(isEtf ? "no account equity" : "no marked state"); equity = null; }
    var rows = state.days || [];
    var peak = null, peakBasis = isEtf ? "ledger" : "days";
    if (isEtf) peak = lat.peak;
    else {
      peak = cfg.pot_usd;
      rows.forEach(function (r) { if (r.equity > peak) peak = r.equity; });
      if (equity !== null && equity > peak) peak = equity;
    }
    if (isEtf && equity !== null && peak !== null && equity > peak) peak = equity;
    var ddPct = equity !== null && peak > 0 ? Math.max(0, Math.round((peak - equity) / peak * 100 * 1e9) / 1e9) : 0;
    var deriskOn = ddPct >= ddl.derisk_drawdown_pct || lat.standing.some(function (x) { return x.kind === "derisk"; });
    var latched = function (k) { return lat.standing.some(function (x) { return x.kind === k; }); };
    var out = [];
    function add(o) { o.measuredOn = measuredOn; o.accountWide = isEtf; out.push(mkRow(o, nearFrac)); }
    var eq = equity === null ? 0 : equity;
    var created = (state.orders || []).filter(function (o) {
      if (!today || !o.created_at) return false;
      return (track === "stock" || isOpt ? nyDate(o.created_at) : utcDate(o.created_at)) === today;
    });
    var dayStart = null;
    rows.forEach(function (r) { if (r.day === today) dayStart = r.equity; });

    if (isEtf) {
      var dep = state.depositedUsd === undefined || state.depositedUsd === null ? null : Number(state.depositedUsd);
      add({ key: "permanent_stop_usd", label: "Permanent stop (loss since deposit)", unit: "usd", limit: acc.permanent_stop_usd,
            value: dep === null || equity === null ? null : Math.max(0, dep - equity), latched: latched("permanent_stop"),
            note: dep === null ? "no deposit amount on record: the daily run was not given one" : null });
      add({ key: "daily_loss_stop_pct", label: "Daily loss stop", unit: "usd", limit: eq * acc.daily_loss_stop_pct / 100,
            value: equity === null || !(num(A.last_equity) >= 0) ? null : Math.max(0, num(A.last_equity) - equity),
            note: pctOf(acc.daily_loss_stop_pct, "of account equity") });
    } else {
      add({ key: "daily_loss_stop_pct", label: "Daily loss stop", unit: "usd", limit: eq * cfg.daily_loss_stop_pct / 100,
            value: equity === null || dayStart === null ? null : Math.max(0, dayStart - equity),
            note: pctOf(cfg.daily_loss_stop_pct, "of the pot's equity") + (track === "stock" || isOpt ? " (day taken as the UTC day)" : "") + (isOpt ? "; closing a spread stays allowed" : "") });
    }
    add({ key: "derisk_drawdown_pct", label: "De-risk (below the peak)", unit: "pct", limit: ddl.derisk_drawdown_pct,
          value: equity === null || peak === null ? null : ddPct, usdPerUnit: peak ? peak / 100 : undefined, latched: latched("derisk"),
          note: peak === null ? "no equity peak on record" : null });
    add({ key: "halt_drawdown_pct", label: "Halt (below the peak)", unit: "pct", limit: ddl.halt_drawdown_pct,
          value: equity === null || peak === null ? null : ddPct, usdPerUnit: peak ? peak / 100 : undefined, latched: latched("halt"),
          note: peak === null ? "no equity peak on record" : null });

    if (isEtf) {
      var best = null;
      var exSt = {}, exCo = {};
      (acc.index_etf_symbols || []).forEach(function (x) { exSt[symKey(x)] = 1; });
      (acc.crypto_exempt_symbols || []).forEach(function (x) { exCo[symKey(x)] = 1; });
      (A.positions || []).forEach(function (p) {
        var mv = Math.abs(num(p.market_value)), cls = p.asset_class;
        if (!(mv >= 0) || !(eq > 0)) return;
        var exempt = (cls === "us_equity" && exSt[symKey(p.symbol)]) || (cls === "crypto" && exCo[symKey(p.symbol)]);
        var cap = exempt ? 100 : acc.max_position_pct, share = mv / eq * 100;
        if (!best || cap - share < best.cap - best.share) best = { symbol: p.symbol, share: share, cap: cap };
      });
      add({ key: "max_position_pct", label: "Largest position (share of equity)", unit: "pct", limit: best ? best.cap : acc.max_position_pct,
            value: best ? best.share : (equity === null ? null : 0), symbol: best ? best.symbol : null, usdPerUnit: eq / 100, strict: true,
            note: best && best.cap === 100 ? "exempt symbol: capped at 100%" : null });
      var big = 0;
      created.forEach(function (o) { big = Math.max(big, orderNotional(o)); });
      add({ key: "max_order_pct", label: "Largest order today (share of equity)", unit: "pct", limit: acc.max_order_pct,
            value: equity === null || !(eq > 0) ? null : big / eq * 100, usdPerUnit: eq / 100, strict: true });
      add({ key: "max_orders_per_day", label: "Orders today", unit: "count", limit: acc.max_orders_per_day, value: created.length });
      add({ key: "risk_per_trade_pct", label: "Planned loss of a trade", unit: "usd", limit: eq * acc.risk_per_trade_pct / 100, value: null, strict: true,
            note: "the daily loop's orders carry no stop, so there is nothing to measure" });
    } else if (isOpt) {
      var fo = deriskOn ? ddl.derisk_exposure_factor : 1, held = M ? M.units : [], big1 = null;
      held.forEach(function (u) { if (!big1 || u.riskUsd > big1.riskUsd) big1 = u; });
      add({ key: "spread_max_loss_pct", label: "Largest open spread (possible loss, share of equity)", unit: "pct", limit: cfg.spread_max_loss_pct * fo,
            value: equity === null || !(eq > 0) ? null : (big1 ? big1.riskUsd / eq * 100 : 0), symbol: big1 ? big1.key : null, usdPerUnit: eq / 100, strict: true,
            note: deriskOn ? "halved under de-risk (ADR-0038)" : null });
      add({ key: "spread_open_risk_pct", label: "All open spreads (possible loss, share of equity)", unit: "pct", limit: cfg.spread_open_risk_pct * fo,
            value: equity === null || !(eq > 0) || !M ? null : M.openRiskUsd / eq * 100, usdPerUnit: eq / 100, strict: true,
            note: "counts the contracts of unfilled opening orders too" + (deriskOn ? "; halved under de-risk (ADR-0038)" : "") });
      add({ key: "max_orders_per_day", label: "Orders today (New York day)", unit: "count", limit: acc.max_orders_per_day, value: created.length });
    } else {
      var f = deriskOn ? cfg.derisk_exposure_factor : 1;
      var biggest = null;
      (M ? M.positions : []).forEach(function (p) { if (!biggest || p.value > biggest.value) biggest = p; });
      if (track === "stock") {
        add({ key: "max_position_usd", label: "Largest position", unit: "usd", limit: cfg.max_position_usd * Math.max(0, eq) / cfg.pot_usd * f,
              value: equity === null ? null : (biggest ? biggest.value : 0), symbol: biggest ? biggest.symbol : null, strict: true,
              note: "scales with the pot's equity (ADR-0051)" + (deriskOn ? " and the de-risk factor" : "") });
      } else {
        add({ key: "max_position_pct", label: "Largest position (share of equity)", unit: "pct", limit: cfg.max_position_pct * f,
              value: equity === null || !(eq > 0) ? null : (biggest ? biggest.value / eq * 100 : 0), symbol: biggest ? biggest.symbol : null,
              usdPerUnit: eq / 100, strict: true, note: deriskOn ? "cut by the de-risk factor" : null });
      }
      var risk = null;
      (ledger || []).forEach(function (r) {
        if (!r || r.kind !== "decision" || !r.payload || !today || String(r.ts_utc || "").slice(0, 10) !== today) return;
        var p = r.payload, d = p.decision || {}, q = num(p.qty), entry = num(d.entry), stop = num(d.stop);
        if (q > 0 && entry > 0 && stop > 0) risk = Math.max(risk === null ? 0 : risk, q * Math.abs(entry - stop));
      });
      add({ key: "risk_per_trade_pct", label: "Planned loss of a trade", unit: "usd", limit: eq * cfg.risk_per_trade_pct / 100, value: risk, strict: true,
            note: risk === null ? "no decision with a stop today" : pctOf(cfg.risk_per_trade_pct, "of the pot's equity") });
      var buys = created.filter(function (o) { return o.side === "buy"; }).length;
      add({ key: "max_trades_per_day", label: "Trades today", unit: "count", limit: cfg.max_trades_per_day, value: buys, noCap: cfg.max_trades_per_day === null || cfg.max_trades_per_day === undefined,
            note: null });
    }
    return { track: track, measuredOn: measuredOn, accountWide: isEtf, equity: equity, peakEquity: peak, peakBasis: peakBasis,
             drawdownPct: ddPct, dayBasis: isEtf ? "account last_equity" : "utc", rows: out, latches: lat.standing, latchLog: lat.log, problems: problems };
  }

  // ---------- reconcile: the checks strip (41.8, A17) ----------
  //
  // reconcile(tracks, live, ledgers, opts?) -> three checks and an overall verdict, so the page draws the strip with no sums.
  //
  // ARGUMENTS (a missing or failed input is passed as null/undefined and makes the check that needs it `unknown`):
  //   tracks  {etf, stock, crypto, options}: each `Object.assign({}, mark(state, prices), {fills: fillsOf(attribute(orders)[name])})`.
  //           Read: `positions` [{symbol, qty}] (mark's; a crypto buy fee in coin is already out of qty), `pnl` (equity - start),
  //           `fills` an ARRAY from fillsOf (replay().fills is only a count and is not used).
  //   live    the /api/live answer {account, positions, ...}: account.equity, positions [{symbol, qty, side, asset_class}].
  //   ledgers {etf, stock, crypto, options}: arrays of ledger records ({kind, ts_utc, payload}); the `fill` ones are read.
  //   opts    accountBaseUsd (REQUIRED for money; no constant in config/ or engine/ holds the paper account's base, so the
  //           page must give it, or money is `unknown`), qtyTolerance (default QTY_TOL), unplaced (attribute(orders).unknown),
  //           nowMs (the page's clock: without it no fill waits), etfRunCron (the daily ETF run's schedule, architecture.json schedules.etf_order_run).
  // SIGN. Every difference is OURS minus the BROKER's: tracks - broker, pots - account, ledger - broker.
  // STATUS. Each check and the whole: "red" if any difference, else "unknown" if any input is missing, else "ok". `ok` is
  //   status === "ok". Unknown is never ok and never red by itself (but a difference found with a part missing stays red).
  // A difference: {kind, value (signed number), unit ("qty" | "usd" | "fills"), ...detail}.

  var QTY_TOL = 1e-8;      // shares or coins: fractional amounts are 8 decimals; the pots round every sum to 8 (r8)
  var PRICE_TOL = 1e-6;    // a ledger fill price against the broker's average price (both are decimal strings of the same number)
  // Money: the broker books each fill and fee in whole cents, the pots carry 8 decimals. n roundings to the nearest cent
  // add up to about 0.29 * sqrt(n) cents, so the pots may differ from the account by 1 cent * sqrt(fills) (3.5 sigma).
  // The difference is always shown; past the allowance it is red.
  function moneyTol(fills) { return Math.floor(Math.sqrt(fills)) / 100; }

  function isNum(x) { return typeof x === "number" && isFinite(x); }
  function normSym(s) { return String(s || "").toUpperCase().replace("/", ""); }
  // wait: nothing differs yet, but a broker fill is younger than LEDGER_WAIT_MS (or, for the daily ETF run, its next run is not
  // due yet) and its ledger line has not reached the page.
  function status(diffs, reasons, waiting) { return diffs.length ? "red" : reasons.length ? "unknown" : waiting ? "wait" : "ok"; }
  function mkCheck(key, label, diffs, reasons, extra) {
    var st = status(diffs, reasons, extra && extra.waiting && extra.waiting.length);
    var o = { key: key, label: label, status: st, ok: st === "ok", differences: diffs, reasons: reasons };
    Object.keys(extra || {}).forEach(function (k) { o[k] = extra[k]; });
    return o;
  }
  function trackPresent(t, name) { return !!t && !!t[name] && typeof t[name] === "object"; }

  function checkPositions(tracks, live, tol) {
    var reasons = [], diffs = [], rows = [];
    TRACKS.forEach(function (n) { if (!trackPresent(tracks, n) || !Array.isArray(tracks[n].positions)) reasons.push("track " + n + " is not loaded"); });
    if (!live || !Array.isArray(live.positions)) reasons.push("the broker's positions are not loaded");
    if (reasons.length) return mkCheck("positions", "Positions", diffs, reasons, { rows: rows, tolerance: tol });
    var by = {};
    function row(sym, crypto) {
      var k = normSym(sym);
      if (!by[k]) by[k] = { symbol: sym, tracks: { etf: 0, stock: 0, crypto: 0, options: 0 }, trackSum: 0, broker: 0, crypto: false };
      if (crypto) { by[k].crypto = true; by[k].symbol = coinOf(sym) + "/USD"; }
      return by[k];
    }
    TRACKS.forEach(function (n) {
      tracks[n].positions.forEach(function (p) { var r = row(p.symbol, n === "crypto" || String(p.symbol).indexOf("/") >= 0); r.tracks[n] = r8(r.tracks[n] + num(p.qty)); });
    });
    live.positions.forEach(function (p) {
      var q = Math.abs(num(p.qty)); if (String(p.side).toLowerCase() === "short") q = -q;
      var r = row(p.symbol, p.asset_class === "crypto");
      r.broker = r8(r.broker + q);
    });
    Object.keys(by).sort().forEach(function (k) {
      var r = by[k];
      r.trackSum = r8(r.tracks.etf + r.tracks.stock + r.tracks.crypto + r.tracks.options);
      r.diff = r8(r.trackSum - r.broker);
      var bad = !(Math.abs(r.diff) <= tol);
      r.ok = !bad; r.unit = "qty";
      r.kind = !bad ? null : Math.abs(r.trackSum) <= tol ? "broker_only" : Math.abs(r.broker) <= tol ? "tracks_only" : "quantity";
      if (Math.abs(r.trackSum) <= tol && Math.abs(r.broker) <= tol) return;      // flat on both sides: no row
      rows.push(r);
      if (bad) diffs.push({ kind: r.kind, symbol: r.symbol, value: r.diff, unit: "qty", tracks: r.tracks, trackSum: r.trackSum, broker: r.broker });
    });
    return mkCheck("positions", "Positions", diffs, [], { rows: rows, tolerance: tol });
  }

  function checkMoney(tracks, live, opts) {
    var reasons = [], diffs = [];
    var base = opts.accountBaseUsd;
    if (!isNum(base)) reasons.push("the account base (opts.accountBaseUsd) was not given");
    var eq = live && live.account ? num(live.account.equity) : NaN;
    if (!(isFinite(eq))) reasons.push("the account's equity is not loaded");
    var per = {}, sum = 0, nFills = 0;
    TRACKS.forEach(function (n) {
      var v = trackPresent(tracks, n) ? tracks[n].pnl : NaN;
      if (!isNum(v)) reasons.push("track " + n + " has no P&L"); else { per[n] = v; sum += v; nFills += (tracks[n].fills || []).length; }
    });
    var unplaced = [];
    (opts.unplaced || []).forEach(function (o) {
      fillsOf([o]).forEach(function (f) {
        var usd = r8(f.qty * f.price) * (f.side === "sell" ? -1 : 1);
        unplaced.push({ id: f.key, clientOrderId: f.coid, symbol: f.symbol, side: f.side, qty: f.qty, price: f.price, filledAt: f.filledAt, usd: usd });
        diffs.push({ kind: "unplaced_order", value: usd, unit: "usd", id: f.key, clientOrderId: f.coid, symbol: f.symbol, side: f.side, note: "filled order no track owns (signed notional, not P&L): its P&L is in the account and in no pot" });
      });
    });
    var extra = { perTrack: per, potsPnl: null, accountEquity: isFinite(eq) ? eq : null, accountBaseUsd: isNum(base) ? base : null, accountPnl: null, diff: null, tolerance: moneyTol(nFills), unplaced: unplaced };
    if (!reasons.length) {
      extra.potsPnl = sum; extra.accountPnl = eq - base;
      extra.diff = cents(sum - extra.accountPnl);
      if (!(cents(Math.abs(extra.diff) - extra.tolerance) <= 0)) diffs.unshift({ kind: "money", value: extra.diff, unit: "usd", potsPnl: cents(sum), accountPnl: cents(extra.accountPnl) });
    }
    return mkCheck("money", "Money", diffs, reasons, extra);
  }

  // One entry per broker order. An order that filled in parts has one ledger line per part: the entry adds up the
  // parts' quantities and dollars, and its price is their quantity-weighted average. When the parts add up to more
  // than the largest cumulative_qty any of them names, the ledger holds a line twice: the entry carries `extraQty`.
  function ledgerFills(records) {
    var groups = {}, order = [];
    (records || []).forEach(function (r) {
      if (!(r && r.kind === "fill" && r.payload)) return;
      var p = r.payload, id = p.order_id, g = groups[id];
      if (!g) { g = groups[id] = { orderId: id, symbol: p.symbol, side: p.side, qty: 0, usd: 0, cumQty: NaN, ts: r.ts_utc, lines: 0 }; order.push(id); }
      var q = num(p.qty), cq = num(p.cumulative_qty);
      g.lines++; g.qty += q; g.usd += q * num(p.price);
      if (isNum(cq) && !(cq <= g.cumQty)) g.cumQty = cq;
      if (Date.parse(r.ts_utc) > Date.parse(g.ts)) g.ts = r.ts_utc;
    });
    return order.map(function (id) {
      var g = groups[id], qty = rq(g.qty), extra = isNum(g.cumQty) ? rq(qty - g.cumQty) : 0;
      return { orderId: id, symbol: g.symbol, side: g.side, qty: qty, usd: g.usd, price: qty ? g.usd / qty : NaN, ts: g.ts, lines: g.lines,
               extraQty: extra > QTY_TOL ? extra : 0 };
    });
  }

  // The options pot's ledger holds one fill record for each part of a two-leg order (contracts, `net_price` a share); the
  // broker's order list gives the whole order (spreadFills). Both are brought to the entry shape above, keyed by the order's
  // client_order_id, with the price in dollars a contract (net x 100), so a difference in dollars is a difference in money.
  function ledgerSpreadFills(records) {
    var groups = {}, order = [];
    (records || []).forEach(function (r) {
      if (!(r && r.kind === "fill" && r.payload)) return;
      var p = r.payload, id = p.client_order_id, g = groups[id];
      if (!g) { g = groups[id] = { orderId: id, symbol: p.unit, side: p.intent, qty: 0, usd: 0, ts: r.ts_utc, lines: 0 }; order.push(id); }
      var q = num(p.qty);
      g.lines++; g.qty += q; g.usd += q * r8(num(p.net_price) * SPREAD_MULT);
      var at = p.filled_at || r.ts_utc;
      if (Date.parse(at) > Date.parse(g.ts)) g.ts = at;
    });
    return order.map(function (id) {
      var g = groups[id], qty = rq(g.qty);
      return { orderId: id, symbol: g.symbol, side: g.side, qty: qty, usd: g.usd, price: qty ? g.usd / qty : NaN, ts: g.ts, lines: g.lines, extraQty: 0 };
    });
  }
  function brokerSpreadFills(fills) {
    return (fills || []).map(function (f) { return { key: f.coid, symbol: f.symbol, side: f.side, qty: f.qty, price: r8(f.price * SPREAD_MULT), filledAt: f.filledAt }; });
  }

  // A trader writes a fill's ledger line seconds after the fill, but the page reads the ledger through GitHub's copy, which
  // can be minutes old. A broker fill this young with no ledger line yet is waiting, not a difference; older, it is red.
  var LEDGER_WAIT_MS = 10 * 60000;

  // The daily ETF run is different: it sends its orders after the close, they fill at the next open, and it writes their fill
  // lines at its NEXT run. So a filled ETF order that the ledger already names (its `order` record, or the "order submitted"
  // note with the broker's order id) is waiting until that run is due, plus ETF_RUN_SLACK_MS for a late run and GitHub's
  // copy; after that it is red like any other. An ETF fill of an order the ledger does not name gets the ten minutes above,
  // and so does every ETF fill when the schedule is not given. Once the ledger has a line later than the fill and no fill
  // line, the fill is `missing_in_ledger` at once, whatever the hour.
  // The schedule is not typed here: the page gives reconcile `etfRunCron`, architecture.json's schedules.etf_order_run,
  // which scripts/cockpit_architecture.py ties to the one cron line of .github/workflows/paper-run.yml.
  var ETF_RUN_SLACK_MS = 60 * 60000;
  /** A cron line of the form "minute hour * * days" (UTC; days 0-7 with 0 and 7 = Sunday, as a list of numbers and ranges)
   *  as {minute, hour, days: [0..6]}; null for anything else. */
  function dailyCron(cron) {
    var f = String(cron || "").trim().split(/\s+/);
    if (f.length !== 5 || f[2] !== "*" || f[3] !== "*" || !/^\d+$/.test(f[0]) || !/^\d+$/.test(f[1]) || !/^\d(-\d)?(,\d(-\d)?)*$/.test(f[4])) return null;
    var days = [];
    f[4].split(",").forEach(function (part) {
      var ab = part.split("-"), a = Number(ab[0]), b = ab.length > 1 ? Number(ab[1]) : a;
      for (var d = a; d <= b; d++) days.push(d % 7);
    });
    var minute = Number(f[0]), hour = Number(f[1]);
    return minute < 60 && hour < 24 && days.length ? { minute: minute, hour: hour, days: days } : null;
  }
  /** The first run of `cron` (dailyCron's form) strictly after `afterMs` (epoch ms), as epoch ms; NaN when the cron is not read. */
  function nextEtfRunMs(afterMs, cron) {
    var c = dailyCron(cron);
    if (!c || !isNum(afterMs)) return NaN;
    var d = new Date(afterMs), t = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate(), c.hour, c.minute);
    for (var i = 0; i < 8; i++, t += 86400000) if (t > afterMs && c.days.indexOf(new Date(t).getUTCDay()) >= 0) return t;
    return NaN;
  }

  function checkLedgers(tracks, ledgers, nowMs, etfRunCron) {
    var reasons = [], diffs = [], rows = [], waitingAll = [];
    TRACKS.forEach(function (n) {
      var recs = ledgers ? ledgers[n] : null, tr = tracks ? tracks[n] : null;
      if (!Array.isArray(recs)) { reasons.push("ledger " + n + " is not loaded"); rows.push({ track: n, status: "unknown", ok: false, reason: "ledger not loaded", differences: [] }); return; }
      if (!tr || !Array.isArray(tr.fills)) { reasons.push("the broker's fills for " + n + " are not loaded"); rows.push({ track: n, status: "unknown", ok: false, reason: "broker fills not loaded", differences: [] }); return; }
      var opt = n === "options", lf = opt ? ledgerSpreadFills(recs) : ledgerFills(recs), bf = opt ? brokerSpreadFills(tr.fills) : tr.fills, td = [];
      var lastTs = 0;
      recs.forEach(function (r) { var t = r && Date.parse(r.ts_utc); if (t > lastTs) lastTs = t; });
      var byId = {}, usedL = {};
      lf.forEach(function (f, i) { (byId[f.orderId] = byId[f.orderId] || []).push(i); });
      var named = {};   // etf only: the orders its ledger already names, by broker order id ("o:") and client order id ("c:")
      if (n === "etf") recs.forEach(function (r) {
        var p = r && r.payload; if (!p) return;
        if (r.kind === "order" && p.client_order_id) named["c:" + p.client_order_id] = true;
        if (r.kind === "note" && p.order_id) named["o:" + p.order_id] = true;
      });
      var behind = [], waiting = [];
      bf.forEach(function (b) {
        var idxs = byId[b.key];
        if (!idxs || !idxs.length) {
          var at = Date.parse(b.filledAt);
          var run = n === "etf" && (named["o:" + b.key] || (b.coid && named["c:" + b.coid])) ? nextEtfRunMs(at, etfRunCron) : NaN;
          var daily = isNum(run), until = daily ? run + ETF_RUN_SLACK_MS : at + LEDGER_WAIT_MS;
          if (at > lastTs) {
            if (isNum(nowMs) && nowMs < until) waiting.push({ fill: b, until: until, why: daily ? "daily_run" : "github" }); else behind.push(b);
          }
          else td.push({ kind: "missing_in_ledger", track: n, value: -1, unit: "fills", orderId: b.key, symbol: b.symbol, side: b.side, usd: -r8(b.qty * b.price), filledAt: b.filledAt });
          return;
        }
        var l = lf[idxs.shift()]; usedL[lf.indexOf(l)] = true;
        if (l.extraQty) td.push({ kind: "ledger_duplicate", track: n, value: l.lines, unit: "fills", orderId: l.orderId, symbol: l.symbol, side: l.side, usd: r8(l.extraQty * l.price), ts: l.ts });
        // the broker's average price is rounded, so an order filled in parts is compared in dollars, to half a cent
        var dq = l.qty - b.qty, dp = l.price - b.price, du = l.usd - b.qty * b.price;
        if (!(Math.abs(dq) <= QTY_TOL) || (l.lines > 1 ? !(Math.abs(du) < 0.005) : !(Math.abs(dp) <= PRICE_TOL))) {
          td.push({ kind: "mismatch", track: n, value: r8(l.qty * l.price - b.qty * b.price), unit: "usd", orderId: b.key, symbol: b.symbol,
                    ledger: { qty: l.qty, price: l.price }, broker: { qty: b.qty, price: b.price } });
        }
      });
      lf.forEach(function (l, i) {
        if (usedL[i]) return;
        var dup = bf.some(function (b) { return b.key === l.orderId; });
        td.push({ kind: dup ? "ledger_duplicate" : "missing_at_broker", track: n, value: 1, unit: "fills", orderId: l.orderId, symbol: l.symbol, side: l.side, usd: r8(l.qty * l.price), ts: l.ts });
      });
      var behindInfo = null;
      if (behind.length) {
        behind.sort(function (a, b) { return Date.parse(a.filledAt) - Date.parse(b.filledAt); });
        var busd = r8(behind.reduce(function (a, b) { return a + b.qty * b.price; }, 0));
        behindInfo = { count: behind.length, usd: busd, since: behind[0].filledAt, orderIds: behind.map(function (b) { return b.key; }),
                       ledgerLastLine: lastTs ? new Date(lastTs).toISOString() : null };
        td.push({ kind: "behind", track: n, value: -behind.length, unit: "fills", usd: -busd, since: behindInfo.since, orderIds: behindInfo.orderIds });
      }
      var lUsd = r8(lf.reduce(function (a, f) { return a + f.usd; }, 0)), bUsd = r8(bf.reduce(function (a, f) { return a + f.qty * f.price; }, 0));
      var rec = null;
      recs.forEach(function (r) { if (r && r.kind === "reconcile" && r.payload) rec = { ok: r.payload.ok, ts: r.ts_utc, reasons: (r.payload.differences || []).map(function (d) { return d.diff || d.item; }) }; });
      var waitInfo = null;
      if (waiting.length) {
        waiting.sort(function (a, b) { return Date.parse(a.fill.filledAt) - Date.parse(b.fill.filledAt); });
        // until: the first moment one of them turns red. why: "daily_run" when every one waits for the ETF run, else "github".
        waitInfo = { count: waiting.length, usd: r8(waiting.reduce(function (a, w) { return a + w.fill.qty * w.fill.price; }, 0)), since: waiting[0].fill.filledAt,
                     until: new Date(Math.min.apply(null, waiting.map(function (w) { return w.until; }))).toISOString(),
                     why: waiting.every(function (w) { return w.why === "daily_run"; }) ? "daily_run" : "github",
                     orderIds: waiting.map(function (w) { return w.fill.key; }) };
        waitingAll.push(Object.assign({ track: n }, waitInfo));
      }
      var st = td.length ? "red" : waiting.length ? "wait" : "ok";
      rows.push({ track: n, status: st, ok: st === "ok", ledgerCount: lf.length, brokerCount: bf.length, countDiff: lf.length - bf.length,
                  ledgerUsd: lUsd, brokerUsd: bUsd, usdDiff: cents(lUsd - bUsd), behind: behindInfo, waiting: waitInfo, lastLedgerLine: lastTs ? new Date(lastTs).toISOString() : null,
                  engineReconcile: rec, differences: td });
      td.forEach(function (d) { diffs.push(d); });
    });
    return mkCheck("ledgers", "Ledgers", diffs, reasons, { rows: rows, waiting: waitingAll, waitMinutes: LEDGER_WAIT_MS / 60000 });
  }

  function reconcile(tracks, live, ledgers, opts) {
    opts = opts || {};
    var tol = isNum(opts.qtyTolerance) ? opts.qtyTolerance : QTY_TOL;
    var checks = [checkPositions(tracks, live, tol), checkMoney(tracks, live, opts), checkLedgers(tracks, ledgers, opts.nowMs, opts.etfRunCron)];
    var any = function (s) { return checks.some(function (c) { return c.status === s; }); };
    var st = any("red") ? "red" : any("unknown") ? "unknown" : any("wait") ? "wait" : "ok";
    return { ok: st === "ok", status: st, checks: checks, byKey: { positions: checks[0], money: checks[1], ledgers: checks[2] } };
  }



  // ---------- real money (41.9, A18) ----------

  var REAL_STALE_HOURS = 36;
  // The three real-money tracks of ADR-0064, in the order of TRACKS. A slot is empty until a track goes live: no number.
  var REAL_SLOTS = [
    { track: "etf", name: "Daily ETF loop" },
    { track: "stock", name: "Stock day trader" },
    { track: "crypto", name: "Crypto day trader" }
  ];

  /** The page's view of the /api/real answer. `now` is epoch ms, ISO text or a Date (the caller supplies the clock).
   *  Returns { accounts, empty, anyStale, staleAfterHours, slots }: each account is the answer's account plus
   *  `ageHours` (null when its time cannot be read; a time in the future counts as 0) and `stale` (36 hours or more, or
   *  unreadable). `empty` is true when there are no accounts: the page says nothing has been copied yet. `slots` is
   *  always the three real-money tracks, each { track, name, empty: true, label: "not live" } and nothing else. */
  function realView(realAnswer, now) {
    var list = realAnswer && Array.isArray(realAnswer.accounts) ? realAnswer.accounts : [];
    var n = toMs(now);
    var accounts = list.map(function (a) {
      var t = toMs(a && a.as_of_utc);
      var age = n === n && t === t ? Math.max(0, n - t) / 3600000 : null;
      var out = {};
      Object.keys(a || {}).forEach(function (k) { out[k] = a[k]; });
      out.ageHours = age;
      out.stale = age === null || age >= REAL_STALE_HOURS;
      return out;
    });
    return {
      accounts: accounts, empty: accounts.length === 0, anyStale: accounts.some(function (a) { return a.stale; }),
      staleAfterHours: REAL_STALE_HOURS,
      slots: REAL_SLOTS.map(function (s) { return { track: s.track, name: s.name, empty: true, label: "not live" }; })
    };
  }

  // ---------- events: the one list the chart, the tape and the decision cards agree on (marks chunk, A?marks) ----------

  /** The ledger notes that are an agent's own act and so a mark of their own. Every other note (stop_placed, order_final,
   *  dry_run, a latch ...) is the bookkeeping of an order and rides on that order's event. */
  var NOTE_MSGS = ["target_sell", "agent_hold"];   // agent_hold (spec 42, 42.9): an agent's hold, one note and no order

  function recSeq(r, i) { return r && r.seq !== undefined && r.seq !== null ? r.seq : i + 1; }
  function isoOf(t) { var ms = Date.parse(t); return ms === ms ? new Date(ms).toISOString() : null; }
  function isStopTyped(o) { var t = o && (o.type || o.order_type); return t === "stop" || t === "stop_limit" || t === "trailing_stop"; }
  /** A client_order_id with its `-stop` tail taken off: the id of the order a crypto stop belongs to. */
  function baseCoid(id) { return typeof id === "string" ? id.replace(/-stop$/, "") : id; }
  /** What the id itself says about an order, nothing more: "stop" (`...-stop`), "flatten" (`-f-`), "sell" (`-sell-`) or null. */
  function idSuffix(id) {
    if (typeof id !== "string") return null;
    if (/-stop$/.test(id)) return "stop";
    if (/-f-/.test(id)) return "flatten";
    if (/-sell-/.test(id)) return "sell";
    return null;
  }

  /** One ordered list (oldest first) of what happened on ONE track, from its broker orders and its ledger records.
   *    events(orders, ledger, opts) -> [event]
   *    orders: that track's top-level broker orders (core.attribute), legs nested; ledger: that track's ledger records.
   *    opts: {track ('etf'|'stock'|'crypto'; stamps the events and builds the ids of ledger events), closed (replay().closed:
   *           the realized result of each closing fill)}.
   *  event = {id (stable), kind: "buy"|"sell"|"stop_out"|"refusal"|"note"|"decision", at (UTC ISO), track, symbol, side?, qty?,
   *    price?, pnl? (realized, a closing fill only), orderId?, parentOrderId?, clientOrderId?, decisionCoid?, leg? ("stop_loss"|
   *    "take_profit"|null), suffix? (what the id says: "stop"|"flatten"|"sell"|null), from ("broker"|"ledger"), ledgerSeqs: [..],
   *    records: {order, parentOrder, decision, ledgerOrder, exitOrder (a sell's own `order` ledger record: it holds `why`), fill, refusal, note, related: [bookkeeping notes]}}.
   *  An `agent_hold` note is a "note" event with hold: true and no side.
   *  A fill is one event: "buy" for a buy, "stop_out" for a sell by a stop order (a filled stop or stop-limit order or leg,
   *  a `-stop` client_order_id, or a ledger fill whose `leg` is stop_loss), "sell" for any other sell. Each ledger refusal and
   *  each agent note (NOTE_MSGS) is one event; a decision whose order never filled is a "decision" event. The id of a fill
   *  is the broker's order (or leg) id; of the others '<track>-seq-<ledger seq>'. Records join by client_order_id (a crypto
   *  stop is '<parent>-stop', a stock bracket leg rides with its parent); the daily loop's decision, which has no
   *  client_order_id, joins to the ledger `order` line that follows it with the same symbol and signal date. */
  function events(orders, ledger, opts) {
    opts = opts || {};
    var track = opts.track || null, recs = (ledger || []).filter(function (r) { return r && typeof r === "object" && r.payload; });
    var closedBy = {};
    (opts.closed || []).forEach(function (c) { closedBy[c.key] = (closedBy[c.key] || 0) + c.pnl; });

    // ledger side
    var decisions = {}, ledgerOrders = {}, ledgerFills = [], notes = [], decisionRecs = [];
    recs.forEach(function (r, i) {
      var p = r.payload, kind = r.kind;
      if (kind === "decision") {
        var coid = p.client_order_id || null, o = p.intended_orders && p.intended_orders[0];
        if (!coid && o) {
          for (var j = i + 1; j < recs.length; j++) {
            var rj = recs[j];
            if (rj.kind === "decision") break;
            var oj = rj.kind === "order" && rj.payload.order;
            if (oj && oj.symbol === o.symbol && (oj.signal_date || null) === (o.signal_date || null)) { coid = rj.payload.client_order_id || null; break; }
          }
        }
        decisionRecs.push({ rec: r, coid: coid });
        if (coid && !decisions[coid]) decisions[coid] = r;
      } else if (kind === "order") { if (p.client_order_id && !ledgerOrders[p.client_order_id]) ledgerOrders[p.client_order_id] = r; }
      else if (kind === "fill") ledgerFills.push(r);
      else if (kind === "note") notes.push(r);
    });

    // the broker's orders: every order and nested leg by id
    var byId = {};
    (orders || []).forEach(function (o) { byId[o.id] = { order: o, parent: null }; (o.legs || []).forEach(function (l) { byId[l.id] = { order: l, parent: o }; }); });

    var out = [], usedLedgerFill = {};
    function seqsOf(list) { var s = []; list.forEach(function (r) { if (r && s.indexOf(recSeq(r, recs.indexOf(r))) < 0) s.push(recSeq(r, recs.indexOf(r))); }); return s.sort(function (a, b) { return a - b; }); }
    function notesFor(key, parentKey, ownCoid) {
      return notes.filter(function (n) {
        var p = n.payload;
        if (NOTE_MSGS.indexOf(p.msg) >= 0) return false;
        if (p.order_id && (p.order_id === key || p.order_id === parentKey)) return true;
        if ((p.legs || []).some(function (l) { return l.order_id === key; })) return true;
        return !!ownCoid && (p.client_order_id === ownCoid || p.parent_client_order_id === ownCoid);
      });
    }
    function ledgerFillFor(f) {
      for (var i = 0; i < ledgerFills.length; i++) {
        var lf = ledgerFills[i], p = lf.payload;
        if (usedLedgerFill[i]) continue;
        if (p.order_id === f.key || (p.client_order_id === f.coid && p.side === f.side && Math.abs(num(p.qty) - f.qty) < 1e-8 && Math.abs(num(p.price) - f.price) < 1e-6 && (!p.order_id || !byId[p.order_id]))) { usedLedgerFill[i] = true; return lf; }
      }
      return null;
    }
    function fillKind(side, order, lf, coid) {
      if (side === "buy") return "buy";
      var stopLeg = lf && lf.payload.leg === "stop_loss";
      return stopLeg || isStopTyped(order) || /-stop$/.test(coid || "") ? "stop_out" : "sell";
    }

    fillsOf(orders || []).forEach(function (f) {
      var ref = byId[f.key] || { order: null, parent: null }, own = ref.order ? ref.order.client_order_id : f.coid;
      var base = baseCoid(f.coid), dec = decisions[base] || null, lo = ledgerOrders[base] || ledgerOrders[f.coid] || null, lf = ledgerFillFor(f);
      var rel = notesFor(f.key, f.parentKey, ref.parent ? null : own);
      var kind = fillKind(f.side, ref.order, lf, own);
      var leg = lf && lf.payload.leg ? lf.payload.leg : ref.parent ? (isStopTyped(ref.order) ? "stop_loss" : "take_profit") : null;
      var ev = {
        id: String(f.key), kind: kind, at: isoOf(f.filledAt), track: track, symbol: f.symbol, side: f.side, qty: f.qty, price: f.price,
        orderId: String(f.key), parentOrderId: f.parentKey ? String(f.parentKey) : null, clientOrderId: f.coid, decisionCoid: dec ? base : null,
        leg: leg, suffix: idSuffix(own) || idSuffix(f.coid), from: "broker",
        records: { order: ref.order, parentOrder: ref.parent, decision: dec, ledgerOrder: lo, exitOrder: f.side === "sell" ? ledgerOrders[f.coid] || ledgerOrders[own] || null : null, fill: lf, refusal: null, note: null, related: rel }
      };
      if (closedBy[f.key] !== undefined) ev.pnl = closedBy[f.key];
      ev.ledgerSeqs = seqsOf([dec, lo, lf].concat(rel));
      out.push(ev);
    });

    // a ledger fill with no broker order behind it still happened: one event, said to come from the ledger
    ledgerFills.forEach(function (lf, i) {
      if (usedLedgerFill[i]) return;
      var p = lf.payload;
      if (p.order_id && byId[p.order_id]) return;
      var base = baseCoid(p.client_order_id), dec = decisions[base] || null, lo = ledgerOrders[base] || null, at = isoOf(p.filled_at || lf.ts_utc);
      var rel = notesFor(p.order_id, null, p.client_order_id), seq = recSeq(lf, recs.indexOf(lf));
      var ev = {
        id: p.order_id ? String(p.order_id) : (track + "-seq-" + seq), kind: fillKind(p.side, null, lf, p.client_order_id), at: at, track: track, symbol: p.symbol, side: p.side, qty: num(p.qty), price: num(p.price),
        orderId: p.order_id ? String(p.order_id) : null, parentOrderId: null, clientOrderId: p.client_order_id || null, decisionCoid: dec ? base : null,
        leg: p.leg || null, suffix: idSuffix(p.client_order_id), from: "ledger",
        records: { order: null, parentOrder: null, decision: dec, ledgerOrder: lo, exitOrder: p.side === "sell" ? ledgerOrders[p.client_order_id] || null : null, fill: lf, refusal: null, note: null, related: rel }
      };
      if (p.order_id && closedBy[p.order_id] !== undefined) ev.pnl = closedBy[p.order_id];
      ev.ledgerSeqs = seqsOf([dec, lo, lf].concat(rel));
      out.push(ev);
    });

    var filledCoids = {};
    out.forEach(function (e) { if (e.decisionCoid) filledCoids[e.decisionCoid] = true; });

    decisionRecs.forEach(function (d) {
      if (d.coid && filledCoids[baseCoid(d.coid)]) return;
      var p = d.rec.payload, dd = p.decision || {}, io = p.intended_orders && p.intended_orders[0] || {}, seq = recSeq(d.rec, recs.indexOf(d.rec));
      out.push({
        id: track + "-seq-" + seq, kind: "decision", at: isoOf(d.rec.ts_utc), track: track, symbol: dd.symbol || p.symbol || io.symbol || null,
        side: io.side || "buy", clientOrderId: d.coid, decisionCoid: d.coid, leg: null, suffix: null, from: "ledger",
        qty: num(p.qty !== undefined ? p.qty : io.qty), price: num(dd.entry !== undefined ? dd.entry : io.est_price),
        records: { order: null, parentOrder: null, decision: d.rec, ledgerOrder: d.coid ? ledgerOrders[d.coid] || null : null, fill: null, refusal: null, note: null, related: [] },
        ledgerSeqs: seqsOf([d.rec, d.coid ? ledgerOrders[d.coid] : null])
      });
      var none = noOrderOf(p);
      if (none) { out[out.length - 1].noOrder = none; delete out[out.length - 1].side; }
    });
    out.forEach(function (e) { if (e.kind === "decision") { if (!(e.qty === e.qty)) delete e.qty; if (!(e.price === e.price)) delete e.price; } });

    recs.forEach(function (r, i) {
      var p = r.payload, seq = recSeq(r, i);
      if (r.kind === "refusal") {
        var dd = p.decision || {};
        out.push({
          id: track + "-seq-" + seq, kind: "refusal", at: isoOf(r.ts_utc), track: track, symbol: dd.symbol || p.symbol || null, side: p.command === "sell" ? "sell" : "buy",
          clientOrderId: p.client_order_id || null, decisionCoid: null, leg: null, suffix: null, from: "ledger",
          records: { order: null, parentOrder: null, decision: null, ledgerOrder: null, fill: null, refusal: r, note: null, related: [] }, ledgerSeqs: [seq]
        });
      } else if (r.kind === "note" && NOTE_MSGS.indexOf(p.msg) >= 0) {
        var coid = p.client_order_id || null, bo = null;
        for (var k in byId) if (byId[k].order.client_order_id === coid && coid) bo = byId[k].order;
        out.push({
          id: track + "-seq-" + seq, kind: "note", at: isoOf(r.ts_utc), track: track, symbol: p.symbol || null, side: "sell", clientOrderId: coid, decisionCoid: null,
          orderId: bo ? String(bo.id) : null, leg: null, suffix: idSuffix(coid), from: "ledger",
          records: { order: bo, parentOrder: null, decision: null, ledgerOrder: coid ? ledgerOrders[coid] || null : null, fill: null, refusal: null, note: r, related: [] }, ledgerSeqs: [seq]
        });
        var last = out[out.length - 1];
        if (p.msg === "agent_hold") { last.side = null; last.hold = true; return; }   // a hold has no side, size or price of an order
        if (p.qty !== undefined && num(p.qty) === num(p.qty)) last.qty = num(p.qty);
        if (p.price !== undefined && p.price !== null && num(p.price) === num(p.price)) last.price = num(p.price);
      }
    });

    out.forEach(function (e) { e.__t = Date.parse(e.at); e.__s = e.ledgerSeqs.length ? e.ledgerSeqs[e.ledgerSeqs.length - 1] : 0; });
    out.sort(function (a, b) { return (a.__t - b.__t) || (a.__s - b.__s) || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0); });
    out.forEach(function (e) { delete e.__t; delete e.__s; });
    return out;
  }


  // ---------- passed over: what a session saw and did not trade ----------

  function str(x) { return typeof x === "string" && x.trim() !== "" ? x : null; }
  function numOrNull(x) { return typeof x === "number" && x === x && isFinite(x) ? x : null; }
  /** The skip log of one day file (analytics route): `file.passed_over`, one record for each candidate the session saw and did not trade.
   *  Returns {date, rows, count, gained, sumR, withResult, forCash}. A row is {symbol, seenUtc|null, outcome|null, why, resultR|null,
   *  resultPct|null, exitKind|null, missing|null}, in the file's own order. `why` is the record's reason, else its refusal_code, else
   *  "No reason on record". `missing` is, for a record with no result_r, the `why` sentence of the file's `missing` entry for
   *  "passed_over <symbol>" (the first one, preferring field result_r), else null. gained counts result_r > 0; sumR adds the
   *  result_r that are not null (a null is no result, never a zero). forCash counts reason "cap" and refusal_code "cash_short";
   *  it is null when no record carries the `outcome` key (a file written before the skip log, which holds no reasons). */
  function passedOver(file) {
    var f = file && typeof file === "object" ? file : {};
    var list = Array.isArray(f.passed_over) ? f.passed_over : [], miss = Array.isArray(f.missing) ? f.missing : [];
    var sentence = function (symbol) {
      var first = null;
      for (var i = 0; i < miss.length; i++) {
        var m = miss[i];
        if (!m || m.where !== "passed_over " + symbol || str(m.why) === null) continue;
        if (m.field === "result_r") return m.why;
        if (first === null) first = m.why;
      }
      return first;
    };
    var rows = [], gained = 0, sum = 0, withResult = 0, cash = 0, anyOutcome = false;
    list.forEach(function (r) {
      r = r && typeof r === "object" ? r : {};
      var R = numOrNull(r.result_r);
      if (R !== null) { withResult++; sum += R; if (R > 0) gained++; }
      if (Object.prototype.hasOwnProperty.call(r, "outcome")) anyOutcome = true;
      if (r.reason === "cap" || r.refusal_code === "cash_short") cash++;
      rows.push({
        symbol: typeof r.symbol === "string" ? r.symbol : "", seenUtc: str(r.seen_utc), outcome: str(r.outcome), why: str(r.reason) || str(r.refusal_code) || "No reason on record",
        resultR: R, resultPct: numOrNull(r.result_pct), exitKind: str(r.exit_kind), missing: R === null ? sentence(r.symbol) : null
      });
    });
    return { date: typeof f.date === "string" ? f.date : null, rows: rows, count: rows.length, gained: gained, sumR: Math.round(sum * 1e6) / 1e6, withResult: withResult, forCash: anyOutcome ? cash : null };
  }


  // ---------- OPTIONS LEDGER RECORDS (spec 41, options view) ----------
  // One reader of what the options pot's own ledger says besides its fills: the agent's decision, a close's request and its `why`,
  // refusals (with `facts` and `order_size` when the line has them), holds, assignments, guard runs, shadow units and the marks
  // of every unit over time. Nothing is computed from these: each field is carried as the line holds it, `null` when absent.
  // An event's id is 'options-seq-<seq of its line>': an order's own line (the decision and the close request join it by
  // client_order_id), a refusal's, a hold's, an assignment's, a guard run's, or a close request that no order followed.

  /** "SPY call 717/722 2027-01-15" from a unit key "SPY|2027-01-15|call|717|722" (the key's own parts, bought strike first). */
  function unitWords(key) {
    var p = String(key || "").split("|");
    return p.length === 5 ? p[0] + " " + p[2] + " " + p[3] + "/" + p[4] + " " + p[1] : String(key || "");
  }

  /** {events (oldest first), marks: {units: {key: [{at, ms, value, basis}]}, shadow: {key: [...]}}, shadows [...], guardRuns [...], holds, assignments}. */
  function spreadRecords(ledger) {
    var recs = (ledger || []).filter(function (r) { return r && typeof r === "object" && r.payload && typeof r.payload === "object"; });
    var byCoid = { decision: {}, close: {}, fills: {}, final: {} };
    function seqOf(r, i) { return r.seq === undefined ? i + 1 : r.seq; }
    function line(r, i) { return { seq: seqOf(r, i), at: r.ts_utc || r.ts || null, kind: r.kind, payload: r.payload }; }
    recs.forEach(function (r, i) {
      var p = r.payload, c = p.client_order_id;
      if (!c) return;
      if (r.kind === "decision") byCoid.decision[c] = line(r, i);
      else if (r.kind === "note" && p.msg === "close_request") byCoid.close[c] = line(r, i);
      else if (r.kind === "fill") (byCoid.fills[c] = byCoid.fills[c] || []).push(line(r, i));
      else if (r.kind === "note" && p.msg === "order_final") byCoid.final[c] = line(r, i);
    });
    var events = [], marks = { units: {}, shadow: {} }, shadows = [], guardRuns = [], holds = [], assignments = [], latches = [], ordered = {};
    function ev(r, i, kind, unit, extra) {
      var l = line(r, i), p = r.payload;
      return Object.assign({ id: "options-seq-" + l.seq, seq: l.seq, at: l.at || p.at || null, track: "options", kind: kind, unit: unit || null, symbol: unit ? unitWords(unit) : null,
                             ledgerSeqs: [l.seq], records: {} }, extra || {});
    }
    recs.forEach(function (r, i) {
      var p = r.payload, c = p.client_order_id, e;
      if (r.kind === "order") {
        e = ev(r, i, p.intent === "close" ? "close" : "open", p.unit, { coid: c || null });
        ordered[c] = true;
        e.records.order = line(r, i);
        if (byCoid.decision[c]) { e.records.decision = byCoid.decision[c]; e.ledgerSeqs.push(byCoid.decision[c].seq); }
        if (byCoid.close[c]) { e.records.closeRequest = byCoid.close[c]; e.ledgerSeqs.push(byCoid.close[c].seq); }
        e.records.fills = byCoid.fills[c] || [];
        e.records.fills.forEach(function (f) { e.ledgerSeqs.push(f.seq); });
        e.records.final = byCoid.final[c] || null;
        if (e.records.final) e.ledgerSeqs.push(e.records.final.seq);
        e.ledgerSeqs.sort(function (a, b) { return a - b; });
        events.push(e);
      } else if (r.kind === "refusal") {
        e = ev(r, i, "refusal", p.unit, { coid: c || null });
        var dd = p.decision && typeof p.decision === "object" ? p.decision : null;
        if (!e.unit && dd && dd.underlying) e.symbol = dd.underlying + (dd.right ? " " + dd.right : "") + (dd.long_strike !== undefined ? " " + dd.long_strike + "/" + dd.short_strike : "") + (dd.expiry ? " " + dd.expiry : "");
        e.records.refusal = line(r, i);
        events.push(e);
      } else if (r.kind === "note") {
        if (p.msg === "close_request" && !ordered[c] && !recs.some(function (x) { return x.kind === "order" && x.payload && x.payload.client_order_id === c; })) {
          e = ev(r, i, "close", p.unit, { coid: c || null, noOrder: true });
          e.records.closeRequest = line(r, i); events.push(e);
        } else if (p.msg === "agent_hold") {
          e = ev(r, i, "hold", p.unit); e.records.note = line(r, i); events.push(e); holds.push(e);
        } else if (p.msg === "assignment_seen") {
          e = ev(r, i, "assignment", p.unit); e.records.note = line(r, i); events.push(e); assignments.push(e);
        } else if (p.msg === "guard_run") {
          e = ev(r, i, "guard", null); e.symbol = "Guard run " + (p.date || ""); e.records.note = line(r, i); events.push(e); guardRuns.push(e);
        } else if (p.msg === "safety_latch_set" || p.msg === "safety_latch_cleared") {
          latches.push({ seq: seqOf(r, i), at: r.ts_utc || null, set: p.msg === "safety_latch_set", latch: p.latch || null, why: typeof p.why === "string" ? p.why : typeof p.reason === "string" ? p.reason : null, payload: p });
        } else if (p.msg === "shadow_open") {
          shadows.push({ id: p.shadow_id || null, seq: seqOf(r, i), at: p.at || r.ts_utc || null, unit: p.unit || null, underlying: p.underlying || null, netSide: p.net_side || null,
                         qty: num(p.qty), entryNet: num(p.entry_net), refusedFor: Array.isArray(p.refused_for) ? p.refused_for : [], reasons: Array.isArray(p.reasons) ? p.reasons : [], payload: p });
        } else if (p.msg === "marks") {
          var ms = Date.parse(p.at || r.ts_utc);
          ["units", "shadow"].forEach(function (part) {
            var o = p[part] && typeof p[part] === "object" ? p[part] : {};
            Object.keys(o).forEach(function (k) {
              var m = o[k], v = m && typeof m === "object" ? num(m.value) : num(m);
              if (v === v) (marks[part][k] = marks[part][k] || []).push({ at: p.at || r.ts_utc || null, ms: ms, value: v, basis: m && typeof m === "object" ? m.basis || null : null, ended: !!(m && m.ended) });
            });
          });
        }
      }
    });
    events.sort(function (a, b) { return (Date.parse(a.at) || 0) - (Date.parse(b.at) || 0) || a.seq - b.seq; });
    return { events: events, marks: marks, shadows: shadows, guardRuns: guardRuns, holds: holds, assignments: assignments, latches: latches };
  }

  /** One day file of /api/analytics/options (results/spreadtrade/analytics/<date>.json) as the view reads it. Every text is the file's own; a field
   *  the file lacks is null, a list it lacks is []. {date, day: {potReturnPct, trades, windowStart, windowEnd}, trades, unitsOpen, shadow, departures, missing, passedOverWhy}.
   *  `passedOverWhy` is the file's own sentence for why `passed_over` is empty (its `missing` row of where "passed_over"), or null. */
  function optionsDay(file) {
    var f = file && typeof file === "object" ? file : {}, d = f.day && typeof f.day === "object" ? f.day : {};
    var list = function (x) { return Array.isArray(x) ? x.filter(function (r) { return r && typeof r === "object"; }) : []; };
    var miss = list(f.missing).map(function (m) { return { where: str(m.where), field: str(m.field), why: str(m.why) }; });
    var po = miss.filter(function (m) { return m.where === "passed_over"; })[0];
    return {
      date: str(f.date), day: { potReturnPct: numOrNull(d.pot_return_pct), trades: numOrNull(d.trades), windowStart: str(d.window_start_utc), windowEnd: str(d.window_end_utc) },
      trades: list(f.trades).map(function (t) {
        return { unit: str(t.symbol), coid: str(t.client_order_id), exitKind: str(t.exit_kind), seconds: numOrNull(t.seconds_in_trade), mfeR: numOrNull(t.mfe_r), maeR: numOrNull(t.mae_r) };
      }),
      unitsOpen: list(f.units_open).map(function (u) {
        return { unit: str(u.unit), underlying: str(u.underlying), netSide: str(u.net_side), qty: numOrNull(u.qty), entryNet: numOrNull(u.entry_net), lastMark: numOrNull(u.last_mark), exitBy: str(u.exit_by), rNow: numOrNull(u.r_now) };
      }),
      shadow: list(f.shadow).map(function (x) {
        return { id: str(x.shadow_id), unit: str(x.unit), netSide: str(x.net_side), qty: numOrNull(x.qty), entryNet: numOrNull(x.entry_net), refusedFor: Array.isArray(x.refused_for) ? x.refused_for.filter(function (c) { return str(c) !== null; }) : [],
                 openedAt: str(x.opened_at), ended: x.ended === true, marks: Array.isArray(x.marks) ? x.marks.length : 0, mfeR: numOrNull(x.mfe_r), maeR: numOrNull(x.mae_r), lastR: numOrNull(x.last_r) };
      }),
      departures: list(f.departures).map(function (x) { return { time: str(x.time), step: str(x.step), did: str(x.did), why: str(x.why) }; }),
      missing: miss, passedOverWhy: po ? po.why : null
    };
  }

  /** The dollars at risk in open spreads at each 00:00 UTC, one row a day, from core.spreadDays rows: {day, riskUsd, potUsd, share, units (count)}. A held unit's
   *  risk is what replaySpreads says it can lose (a debit unit its net paid, a credit unit the width less the net), so no mark enters it. */
  function spreadRisk(orders, startUsd, days) {
    return (days || []).map(function (r) {
      var st = replaySpreads(orders, startUsd, { until: r.ms }), risk = 0;
      st.units.forEach(function (u) { risk += u.riskUsd; });
      var pot = r.equity;
      return { day: r.day, ms: r.ms, riskUsd: risk, potUsd: pot, share: pot > 0 ? risk / pot : null, units: st.units.length };
    });
  }

  return {
    TRACKS: TRACKS, passedOver: passedOver, cents: cents, trackOfClientOrderId: trackOfClientOrderId, attribute: attribute, fillsOf: fillsOf,
    attributeFees: attributeFees, feeUsdOf: feeUsdOf, noOrderOf: noOrderOf, slippage: slippage, replay: replay, mark: mark, pnlParts: pnlParts,
    barIndex: barIndex, days: days, exposure: exposure, twr: twr, drawdown: drawdown, spyHold: spyHold, limitsView: limitsView, freshness: freshness,
    LIVE_UNDER_SEC: LIVE_UNDER_SEC, DEAD_FROM_SEC: DEAD_FROM_SEC, freshLimits: freshLimits, reconcile: reconcile, nextEtfRunMs: nextEtfRunMs,
    realView: realView, REAL_STALE_HOURS: REAL_STALE_HOURS,
    events: events, NOTE_MSGS: NOTE_MSGS,
    SPREAD_PREFIX: SPREAD_PREFIX, SPREAD_MULT: SPREAD_MULT, isSpreadOrder: isSpreadOrder, parseOcc: parseOcc, spreadKey: spreadKey,
    spreadOrders: spreadOrders, spreadFills: spreadFills, replaySpreads: replaySpreads, spreadMarkOf: spreadMarkOf, markSpreads: markSpreads,
    latestMarks: latestMarks, marksFor: marksFor, spreadDays: spreadDays, spreadRecords: spreadRecords, unitWords: unitWords, optionsDay: optionsDay, spreadRisk: spreadRisk
  };
});
