"""The crypto trader's estimate log (plan 37, A?cpt-estimate-cmd). RECORD-ONLY: it sends nothing and cancels nothing.

  python3 scripts/crypto_estimate.py --best COIN/USD --entry P --stop P --target P --reason "text"
  python3 scripts/crypto_estimate.py --best none --reason "text"
  (either form takes --ledger FILE, the pot's ledger; default data/cryptotrade/ledger.jsonl)

At each 15-minute check the session runs this once after `refresh`. It appends ONE checked line to
results/cryptotrade/estimates/<UTC DATE>.jsonl, marked an estimate:

  held   for each coin the pot holds (read from the pot's ledger, read-only): qty, entry_fill (the buy fills' average
         price), avg_entry (the pot's cost basis), the resting stop and the decision's target, the latest trade price
         (public market data, no key), result_usd (after the sell fee), result_r (result_usd over qty times the entry
         fill less the resting stop; null when there is no stop under the entry), held_minutes. A coin whose price
         cannot be read is listed with null figures and `unavailable` naming the error type only.
  best   the session's own best other candidate (symbol, entry, stop, target, reason), or symbol null with the reason
         for `--best none`. The session's figures, checked here, never worked out here: the coin is not held, not a
         stablecoin, and stop < entry < target.

A refused call (a held or stablecoin candidate, bad prices, no reason, an unreadable ledger or config) prints the codes,
exits 1 and writes nothing. With no coin held and `--best none` there is nothing to log: exit 0, nothing written.

This script imports no broker, no order module and no key reader, builds no client, writes no ledger record and touches
no config or limit. The estimate feeds no rule and no limit and the session acts on none of it; acting on it would need a
new ADR. A failure of this script never blocks or delays a buy, a sell-target or the flatten.
Exit 0 recorded or nothing to log, 1 refused or failed, 2 usage error.
"""
import argparse
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.cryptotrade import calllog  # noqa: E402
from engine.cryptotrade import config as cconfig  # noqa: E402
from engine.cryptotrade import data as cdata  # noqa: E402
from engine.cryptotrade import pot  # noqa: E402
from engine.ledger import Ledger  # noqa: E402

UTC = timezone.utc
DEFAULT_LEDGER = ROOT / "data" / "cryptotrade" / "ledger.jsonl"
ESTIMATES_DIR = ROOT / "results" / "cryptotrade" / "estimates"
MAX_REASON = 500
DUST = Decimal("1e-12")
_SYMBOL = re.compile(r"[A-Z0-9]{1,10}/USD")
NOTES = ["an estimate on the latest trade price, after the sell fee: record only; it feeds no rule and no limit, and the "
         "session acts on none of it"]


class UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"usage: {message}")


def _parser():
    ap = _Parser(prog="crypto_estimate.py", description=__doc__.split("\n")[0])
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER), help="the pot's ledger file (read only)")
    ap.add_argument("--best", required=True, help="the best other candidate, like ETH/USD, or none")
    ap.add_argument("--entry")
    ap.add_argument("--stop")
    ap.add_argument("--target")
    ap.add_argument("--reason")
    return ap


@dataclass
class Deps:
    """What is injected in tests; None means the real thing."""
    now: object = None            # () -> aware datetime
    trade: object = None          # (symbol) -> engine.cryptotrade.data.latest_trade's dict (public data, no key)
    estimates_dir: object = None  # default ESTIMATES_DIR
    config_path: object = cconfig.CONFIG_PATH
    limits_path: object = cconfig.LIMITS_PATH
    costs_path: object = cconfig.COSTS_PATH


def _stamp(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _num(x, places):
    return None if x is None else float(round(x, places))


def _price(text):
    """A positive finite Decimal from text, or None."""
    try:
        d = Decimal(str(text).strip())
    except Exception:
        return None
    return d if d.is_finite() and d > 0 else None


def _check_best(a, cfg, held):
    """(best dict, [codes], [reasons]); a non-empty codes list means refuse."""
    codes, why = [], []

    def bad(code, text):
        codes.append(code)
        why.append(text)
    reason = (a.reason or "").strip()
    if not reason:
        bad("reason_missing", "--reason is needed: the session's words")
    elif len(reason) > MAX_REASON:
        bad("reason_too_long", f"--reason is over {MAX_REASON} characters")
    given = [x for x in (a.entry, a.stop, a.target) if x is not None]
    if a.best == "none":
        if given:
            bad("none_with_prices", "--best none takes no --entry, --stop or --target")
        return {"symbol": None, "entry": None, "stop": None, "target": None, "reason": reason}, codes, why
    if not _SYMBOL.fullmatch(a.best):
        bad("symbol_invalid", "--best must look like ETH/USD, or be none")
        return None, codes, why
    if a.best.split("/")[0] in cfg.stablecoins:
        bad("stablecoin", f"{a.best} is a stablecoin")
    if a.best in held:
        bad("held", f"{a.best} is held by the pot: the best other candidate is a coin that is not held")
    if len(given) < 3:
        bad("price_missing", "--entry, --stop and --target are all needed")
        return None, codes, why
    entry, stop, target = (_price(x) for x in (a.entry, a.stop, a.target))
    if None in (entry, stop, target):
        bad("price_invalid", "--entry, --stop and --target must be positive numbers")
        return None, codes, why
    if not stop < entry:
        bad("stop_not_below_entry", "the stop must be below the entry")
    if not target > entry:
        bad("target_not_above_entry", "the target must be above the entry")
    return {"symbol": a.best, "entry": _num(entry, 8), "stop": _num(stop, 8), "target": _num(target, 8),
            "reason": reason}, codes, why


def _lots(records, cfg):
    """{symbol: {entry_fill, opened}} for each lot still open: the buy fills' average price and the first buy's time."""
    keep = 1 - Decimal(str(cfg.fee_taker_bps)) / 10000
    state = {}
    for r in records:
        p = r.get("payload")
        if r.get("kind") != "fill" or not isinstance(p, dict) or p.get("broker") != cfg.broker:
            continue
        sym, side = p.get("symbol"), p.get("side")
        q, px = Decimal(str(p["qty"])), Decimal(str(p["price"]))
        fee = p.get("fee_usd")
        s = state.get(sym)
        if side == "buy":
            if s is None:
                s = state[sym] = {"held": Decimal(0), "bq": Decimal(0), "bc": Decimal(0),
                                  "opened": p.get("filled_at") or r["ts_utc"]}
            s["held"] += q * keep if fee is None else q - Decimal(str(fee)) / px
            s["bq"] += q
            s["bc"] += q * px
        elif s is not None:
            s["held"] -= q
            if s["held"] <= DUST:
                del state[sym]
    return {k: {"entry_fill": v["bc"] / v["bq"], "opened": v["opened"]} for k, v in state.items()}


def _targets(records, cfg):
    """{symbol: target} of the latest decision record for each symbol (as the order script reads it)."""
    out = {}
    for r in records:
        p = r.get("payload")
        if r.get("kind") == "decision" and isinstance(p, dict) and p.get("broker") == cfg.broker \
                and isinstance(p.get("decision"), dict) and p["decision"].get("symbol"):
            try:
                out[p["decision"]["symbol"]] = Decimal(repr(float(p["decision"]["target"])))
            except Exception:
                continue
    return out


def _held_row(p, lot, target, now, trade, fee_bps):
    row = {"symbol": p.symbol, "qty": _num(p.qty, 9), "entry_fill": _num(lot["entry_fill"], 8) if lot else None,
           "avg_entry": _num(p.avg_entry, 8), "stop": _num(p.stop, 8), "target": _num(target, 8),
           "price": None, "price_time": None, "price_age_seconds": None, "result_usd": None, "result_r": None,
           "held_minutes": None, "unavailable": None}
    if lot:
        opened = datetime.fromisoformat(lot["opened"])
        row["held_minutes"] = round((now - opened).total_seconds() / 60, 1)
    try:
        t = trade(p.symbol)
        price, when = Decimal(str(t["price"])), t["time"]
    except Exception as e:      # a client's message may echo request details: the type only
        row["unavailable"] = type(e).__name__
        return row
    net = p.qty * price * (1 - Decimal(str(fee_bps)) / 10000)
    usd = net - p.qty * p.avg_entry
    row.update(price=_num(price, 8), price_time=_stamp(when), price_age_seconds=round((now - when).total_seconds(), 1),
               result_usd=_num(usd, 2))
    if p.stop is not None and lot and lot["entry_fill"] > p.stop:
        row["result_r"] = _num(usd / (p.qty * (lot["entry_fill"] - p.stop)), 4)
    return row


def _estimate(a, d):
    now = d.now()
    stamp = _stamp(now)
    failed = {"command": "estimate", "written": False, "fetched_at": stamp}
    try:
        cfg = cconfig.load(d.config_path, d.limits_path, d.costs_path)
    except Exception as e:
        return {**failed, "outcome": "failed", "error": "config_unreadable", "error_type": type(e).__name__}, 1
    state = pot.from_ledger(a.ledger, cfg, now)
    if not state.ok:
        return {**failed, "outcome": "failed", "error": "ledger_unreadable", "reason": state.reason}, 1
    best, codes, why = _check_best(a, cfg, {})     # the argument checks first: a refusal reads no price
    if codes:
        return {**failed, "outcome": "refused", "codes": codes, "reasons": why}, 1
    records = list(Ledger(a.ledger))
    lots, targets = _lots(records, cfg), _targets(records, cfg)
    trade = d.trade or cdata.latest_trade
    rows, held = [], {}
    for p in state.positions:
        row = _held_row(p, lots.get(p.symbol), targets.get(p.symbol), now, trade, cfg.fee_taker_bps)
        # a fee remainder is not a held coin (the coin's spec is not read here: the notional fallback of the shared rule)
        if row["price"] is not None and pot.is_dust_by_notional(p.qty, row["price"], cfg.min_order_notional_usd):
            continue
        rows.append(row)
        held[p.symbol] = p
    best, codes, why = _check_best(a, cfg, held)
    if codes:
        return {**failed, "outcome": "refused", "codes": codes, "reasons": why}, 1
    if not held and best["symbol"] is None:
        return {**failed, "outcome": "nothing_to_log"}, 0
    line = {"kind": "estimate", "estimate": True, "date": stamp[:10], "at_utc": stamp, "fee_taker_bps": cfg.fee_taker_bps,
            "held": rows, "best": best, "notes": NOTES}
    try:
        folder = Path(d.estimates_dir or ESTIMATES_DIR)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{stamp[:10]}.jsonl"
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(line, sort_keys=True, allow_nan=False) + "\n")
    except OSError as e:
        return {**failed, "outcome": "failed", "error": "write_failed", "error_type": type(e).__name__}, 1
    try:
        shown = str(path.relative_to(ROOT))
    except ValueError:
        shown = path.name
    return {"command": "estimate", "outcome": "recorded", "written": True, "file": shown, "held": len(rows),
            "best": best["symbol"], "fetched_at": stamp}, 0


@calllog.logged("crypto_estimate")
def main(argv=None, deps=None, out=None):
    out = sys.stdout if out is None else out
    d = deps or Deps()
    d.now = d.now or (lambda: datetime.now(UTC))
    try:
        a = _parser().parse_args(argv)
        result, code = _estimate(a, d)
    except UsageError as e:
        result, code = {"error": str(e), "written": False}, 2
    except Exception as e:     # the type only
        result, code = {"error": "unexpected error", "error_type": type(e).__name__, "written": False}, 1
    print(json.dumps(result, allow_nan=False, default=str), file=out)
    return code


if __name__ == "__main__":
    sys.exit(main())
