"""One Alpaca PAPER session: fetch recent bars, run a strategy, send orders through the governor.

  python3 scripts/daily_paper_run.py --experiment 0001 [--strategy buyhold|trend] [--symbol SPY]
                                     [--rules config/paper_rules.yaml]
                                     [--ledger results/paper/ledger.jsonl] [--cash-symbol BIL] [--submit]

Default is a DRY RUN: bars are fetched and read-only account state is read, intended orders are
printed and logged as a decision, nothing is sent. Orders are sent only with --submit, only to the
Alpaca PAPER endpoint (AlpacaPaperBroker refuses anything else), and only through the governor.

Refuses (exit 2) when: the experiment file is missing or its status is not shakedown/counts
(pre-registration, same rule as run_backtest.py); limits mode is not 'paper'; keys are missing;
the newest bar is stale; --submit while the STOP flag (--stop-path, default config/STOP) is set or
cannot be checked, an empty --stop-path "" included (engine.stop; a dry run goes on); --submit
would repeat orders already logged for the same signal bar (S5-C: keyed on the bar, not the UTC date);
or the broker's open orders cannot be listed (they count in the position used for sizing).
The summary line counts each order as filled, pending, rejected (an order Alpaca ends at once included,
S5-H) or outcome unknown (the send call raised; the next run looks it up, S5-B). After an unknown
outcome the run sends none of its remaining orders.
Every run with a starting-cash note (or a fill) in its ledger compares the ledger with the broker after the follow-up
of earlier orders and records one `reconcile` line (31.2): a report only, a mismatch changes no order and not the
exit code. The first submit run writes the slice's starting-cash note (2,000 USD) before it sends anything.
Orders whose client order id starts with "dt-" (the day-trading track's, ADR-0048, 35.3) are taken out of every
account read the run makes (engine.dt_filter): the run never counts, sells or cancels one, and with none in the
account it reads exactly what it always read.
--cash-symbol BIL (23.5, ADR-0043) holds the share the rule does not use in that fund: the rule is wrapped in
`Rotate(rule, "BIL")`, bars and a price are read for both symbols (one asset class, us_equity: the run's legs are a
list, so spec 20's stage 3 can add a class per symbol), and the sleeve stays the virtual slice, so the BIL leg is at
most its unused part. Sells go before buys. A BIL price that cannot be read (no bar, a failed read, a stale bar)
drops the BIL leg only, with the reason on the output and in a `cash_leg_dropped` note; the rule's own leg still goes
out, and a held BIL position with no price is left unordered, never a stop. Without the flag the run is exactly as
before. The flag is a run flag, never a key of config/paper_rules.yaml, so it is not part of a rule's identity.
--repair-starting-cash (31.9) is a one-time repair, never with --submit and never on the schedule: it reads the
broker's order for each order in the ledger and its cash, and writes the starting-cash note (`repair: true`) on a
ledger that has fills and no note only when every fill matches the broker's; otherwise it refuses (exit 2) and
writes nothing. It sends no order and fetches no bars. With an explicit --dry-run it does every check, prints what it
would write and writes nothing (exit 0; a refusal is still exit 2); the workflow passes no mode flag with it.
Keys come from the environment only and are never printed: APCA_API_KEY_ID / APCA_API_SECRET_KEY
first, else ALPACA_API_KEY / ALPACA_API_SECRET (engine.envkeys). This script does NOT read .env:
a local run needs the keys exported in the shell on purpose (scripts/fetch_bars.py does read it).
"""
import argparse
import math
import sys
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from engine.alpaca_adapter import DEFAULT_STOP_PATH, UNKNOWN, AdapterError, AlpacaPaperBroker  # noqa: E402
from engine.broker import Fill, Pending, Rejection  # noqa: E402
from engine.data import NY, ClockGate, DataError, SessionClock, build_bar, validate_bars  # noqa: E402
from engine.dt_filter import exclude_daytrade  # noqa: E402
from engine.fetch import FetchError, fetch_daily_bars  # noqa: E402
from engine.governor import drawdown_limits, load_limits  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.reconcile import reconcile, record_starting_cash, repair_starting_cash, slice_order_ids  # noqa: E402
from engine.safety import Safety  # noqa: E402
from engine.slice import ledger_fills, slice_state  # noqa: E402
from engine.stop import is_stopped  # noqa: E402
from engine.strategies import BuyAndHold, Context, Rotate, TrendSMA, TrendSMAWeekly, floor_qty, weights_to_orders  # noqa: E402
from engine import paper_rules  # noqa: E402
from run_backtest import find_experiment  # noqa: E402

MAX_STALE_DAYS = 5


class Refused(Exception):
    pass


VIRTUAL_EQUITY_USD = 2000.0   # ADR-0024
PAPER_BROKER = "alpaca_paper"
RECONCILE_CASH_TOLERANCE_USD = 1.00   # D143: Alpaca's cash is to the cent; a missed fill is hundreds of dollars


def et_date(now):
    """The New York date of the run's clock: the session day the run belongs to. The run follows the daily
    loop (plan/20, A6) and may start after 00:00 UTC; the UTC date would then be a day ahead of the session
    it trades. At 23:43 UTC and at 01:15 UTC the next day the New York date is the same."""
    return now.astimezone(NY).date()


def recent_bars(symbol, today, lookback_days, feed, data_client, request_builder, env, now=None):
    # now is the run's clock (injected in tests), so the forming-bar check agrees with the run.
    rows = fetch_daily_bars(symbol, today - timedelta(days=lookback_days), today, client=data_client,
                            feed=feed, request_builder=request_builder, env=env, now=now)
    clock = SessionClock(rows[0].date, rows[-1].date)
    return tuple(validate_bars([build_bar(symbol, r.date, r.open, r.high, r.low, r.close, r.volume, clock)
                                for r in rows]))


def month_end_flag(visible, clock):
    """Last visible bar is a month-end iff the next session after it falls in another month, as in
    engine.backtest.run. Decided by the calendar, not by `now` (S1-H)."""
    last = visible[-1].date
    n = clock.next_session(last)
    return (n.year, n.month) != (last.year, last.month)


def week_end_flag(visible, clock):
    """Last visible bar is a week-end iff the next session after it is in another ISO week."""
    last = visible[-1].date
    return clock.next_session(last).isocalendar()[:2] != last.isocalendar()[:2]


def orders_logged_for_bar(ledger, signal_date):
    """Order records whose signal came from the bar dated `signal_date` (S5-C, D23). Keyed on the
    bar, not on the UTC date of the run: two runs that see the same last bar, either side of 00:00 UTC
    or either side of a market holiday, find the first run's orders; a late run for the next bar
    does not. An order whose send failed still counts (it may have reached the broker)."""
    day = signal_date.isoformat()
    return sum(1 for r in ledger if r["kind"] == "order"
               and (r["payload"].get("order") or {}).get("signal_date") == day)


def ledger_net_qty(ledger, symbol, broker="alpaca_paper"):
    """Shares of `symbol` this ledger bought and has not sold (D56): buy fills minus sell fills from this broker.
    Symbols compare with any '/' removed, as the adapter normalises a pair."""
    want = symbol.replace("/", "")
    net = 0.0
    for r in ledger:
        p = r["payload"]
        if r["kind"] == "fill" and p.get("broker") == broker and str(p.get("symbol", "")).replace("/", "") == want:
            q = float(p.get("qty") or 0.0)
            net += q if p.get("side") == "buy" else -q if p.get("side") == "sell" else 0.0
    return net


def cash_leg_price(symbol, now, a, data_client, request_builder, env):
    """23.5: (price, None) of the cash symbol's last completed bar, or (None, reason) when it cannot be read: no
    bars, a failed read, no completed bar, or a newest bar older than MAX_STALE_DAYS. Never raises for those: the
    BIL leg is dropped, the rule's own leg is not."""
    try:
        vis = ClockGate(recent_bars(symbol, now.date(), a.lookback_days, a.feed, data_client, request_builder,
                                    env, now=now)).visible(now)
    except (FetchError, DataError) as e:
        return None, f"no price for {symbol}: {e}"
    if not vis:
        return None, f"no price for {symbol}: no completed bars"
    if (et_date(now) - vis[-1].date).days > MAX_STALE_DAYS:
        return None, f"newest completed bar of {symbol} is {vis[-1].date}, older than {MAX_STALE_DAYS} days"
    return vis[-1].close, None


def price_other_holdings(ledger, positions, symbol, prices, a, now, data_client, request_builder, env, out,
                         open_sells=None, cash_symbol=None, cash_price=None):
    """P4-B, D56: a symbol the account holds that the rule does not name. The run only ever sells the ledger's
    own net quantity (buy fills minus sell fills) of a long position, priced from its own last completed bar
    (stale beyond MAX_STALE_DAYS refuses), so the rule's weight of 0 sells that much. A symbol the ledger has no
    net quantity in, a short, a crypto pair, and any holding beyond the ledger's net are left alone and noted
    by name. A sellable one with no price stops the run, naming it. `open_sells` is the rest of this account's
    sell orders still open at the broker, by symbol: those shares are already spoken for, so the sell is sized to
    min(held, max(0, net - open sell)) and the send-time cap (held minus open sells) can never exceed it.
    `cash_symbol` (23.5) is a leg of this run, not an other holding: it is priced by `cash_price` and capped the
    same way, and with no price (None) it is dropped from `positions` and noted, never a stop."""
    open_sells = open_sells or {}
    def leave(sym, msg, text, **extra):
        out(f"holding {sym} {text}")
        ledger.append("note", {"msg": msg, "symbol": sym, "qty": positions[sym], **extra})
    for sym in sorted(set(positions) - {symbol}):
        if abs(positions[sym]) <= 1e-9:
            continue
        if not paper_rules.is_equity_ticker(sym):
            leave(sym, "held_not_ticker_left_alone",
                  "is not a plain equity ticker: left alone, not priced or ordered here")
            del positions[sym]
            continue
        net = ledger_net_qty(ledger, sym)
        if net <= 1e-9:
            leave(sym, "held_not_bought_by_ledger", "was not bought by this ledger: left alone, not ordered")
            del positions[sym]
            continue
        if positions[sym] < 0:
            leave(sym, "held_short_left_alone", "is a short position: left alone, not covered")
            del positions[sym]
            continue
        held = positions[sym]
        if sym == cash_symbol:
            if cash_price is None:
                leave(sym, "held_cash_leg_no_price", "has no price: the cash leg is dropped, not ordered")
                del positions[sym]
                continue
            prices[sym] = cash_price
        else:
            try:
                vis = ClockGate(recent_bars(sym, now.date(), a.lookback_days, a.feed, data_client, request_builder,
                                            env, now=now)).visible(now)
            except (FetchError, DataError) as e:
                raise Refused(f"no price for held symbol {sym} (bought by this ledger): {e}")
            if not vis:
                raise Refused(f"no price for held symbol {sym} (bought by this ledger): no completed bars")
            if (et_date(now) - vis[-1].date).days > MAX_STALE_DAYS:
                raise Refused(f"newest completed bar of held symbol {sym} is {vis[-1].date}, older than "
                              f"{MAX_STALE_DAYS} days")
            prices[sym] = vis[-1].close
        cap = min(held, max(0.0, net - open_sells.get(sym, 0.0)))
        if held > cap + 1e-9:
            rest = held - cap
            out(f"holding {sym}: {rest:.6f} beyond the ledger's {net:.6f} (less open sells) is left alone")
            ledger.append("note", {"msg": "held_beyond_ledger", "symbol": sym, "qty": rest, "ledger_net": net,
                                   "open_sells": open_sells.get(sym, 0.0)})
            positions[sym] = cap


def note_slice(ledger, broker, symbol, last, account_equity, held, prices):
    """One `slice_state` note per run (S5-A, D24, 24.6): the virtual $2,000 slice rebuilt from the ledger's
    fills, beside the account's equity and cash. The note is written first; `sizing_equity` then reads the
    returned state to size the day's orders (25.11, ADR-0058). The governor and the safety layer are unchanged
    (24.8 is held for ADR-0046)."""
    s = slice_state(ledger, held, prices, symbols=(symbol,), virtual_usd=VIRTUAL_EQUITY_USD)
    ledger.append("note", {"msg": "slice_state", "signal_date": last.date.isoformat(), "slice": s,
                           "account": {"equity": account_equity, "cash": broker.cash()}})
    return s


def slice_view_of_held(ledger, held):
    """25.11 (lead's call, keeps 25.17): what the account holds, as the slice may compare it with the ledger.
    A long holding is capped at the ledger's net (outside extra shares are not the slice's and do not touch its
    equity, which comes from the ledger's fills); a short, or a holding that is not a plain equity ticker (a crypto
    pair), in a symbol the ledger holds is left alone, as `price_other_holdings` leaves it, so it counts as
    matching; a symbol the ledger holds no net of is outside the slice. A symbol the ledger holds that the account
    holds less of, or not at all, stays a difference: shares are missing and the slice cannot be read."""
    _, lpos, _ = ledger_fills(list(ledger), PAPER_BROKER)
    view = {}
    for sym, q in held.items():
        net = ledger_net_qty(ledger, sym)
        if net <= 1e-9:
            continue
        if q < 0 or not paper_rules.is_equity_ticker(sym):
            for lsym, lq in lpos.items():
                if lsym.replace("/", "") == sym.replace("/", ""):
                    view[lsym] = lq
        else:
            view[sym] = min(q, net)
    return view


def sizing_equity(s, account_equity):
    """25.11 (A18, ADR-0058): the equity the day's orders are sized on, the slice's own: $2,000 plus its realised
    and unrealised gains and losses (`slice_state`), never above the account's own equity. An empty ledger's
    slice is exactly $2,000. A slice that cannot be read (the ledger and the broker disagree on a position,
    so `ok` is false and `equity` null), a non-finite equity or one at or below zero refuses to size: there
    is no fall back to $2,000."""
    eq = s.get("equity")
    if not s.get("ok") or eq is None or not math.isfinite(eq):
        items = "; ".join(str(d.get("item")) for d in s.get("differences") or []) or "no equity"
        raise Refused(f"the slice's equity cannot be read from the ledger ({items}); refusing to size "
                      "(it is not replaced by $2,000); nothing is sent")
    if eq <= 0:
        raise Refused(f"the slice's equity is {eq:.2f}, at or below zero; refusing to size; nothing is sent")
    return min(float(account_equity), float(eq))


def reconcile_with_broker(ledger, broker, submit, out):
    """31.2 (S5-D, TW-4; D141 to D143): compare the ledger with the broker's positions and cash, append one
    `reconcile` record and print one line. Report only: a mismatch changes no order and not the exit code
    (the `alert` job of paper-run.yml turns it into an issue). The first submit run on a ledger with no
    starting-cash note and no fill writes the slice's note first (2,000 USD, with the account's cash as
    `account_usd` so the slice's cash is compared, not the account's); a ledger with a fill and no note is
    reported as a mismatch and no note is written (a note after fills would hide them). A dry run writes no
    note. It reads only positions and cash, the same account reads the run makes anyway."""
    recs = [r for r in ledger]
    has_note = any(r["kind"] == "note" and r["payload"].get("msg") == "starting_cash"
                   and r["payload"].get("broker") in (None, PAPER_BROKER) for r in recs)
    has_fill = any(r["kind"] == "fill" for r in recs)
    if not has_note and not has_fill:
        if not submit:
            out("reconcile: not run, no starting cash yet")
            return None
        record_starting_cash(ledger, VIRTUAL_EQUITY_USD, broker=PAPER_BROKER, account_usd=broker.cash())
    rep = reconcile(ledger, broker.held_positions(), broker.cash(), RECONCILE_CASH_TOLERANCE_USD,
                    broker=PAPER_BROKER)
    if rep.ok:
        out(f"reconcile: ok, {rep.fills} paper fills")
    else:
        out("reconcile: MISMATCH " + "; ".join(str(d["item"]) for d in rep.differences))
    return rep


def repair_run(a, limits, trading_client, env, order_builder, now, out):
    """31.9 (A?start-cash-repair): the one-time repair. Reads the broker's own order for every order of the ledger
    (by client order id) and its cash, and writes the slice's starting-cash note only when every ledger fill is
    matched by them (engine.reconcile.repair_starting_cash). Sends, cancels and changes no order; writes at most
    the one note. A refusal writes nothing and exits 2 through Refused."""
    if a.submit:
        raise Refused("--repair-starting-cash sends no order: it cannot be combined with --submit")
    Path(a.ledger).parent.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(a.ledger)
    kw = {"client": trading_client, "env": env, "stop_path": a.stop_path}
    if order_builder is not None:
        kw["request_builder"] = order_builder
    try:
        broker = AlpacaPaperBroker(ledger, limits, a.deposited_usd, **kw)
    except AdapterError as e:
        raise Refused(str(e))
    broker._client = client = exclude_daytrade(broker._client, today=now.date())   # as run() reads the account
    found = {}
    for coid in slice_order_ids(ledger, PAPER_BROKER):
        try:
            o = client.get_order_by_client_id(coid)
        except Exception as e:                      # no answer: left out, so the repair refuses (type only)
            out(f"repair: order {coid} could not be read from the broker ({type(e).__name__})")
            continue
        found[coid] = {"symbol": str(o.symbol), "side": str(getattr(o.side, "value", o.side)).lower().rsplit(".", 1)[-1],
                       "qty": o.filled_qty or 0, "price": o.filled_avg_price}
    dry = bool(getattr(a, "dry_run", False))        # only an explicit --dry-run: the workflow passes no mode flag
    res = repair_starting_cash(ledger, found, broker.cash(), VIRTUAL_EQUITY_USD, broker=PAPER_BROKER, record=not dry)
    if not res.ok:
        raise Refused("starting-cash repair refused, nothing written: " + "; ".join(res.reasons))
    if dry:
        out(f"repair: dry run, nothing written; it would write the starting-cash note (repair: true): "
            f"{res.fills_checked} fill(s) matched the broker, account cash before the first fill {res.account_usd}; "
            "no order sent")
        return 0
    out(f"repair: starting-cash note written (repair: true), {res.fills_checked} fill(s) matched the broker, "
        f"account cash before the first fill {res.account_usd}; no order sent")
    return 0


def run(a, data_client=None, trading_client=None, request_builder=None, order_builder=None,
        env=None, now=None, out=print):
    now = now or datetime.now(timezone.utc)
    try:
        find_experiment(a.experiment, a.experiments_dir)
    except ValueError as e:
        raise Refused(str(e))
    rules = None
    if getattr(a, "rules", None):            # ADR-0030: the rules file decides symbol and strategy
        try:
            rules = paper_rules.load(a.rules)
        except (OSError, paper_rules.RulesError) as e:
            raise Refused(f"rules file {a.rules}: {e}")
        a.symbol = rules["symbol"]
    cash_symbol = getattr(a, "cash_symbol", None) or None     # 23.5: a run flag, never a rules key
    try:
        paper_rules.refuse_crypto(a.symbol)     # crypto is simulate only (plan/20, A8)
        if cash_symbol:
            paper_rules.refuse_crypto(cash_symbol)      # the legs are one class: us_equity
    except paper_rules.RulesError as e:
        raise Refused(str(e))
    if cash_symbol == a.symbol:
        raise Refused(f"--cash-symbol {cash_symbol} is the rule's own symbol; it must differ")
    legs = (a.symbol,) + ((cash_symbol,) if cash_symbol else ())     # the symbols this run trades (23.5)
    limits = load_limits(a.limits)
    if limits.get("mode") != "paper":
        raise Refused("limits mode is not 'paper'; this script is paper only")
    if getattr(a, "repair_starting_cash", False):      # 31.9: no bars, no sizing, no order
        return repair_run(a, limits, trading_client, env, order_builder, now, out)

    bars = recent_bars(a.symbol, now.date(), a.lookback_days, a.feed, data_client, request_builder, env, now=now)
    gate = ClockGate(bars)
    visible = gate.visible(now)
    if not visible:
        raise Refused("no completed bars visible at the current time")
    last = visible[-1]
    if (et_date(now) - last.date).days > MAX_STALE_DAYS:
        raise Refused(f"newest completed bar {last.date} is older than {MAX_STALE_DAYS} days")

    if rules is not None:
        strat = paper_rules.build(rules)
    elif a.strategy == "buyhold":
        strat = BuyAndHold(a.symbol)
    elif a.strategy == "trend_weekly":
        strat = TrendSMAWeekly(a.symbol, a.weeks)
    else:
        strat = TrendSMA(a.symbol, a.months)
    cash_price, cash_drop = None, None
    if cash_symbol:
        cash_price, cash_drop = cash_leg_price(cash_symbol, now, a, data_client, request_builder, env)
        if cash_drop:
            out(f"cash leg {cash_symbol} dropped: {cash_drop}; the rule's own leg still goes out")
    flag_clock = SessionClock(last.date, last.date)
    targeter = Rotate(strat, cash_symbol) if cash_symbol else strat
    rule_ctx = Context(now, month_end_flag(visible, flag_clock), week_end_flag(visible, flag_clock))
    targets = targeter.target_weights(visible, rule_ctx)
    rule_inputs = strat.inputs(visible, rule_ctx)     # spec 42 (A5): what the rule read, written beside `targets`

    ledger = Ledger(a.ledger)
    Path(a.ledger).parent.mkdir(parents=True, exist_ok=True)
    safety = Safety(ledger, limits)           # ADR-0038: latches and drawdown limits that outlive this run
    kw = {"client": trading_client, "env": env, "stop_path": a.stop_path, "safety": safety}
    if order_builder is not None:
        kw["request_builder"] = order_builder
    try:
        broker = AlpacaPaperBroker(ledger, limits, a.deposited_usd, **kw)
    except AdapterError as e:
        raise Refused(str(e))
    # 35.3 (A3, ADR-0048): the account is shared with the day-trading track, whose orders carry a dt- client order
    # id. Everything this run reads from the account (reconcile, slice, sizing, the governor's and the safety
    # layer's numbers, the sell room, the open orders) is read with that track taken out; see engine.dt_filter.
    broker._client = exclude_daytrade(broker._client, today=now.date())

    stopped = is_stopped(a.stop_path)
    if stopped and a.submit:
        raise Refused(f"STOP flag is set ({a.stop_path}); refusing to submit")
    # Follow up earlier orders first (records late fills in the ledger; never cancels).
    # hasattr guards keep this script working with an adapter that lacks the method.
    if hasattr(broker, "refresh_pending"):
        broker.refresh_pending(a.stale_minutes)
    if a.submit and a.cancel_stale and hasattr(broker, "cancel_stale"):
        broker.cancel_stale(a.stale_minutes)
    reconcile_with_broker(ledger, broker, bool(a.submit), out)   # 31.2: a report, never a stop

    derisked = broker.derisk_active(write=bool(a.submit))  # ADR-0038: 15% below the peak, the targets are cut to 50%
    if derisked:
        if cash_symbol:     # the cut applies to the rule's weight; what it frees goes to the cash leg, but the
            # governor refuses a buy over derisk_exposure_factor of equity (ADR-0038), BIL included, so the cash
            # leg is capped at that factor and the rest stays idle cash
            targets = safety.scale_targets({a.symbol: targets[a.symbol]}, True)
            targets[cash_symbol] = min(1.0 - targets[a.symbol], drawdown_limits(limits)["derisk_exposure_factor"])
        else:
            targets = safety.scale_targets(targets, True)
        out("de-risk (ADR-0038): targets cut to 50% until equity is back within 10% of its peak")

    # ADR-0024: trade as a virtual $2,000 account inside the larger paper balance; ADR-0058 (25.11): that stake
    # compounds, so the orders are sized on the slice's own equity (never above the account's).
    # S5-C: orders still open at the broker count in the position, so a repeat run sizes to zero.
    prices = {a.symbol: last.close}
    if cash_price is not None:
        prices[cash_symbol] = cash_price
    elif cash_symbol:        # no price: the cash leg is dropped, and the rule's own leg is not touched
        targets.pop(cash_symbol, None)
        ledger.append("note", {"msg": "cash_leg_dropped", "symbol": cash_symbol, "reason": cash_drop,
                               "signal_date": last.date.isoformat()})
    pending = broker.open_order_positions(prices)
    account_equity = broker.equity()
    positions = broker.positions(prices)
    held = broker.held_positions()
    slice_now = note_slice(ledger, broker, a.symbol, last, account_equity,
                           slice_view_of_held(ledger, held), prices)   # S5-A, 24.6
    equity = sizing_equity(slice_now, account_equity)    # refuses on an unreadable slice, before any order
    for sym in sorted(set(pending) - set(legs)):     # open orders in symbols this run does not trade
        if abs(pending[sym]) > 1e-9:
            out(f"open order in {sym}, not traded by this run: not counted in sizing")
        if sym in held:
            positions[sym] = held[sym]
        else:
            positions.pop(sym, None)
    price_other_holdings(ledger, positions, a.symbol, prices, a, now, data_client, request_builder, env, out,
                         open_sells=broker.open_sell_positions(prices), cash_symbol=cash_symbol,
                         cash_price=cash_price)
    # 25.32 (D?paper-dust-floor): no order under the floor; each one left out is said, and kept in the decision.
    floor = float(rules.get("min_order_usd", paper_rules.MIN_ORDER_USD)) if rules else paper_rules.MIN_ORDER_USD
    skipped_small = []
    orders = weights_to_orders(targets, positions, equity, prices, last.date, min_notional=floor,
                               on_skip=skipped_small.append)
    submit = bool(a.submit)
    out(f"{type(strat).__name__} on {a.symbol}, last bar {last.date} close {last.close:.2f}, "
        f"equity {equity:.2f}, positions {positions}, mode {'SUBMIT (paper)' if submit else 'DRY RUN'}")
    if any(abs(q) > 1e-9 for q in pending.values()):
        out(f"orders still open at the broker, counted in positions: {pending}")
    out(f"targets {targets}; {len(orders)} intended order(s)")
    for o in orders:
        out(f"  {o.side} {o.qty:.6f} {o.symbol} @ est {o.est_price:.2f}")
    for x in skipped_small:
        out(f"  skipped_small: {x['side']} {x['qty']:.6f} {x['symbol']} (about ${x['notional']:.2f}, "
            f"under the ${floor:g} floor): not sent")
    def write_decision():
        # D61: written after the repeat guard, so a refused run leaves none. `dry_run: false` means the run
        # was allowed to send; the orders it sent are the `order` records after it.
        ledger.append("decision", {"source": "daily_paper_run", "experiment": a.experiment,
                                   "strategy": type(strat).__name__, "symbol": a.symbol, "targets": targets,
                                   "inputs": rule_inputs,
                                   "rules": paper_rules.label(rules) if rules else None,
                                   "signal_date": last.date.isoformat(), "dry_run": not submit,
                                   "intended_orders": [o.to_payload() for o in orders],
                                   "skipped_small": [{"symbol": x["symbol"], "side": x["side"], "qty": x["qty"],
                                                      "notional": round(x["notional"], 2)}
                                                     for x in skipped_small],
                                   **({"cash_symbol": cash_symbol, "cash_leg_dropped": cash_drop}
                                      if cash_symbol else {})})
    if not submit:
        write_decision()
        out("dry run: nothing sent")
        return 0
    if orders and orders_logged_for_bar(ledger, last.date) > 0:
        raise Refused(f"orders for signal bar {last.date} were already logged; refusing to submit again "
                      "(a second run that sees the same last bar sends nothing)")
    write_decision()
    n = {"fill": 0, "pending": 0, "rejected": 0, "unknown": 0}
    not_sent = 0
    for i, o in enumerate(orders):
        if n["unknown"]:
            # S5-B, D27: a send whose outcome is unknown may be at the broker yet not in its open-order
            # list; sizing the next order from that view could oversize it, so nothing more is sent.
            not_sent = len(orders) - i
            out(f"  a send's outcome is unknown: the run's other {not_sent} order(s) are not sent")
            break
        if o.side == "sell":
            # Never sell more than held minus open sells; an earlier open buy must not turn the exit
            # into a refused short. Nothing is cancelled.
            # Netted positions are floats; floor both sides to 6 decimals so no float noise is sent.
            o = replace(o, qty=floor_qty(o.qty))
            room = floor_qty(max(0.0, broker.positions({o.symbol: o.est_price}, "sell").get(o.symbol, 0.0)))
            if o.qty > room + 1e-9:
                out(f"  sell {o.qty:.6f} {o.symbol} capped at {room:.6f} (held minus open sells)")
                if room <= 0:
                    continue
                o = replace(o, qty=room)
        res = broker.submit(o)
        if isinstance(res, Fill):
            n["fill"] += 1
        elif isinstance(res, Pending) and res.status == UNKNOWN:
            n["unknown"] += 1      # not a refusal: the next run looks it up by client order id
            out("  send raised: outcome unknown, looked up again by the next run")
        elif isinstance(res, Pending):
            n["pending"] += 1
        elif isinstance(res, Rejection):
            n["rejected"] += 1     # an order Alpaca ended at once counts here, not as pending (S5-H)
            out(f"  rejected by {res.source}: {'; '.join(res.reasons)}")
    out(f"submitted {len(orders)}: filled {n['fill']}, pending {n['pending']}, rejected {n['rejected']}, "
        f"outcome unknown {n['unknown']}" + (f", not sent {not_sent}" if not_sent else ""))
    out(f"ledger {a.ledger}")
    return 0


def main(argv=None, **injected):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--experiment", required=True)
    ap.add_argument("--strategy", default="buyhold", choices=["buyhold", "trend", "trend_weekly"])
    ap.add_argument("--symbol", default="SPY")
    ap.add_argument("--rules", help="paper rules YAML (ADR-0030); overrides --strategy/--symbol")
    ap.add_argument("--cash-symbol", default=None, metavar="SYMBOL",
                    help="hold the share the rule does not use in this fund, e.g. BIL (23.5, ADR-0043); "
                         "off by default; a run flag, not a rules key")
    ap.add_argument("--months", type=int, default=10)
    ap.add_argument("--weeks", type=int, default=40)
    ap.add_argument("--feed", default="iex", choices=["iex", "sip"])
    ap.add_argument("--lookback-days", type=int, default=420)
    ap.add_argument("--deposited-usd", type=float, default=2000.0,
                    help="owner's total deposits for the cumulative-loss stop (ADR-0005 budget)")
    ap.add_argument("--ledger", default=str(ROOT / "results" / "paper" / "ledger.jsonl"))
    ap.add_argument("--stop-path", default=str(DEFAULT_STOP_PATH), help="STOP flag file (engine.stop)")
    ap.add_argument("--stale-minutes", type=int, default=60)
    ap.add_argument("--cancel-stale", action="store_true",
                    help="with --submit: cancel paper orders still open after --stale-minutes (off by default)")
    ap.add_argument("--experiments-dir", default=str(ROOT / "docs" / "experiments"))
    ap.add_argument("--limits", default=str(ROOT / "config" / "limits.yaml"))
    ap.add_argument("--repair-starting-cash", action="store_true",
                    help="one-time: write the starting-cash note on a ledger with fills and none, only when every "
                         "fill matches the broker's own (31.9); sends no order")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="default: print intended orders, send nothing")
    mode.add_argument("--submit", action="store_true", help="send orders to the Alpaca PAPER endpoint")
    a = ap.parse_args(argv)
    try:
        return run(a, **injected)
    except (Refused, FetchError, DataError, ValueError, AdapterError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
