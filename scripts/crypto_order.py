"""The ONE way a crypto day-trading paper order is sent (spec 37, chunk 37.6, A6; ADR-0056, ADR-0049).

  python3 scripts/crypto_order.py [--ledger PATH] status
  python3 scripts/crypto_order.py [--ledger PATH] buy --decision decision.json [--dry]
  python3 scripts/crypto_order.py [--ledger PATH] sell-target --symbol BTC/USD [--now --reason TEXT]
  python3 scripts/crypto_order.py [--ledger PATH] refresh
  python3 scripts/crypto_order.py [--ledger PATH] hold add --symbol COIN/USD --reason TEXT
        --input KIND REF TIME [--input KIND REF TIME ...]
  python3 scripts/crypto_order.py candidates add --symbol COIN/USD --outcome taken|skipped|refused
        [--reason CODE] [--refusal-code CODE] [--scan-rank N] [--seen-utc TIME]
        [--helper-verdict go|no_go|unclear --helper-model MODEL --helper-seconds N [--helper-reread-agreed yes|no]]
  python3 scripts/crypto_order.py departures add --step STEP --did WHAT --why REASON

Plain code outside the AI. It sizes the order from the stop, runs the pot's limits and the governor, writes the
decision record, sends a market buy to the Alpaca PAPER endpoint, follows it to the fill and places the coin's resting
stop-limit sell; it fails closed: anything it cannot read or check is a refusal. Long only, fractional coins, UTC. The
AI session is told to place an order by no other means. Alpaca has no bracket for crypto, so there is no target order:
the session calls `sell-target` when the price is there.

  status       the pot's state as JSON (cash, equity, positions with quantity, average entry and resting stop, latches,
               risk_usd, max_position_usd, the UTC clock, in_session, entry_allowed). Writes nothing.
  buy          refuses, sends nothing, writes a `refusal` record, prints the reasons and exits 1 when: the decision is
               missing or invalid; it is outside the entry window; the pot is `broker_refusing` (always, whatever it holds
               and however long it has been: chunk 37.23); a latch is set or the trades cap is reached; the coin
               is already held or is not on Alpaca's tradable list; the latest quote is over 60 s old, crossed, or its
               ask is more than 10% of the risk (entry - stop) above the entry; sizing gives nothing; the governor
               refuses; anything cannot be read. Otherwise the `decision` record goes into the ledger FIRST (client
               order id `cdt-<UTC date>-<n>-<uuid8>`), then the market buy is sent and followed (bounded polls) until
               it fills; the adapter writes the `order` and `fill` records; the resting stop-limit sell for the HELD
               quantity (net of the coin fee, floored to the coin's increment) goes out and `stop_placed` is written.
               If the stop cannot be placed the output says `stop_missing: true` and the exit is 1. --dry does all
               but the sends and writes a `dry_run` note (it counts as no trade).
  sell-target  for a held coin: reads the latest trade; at or above the decision's target (or with --now and a
               --reason: the session's own call to leave early) it cancels the resting stop, confirms the cancel, writes
               `stop_cancelled`, then sells the held quantity at market (`target_sell`, then the adapter's records) and
               follows the fill. A stop that turns out filled is recorded and nothing is sold. If the market sell is
               refused, the stop is put back.
  refresh      asks Alpaca about the ledger's open orders and writes their fills (buys, stops, sells); for every held
               coin with no live resting stop, places one (`stop_placed`), adopting a live one the ledger lacks.
               First it cancels again any probe left open (see below). While the pot is `broker_refusing` (chunk 37.21)
               and holds no coin (dust aside), 30 minutes after the run's last refused send and the last probe attempt of
               any outcome (refused by the governor or the stop flag, rejected at once, raised, accepted) it sends the probe
               (chunk 37.23): ONE limit buy, gtc, at half the coin's bid (floored to the price step), about $10 at
               that limit (rounded up to the quantity step, not under the coin's minimum order, and never worth more than
               $20: a coin whose probe would be over that falls back to BTC/USD, else none is sent), client order id
               `cdt-probe-<UTC date>-<uuid8>`, for the coin of the last refused send (else BTC/USD). It is not an entry:
               no decision, no trade. If Alpaca takes it, it is cancelled at once by its order id (`probe_accepted`,
               then `probe_cancelled`; `probe_cancel_failed` is a loud line and the next run tries again; `probe_filled`
               if it filled first: a real position). If the send raises it counts as a refused send of kind probe; if Alpaca had in fact taken it, the next
               refresh (one extra read of open orders, only while a raised probe has no order_final) finds it open and
               cancels it the same way (`probe_accepted` with found_open, then `probe_cancelled`).
               The probe goes through the governor and the stop flag like any buy. The output key `probe` says what
               happened or why no probe was sent (not_due, coin_held, no_bid, no_coin_spec ...).
  hold add     (spec 42, A9) writes ONE ledger `note` with msg `agent_hold` (source, symbol, qty_held, reason, inputs, at):
               the session looked at a coin the pot holds and chose to keep it. Nothing else: no broker is built, no
               request is sent, no order, stop or target is touched. It refuses (exit 1, outcome refused, and NOTHING is
               written, not even a refusal record) when the config or the pot's ledger cannot be read, from `flat_from`
               on (the flatten holds the ledger), when the pot does not hold the coin, the reason or an input is not
               valid, the last hold for the coin is younger than `hold_gap_minutes`, or the UTC day has
               `hold_notes_per_session` holds already (both keys of the pot's own config file). A refusal or failure
               of it never stops or delays an order.
  candidates add  appends one checked candidate record (and the helper's answer when the helper options are given) to
               results/cryptotrade/candidates/<DATE>.jsonl, the track's own results folder (spec 40, A11). A pure local
               file append: it builds no broker, reads no key, never opens the ledger or the config, and cannot change
               what `buy`, `status`, `sell-target` or `refresh` do. A bad record (an unknown reason code, a missing
               refusal code, a field outside the shape) is refused with a JSON error, exit 1, and nothing is written.
  departures add  appends one line (time, step, what was done instead, why) to results/cryptotrade/departures/<DATE>.jsonl,
               the stock track's departures log for the crypto track. A pure local file append like `candidates add`: no
               broker, no key, no ledger, no config. An empty field or one over 2000 characters is refused with a JSON
               error, exit 1, and nothing is written. Logging a departure is not permission for it.

Exit codes: 0 an order was sent, a dry run completed, a nothing-to-do answer, or a read command worked; 1 a refusal or
a failure (an unprotected position is always 1); 2 a usage error or an unexpected error.
Output is one JSON object on stdout. A client exception is named by its type only; keys are never read here, put in a
record or printed. There is no option for an account, an endpoint or real money: the broker is built with paper=True
and the ledger path is the one argument. `cancel_stale` is never called: it would cancel a resting stop.
"""
import argparse
import dataclasses
import json
import os
import sys
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import envkeys, governor  # noqa: E402
from engine import analytics_shapes  # noqa: E402
from engine.alpaca_adapter import DEFAULT_STOP_PATH, UNKNOWN, AlpacaPaperBroker, send_error_detail  # noqa: E402
from engine.broker import Fill, Pending, Rejection  # noqa: E402
from engine.cryptotrade import calllog  # noqa: E402
from engine.cryptotrade import candidates as ccandidates  # noqa: E402
from engine.cryptotrade import coins as coinlist  # noqa: E402
from engine.cryptotrade import config as cconfig  # noqa: E402
from engine.cryptotrade import data as cdata  # noqa: E402
from engine.cryptotrade import decision as dec  # noqa: E402
from engine.cryptotrade import departures as cdepartures  # noqa: E402
from engine.cryptotrade import pot  # noqa: E402
from engine.cryptotrade import refusing  # noqa: E402
from engine.ledger import Ledger  # noqa: E402

UTC = timezone.utc
DEFAULT_LEDGER = ROOT / "data" / "cryptotrade" / "ledger.jsonl"      # data/cryptotrade/ is git-ignored
SOURCE = "crypto_order"
ASK_TOLERANCE_OF_RISK = Decimal("0.10")    # the ask may sit this share of the risk above the entry
QUOTE_MAX_AGE_SECONDS = 60
TRADE_MAX_AGE_SECONDS = 120                # a target sell needs a trade price no older than this
POLLS = 15                                 # follow an order up to POLLS reads, POLL_WAIT_S apart (about 30 s)
POLL_WAIT_S = 2.0
STALE_MINUTES = 30
FINAL = ("filled", "canceled", "expired", "rejected", "replaced")
PROBE_USD = Decimal(10)                    # chunk 37.23: the probe is worth about this at its limit price
PROBE_PRICE_FACTOR = Decimal("0.5")        # ... and its limit is this share of the coin's bid
PROBE_ID = "probe-"                        # the probe's client order id is <pot prefix>probe-<UTC date>-<uuid8>
PROBE_FALLBACK_COIN = "BTC/USD"
PROBE_MAX_USD = Decimal(20)                # a probe worth more than this at its limit is never sent (the owner said ~$10)


class UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"usage: {message}")


def _parser():
    ap = _Parser(prog="crypto_order.py", description=__doc__.split("\n")[0])
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER), help="the pot's ledger file")
    sub = ap.add_subparsers(dest="command", required=True, parser_class=_Parser)
    sub.add_parser("status")
    b = sub.add_parser("buy")
    b.add_argument("--decision", required=True, help="the decision record: a JSON file")
    b.add_argument("--dry", action="store_true", help="do everything but send; write a dry_run note")
    s = sub.add_parser("sell-target")
    s.add_argument("--symbol", required=True, help="the held coin, like BTC/USD")
    s.add_argument("--now", action="store_true", help="sell now, below the target (needs --reason)")
    s.add_argument("--reason", help="why the session leaves early (with --now)")
    sub.add_parser("refresh")
    h = sub.add_parser("hold")
    hsub = h.add_subparsers(dest="hold_command", required=True, parser_class=_Parser)
    ha = hsub.add_parser("add")
    ha.add_argument("--symbol", required=True, help="the held coin the session chose to keep, like BTC/USD")
    ha.add_argument("--reason", required=True, help="why, in the session's own words")
    ha.add_argument("--input", action="append", nargs=3, metavar=("KIND", "REF", "TIME"), default=[],
                    help="what the session read: kind (bars, quote, news, scan, clock, trade, orderbook), ref, ISO time; repeat")
    c = sub.add_parser("candidates")
    csub = c.add_subparsers(dest="candidates_command", required=True, parser_class=_Parser)
    ca = csub.add_parser("add")
    ca.add_argument("--symbol", required=True)
    ca.add_argument("--outcome", required=True, help="taken, skipped or refused")
    ca.add_argument("--reason", default=None, help="skipped only: a reason code from the closed list")
    ca.add_argument("--refusal-code", default=None, help="refused only: the order script's code")
    ca.add_argument("--scan-rank", type=int, default=None)
    ca.add_argument("--seen-utc", default=None, help="UTC time like 2026-12-11T14:45:00Z; default now")
    ca.add_argument("--helper-verdict", default=None, help="go, no_go or unclear")
    ca.add_argument("--helper-model", default=None)
    ca.add_argument("--helper-seconds", type=float, default=None)
    ca.add_argument("--helper-reread-agreed", choices=("yes", "no"), default=None)
    dp = sub.add_parser("departures")
    dsub = dp.add_subparsers(dest="departures_command", required=True, parser_class=_Parser)
    da = dsub.add_parser("add")
    da.add_argument("--step", required=True, help="the skill step departed from")
    da.add_argument("--did", required=True, help="what was done instead")
    da.add_argument("--why", required=True, help="the reason")
    return ap


# ---- what is injected in tests, and what is real ---------------------------------------------------------------------

def default_broker(ledger, limits, cfg, stop_path, env=None):
    """The paper broker for the pot: paper=True always, the config's broker name in every record. Keys come from the
    environment inside the adapter, which refuses without a pair and never stores or prints them."""
    return AlpacaPaperBroker(ledger, limits, cfg.pot_usd, paper=True, stop_path=stop_path, broker_name=cfg.broker,
                             env=env)


@dataclass
class Deps:
    now: object = None            # () -> aware datetime
    quote: object = None          # (symbol) -> engine.cryptotrade.data.latest_quote's dict
    trade: object = None          # (symbol) -> engine.cryptotrade.data.latest_trade's dict
    coins: object = None          # (cfg) -> {symbol: CoinSpec}
    make_broker: object = None    # (ledger, limits, cfg, stop_path) -> a broker
    sleep: object = None
    polls: int = POLLS
    poll_wait: float = POLL_WAIT_S
    config_path: object = cconfig.CONFIG_PATH
    limits_path: object = cconfig.LIMITS_PATH
    costs_path: object = cconfig.COSTS_PATH
    stop_path: object = DEFAULT_STOP_PATH
    candidates_dir: object = None     # where `candidates add` writes; default engine.cryptotrade.candidates.CANDIDATES_DIR
    departures_dir: object = None     # where `departures add` writes; default engine.cryptotrade.departures.DEPARTURES_DIR


def _fill_deps(d, env):
    def real_coins(cfg):  # pragma: no cover - needs alpaca-py and keys
        from alpaca.trading.client import TradingClient
        key, secret = envkeys.resolve(env)
        if not key or not secret:
            raise RuntimeError("no keys")
        return coinlist.fetch_coins(TradingClient(key, secret, paper=True), cfg)

    return dataclasses.replace(
        d, now=d.now or (lambda: datetime.now(UTC)), quote=d.quote or cdata.latest_quote,
        trade=d.trade or cdata.latest_trade, coins=d.coins or real_coins,
        make_broker=d.make_broker or (lambda ledger, limits, cfg, stop_path:
                                      default_broker(ledger, limits, cfg, stop_path, env)),
        sleep=d.sleep or time.sleep)


# ---- small helpers -----------------------------------------------------------------------------------------------------

def _stamp(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ensure_dir(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)


def _dec(x):
    return x if isinstance(x, Decimal) else Decimal(str(x))


def _floor_to(x, step):
    return (_dec(x) / step).to_integral_value(rounding=ROUND_FLOOR) * step


def _plain(x):
    return format(_dec(x), "f")


class Reasons:
    """The refusal's reasons, each a stable code and a sentence."""

    def __init__(self):
        self.items = []
        self.facts = []          # spec 42: what the numeric checks measured (engine.governor.Decision.facts shape)
        self.order_size = None   # spec 42: the order the refusal was about, written beside the facts

    def add(self, code, message, fact=None):
        self.items.append((code, message))
        if fact is not None:
            self.facts.append(dict(fact))

    def sized(self, symbol, side, qty, est_price):
        """Say what order the numeric checks were about. The notional is qty x est_price."""
        self.order_size = {"symbol": symbol, "side": side, "qty": qty, "est_price": est_price,
                           "notional_usd": None if est_price is None else float(Decimal(repr(qty)) * Decimal(repr(est_price)))}

    def governor(self, verdict):
        """The governor's reasons, each with its own facts, and the governor's facts beside them."""
        for why in verdict.reasons:
            self.add("governor", why)
        self.facts.extend(dict(f) for f in verdict.facts)

    def __bool__(self):
        return bool(self.items)

    @property
    def codes(self):
        out = []
        for c, _ in self.items:
            if c not in out:
                out.append(c)
        return out

    @property
    def messages(self):
        return [f"{c}: {m}" for c, m in self.items]


def _write(ledger, kind, payload, ledger_path):
    """Append one record. True when it is on disk. Never raises: a ledger that cannot be written is reported."""
    try:
        _ensure_dir(ledger_path)
        ledger.append(kind, payload)
        return True
    except Exception:
        return False


def _note(ledger, msg, payload, ledger_path):
    """A crypto-pot record kept as a ledger `note` with payload msg (the ledger's kinds are closed): stop_placed,
    stop_cancelled, target_sell, dry_run."""
    return _write(ledger, "note", {"msg": msg, **payload}, ledger_path)


def _refusal(a, ledger, broker, reasons, now, decision=None, err=None, **extra):
    """Write the refusal record (best effort) and return (result, 1). Sends nothing."""
    payload = {"source": SOURCE, "broker": broker, "command": a.command, "dry": bool(getattr(a, "dry", False)),
               "reasons": reasons.messages, "codes": reasons.codes,
               "decision": decision.record() if decision is not None else (getattr(err, "obj", None))}
    if decision is None and getattr(err, "text", None) is not None:
        payload["decision_text"] = err.text
    payload.update({k: v for k, v in extra.items() if k in ("symbol",)})
    if reasons.facts:                       # spec 42: only a refusal over a number carries facts and the order's size
        payload["facts"] = list(reasons.facts)
        payload["order_size"] = reasons.order_size
    written = _write(ledger, "refusal", payload, a.ledger) if ledger is not None else False
    res = {"command": a.command, "dry": payload["dry"], "outcome": "refused", "sent": False,
           "reasons": reasons.messages, "codes": reasons.codes, "record_written": written,
           "fetched_at": _stamp(now), **extra}
    return res, 1


def _pot_summary(s, marks=None):
    marks = marks or {}
    return {"ok": s.ok, "reason": s.reason, "as_of": _stamp(s.as_of), "session_date": s.session_date,
            "broker": s.broker, "pot_usd": s.pot_usd, "cash": s.cash, "equity": s.equity,
            "equity_basis": s.equity_basis,
            "positions": [{"symbol": p.symbol, "qty": p.qty, "avg_entry": p.avg_entry, "stop": p.stop,
                           "mark": marks.get(p.symbol)} for p in s.positions],
            "realized_today": s.realized_today, "realized_total": s.realized_total, "unrealized": s.unrealized,
            "trades_today": s.trades_today, "orders_today": s.orders_today,
            "loss_today_usd": s.loss_today_usd, "daily_loss_limit_usd": s.daily_loss_limit_usd,
            "peak_equity": s.peak_equity, "drawdown_pct": s.drawdown_pct,
            "latches": s.latches, "entries_blocked": s.entries_blocked, "block_reasons": list(s.block_reasons),
            "risk_usd": s.risk_usd, "max_position_usd": s.max_position_usd,
            "latch_note_pending": bool(s.latch_notes()), "warnings": list(s.warnings)}


def _write_latch_notes(ledger, state, ledger_path):
    """Put a latch the pot has tripped into the ledger (engine.safety's own note shape)."""
    if state is None or not state.ok:
        return
    for kind, payload in state.latch_notes():
        _write(ledger, kind, payload, ledger_path)


def _load_config(d):
    try:
        cfg = cconfig.load(d.config_path, d.limits_path, d.costs_path)
        limits = governor.load_limits(d.limits_path)
        # The pot's own caps, as the stock pot does (ADR-0053): config/limits.yaml is not edited.
        limits = {**limits, "max_position_pct": cfg.max_position_pct, "risk_per_trade_pct": cfg.risk_per_trade_pct}
    except (cconfig.CryptoTradeConfigError, governor.LimitsError, OSError) as e:
        return None, None, f"{type(e).__name__}: {e}"[:300]
    return cfg, limits, None


def _gov_state(s):
    """The account_state dict engine.governor.check wants, for the pot alone (not the whole account)."""
    g = {"equity": max(0.0, float(s.equity)), "cash": float(s.cash),
         "positions": {p.symbol: float(p.qty) for p in s.positions},
         "cumulative_loss_usd": max(0.0, float(s.pot_usd - s.equity)),
         "today_loss_usd": float(s.loss_today_usd), "orders_today": int(s.orders_today),
         "derisk": bool(s.derisk), "halt_latched": bool(s.halt_latched)}
    if s.peak_equity and s.peak_equity > 0:
        g["peak_equity"] = float(s.peak_equity)
    return g


def _clock_fields(cfg, now):
    t = now.astimezone(UTC).time().replace(microsecond=0)
    return {"now_utc": _stamp(now), "in_session": cfg.in_session(t), "entry_allowed": cfg.entry_allowed(t),
            "session": {"start": f"{cfg.session_start:%H:%M}", "last_entry": f"{cfg.last_entry:%H:%M}",
                        "end": f"{cfg.session_end:%H:%M}", "flat_from": f"{cfg.flat_from:%H:%M}"}}


def _spec_for(d, cfg, symbol):
    """(CoinSpec or None, error text or None) from Alpaca's tradable list."""
    try:
        coins = d.coins(cfg)
    except Exception as e:
        return None, f"the coin list could not be read ({type(e).__name__})"
    spec = coins.get(symbol)
    return spec, None if spec is not None else f"{symbol} is not on Alpaca's tradable USD coin list"


def _build_broker(d, ledger, limits, cfg):
    return d.make_broker(ledger, limits, cfg, d.stop_path)


def _records(ledger, cfg):
    return [r for r in ledger if isinstance(r.get("payload"), dict) and r["payload"].get("broker") == cfg.broker]


def _refusing(ledger, cfg, now):
    """The pot's broker_refusing state (engine.cryptotrade.refusing) or None. Never raises: an unreadable ledger is
    another check's refusal."""
    try:
        return refusing.state(_records(ledger, cfg), cfg.broker, now)
    except Exception:
        return None


def _apply_refusing(summary, rs):
    """Add the broker_refusing block and its block reason to a status or refresh pot summary."""
    if rs:
        summary["broker_refusing"] = refusing.public(rs)
        if refusing.CODE not in summary["block_reasons"]:
            summary["block_reasons"].append(refusing.CODE)
        summary["entries_blocked"] = True
    return summary


def _refusing_text(rs):
    return (f"the broker answered HTTP {rs['http_status']} code {rs['broker_code']} to the last {rs['count']} sends "
            f"since {rs['since']}")


def _coid_summary(ledger, coid):
    """What the ledger says of one order: filled quantity (Decimal), average price, whether it is final, its status."""
    qty = notional = Decimal(0)
    final, status = False, None
    for r in ledger:
        p = r["payload"]
        if not isinstance(p, dict) or p.get("client_order_id") != coid:
            continue
        if r["kind"] == "fill":
            q, px = Decimal(str(p["qty"])), Decimal(str(p["price"]))
            qty, notional = qty + q, notional + q * px
            status = p.get("status", status)
            if p.get("status") == "filled":
                final = True
        elif r["kind"] == "note" and p.get("msg") == "order_final":
            final, status = True, p.get("status")
        elif r["kind"] == "refusal":
            final, status = True, "refused"
    return {"qty": qty, "price": (notional / qty) if qty > 0 else None, "final": final, "status": status}


def _follow(broker, ledger, coid, d):
    """Poll one order until it is final or the polls are used. Returns _coid_summary of it."""
    s = _coid_summary(ledger, coid)
    for i in range(max(0, d.polls)):
        if s["final"]:
            break
        d.sleep(d.poll_wait)
        try:
            broker.refresh_pending(STALE_MINUTES, now=d.now())
        except Exception:
            pass
        s = _coid_summary(ledger, coid)
    return s


def _account_qty(broker, sym):
    """What the account itself can still sell of `sym` (Decimal). None when the position list cannot be read, the
    broker cannot read it, or the list does not name the coin: then nothing is capped. A coin the list does not name
    is never read as zero: a sell Alpaca refuses costs nothing, a sale skipped on a misread list leaves a coin held."""
    try:
        return broker.crypto_qty_available().get(sym)
    except Exception:
        return None


def cap_by_account(qty, acct_q, step):
    """(quantity to sell, cap dict or None): `qty` (already floored) held down to the account's own figure, floored to
    `step`. The cap dict is set only when the account figure is the lower one."""
    if acct_q is None or qty <= 0:
        return qty, None
    capped = min(qty, _floor_to(acct_q, step))
    if capped >= qty:
        return qty, None
    return capped, {"account": _plain(acct_q), "computed": _plain(qty)}


def _held_qty(broker, cfg, state, sym, spec, now):
    """(quantity to sell, the pot's own quantity, cap): the least of the pot's ledger, Alpaca's own fills for the prefix
    (net of the coin fee) and the account's qty_available for the coin, floored to the coin's increment. cap is
    {"account", "computed"} (chunk 37.22) when the account figure was the least, else None."""
    p = state.positions_by_symbol().get(sym)
    pot_q = p.qty if p is not None else None
    adapter_q = None
    try:
        adapter_q = broker.crypto_positions_by_prefix(cfg.client_order_id_prefix, str(cfg.fee_taker_bps),
                                                      now=now).get(sym, {}).get("net_qty")
    except Exception:
        adapter_q = None
    cands = [q for q in (pot_q, adapter_q) if q is not None]
    if not cands:
        return Decimal(0), pot_q, None
    step = spec.min_trade_increment if spec is not None else Decimal(1).scaleb(-cfg.quantity_decimals)
    qty, cap = cap_by_account(_floor_to(min(cands), step), _account_qty(broker, sym), step)
    return qty, pot_q, cap


def _is_dust(p, spec, cfg):
    """A position below the coin's minimum order after flooring to its increment (what a floored stop sale leaves
    behind): nothing can be sold or protected."""
    if spec is None:
        return False
    return pot.is_dust_by_spec(p.qty, spec.min_order_size, spec.min_trade_increment)


def _live_stops(broker, cfg, sym, now):
    """The sell stop orders still open at Alpaca for `sym` under the prefix. Raises when Alpaca cannot be read."""
    return [o for o in broker.open_orders_by_prefix(cfg.client_order_id_prefix, now=now)
            if o["symbol"] == sym and o["side"] == "sell" and (o.get("type") or "") in ("stop_limit", "stop")]


def _stop_levels(ledger, cfg, sym):
    """(stop, parent coid) for a coin: the latest decision record's stop (the plan), else the last stop_placed."""
    stop = parent = None
    for r in _records(ledger, cfg):
        p = r["payload"]
        if r["kind"] == "decision" and isinstance(p.get("decision"), dict) and p["decision"].get("symbol") == sym:
            stop, parent = Decimal(repr(float(p["decision"]["stop"]))), p.get("client_order_id")
        elif r["kind"] == "note" and p.get("msg") == "stop_placed" and p.get("symbol") == sym and p.get("stop_price") is not None:
            stop = stop if stop is not None else Decimal(str(p["stop_price"]))
    return stop, parent


_NO_ANSWER = {"http_status": None, "broker_code": None, "request_id": None, "broker_message": None}


def _broker_answer(broker, coid, exc=None):
    """What the broker answered to a send that raised (chunk 37.20): the adapter's record for that client order id,
    else read from the exception, else all null. Never raises; never carries str(e), a body or a header."""
    try:
        d = broker.send_detail(coid)
        if d is None and exc is not None:
            d = send_error_detail(exc)
        return dict(d) if d is not None else dict(_NO_ANSWER)
    except Exception:
        return dict(_NO_ANSWER)


def _stop_why(now, stop, parent):
    """The exit reason of a resting stop (spec 42, A7): the decision's stop price and the parent buy's id."""
    return {"kind": "stop", "rule": "the decision's stop, resting as a stop-limit sell", "at": _stamp(now),
            "stop_price": float(stop), "parent_client_order_id": parent, "source": "crypto_order"}


def _place_stop(broker, ledger, cfg, spec, state, sym, stop, parent, d, ledger_path, coid=None):
    """Place the resting stop-limit sell for what the pot holds. Returns a dict: placed, plus why not when not."""
    now = d.now()
    out = {"placed": False, "symbol": sym, "parent_client_order_id": parent}
    try:
        stop_f = coinlist.floor_price(stop, spec.price_increment)
        lim = Decimal(repr(cfg.stop_limit_price(float(stop_f))))
        limit_f = min(coinlist.floor_price(lim, spec.price_increment), stop_f)
    except (ValueError, ArithmeticError) as e:
        return {**out, "reason": f"stop or limit price unusable ({type(e).__name__})"}
    qty, pot_q, cap = _held_qty(broker, cfg, state, sym, spec, now)
    out.update(stop_price=stop_f, limit_price=limit_f, qty=qty)
    if cap:
        out["qty_capped_by_account"] = cap
    if pot_q is None or qty <= 0 or qty < spec.min_order_size:
        return {**out, "reason": f"nothing to protect: the held quantity {qty} is below the coin's minimum order"}
    rs = _refusing(ledger, cfg, now)
    if not refusing.may_send(rs, sym, "stop", now):  # the broker keeps refusing: one stop probe per coin per 30 min
        nt = rs["next_try"][sym]["stop"]
        return {**out, "reason": f"broker_refusing: {_refusing_text(rs)}; no stop is sent for {sym} before {nt}",
                "broker_refusing": True, "next_try": nt}
    coid = coid or f"{cfg.client_order_id_prefix}{now.astimezone(UTC).date().isoformat()}-stop-{uuid.uuid4().hex[:8]}"
    out["client_order_id"] = coid
    try:
        res = broker.submit_crypto_stop_limit_sell(sym, qty, stop_f, limit_f, coid, max_qty=pot_q,
                                                   why=_stop_why(now, stop, parent))
    except Exception as e:
        return {**out, "reason": f"the stop send raised {type(e).__name__}: it may exist; run refresh, "
                                 "do not send it again", "unknown": True,
                     "broker_answer": _broker_answer(broker, coid, e)}
    if isinstance(res, Rejection):
        return {**out, "reason": f"{res.source}: " + "; ".join(res.reasons)}
    if isinstance(res, Fill):
        return {**out, "placed": True, "filled": True, "order_id": res.order_id}
    if isinstance(res, Pending) and res.status == UNKNOWN:
        return {**out, "reason": "the stop send raised: Alpaca may have it. Run refresh; do not send it again",
                "unknown": True, "broker_answer": _broker_answer(broker, coid)}
    rec = {"broker": cfg.broker, "client_order_id": coid, "parent_client_order_id": parent, "symbol": sym,
           "stop_price": _plain(stop_f), "limit_price": _plain(limit_f), "qty": _plain(qty),
           "order_id": res.order_id}
    if not _note(ledger, "stop_placed", rec, ledger_path):
        return {**out, "placed": True, "order_id": res.order_id, "record_written": False,
                "reason": "the stop is at Alpaca but stop_placed could not be written: run refresh"}
    return {**out, "placed": True, "order_id": res.order_id, "record_written": True}


# ---- status ----------------------------------------------------------------------------------------------------------------

def _status(a, d):
    now = d.now()
    cfg, _limits, err = _load_config(d)
    if cfg is None:
        return {"command": "status", "ok": False, "entries_blocked": True, "error": "config_unreadable",
                "reason": err, "fetched_at": _stamp(now)}, 1
    state = pot.from_ledger(a.ledger, cfg, now)
    marks = {}
    for p in state.positions:                 # a mark is best effort: status still answers without one
        try:
            marks[p.symbol] = d.trade(p.symbol)["price"]
        except Exception:
            pass
    if marks and state.ok:
        state = pot.from_ledger(a.ledger, cfg, now, marks)
    out = _apply_refusing(_pot_summary(state, marks), _refusing(Ledger(a.ledger), cfg, now))
    specs = {}
    if state.positions:
        try:
            specs = d.coins(cfg)
        except Exception:
            pass                              # spec unreadable: dust is false (treat it as a real position)
    for row, p in zip(out["positions"], state.positions):
        row["dust"] = _is_dust(p, specs.get(p.symbol), cfg)
    out.update(command="status", max_trades_per_day=cfg.max_trades_per_day, fetched_at=_stamp(now),
               **_clock_fields(cfg, now))
    return out, 0 if state.ok else 1


# ---- buy -------------------------------------------------------------------------------------------------------------------

def _decision_code(err):
    return "bad_levels" if any(p.startswith("levels:") for p in err.problems) else "decision_invalid"


def _check_pot(state, cfg, reasons):
    if "max_trades_per_day" in state.block_reasons:
        reasons.add("max_trades", f"{state.trades_today} of {cfg.max_trades_per_day} trades are taken today")
    if state.halt_latched:
        reasons.add("latch", "the drawdown halt is latched: no new entry until the owner clears it")
    if state.daily_loss_stop:
        reasons.add("latch", f"daily_loss_stop: today's loss of ${state.loss_today_usd:.2f} is at the limit "
                             f"(${state.daily_loss_limit_usd:.2f}); no new entry today")


def _check_refusing(d, cfg, ledger, state, now, reasons):
    """No entry while the broker keeps refusing, whatever the pot holds and however long it has been (chunk 37.23: the
    one market buy as the probe is gone). `refresh` sends the labelled probe that can end the state."""
    rs = _refusing(ledger, cfg, now)
    if rs:
        reasons.add(refusing.CODE, f"{_refusing_text(rs)}; no entry until an order is accepted (refresh sends the "
                                   "probe)")


def _check_quote(q, dd, now, reasons):
    """Refuse a quote that is missing, stale, crossed or has moved away from the decision. Returns the ask when usable."""
    try:
        bid, ask, qt = _dec(q["bid"]), _dec(q["ask"]), q["time"]
        age = (now - qt).total_seconds()
    except Exception:
        reasons.add("quote_unavailable", "the quote has no usable bid, ask and time")
        return None
    if bid <= 0 or ask <= 0:
        reasons.add("quote_unavailable", "the quote has no usable bid and ask")
        return None
    if ask < bid:
        reasons.add("quote_crossed", f"the book is crossed (bid {bid}, ask {ask})")
        return None
    if age > QUOTE_MAX_AGE_SECONDS or age < -QUOTE_MAX_AGE_SECONDS:
        reasons.add("quote_stale", f"the quote is {age:.0f} s old (the limit is {QUOTE_MAX_AGE_SECONDS} s)")
        return None
    tol = (dd.entry - dd.stop) * ASK_TOLERANCE_OF_RISK
    if ask > dd.entry + tol:
        reasons.add("price_moved", f"the ask {ask} is more than {tol} above the decision's entry {dd.entry} "
                                   "(10% of the risk)")
    if ask >= dd.target:
        reasons.add("price_moved", f"the ask {ask} is at or above the target {dd.target}")
    if bid <= dd.stop:
        reasons.add("price_moved", f"the bid {bid} is at or below the stop {dd.stop}")
    return ask


def _buy(a, d):
    now = d.now()
    cfg, limits, cfg_err = _load_config(d)
    if cfg is None:
        r = Reasons()
        r.add("config_unreadable", cfg_err)
        ledger = Ledger(a.ledger) if Path(a.ledger).exists() else None
        return _refusal(a, ledger, cconfig.FIXED["broker"], r, now)
    ledger = Ledger(a.ledger)
    state = pot.from_ledger(a.ledger, cfg, now)
    if not state.ok:
        r = Reasons()
        r.add("ledger_unreadable", f"the pot's ledger cannot be read or verified ({state.reason}); no order")
        return _refusal(a, ledger, cfg.broker, r, now)
    try:
        return _buy_checked(a, d, now, cfg, limits, ledger, state)
    finally:
        _write_latch_notes(ledger, state, a.ledger)


def _size_fact(decided, basis, stop, state, cfg, sized_cfg, spec):
    """The sizing refusal as a fact (spec 42), from the numbers the sizer was handed. The room that left the
    least dollars is the one that decided (the same three rooms as engine.cryptotrade.decision.size_order); the
    measured value is the dollars of the smallest order the coin allows (or the config's minimum notional). None
    for a code with no number (bad_levels)."""
    if decided not in ("zero_qty", "below_min_order_size", "below_min_notional") or not basis > stop:
        return None
    equity = Decimal(str(state.equity))
    rooms = (("risk_per_trade_pct", cfg.risk_per_trade_pct,
              Decimal(str(sized_cfg.risk_usd(float(equity)))) / (basis - stop) * basis),
             ("max_position_pct", cfg.max_position_pct, Decimal(str(sized_cfg.max_position_usd(float(equity))))),
             (None, None, max(Decimal(0), Decimal(str(state.cash)))))
    key, limit, room = min(rooms, key=lambda x: x[2])
    if decided == "below_min_notional":
        need, rule = Decimal(str(cfg.min_order_notional_usd)), "order notional at least min_order_notional_usd"
        key, limit = "min_order_notional_usd", cfg.min_order_notional_usd
    else:
        need, rule = spec.min_order_size * basis, "the room left allows the coin's smallest order"
    return {"code": decided, "rule": rule, "limit_key": key, "limit": limit, "cap": float(room),
            "measured": float(need), "unit": "usd"}


def _buy_checked(a, d, now, cfg, limits, ledger, state):
    r = Reasons()
    dd, derr = None, None
    try:
        dd = dec.load(a.decision, now)
    except dec.DecisionMissing as e:
        derr = e
        r.add("decision_missing", "there is no decision record at that path: write it first")
    except dec.DecisionError as e:
        derr = e
        for p in e.problems:
            r.add(_decision_code(e) if p.startswith("levels:") else "decision_invalid", p)
    t = now.astimezone(UTC).time()
    if not cfg.entry_allowed(t):
        r.add("outside_entry_window", f"it is {t:%H:%M:%S} UTC; entries run from {cfg.session_start:%H:%M} until "
                                      f"{cfg.last_entry:%H:%M} UTC")
    _check_pot(state, cfg, r)
    _check_refusing(d, cfg, ledger, state, now, r)
    held = state.positions_by_symbol().get(dd.symbol) if dd is not None else None
    if held is not None and not _is_dust(held, _spec_for(d, cfg, dd.symbol)[0], cfg):   # a fee remainder is not held
        r.add("already_held", f"{dd.symbol} is already held: one position a coin (its stop covers the whole of it)")
    if r:
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd, err=derr)

    spec, why = _spec_for(d, cfg, dd.symbol)
    if spec is None:
        r.add("not_tradable", why)
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd)
    try:
        q = d.quote(dd.symbol)
        if not isinstance(q, dict):
            raise TypeError("quote")
    except Exception as e:
        r.add("quote_unavailable", f"no quote for {dd.symbol} ({type(e).__name__}); no order without one")
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd)
    ask = _check_quote(q, dd, now, r)
    if r:
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd)

    basis = max(dd.entry, ask)        # risk is judged from the dearer of the plan and the price the buy will meet
    f = Decimal(str(cfg.derisk_exposure_factor)) if state.derisk else Decimal(1)
    sized_cfg = dataclasses.replace(cfg, risk_per_trade_pct=float(Decimal(str(cfg.risk_per_trade_pct)) * f),
                                    max_position_pct=float(Decimal(str(cfg.max_position_pct)) * f))
    qty, decided = dec.size_order(basis, dd.stop, state.equity, state.cash, sized_cfg, spec)
    if qty <= 0:
        fact = _size_fact(decided, basis, dd.stop, state, cfg, sized_cfg, spec)
        if fact:
            r.sized(dd.symbol, "buy", 0.0, float(basis))
        r.add(decided, f"sizing gives no order ({decided}): risk ${state.risk_usd:.2f}, cap "
                       f"${state.max_position_usd:.2f}, cash ${state.cash:.2f}, basis {basis}, stop {dd.stop}", fact)
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd)

    gs = _gov_state(state)
    order = {"symbol": dd.symbol, "asset_class": "crypto", "side": "buy", "qty": float(qty),
             "est_price": float(basis), "order_type": "market", "stop_price": float(dd.stop)}
    verdict = governor.check(order, gs, limits)
    if not verdict.allowed:
        r.sized(dd.symbol, "buy", order["qty"], order["est_price"])
        r.governor(verdict)
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd)

    coid = f"{cfg.client_order_id_prefix}{state.session_date}-{state.trades_today + 1}-{uuid.uuid4().hex[:8]}"
    shown = {"command": "buy", "dry": bool(a.dry), "symbol": dd.symbol, "client_order_id": coid, "qty": qty,
             "entry": dd.entry, "stop": dd.stop, "target": dd.target, "basis": basis, "decided_by": decided,
             "risk_usd": state.risk_usd, "notional_usd": qty * basis, "fetched_at": _stamp(now)}
    body = {"broker": cfg.broker, "client_order_id": coid, "decision": dd.record(), "qty": _plain(qty),
            "decided_by": decided, "basis": _plain(basis),
            "quote": {"bid": _plain(q["bid"]), "ask": _plain(q["ask"]), "time": _stamp(q["time"])},
            "pot": {"session_date": state.session_date, "cash": _plain(state.cash), "equity": _plain(state.equity),
                    "trades_today": state.trades_today}}

    if a.dry:
        if not _note(ledger, "dry_run", body, a.ledger):
            r.add("ledger_write_failed", "the dry_run note could not be written")
            return _refusal(a, ledger, cfg.broker, r, now, decision=dd)
        return {**shown, "outcome": "dry_run", "sent": False, "record_written": True, "reasons": [], "codes": []}, 0

    try:
        broker = _build_broker(d, ledger, limits, cfg)
    except Exception as e:
        r.add("broker_unavailable", f"the paper broker could not be built ({type(e).__name__})")
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd)
    if not _write(ledger, "decision", body, a.ledger):         # the decision first; no record, no order
        r.add("ledger_write_failed", "the decision record could not be written to the ledger; no order sent")
        return _refusal(a, ledger, cfg.broker, r, now, decision=dd)
    try:
        res = broker.submit_crypto_buy(dd.symbol, qty, coid, est_price=basis, stop_price=dd.stop, gov_state=gs)
    except Exception as e:
        # Something raised after the order may have been sent. Do not retry: look it up with `refresh`.
        r.add("send_failed", f"the send raised {type(e).__name__}; the order may have been sent: run refresh, "
                             "do not send again")
        res_out, _ = _refusal(a, ledger, cfg.broker, r, now, decision=dd)
        res_out.update(shown, outcome="unknown", sent=None, broker_answer=_broker_answer(broker, coid, e))
        return res_out, 1
    if isinstance(res, Rejection):
        for w in res.reasons:
            r.add("adapter_refused", f"{res.source}: {w}")
        return {**shown, "outcome": "refused", "sent": False, "reasons": r.messages, "codes": r.codes,
                "record_written": True}, 1
    unknown = isinstance(res, Pending) and res.status == UNKNOWN
    s = _follow(broker, ledger, coid, d)
    out = {**shown, "sent": True, "order_id": getattr(res, "order_id", None), "record_written": True,
           "reasons": [], "codes": [], "filled_qty": s["qty"], "fill_price": s["price"], "order_status": s["status"]}
    if unknown and s["qty"] <= 0 and not s["final"]:
        return {**out, "outcome": "pending", "outcome_unknown": True, "stop_missing": False,
                "broker_answer": _broker_answer(broker, coid),
                "note": "the send call raised: Alpaca may have the order. Run refresh; do not send it again."}, 1
    if s["qty"] <= 0:
        if s["final"]:
            return {**out, "outcome": "not_filled", "stop_missing": False,
                    "note": f"the order ended {s['status']} with nothing filled"}, 1
        return {**out, "outcome": "pending", "stop_missing": False,
                "note": "the buy is not filled yet: run refresh (it writes the fill and places the stop)"}, 0
    if not s["final"]:
        return {**out, "outcome": "pending", "stop_missing": True,
                "note": "part of the buy filled and the rest is open: no stop is placed until it settles. "
                        "Run refresh; it places the stop for what is held"}, 1
    state2 = pot.from_ledger(a.ledger, cfg, d.now())
    stop = _place_stop(broker, ledger, cfg, spec, state2, dd.symbol, dd.stop, coid, d, a.ledger,
                       coid=f"{coid}-stop")
    out.update(outcome="filled", stop=stop, stop_missing=not stop["placed"])
    if not stop["placed"]:
        out.update(loud="STOP MISSING: the coin is held with no resting stop. Place one with refresh, or sell it "
                        "with sell-target --now. " + str(stop.get("reason")))
        return out, 1
    return out, 0


# ---- sell-target -----------------------------------------------------------------------------------------------------------

def _target_of(ledger, cfg, sym):
    """The target of the latest decision record for `sym`, or None."""
    target = None
    for r in _records(ledger, cfg):
        p = r["payload"]
        if r["kind"] == "decision" and isinstance(p.get("decision"), dict) and p["decision"].get("symbol") == sym:
            target = Decimal(repr(float(p["decision"]["target"])))
    return target


def _sell_target(a, d):
    now = d.now()
    cfg, limits, cfg_err = _load_config(d)
    if cfg is None:
        return {"command": "sell-target", "outcome": "failed", "sent": False, "error": "config_unreadable",
                "reason": cfg_err, "fetched_at": _stamp(now)}, 1
    ledger = Ledger(a.ledger)
    state = pot.from_ledger(a.ledger, cfg, now)
    sym, r = a.symbol, Reasons()
    if not state.ok:
        r.add("ledger_unreadable", f"the pot's ledger cannot be read or verified ({state.reason}); no order")
        return _refusal(a, ledger, cfg.broker, r, now, symbol=sym)
    if a.now and not (a.reason and a.reason.strip()):
        r.add("reason_missing", "--now needs --reason: the session's words for leaving early")
    if not a.now and a.reason:
        r.add("usage", "--reason goes with --now")
    pos = state.positions_by_symbol().get(sym)
    if pos is None:
        r.add("not_held", f"{sym} is not held by the pot")
    if r:
        return _refusal(a, ledger, cfg.broker, r, now, symbol=sym)
    target = _target_of(ledger, cfg, sym)
    price, tr_err = None, None
    try:
        tr = d.trade(sym)
        age = (now - tr["time"]).total_seconds()
        if age > TRADE_MAX_AGE_SECONDS or age < -TRADE_MAX_AGE_SECONDS:
            tr_err = f"the latest trade is {age:.0f} s old (the limit is {TRADE_MAX_AGE_SECONDS} s)"
        else:
            price = _dec(tr["price"])
    except Exception as e:
        tr_err = f"no latest trade ({type(e).__name__})"
    if not a.now:
        if target is None:
            r.add("no_target", f"no decision record with a target for {sym}")
        if price is None:
            r.add("trade_unavailable", tr_err)
        if r:
            return _refusal(a, ledger, cfg.broker, r, now, symbol=sym)
        if price < target:
            return {"command": "sell-target", "symbol": sym, "outcome": "below_target", "sent": False,
                    "price": price, "target": target, "fetched_at": _stamp(now)}, 0
    rs = _refusing(ledger, cfg, now)
    if not refusing.may_send(rs, sym, "sell", now):    # before the stop is touched: a cancel must not leave it bare
        nt = rs["next_try"][sym]["sell"]
        r.add(refusing.CODE, f"{_refusing_text(rs)}; no sell of {sym} before {nt}")
        return _refusal(a, ledger, cfg.broker, r, now, symbol=sym, broker_refusing=refusing.public(rs), next_try=nt)
    spec, _why = _spec_for(d, cfg, sym)
    try:
        broker = _build_broker(d, ledger, limits, cfg)
    except Exception as e:
        r.add("broker_unavailable", f"the paper broker could not be built ({type(e).__name__})")
        return _refusal(a, ledger, cfg.broker, r, now, symbol=sym)
    base = {"command": "sell-target", "symbol": sym, "price": price, "target": target, "early": bool(a.now),
            "fetched_at": _stamp(now)}

    try:             # first write what Alpaca already did (a stop that filled), so the pot's quantity is true
        broker.refresh_pending(STALE_MINUTES, now=now)
    except Exception:
        pass
    state = pot.from_ledger(a.ledger, cfg, d.now())
    held = state.positions_by_symbol().get(sym)
    if state.ok and (held is None or _is_dust(held, spec, cfg)):
        return {**base, "outcome": "stop_filled", "sent": False, "note": "the coin is already sold (its resting "
                "stop filled); nothing more to sell", "pot": _pot_summary(state)}, 0
    try:
        stops = _live_stops(broker, cfg, sym, now)
    except Exception as e:
        r.add("stops_unreadable", f"Alpaca's open orders could not be read ({type(e).__name__}); no sell")
        return _refusal(a, ledger, cfg.broker, r, now, symbol=sym)
    stop_parent, stop_levels = None, _stop_levels(ledger, cfg, sym)[0]
    for s in stops:                                           # cancel, then confirm, every live stop: never sell over one
        cr = broker.cancel_order_by_id(s["order_id"], prefix=cfg.client_order_id_prefix)
        conf = broker.confirm_cancel(s["order_id"], sleep=d.sleep)
        if conf.status == "filled":                           # the stop sold the coin first: record it and stop
            try:
                broker.refresh_pending(STALE_MINUTES, now=d.now())
            except Exception:
                pass
            return {**base, "outcome": "stop_filled", "sent": False, "order_id": s["order_id"],
                    "client_order_id": s["client_order_id"], "note": "the resting stop had already filled; nothing "
                    "more to sell", "pot": _pot_summary(pot.from_ledger(a.ledger, cfg, d.now()))}, 0
        if conf.status != "canceled":
            r.add("stop_not_canceled", f"the stop {s['order_id']} is {conf.status or 'unreadable'} after the cancel "
                                       f"({cr.result}); no sell, the coin may still be protected")
            return _refusal(a, ledger, cfg.broker, r, now, symbol=sym, stop_missing=False)
        _note(ledger, "stop_cancelled", {"broker": cfg.broker, "symbol": sym, "order_id": s["order_id"],
                                          "client_order_id": s["client_order_id"], "reason": "sell-target"}, a.ledger)
        stop_parent = s["client_order_id"]

    state = pot.from_ledger(a.ledger, cfg, d.now())
    qty, pot_q, cap = _held_qty(broker, cfg, state, sym, spec, now)
    if cap:
        base = {**base, "qty_capped_by_account": cap}
    if qty <= 0:
        r.add("zero_qty", f"nothing to sell: the held quantity floors to {qty}")
        return _refusal(a, ledger, cfg.broker, r, now, symbol=sym, unprotected=bool(stops),
                        **({"qty_capped_by_account": cap} if cap else {}))
    coid = f"{cfg.client_order_id_prefix}{state.session_date}-sell-{uuid.uuid4().hex[:8]}"
    _note(ledger, "target_sell", {"broker": cfg.broker, "client_order_id": coid, "symbol": sym, "qty": _plain(qty),
                                   "price": None if price is None else _plain(price),
                                   "target": None if target is None else _plain(target), "early": bool(a.now),
                                   "reason": a.reason if a.now else "target reached",
                                   "cancelled_stop": stop_parent}, a.ledger)
    try:
        res = broker.submit_crypto_market_sell(sym, qty, coid, max_qty=pot_q)
    except Exception as e:
        return {**base, "outcome": "unknown", "sent": None, "client_order_id": coid, "unprotected": bool(stops),
                "reasons": [f"send_failed: the send raised {type(e).__name__}; the sell may have been sent: run "
                            "refresh, do not send again"], "codes": ["send_failed"],
                "broker_answer": _broker_answer(broker, coid, e)}, 1
    if isinstance(res, Rejection):
        out = {**base, "outcome": "refused", "sent": False, "client_order_id": coid,
               "reasons": [f"adapter_refused: {res.source}: {w}" for w in res.reasons], "codes": ["adapter_refused"]}
        if stops and stop_levels is not None and spec is not None:     # put the protection back
            st = _place_stop(broker, ledger, cfg, spec, pot.from_ledger(a.ledger, cfg, d.now()), sym, stop_levels,
                             stop_parent, d, a.ledger)
            out.update(stop=st, stop_missing=not st["placed"], unprotected=not st["placed"])
        return out, 1
    unknown = isinstance(res, Pending) and res.status == UNKNOWN
    s = _follow(broker, ledger, coid, d)
    out = {**base, "sent": True, "client_order_id": coid, "qty": qty, "order_id": getattr(res, "order_id", None),
           "filled_qty": s["qty"], "fill_price": s["price"], "order_status": s["status"],
           "cancelled_stop": stop_parent}
    if unknown and s["qty"] <= 0 and not s["final"]:
        return {**out, "outcome": "unknown", "outcome_unknown": True, "note": "the sell raised: run refresh",
                "broker_answer": _broker_answer(broker, coid)}, 1
    if s["final"] and s["qty"] > 0:
        out["outcome"] = "sold"
        out["pot"] = _pot_summary(pot.from_ledger(a.ledger, cfg, d.now()))
        return out, 0
    if s["final"]:
        return {**out, "outcome": "not_filled", "unprotected": bool(stops),
                "note": f"the sell ended {s['status']} with nothing filled; the stop was cancelled: run refresh "
                        "to put it back"}, 1
    return {**out, "outcome": "pending", "note": "the sell is not filled yet: run refresh"}, 0


# ---- the probe (chunk 37.23) ---------------------------------------------------------------------------------------------

def _cancel_probe(broker, ledger, cfg, d, ledger_path, order_id, coid, symbol):
    """Cancel one accepted probe by its order id and write how it ended: `probe_cancelled` (the order read back
    canceled or expired, which also covers an order Alpaca had already closed), `probe_filled` (it filled, wholly or in
    part, before the cancel: the fill is booked as a real fill and stays labelled probe) or `probe_cancel_failed`.
    Returns {"outcome": "cancelled" | "filled" | "cancel_failed", ...}. Never raises."""
    base = {"broker": cfg.broker, "order_id": order_id, "client_order_id": coid, "symbol": symbol}
    reason = None
    try:
        broker.cancel_order_by_id(order_id, cfg.client_order_id_prefix)
    except Exception as e:
        reason = f"cancel raised {type(e).__name__}"
    status, filled = "", Decimal(0)
    try:
        c = broker.confirm_cancel(order_id, tries=max(1, min(d.polls, 5)), wait_s=min(d.poll_wait, 1.0), sleep=d.sleep)
        status = c.status
        filled = _dec(c.filled_qty or 0)
    except Exception as e:
        reason = reason or f"the order could not be read back ({type(e).__name__})"
    try:
        broker.refresh_pending(STALE_MINUTES, now=d.now())      # books a fill, and the order's final note
    except Exception:
        pass
    shown = {"order_id": order_id, "client_order_id": coid, "symbol": symbol, "status": status or None}
    if status == "filled" or filled > 0:
        _note(ledger, "probe_filled", {**base, "status": status, "filled_qty": _plain(filled)}, ledger_path)
        return {"outcome": "filled", "filled_qty": _plain(filled), **shown}
    if status in ("canceled", "expired"):
        _note(ledger, "probe_cancelled", {**base, "status": status}, ledger_path)
        return {"outcome": "cancelled", **shown}
    why = reason or f"the order reads back as {status or 'unreadable'}, not canceled"
    _note(ledger, "probe_cancel_failed", {**base, "reason": why}, ledger_path)
    return {"outcome": "cancel_failed", "reason": why, **shown}


def _retry_probe_cancels(broker, ledger, cfg, d, ledger_path):
    """Before anything else in a refresh: cancel again every accepted probe the ledger shows with no end (a
    probe_accepted with no later probe_cancelled, probe_filled or order_final for its order id)."""
    try:
        open_ = refusing.open_probes(_records(ledger, cfg), cfg.broker)
    except Exception:
        return []
    return [_cancel_probe(broker, ledger, cfg, d, ledger_path, p["order_id"], p["client_order_id"], p["symbol"])
            for p in open_]


def _cancel_unlisted_probes(broker, ledger, cfg, d, ledger_path, now):
    """After refresh_pending: a raised probe that Alpaca had in fact taken rests open and `open_probes` does not list
    it (no `probe_accepted`). Only while the ledger shows a raised probe with no order_final, read the pot's open orders
    (the one extra read of a refresh; `refresh` makes no other unless a coin is held) and cancel every open order
    whose client order id starts with the probe prefix and whose order id the ledger does not list, writing its
    `probe_accepted` first. Returns (results, read) where read is None when no read was needed, else
    {"ok": bool, "error_type"?}. Never raises."""
    try:
        records = _records(ledger, cfg)
        if not refusing.unsettled_raised_probes(records, cfg.broker):
            return [], None
        listed = {p["order_id"] for p in refusing.open_probes(records, cfg.broker)}
    except Exception:
        return [], None
    mark = cfg.client_order_id_prefix + PROBE_ID
    try:
        orders = broker.open_orders_by_prefix(cfg.client_order_id_prefix, now=now)
    except Exception as e:
        return [], {"ok": False, "error_type": type(e).__name__}
    out = []
    for o in orders:
        if not str(o.get("client_order_id") or "").startswith(mark) or o["order_id"] in listed:
            continue
        _note(ledger, "probe_accepted", {"broker": cfg.broker, "order_id": o["order_id"],
                                         "client_order_id": o["client_order_id"], "symbol": o["symbol"],
                                         "limit_price": None if o.get("limit_price") is None else _plain(o["limit_price"]),
                                         "qty": None if o.get("qty") is None else _plain(o["qty"]),
                                         "found_open": True}, ledger_path)
        out.append(_cancel_probe(broker, ledger, cfg, d, ledger_path, o["order_id"], o["client_order_id"], o["symbol"]))
    return out, {"ok": True}


def _probe_loud(res):
    if res["outcome"] == "cancel_failed":
        return (f"PROBE NOT CANCELLED: the probe order {res['order_id']} ({res['symbol']}, limit buy) is still open "
                f"at Alpaca ({res['reason']}). The next refresh and the flatten try again.")
    if res["outcome"] == "filled":
        return (f"PROBE FILLED: the probe order {res['order_id']} ({res['symbol']}) filled {res['filled_qty']} "
                "before the cancel. It is a real position with no stop and no decision: sell it with sell-target "
                "--now, or run the flatten.")
    return None


def _probe_size(bid, spec):
    """(limit price, quantity) of the probe: half the bid floored to the coin's price step, and about PROBE_USD at
    that limit, rounded up to the coin's quantity step and not under the coin's minimum order. (None, None) when
    half the bid floors to nothing."""
    limit = coinlist.floor_price(bid * PROBE_PRICE_FACTOR, spec.price_increment) if bid * PROBE_PRICE_FACTOR >= \
        spec.price_increment else Decimal(0)
    if limit <= 0:
        return None, None
    step = spec.min_trade_increment
    qty = (PROBE_USD / limit / step).to_integral_value(rounding=ROUND_CEILING) * step
    floor = (spec.min_order_size / step).to_integral_value(rounding=ROUND_CEILING) * step
    return limit, max(qty, floor)


def _probe_plan(d, specs, sym):
    """{symbol, bid, limit, qty} for the probe of `sym`, or a dict with an "outcome" saying why there is none
    (no_coin_spec, no_bid, probe_too_large). Reads the coin's quote; writes and sends nothing."""
    spec = specs.get(sym)
    if spec is None:
        return {"outcome": "no_coin_spec", "symbol": sym,
                "why": f"{sym} is not on Alpaca's tradable USD coin list; no probe"}
    try:
        q = d.quote(sym)
        bid = _dec(q["bid"])
        if bid <= 0:
            raise ValueError("bid")
    except Exception as e:
        return {"outcome": "no_bid", "symbol": sym, "why": f"no usable bid for {sym} ({type(e).__name__}); no probe"}
    limit, qty = _probe_size(bid, spec)
    if limit is None:
        return {"outcome": "no_bid", "symbol": sym, "bid": _plain(bid),
                "why": f"half the bid of {sym} is under its price step; no probe"}
    notional = limit * qty
    if notional > PROBE_MAX_USD:
        return {"outcome": "probe_too_large", "symbol": sym, "bid": _plain(bid), "limit_price": _plain(limit),
                "qty": _plain(qty), "notional_usd": _plain(notional), "max_usd": _plain(PROBE_MAX_USD),
                "min_order_size": _plain(spec.min_order_size),
                "why": f"the probe of {sym} would be worth ${_plain(notional)} at its limit (its minimum order is "
                       f"{_plain(spec.min_order_size)}), over the cap of ${_plain(PROBE_MAX_USD)}; none sent"}
    return {"symbol": sym, "bid": bid, "limit": limit, "qty": qty}


def _send_probe(d, cfg, limits, ledger, broker, rs, now, ledger_path):
    """The one probe of a refresh run (chunk 37.23). Returns a dict whose "outcome" says what happened; nothing is
    sent unless it is "send_raised", "refused_by_adapter" (nothing reached Alpaca), or one of the accepted_* ones."""
    state = pot.from_ledger(ledger_path, cfg, d.now())
    if not state.ok:
        return {"outcome": "ledger_unreadable", "why": f"the pot's ledger cannot be read ({state.reason}); no probe"}
    try:
        specs = d.coins(cfg)
    except Exception as e:
        specs = None
        spec_err = f"the coin list could not be read ({type(e).__name__})"
    if state.positions:
        if specs is None or not all(_is_dust(p, specs.get(p.symbol), cfg) for p in state.positions):
            return {"outcome": "coin_held", "why": "the pot holds a coin: its stop and its sell are their own probes"}
    due = refusing.probe_due_at(rs, _records(ledger, cfg), cfg.broker)
    if due is not None and now < refusing._parse(due):
        return {"outcome": "not_due", "next_try": due,
                "why": f"a probe goes {refusing.PROBE_MINUTES} minutes after the run's last refused send ({rs['last']}) "
                       "and after the last probe attempt of any outcome"}
    if specs is None:
        return {"outcome": "no_coin_spec", "why": f"{spec_err}; no probe"}
    sym = rs.get("last_symbol") if rs.get("last_symbol") in specs else PROBE_FALLBACK_COIN
    plan = _probe_plan(d, specs, sym)
    fell_back_from = None
    if plan.get("outcome") == "probe_too_large" and sym != PROBE_FALLBACK_COIN:
        alt = _probe_plan(d, specs, PROBE_FALLBACK_COIN)
        if "outcome" not in alt:
            fell_back_from, plan = sym, alt
        else:
            plan = {**plan, "fallback": {"symbol": PROBE_FALLBACK_COIN, "outcome": alt["outcome"],
                                         **{k: alt[k] for k in ("notional_usd", "why") if k in alt}}}
            plan["why"] += f"; the fallback {PROBE_FALLBACK_COIN} cannot take it either ({alt['outcome']})"
    if "outcome" in plan:
        return plan
    sym, bid, limit, qty = plan["symbol"], plan["bid"], plan["limit"], plan["qty"]
    coid = f"{cfg.client_order_id_prefix}{PROBE_ID}{state.session_date}-{uuid.uuid4().hex[:8]}"
    shown = {"symbol": sym, "client_order_id": coid, "bid": _plain(bid), "limit_price": _plain(limit),
             "qty": _plain(qty), "notional_usd": _plain(limit * qty),
             **({"fell_back_from": fell_back_from} if fell_back_from else {})}
    try:
        r = broker.submit_crypto_probe_buy(sym, qty, limit, coid, probe_prefix=cfg.client_order_id_prefix + PROBE_ID,
                                           gov_state=_gov_state(state))
    except Exception as e:
        return {**shown, "outcome": "send_error", "error_type": type(e).__name__, "broker_answer": _broker_answer(broker, coid, e),
                "why": "the send call raised before or after the order was sent: it counts as a refused send"}
    if isinstance(r, Rejection):
        return {**shown, "outcome": "refused_by_adapter", "source": r.source, "reasons": list(r.reasons),
                "why": "nothing was sent"}
    if isinstance(r, Pending) and r.status == UNKNOWN:
        return {**shown, "outcome": "send_raised", "broker_answer": _broker_answer(broker, coid),
                "why": "Alpaca refused the probe (it counts as a refused send)"}
    oid = getattr(r, "order_id", None)
    if not oid:
        return {**shown, "outcome": "send_error", "why": "Alpaca answered with no order id"}
    _note(ledger, "probe_accepted", {"broker": cfg.broker, "order_id": oid, "client_order_id": coid, "symbol": sym,
                                     "limit_price": _plain(limit), "qty": _plain(qty)}, ledger_path)
    res = _cancel_probe(broker, ledger, cfg, d, ledger_path, oid, coid, sym)
    return {**shown, "order_id": oid, "outcome": "accepted_" + res["outcome"], "status": res["status"],
            **({"reason": res["reason"]} if "reason" in res else {}),
            **({"filled_qty": res["filled_qty"]} if "filled_qty" in res else {})}


# ---- refresh ---------------------------------------------------------------------------------------------------------------

def _refresh(a, d):
    now = d.now()
    cfg, limits, cfg_err = _load_config(d)
    if cfg is None:
        return {"command": "refresh", "outcome": "failed", "error": "config_unreadable", "reason": cfg_err,
                "fetched_at": _stamp(now)}, 1
    ledger = Ledger(a.ledger)
    try:
        _ensure_dir(a.ledger)
        broker = _build_broker(d, ledger, limits, cfg)
        before = sum(1 for _ in ledger)
        retries = _retry_probe_cancels(broker, ledger, cfg, d, a.ledger)     # first: a probe left open is cancelled
        fu = broker.refresh_pending(STALE_MINUTES, now=now)      # never cancel_stale: it would cancel a resting stop
        found, open_read = _cancel_unlisted_probes(broker, ledger, cfg, d, a.ledger, now)
        retries = retries + found
    except Exception as e:
        return {"command": "refresh", "outcome": "failed", "error_type": type(e).__name__,
                "fetched_at": _stamp(now)}, 1
    new = [rec for rec in ledger if rec["seq"] > before]
    state = pot.from_ledger(a.ledger, cfg, d.now())
    _write_latch_notes(ledger, state, a.ledger)
    stops, missing = [], False
    if state.ok and state.positions:
        spec_all = {}
        try:
            spec_all = d.coins(cfg)
        except Exception:
            pass
        for p in state.positions:
            item = {"symbol": p.symbol}
            try:
                live = _live_stops(broker, cfg, p.symbol, now)
            except Exception as e:
                stops.append({**item, "action": "unknown", "reason": f"open orders unreadable ({type(e).__name__})"})
                missing = True
                continue
            if live:
                s = live[0]
                if not any(r["payload"].get("msg") == "stop_placed" and r["payload"].get("order_id") == s["order_id"]
                           for r in ledger if r["kind"] == "note"):    # a live stop the ledger lacks: adopt it
                    _note(ledger, "stop_placed", {
                        "broker": cfg.broker, "client_order_id": s["client_order_id"], "symbol": p.symbol,
                        "stop_price": _plain(s["stop_price"]), "limit_price": None if s["limit_price"] is None
                        else _plain(s["limit_price"]), "qty": _plain(s["qty"]), "order_id": s["order_id"],
                        "adopted": True}, a.ledger)
                    stops.append({**item, "action": "adopted", "order_id": s["order_id"]})
                else:
                    stops.append({**item, "action": "live", "order_id": s["order_id"]})
                continue
            spec = spec_all.get(p.symbol)
            if _is_dust(p, spec, cfg):
                stops.append({**item, "action": "dust", "qty": p.qty})
                continue
            stop, parent = _stop_levels(ledger, cfg, p.symbol)
            if spec is None or stop is None:
                stops.append({**item, "action": "missing", "reason": "no coin spec or no stop level on record"})
                missing = True
                continue
            res = _place_stop(broker, ledger, cfg, spec, pot.from_ledger(a.ledger, cfg, d.now()), p.symbol, stop,
                              parent, d, a.ledger)
            stops.append({**item, "action": "placed" if res["placed"] else "missing", **res})
            missing = missing or not res["placed"]
    probe = None
    rs = _refusing(ledger, cfg, d.now())
    if rs and state.ok:
        probe = _send_probe(d, cfg, limits, ledger, broker, rs, d.now(), a.ledger)
    final = pot.from_ledger(a.ledger, cfg, d.now())
    new = [rec for rec in ledger if rec["seq"] > before]
    fills = [{"seq": rec["seq"], "symbol": rec["payload"].get("symbol"), "side": rec["payload"].get("side"),
              "qty": rec["payload"].get("qty"), "price": rec["payload"].get("price"),
              "client_order_id": rec["payload"].get("client_order_id")} for rec in new if rec["kind"] == "fill"]
    brief = [{"seq": rec["seq"], "kind": rec["kind"], "msg": rec["payload"].get("msg"),
              "client_order_id": rec["payload"].get("client_order_id")} for rec in new]
    out = {"command": "refresh", "outcome": "refreshed", "updated": list(fu.updated),
           "still_open": list(fu.still_open), "stale": list(fu.stale),
           "errors": [{"client_order_id": c, "error_type": t} for c, t in fu.errors], "fills": fills,
           "stops": stops, "stop_missing": missing, "new_records": brief, "pot": _pot_summary(final),
           "fetched_at": _stamp(now)}
    rs = _refusing(ledger, cfg, d.now())
    _apply_refusing(out["pot"], rs)
    if rs:
        out["broker_refusing"] = refusing.public(rs)
    if probe is not None:
        out["probe"] = probe
    if open_read is not None and not open_read["ok"]:
        out["probe_open_read"] = open_read
    probe_loud = []
    if retries:
        out["probe_retry"] = retries[0] if len(retries) == 1 else retries
        probe_loud += [_probe_loud(x) for x in retries if _probe_loud(x)]
    if probe is not None and probe["outcome"] in ("accepted_cancel_failed", "accepted_filled"):
        probe_loud.append(_probe_loud({**probe, "outcome": probe["outcome"][len("accepted_"):]}))
    if missing:
        out["loud"] = "STOP MISSING: a held coin has no resting stop. Sell it with sell-target --now."
        if rs:
            out["loud"] = ("STOP MISSING: a held coin has no resting stop and the broker is refusing sends (see "
                           "broker_refusing). Run sell-target --now once; if it is refused too, wait for next_try.")
    if probe_loud:
        out["loud"] = " | ".join(([out["loud"]] if out.get("loud") else []) + probe_loud)
    return out, 1 if missing or probe_loud or not final.ok else 0


# ---- hold add --------------------------------------------------------------------------------------------------------------

HOLD_MSG = "agent_hold"


def _hold_refusal(r, now, symbol):
    """A refused hold writes nothing (spec 42, A9): the ledger cannot fill with them. Only the answer is printed."""
    return {"command": "hold", "outcome": "refused", "sent": False, "written": False, "record_written": False,
            "symbol": symbol, "reasons": r.messages, "codes": r.codes, "fetched_at": _stamp(now)}, 1


def _hold_add(a, d):
    """Write one agent_hold note for a coin the pot holds, on a cap. No broker, no request, no order."""
    now = d.now()
    r = Reasons()
    cfg, _limits, cfg_err = _load_config(d)
    if cfg is None:
        r.add("config_unreadable", cfg_err)
        return _hold_refusal(r, now, a.symbol)
    state = pot.from_ledger(a.ledger, cfg, now)
    if not state.ok:
        r.add("ledger_unreadable", f"the pot's ledger cannot be read or verified ({state.reason}); no hold note")
        return _hold_refusal(r, now, a.symbol)
    ledger = Ledger(a.ledger)
    inputs = [{"kind": k, "ref": ref, "time": t} for k, ref, t in a.input]
    try:
        dec.parse_hold({"symbol": a.symbol, "reason": a.reason, "inputs": inputs, "written_at": _stamp(now)}, now)
    except dec.DecisionError as e:
        for p in e.problems:
            r.add("decision_invalid", p)
    if now.astimezone(UTC).time() >= cfg.flat_from:
        r.add("flatten_hold", f"from {cfg.flat_from:%H:%M} UTC the flatten job holds the ledger: no hold note")
    pos = state.positions_by_symbol().get(a.symbol)
    if pos is None:
        r.add("not_held", f"the pot holds no {a.symbol}: nothing to hold")
    notes = [rec for rec in ledger if rec["kind"] == "note" and rec["payload"].get("msg") == HOLD_MSG
             and rec["payload"].get("broker") == cfg.broker]
    today = state.session_date
    used = sum(1 for rec in notes if datetime.fromisoformat(rec["ts_utc"]).astimezone(UTC).date().isoformat() == today)
    if used >= cfg.hold_notes_per_session:
        r.add("hold_cap", f"{used} hold notes are written today; the session may write {cfg.hold_notes_per_session}")
    last = None
    for rec in notes:
        p = rec["payload"]
        if p.get("symbol") == a.symbol and isinstance(p.get("at"), str):
            try:
                t = datetime.fromisoformat(p["at"].replace("Z", "+00:00"))
            except ValueError:
                continue
            last = t if last is None or t > last else last
    if last is not None and now - last < timedelta(minutes=cfg.hold_gap_minutes):
        r.add("hold_gap", f"the last hold note for {a.symbol} is {int((now - last).total_seconds() // 60)} minutes "
                          f"old; the gap is {cfg.hold_gap_minutes} minutes")
    if r:
        return _hold_refusal(r, now, a.symbol)
    qty = _plain(pos.qty)
    payload = {"msg": HOLD_MSG, "source": SOURCE, "broker": cfg.broker, "symbol": a.symbol, "qty_held": qty,
               "reason": a.reason, "inputs": inputs, "at": _stamp(now)}
    if not _write(ledger, "note", payload, a.ledger):
        r.add("ledger_write_failed", "the hold note could not be written to the ledger")
        return _hold_refusal(r, now, a.symbol)
    return {"command": "hold", "outcome": "recorded", "sent": False, "written": True, "symbol": a.symbol,
            "qty_held": qty, "holds_today": used + 1, "holds_left": cfg.hold_notes_per_session - used - 1,
            "at": payload["at"], "reasons": [], "codes": [], "fetched_at": _stamp(now)}, 0


# ---- candidates add --------------------------------------------------------------------------------------------------------

def _candidates_add(a, d):
    """Append one checked candidate (and helper) record. Touches no broker, key, ledger, config, pot or limit."""
    now = d.now()
    seen = a.seen_utc if a.seen_utc is not None else _stamp(now)
    candidate = {"symbol": a.symbol, "seen_utc": seen, "scan_rank": a.scan_rank, "outcome": a.outcome,
                 "reason": a.reason, "refusal_code": a.refusal_code}
    helper = None
    given = [a.helper_verdict, a.helper_model, a.helper_seconds]
    if any(x is not None for x in given + [a.helper_reread_agreed]):
        helper = {"symbol": a.symbol, "verdict": a.helper_verdict, "model": a.helper_model,
                  "seconds": a.helper_seconds,
                  "reread_agreed": None if a.helper_reread_agreed is None else a.helper_reread_agreed == "yes"}
    fail = {"command": "candidates", "outcome": "invalid", "error": "candidate_invalid", "written": False,
            "fetched_at": _stamp(now)}
    try:
        secs = None if helper is None else helper["seconds"]
        if secs is not None and not (secs == secs and abs(secs) != float("inf")):
            raise analytics_shapes.ShapeError("helper.seconds: must be a finite number")
        lines = ccandidates.build(candidate, helper)
        date = lines[0]["record"]["seen_utc"][:10]
    except analytics_shapes.ShapeError as e:
        return {**fail, "reasons": [str(e)]}, 1
    try:
        path = ccandidates.append(lines, d.candidates_dir or ccandidates.CANDIDATES_DIR, date)
    except OSError as e:
        return {**fail, "error": "write_failed", "error_type": type(e).__name__}, 1
    try:
        shown = str(path.relative_to(ROOT))
    except ValueError:
        shown = path.name
    return {"command": "candidates", "outcome": "recorded", "written": True, "file": shown, "lines": len(lines),
            "symbol": a.symbol, "fetched_at": _stamp(now)}, 0


# ---- departures add --------------------------------------------------------------------------------------------------------

def _departures_add(a, d):
    """Append one departure record. Touches no broker, key, ledger, config, pot or limit, and is never a reason to hold
    an order up. Logging a departure is not permission for it."""
    now = d.now()
    fail = {"command": "departures", "outcome": "invalid", "error": "departure_invalid", "written": False,
            "fetched_at": _stamp(now)}
    try:
        record = cdepartures.build(_stamp(now), a.step, a.did, a.why)
    except cdepartures.DepartureError as e:
        return {**fail, "reasons": [str(e)]}, 1
    try:
        path = cdepartures.append(record, d.departures_dir or cdepartures.DEPARTURES_DIR, record["time"][:10])
    except OSError as e:
        return {**fail, "error": "write_failed", "error_type": type(e).__name__}, 1
    try:
        shown = str(path.relative_to(ROOT))
    except ValueError:
        shown = path.name
    return {"command": "departures", "outcome": "recorded", "written": True, "file": shown, "lines": 1,
            "step": a.step, "fetched_at": _stamp(now)}, 0


# ---- main ------------------------------------------------------------------------------------------------------------------

@calllog.logged("crypto_order", subcommands=("buy", "status", "refresh", "sell-target", "hold", "candidates", "departures"))
def main(argv=None, env=None, out=None, deps=None):
    out = sys.stdout if out is None else out
    try:
        a = _parser().parse_args(argv)
        env = os.environ if env is None else env
        d = _fill_deps(deps or Deps(), env)
        handler = {"buy": _buy, "status": _status, "refresh": _refresh, "sell-target": _sell_target,
                   "hold": _hold_add, "candidates": _candidates_add, "departures": _departures_add}[a.command]
        result, code = handler(a, d)
    except UsageError as e:
        result, code = {"error": str(e)}, 2
    except Exception as e:     # a client's message may echo request details: the type only
        result, code = {"error": "unexpected error", "error_type": type(e).__name__}, 2
    print(json.dumps(result, allow_nan=False, default=str), file=out)
    return code


if __name__ == "__main__":
    sys.exit(main())
