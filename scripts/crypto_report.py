"""The day's report for the crypto day-trading pot (spec 37, chunk 37.9, A9).

  python3 scripts/crypto_report.py [--ledger PATH] [--day YYYY-MM-DD] [--no-broker] [--out DIR]

Read only. Reads the pot's ledger (default data/cryptotrade/ledger.jsonl) and checks its hash chain, BTC/USD daily
closes through alpaca-py's CryptoHistoricalDataClient (no key needed), SPY's closes from data/verified/spy_daily.csv
and, unless --no-broker, the paper account's cdt- orders with ONE read-only request (paper=True). Writes
results/cryptotrade/<day>.json and <day>.md (default --day: today, UTC) and prints one JSON object.
See engine/cryptotrade/report.py for what the report holds.

Exit codes: 0 the report is written (a reconcile difference is in the report, not an error); 1 the ledger or the
config cannot be read or fails its check (fail closed, nothing written); 2 a usage error or an unexpected error.
"""
import argparse
import csv
import json
import os
import sys
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import envkeys  # noqa: E402
from engine.cryptotrade import config as cc  # noqa: E402
from engine.cryptotrade import report  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.cryptotrade.calllog import logged  # noqa: E402

UTC = timezone.utc
DEFAULT_LEDGER = ROOT / "data" / "cryptotrade" / "ledger.jsonl"
DEFAULT_OUT = ROOT / "results" / "cryptotrade"
SPY_CSV = ROOT / "data" / "verified" / "spy_daily.csv"
BTC = "BTC/USD"


class UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"usage: {message}")


class _ReadOnlyOrders:
    """The one thing the report may ask the trading client: its orders."""

    def __init__(self, client):
        self._client = client

    def get_orders(self, filter=None):
        return self._client.get_orders(filter=filter)


@dataclass
class Deps:
    now: object = None            # () -> aware datetime
    btc_closes: object = None     # (start date, end date) -> {"YYYY-MM-DD": close}
    broker_orders: object = None  # (since datetime) -> list of order dicts or objects
    spy_csv: object = SPY_CSV
    config_path: object = cc.CONFIG_PATH
    limits_path: object = cc.LIMITS_PATH
    costs_path: object = cc.COSTS_PATH


def _real_btc_closes(env):   # pragma: no cover - needs alpaca-py and the network
    def get(start, end):
        from alpaca.data.historical import CryptoHistoricalDataClient
        from alpaca.data.requests import CryptoBarsRequest
        from alpaca.data.timeframe import TimeFrame
        req = CryptoBarsRequest(symbol_or_symbols=BTC, timeframe=TimeFrame.Day,
                                start=datetime.combine(start, time.min, tzinfo=UTC),
                                end=datetime.combine(end, time(23, 59, 59), tzinfo=UTC))
        res = CryptoHistoricalDataClient().get_crypto_bars(req)
        bars = res.data.get(BTC, []) if hasattr(res, "data") else res[BTC]
        return {b.timestamp.astimezone(UTC).date().isoformat(): float(b.close) for b in bars}
    return get


def _real_broker_orders(env, prefix):   # pragma: no cover - needs alpaca-py and keys
    def get(since):
        from engine import alpaca_adapter as aa
        key, secret = envkeys.resolve(env)
        if not key or not secret:
            raise RuntimeError("no paper keys in the environment")
        from alpaca.trading.client import TradingClient
        client = _ReadOnlyOrders(TradingClient(key, secret, paper=True))
        orders = list(client.get_orders(filter=aa._orders_filter(
            status="all", nested=True, limit=aa.ORDERS_PAGE_MAX, after=since)))
        if len(orders) >= aa.ORDERS_PAGE_MAX:
            raise RuntimeError("a full page of orders, more may exist")
        return [{"client_order_id": str(o.client_order_id or ""), "status": str(getattr(o.status, "value", o.status)),
                 "qty": None if o.qty is None else str(o.qty),
                 "filled_qty": None if o.filled_qty is None else str(o.filled_qty),
                 "side": str(getattr(o.side, "value", o.side)), "symbol": o.symbol} for o in orders]
    return get


def _spy_closes(path):
    with open(path, encoding="utf-8", newline="") as f:
        return {row["date"]: float(row["close"]) for row in csv.DictReader(f) if row.get("close")}


def _read_ledger(path):
    led = Ledger(path)
    ok, bad = led.verify()
    if not ok:
        raise ValueError(f"ledger failed verification at seq {bad}")
    return list(led)


def _write_atomic(path, text):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _shown(p):
    try:
        return Path(p).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return Path(p).name


def run(a, d, env):
    now = d.now()
    today = now.astimezone(UTC).date()
    try:
        day = today if a.day is None else date.fromisoformat(a.day)
    except ValueError:
        raise UsageError("usage: --day must be YYYY-MM-DD")
    if day > today:
        raise UsageError("usage: --day is in the future")
    try:
        cfg = cc.load(d.config_path, d.limits_path, d.costs_path)
        records = _read_ledger(a.ledger)
    except Exception as e:
        return {"ok": False, "error": "ledger_or_config_unreadable", "error_type": type(e).__name__,
                "reason": str(e)[:200]}, 1
    mine = [r for r in records if isinstance(r.get("payload"), dict) and r["payload"].get("broker") == cfg.broker]
    start = min((report._when(r["ts_utc"]).date() for r in mine), default=day)
    warnings = []
    try:
        btc = (d.btc_closes or _real_btc_closes(env))(start, day)
    except Exception as e:
        btc, _ = {}, warnings.append(f"btc closes not read: {type(e).__name__}")
    try:
        spy = _spy_closes(d.spy_csv)
    except Exception as e:
        spy, _ = {}, warnings.append(f"spy closes not read: {type(e).__name__}")
    orders = None
    if not a.no_broker:
        try:
            orders = (d.broker_orders or _real_broker_orders(env, cfg.client_order_id_prefix))(
                datetime.combine(start, time.min, tzinfo=UTC) - timedelta(days=1))
        except Exception as e:
            warnings.append(f"account not read: {type(e).__name__}")
    marks = {BTC: btc[day.isoformat()]} if btc.get(day.isoformat()) else {}
    try:
        rep = report.build_report(records, cfg, day, marks, spy, btc, orders)
    except Exception as e:
        return {"ok": False, "error": "report_failed", "error_type": type(e).__name__, "reason": str(e)[:200]}, 1
    rep["warnings"] = warnings
    rep["generated_at"] = now.astimezone(UTC).isoformat()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    jp, mp = out / f"{day.isoformat()}.json", out / f"{day.isoformat()}.md"
    _write_atomic(jp, json.dumps(rep, indent=2, allow_nan=False, default=str) + "\n")
    _write_atomic(mp, report.render_markdown(rep))
    return {"ok": True, "day": day.isoformat(), "json": _shown(jp), "markdown": _shown(mp),
            "trades": len(rep["trades"]), "fills": rep["fills"], "equity": rep["pot"]["equity"],
            "realized_today": rep["pot"]["realized_today"], "reconciled": rep["reconciled"],
            "stage_3": rep["stage_3"], "warnings": warnings}, 0


@logged("crypto_report", subcommands=())
def main(argv=None, env=None, out=None, deps=None):
    out = sys.stdout if out is None else out
    try:
        ap = _Parser(prog="crypto_report.py", description=__doc__.split("\n")[0])
        ap.add_argument("--ledger", default=str(DEFAULT_LEDGER))
        ap.add_argument("--day", default=None, help="the UTC date (default: today)")
        ap.add_argument("--no-broker", action="store_true", help="do not read the account's orders")
        ap.add_argument("--out", default=str(DEFAULT_OUT))
        a = ap.parse_args(argv)
        env = os.environ if env is None else env
        d = deps or Deps()
        d.now = d.now or (lambda: datetime.now(UTC))
        result, code = run(a, d, env)
    except UsageError as e:
        result, code = {"error": str(e)}, 2
    except Exception as e:
        result, code = {"error": "unexpected error", "error_type": type(e).__name__}, 2
    print(json.dumps(result, allow_nan=False, default=str), file=out)
    return code


if __name__ == "__main__":
    sys.exit(main())
