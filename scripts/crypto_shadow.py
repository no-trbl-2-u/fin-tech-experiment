"""The crypto trader's shadow book (plan 37.17). RECORD-ONLY and HYPOTHETICAL: it sends nothing and cancels nothing.

  python3 scripts/crypto_shadow.py buy --symbol COIN/USD --usd AMOUNT --reason "text"
  python3 scripts/crypto_shadow.py sell --symbol COIN/USD [--qty Q] --reason "text"
  python3 scripts/crypto_shadow.py status
  (each takes --ledger FILE, the pot's ledger, default data/cryptotrade/ledger.jsonl, and --out-dir DIR, default
   results/cryptotrade/shadow)

The owner asked to compare what would have been if the agent made its own decisions and trades against the actual
trades. The shadow book is that: a paper-on-paper book kept in results/cryptotrade/shadow/<UTC DATE>.jsonl, in which the
session is free of every trading rule (any Alpaca USD coin, any size up to the shadow cash, any time, no stop or target
needed, sells when it wants), long only and with no leverage. A buy or sale fills at the latest trade price, public market
data and no key, less the config's taker fee on the notional. No spread and no slippage are modelled.

The first command of a UTC day writes the day's `start` line: the shadow cash is the real pot's equity read then from
the pot's ledger (read only), with the time. Nothing carries over from an earlier day. The state is rebuilt from the file
on each call (engine.cryptotrade.shadow.replay). Every line is marked `"shadow": true, "hypothetical": true`.

A buy is refused (exit 1, codes, nothing written) only when the symbol is not like ETH/USD, the reason is empty, the
amount is not above zero, the amount plus the fee exceeds the shadow cash, the price cannot be read, or the ledger cannot
be read for the day's start. A sale is refused only when none of the coin is in the shadow book, the quantity is not
above zero or exceeds the holding, the price cannot be read, or the reason is empty.

This script imports no broker, no order module and no key reader, builds no client, writes no ledger record and touches
no config or limit. Nothing real is bought, sold or cancelled because of the shadow book and no real decision is changed
to match it. A failure of this script never blocks or delays a buy, a sell-target or the flatten.
Exit 0 recorded, 1 refused or failed, 2 usage error.
"""
import argparse
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.cryptotrade import calllog  # noqa: E402
from engine.cryptotrade import config as cconfig  # noqa: E402
from engine.cryptotrade import data as cdata  # noqa: E402
from engine.cryptotrade import pot  # noqa: E402
from engine.cryptotrade import shadow  # noqa: E402

UTC = timezone.utc
DEFAULT_LEDGER = ROOT / "data" / "cryptotrade" / "ledger.jsonl"
SHADOW_DIR = ROOT / "results" / "cryptotrade" / "shadow"
MAX_REASON = 500
_SYMBOL = re.compile(r"[A-Z0-9]{1,10}/USD")
CENT = Decimal("0.01")
PCT = Decimal("0.0001")
NOTES = ["paper-on-paper: shadow fills at the last price with the taker fee, no spread or slippage; one day shows "
         "nothing about skill"]


class UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"usage: {message}")


def _parser():
    common = _Parser(add_help=False)
    common.add_argument("--ledger", default=str(DEFAULT_LEDGER), help="the pot's ledger file (read only)")
    common.add_argument("--out-dir", default=None, help="the shadow folder (default: results/cryptotrade/shadow)")
    ap = _Parser(prog="crypto_shadow.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", parser_class=_Parser)
    b = sub.add_parser("buy", parents=[common])
    b.add_argument("--symbol", required=True)
    b.add_argument("--usd", required=True)
    b.add_argument("--reason", default=None)
    s = sub.add_parser("sell", parents=[common])
    s.add_argument("--symbol", required=True)
    s.add_argument("--qty", default=None)
    s.add_argument("--reason", default=None)
    sub.add_parser("status", parents=[common])
    return ap


@dataclass
class Deps:
    """What is injected in tests; None means the real thing."""
    now: object = None            # () -> aware datetime
    trade: object = None          # (symbol) -> engine.cryptotrade.data.latest_trade's dict (public data, no key)
    shadow_dir: object = None     # default SHADOW_DIR
    config_path: object = cconfig.CONFIG_PATH
    limits_path: object = cconfig.LIMITS_PATH
    costs_path: object = cconfig.COSTS_PATH


def _stamp(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _s(x):
    return None if x is None else str(x)


def _read_lines(path):
    """[dict] of the day's file; [] when it is not there. Raises ValueError or OSError on a bad file."""
    if not path.is_file():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def _price(trade, symbol):
    """(Decimal price, time) or raises."""
    t = trade(symbol)
    px = shadow.dec(t["price"])
    if px is None or px <= 0:
        raise ValueError("price not positive")
    return px, t["time"]


def _start_line(a, d, cfg, now):
    """(start line, None) from the pot's equity now, or (None, failure dict)."""
    state = pot.from_ledger(a.ledger, cfg, now)
    if not state.ok:
        return None, {"error": "ledger_unreadable", "reason": state.reason}
    marks = {}
    for p in state.positions:                       # a held coin is marked at its latest trade when that can be read
        try:
            marks[p.symbol] = _price(d.trade, p.symbol)[0]
        except Exception:
            pass
    if marks:
        state = pot.from_ledger(a.ledger, cfg, now, marks)
    eq = state.equity.quantize(shadow.USD_PLACES, rounding=ROUND_HALF_UP)
    if eq <= 0:
        return None, {"error": "no_starting_equity"}
    return {"kind": "start", "shadow": True, "hypothetical": True, "date": _stamp(now)[:10], "at_utc": _stamp(now),
            "cash": str(eq), "price": None, "price_time": None, "fee_usd": "0", "fee_taker_bps": cfg.fee_taker_bps,
            "cash_after": str(eq), "source": "the real pot's equity from its ledger", "equity_basis": state.equity_basis,
            "notes": NOTES}, None


def _append(path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        for ln in lines:
            f.write(json.dumps(ln, sort_keys=True, allow_nan=False) + "\n")


def _shown(path):
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return path.name


def _fmt(x, places):
    """A decimal string at `places`, with a zero never signed."""
    q = x.quantize(places, rounding=ROUND_HALF_UP)
    return str(abs(q) if q == 0 else q)


def _status(state, rows, eq, real):
    eq, res = eq.quantize(shadow.USD_PLACES, rounding=ROUND_HALF_UP), eq.quantize(shadow.USD_PLACES, rounding=ROUND_HALF_UP) - state.start_cash
    out = {"shadow": True, "hypothetical": True, "start_equity": str(state.start_cash), "start_at": state.start_at,
           "cash": str(state.cash),
           "holdings": [{"symbol": r["symbol"], "qty": str(r["qty"]), "avg_cost": str(r["avg_cost"].quantize(shadow.USD_PLACES)),
                         "price": str(r["price"]), "price_source": r["price_source"],
                         "value": str(r["value"].quantize(shadow.USD_PLACES))} for r in rows],
           "equity": str(eq.quantize(shadow.USD_PLACES)), "result_usd": _fmt(res, CENT),
           "result_pct": _fmt(res / state.start_cash * 100, PCT),
           "trades": len(state.trades), "real": None, "notes": NOTES}
    if real is not None:
        real = real.quantize(shadow.USD_PLACES, rounding=ROUND_HALF_UP)
        rr = real - state.start_cash
        out["real"] = {"equity": str(real.quantize(shadow.USD_PLACES)),
                       "result_usd": _fmt(rr, CENT),
                       "result_pct": _fmt(rr / state.start_cash * 100, PCT)}
        out["difference_usd"] = _fmt(res - rr, CENT)
    return out


def _run(a, d):
    now = d.now()
    stamp = _stamp(now)
    failed = {"command": a.cmd, "written": False, "fetched_at": stamp, "shadow": True, "hypothetical": True}

    def refuse(codes, why):
        return {**failed, "outcome": "refused", "codes": codes, "reasons": why}, 1

    sym = getattr(a, "symbol", None)
    if a.cmd in ("buy", "sell"):
        codes, why = [], []
        if not _SYMBOL.fullmatch(sym or ""):
            codes.append("symbol_invalid")
            why.append("--symbol must look like ETH/USD")
        reason = (a.reason or "").strip()
        if not reason:
            codes.append("reason_missing")
            why.append("--reason is needed: the session's words")
        elif len(reason) > MAX_REASON:
            codes.append("reason_too_long")
            why.append(f"--reason is over {MAX_REASON} characters")
        if a.cmd == "buy":
            u = shadow.dec(a.usd)
            if u is None or u <= 0:
                codes.append("amount_not_positive")
                why.append("--usd must be a number above zero")
        elif a.qty is not None:
            q = shadow.dec(a.qty)
            if q is None or q <= 0:
                codes.append("qty_not_positive")
                why.append("--qty must be a number above zero")
        if codes:
            return refuse(codes, why)
    try:
        cfg = cconfig.load(d.config_path, d.limits_path, d.costs_path)
    except Exception as e:
        return {**failed, "outcome": "failed", "error": "config_unreadable", "error_type": type(e).__name__}, 1
    path = Path(d.shadow_dir or SHADOW_DIR) / f"{stamp[:10]}.jsonl"
    try:
        lines = _read_lines(path)
    except (OSError, ValueError) as e:
        return {**failed, "outcome": "failed", "error": "shadow_file_unreadable", "error_type": type(e).__name__}, 1
    pending = []
    if not lines:                                    # the day's first command writes the start line (with its own line)
        start, bad = _start_line(a, d, cfg, now)
        if bad:
            return {**failed, "outcome": "refused" if bad["error"] == "ledger_unreadable" else "failed",
                    "codes": [bad["error"]], **bad}, 1
        pending = [start]
    try:
        state = shadow.replay(pending + lines)
    except shadow.ShadowError as e:
        return {**failed, "outcome": "failed", "error": "shadow_file_unreadable", "reason": str(e)[:200]}, 1

    if a.cmd == "status":
        prices, rows_unavail = {}, []
        for s_ in sorted(state.holdings):
            try:
                prices[s_] = _price(d.trade, s_)[0]
            except Exception as e:                   # the type only
                rows_unavail.append((s_, type(e).__name__))
        eq, rows = shadow.equity(state, prices)
        real = None
        rs = pot.from_ledger(a.ledger, cfg, now)
        if rs.ok:
            marks = {}
            for p in rs.positions:
                try:
                    marks[p.symbol] = prices[p.symbol] if p.symbol in prices else _price(d.trade, p.symbol)[0]
                except Exception:
                    pass
            real = pot.from_ledger(a.ledger, cfg, now, marks).equity
        try:
            if pending:
                _append(path, pending)
        except OSError as e:
            return {**failed, "outcome": "failed", "error": "write_failed", "error_type": type(e).__name__}, 1
        out = _status(state, rows, eq, real)
        for r in out["holdings"]:
            r["unavailable"] = dict(rows_unavail).get(r["symbol"])
        return {"command": "status", "outcome": "status", "written": bool(pending), "file": _shown(path),
                "fetched_at": stamp, **out}, 0

    try:
        price, ptime = _price(d.trade, sym)
    except Exception as e:                           # a client's message may echo request details: the type only
        return {**refuse(["price_unreadable"], ["the latest price could not be read"]) [0], "error_type": type(e).__name__}, 1
    taker = cfg.fee_taker_bps
    if a.cmd == "buy":
        codes, qty, fee = shadow.check_buy(state, sym, a.usd, price, taker)
    else:
        codes, qty, fee = shadow.check_sell(state, sym, a.qty, price, taker)
    if codes:
        return refuse(codes, ["refused by the shadow book's arithmetic: " + c for c in codes])
    usd = qty * price
    cash_after = state.cash - (usd + fee) if a.cmd == "buy" else state.cash + usd - fee
    line = {"kind": a.cmd, "shadow": True, "hypothetical": True, "date": stamp[:10], "at_utc": stamp, "symbol": sym,
            "qty": str(qty), "usd": str(usd.quantize(shadow.USD_PLACES, rounding=ROUND_HALF_UP)), "price": str(price), "price_time": _stamp(ptime), "fee_usd": str(fee),
            "fee_taker_bps": taker, "cash_after": cash_after, "reason": (a.reason or "").strip(), "notes": NOTES}
    cash_after = cash_after.quantize(shadow.USD_PLACES, rounding=ROUND_HALF_UP)
    line["cash_after"] = str(cash_after)
    try:
        _append(path, pending + [line])
    except OSError as e:
        return {**failed, "outcome": "failed", "error": "write_failed", "error_type": type(e).__name__}, 1
    return {"command": a.cmd, "outcome": "recorded", "written": True, "file": _shown(path), "symbol": sym,
            "qty": str(qty), "price": str(price), "fee_usd": str(fee), "cash_after": str(cash_after),
            "shadow": True, "hypothetical": True, "fetched_at": stamp}, 0


@calllog.logged("crypto_shadow", subcommands=("buy", "sell", "status"))
def main(argv=None, deps=None, out=None):
    out = sys.stdout if out is None else out
    d = deps or Deps()
    d.now = d.now or (lambda: datetime.now(UTC))
    d.trade = d.trade or cdata.latest_trade
    try:
        a = _parser().parse_args(argv)
        if not a.cmd:
            raise UsageError("usage: a subcommand is needed: buy, sell or status")
        if a.out_dir and not d.shadow_dir:
            d.shadow_dir = a.out_dir
        result, code = _run(a, d)
    except UsageError as e:
        result, code = {"error": str(e), "written": False}, 2
    except Exception as e:     # the type only
        result, code = {"error": "unexpected error", "error_type": type(e).__name__, "written": False}, 1
    print(json.dumps(result, allow_nan=False, default=str), file=out)
    return code


if __name__ == "__main__":
    sys.exit(main())
