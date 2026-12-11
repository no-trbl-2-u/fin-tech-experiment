"""The day's record of the day-trading paper pot, reconciled with the account (spec 35, chunk 35.8, A12).

  python3 scripts/daytrade_report.py [--date YYYY-MM-DD] [--ledger PATH] [--daily-ledger PATH] [--out-dir DIR]

Read only and paper only. It reads the pot's ledger (and checks its hash chain), the daily ledger's order ids, and the
Alpaca paper account's orders with ONE request (`get_orders`), and writes two files under results/daytrade/:

  <date>.json   every decision, order, fill and refusal of the New York day; the pot's profit and loss, value and
                latches; SPY's return the same day; the running count of fills; the counts of decisions, orders,
                trades, fills and refusals by half hour of the session; refusals by reason code; the reconcile.
  <date>.md     the short summary of the same.

The reconcile compares the pot's ledger with the account's dt- orders (quantity and dollars per order, the open
position per symbol) and names every mismatch, including an order in the account that neither the pot's ledger nor
the daily ledger holds. See engine/daytrade/report.py for the list. Any mismatch, an unverified ledger or an account
that cannot be read makes the exit code 1; the files are written all the same.

This script has no code path that sends, cancels or changes an order or writes a ledger record: the account is wrapped
so that `get_orders` is the one method that exists, the broker is the paper endpoint (paper=True, in one place), and
there is no option for an account, an endpoint, a key or real-money trading. Keys come from the environment, are never
printed or written, and a client's error is named by its type only.

Exit codes: 0 the record is written and the pot and the account reconcile; 1 a mismatch, an unverified ledger, an
unreadable account or config (the record is written when it can be); 2 a usage error or an unexpected error.
Output is one JSON object on stdout.
"""
import argparse
import json
import os
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import envkeys  # noqa: E402
from engine.daytrade import config as dtconfig  # noqa: E402
from engine.daytrade.calllog import logged  # noqa: E402
from engine.daytrade import report  # noqa: E402
from engine.ledger import Ledger  # noqa: E402

UTC = timezone.utc
NY = ZoneInfo("America/New_York")
DEFAULT_OUT_DIR = ROOT / "results" / "daytrade"                   # the day-trading track's own results folder
DEFAULT_LEDGER = ROOT / "data" / "daytrade" / "ledger.jsonl"      # same file the order script writes (git-ignored)
DEFAULT_DAILY_LEDGER = ROOT / "results" / "paper" / "ledger.jsonl"   # the daily track's ledger, read only


class UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"usage: {message}")


def _parser():
    ap = _Parser(prog="daytrade_report.py", description=__doc__.split("\n")[0])
    ap.add_argument("--date", default=None, help="the New York date of the record (default: today)")
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER), help="the pot's ledger file (read only)")
    ap.add_argument("--daily-ledger", default=str(DEFAULT_DAILY_LEDGER),
                    help="the daily track's ledger file (read only); names the orders that are not the pot's")
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR), help="where the record is written")
    return ap


# ---- what is injected in tests, and what is real ---------------------------------------------------------------------

class _ReadOnlyOrders:
    """The one thing the report may ask the trading client: its orders."""

    def __init__(self, client):
        self._client = client

    def get_orders(self, filter=None):
        return self._client.get_orders(filter=filter)


def _real_client(env):   # pragma: no cover - needs alpaca-py and keys
    key, secret = envkeys.resolve(env)
    if not key or not secret:
        raise RuntimeError("no paper keys in the environment")
    from alpaca.trading.client import TradingClient
    return _ReadOnlyOrders(TradingClient(key, secret, paper=True))


def _real_spy(env):   # pragma: no cover - needs alpaca-py and keys
    def spy(day):
        key, secret = envkeys.resolve(env)
        if not key or not secret:
            raise RuntimeError("no paper keys in the environment")
        from alpaca.data.enums import DataFeed
        from alpaca.data.historical import StockHistoricalDataClient
        from alpaca.data.requests import StockBarsRequest
        from alpaca.data.timeframe import TimeFrame
        d = date.fromisoformat(day)
        start = datetime(d.year, d.month, d.day, tzinfo=NY).astimezone(UTC)
        req = StockBarsRequest(symbol_or_symbols="SPY", timeframe=TimeFrame.Day, start=start,
                               end=start + timedelta(days=1), feed=DataFeed.IEX)
        res = StockHistoricalDataClient(key, secret).get_stock_bars(req)
        rows = [b for b in (res.data if hasattr(res, "data") else res).get("SPY", [])
                if b.timestamp.astimezone(NY).date() == d]
        if len(rows) != 1 or not rows[0].open or rows[0].open <= 0:
            raise ValueError("no usable daily bar")
        b = rows[0]
        return {"symbol": "SPY", "date": day, "open": b.open, "close": b.close,
                "return_pct": round((b.close / b.open - 1) * 100, 4),
                "source": "Alpaca IEX daily bar, open to close (a partial day while the market is open)"}
    return spy


@dataclass
class Deps:
    now: object = None              # () -> aware datetime
    client: object = None           # an object with get_orders(filter=...)
    filter_builder: object = None   # (**kw) -> an orders filter; the default builds alpaca-py's
    spy: object = None              # (date string) -> {"symbol", "date", "open", "close", "return_pct", "source"}
    config_path: object = dtconfig.CONFIG_PATH
    limits_path: object = dtconfig.LIMITS_PATH


# ---- reading the two ledgers -----------------------------------------------------------------------------------------

def _lenient(path):
    """Every line of the file that parses as a JSON object, for a ledger that failed its check (shown, not trusted)."""
    out = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if isinstance(rec, dict) and isinstance(rec.get("payload"), dict):
                    out.append(rec)
    except OSError:
        pass
    return out


def _read_pot_ledger(path):
    led = Ledger(path)
    ok, _bad = led.verify()
    records = list(led) if ok else _lenient(path)
    return records, {"path": _shown(path), "verified": bool(ok), "records": len(records)}


def _read_daily(path):
    """{"read", "path", "orders", "order_ids"} from the daily ledger: the client order ids of its order records."""
    info = {"read": False, "path": _shown(path), "orders": 0, "order_ids": set()}
    if not Path(path).exists():
        return info
    try:
        led = Ledger(path)
        ok, _bad = led.verify()
        if not ok:
            return info
        ids = {r["payload"].get("client_order_id") for r in led
               if r.get("kind") == "order" and isinstance(r.get("payload"), dict) and r["payload"].get("client_order_id")}
    except Exception:
        return info
    return {**info, "read": True, "orders": len(ids), "order_ids": ids}


def _shown(path):
    p = Path(path)
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return p.name


# ---- writing -----------------------------------------------------------------------------------------------------------

def _write_atomic(path, text):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _day(a, now):
    today = now.astimezone(NY).date()
    if a.date is None:
        return today
    try:
        d = date.fromisoformat(a.date)
    except ValueError:
        raise UsageError("usage: --date must be YYYY-MM-DD")
    if d > today:
        raise UsageError("usage: --date is in the future")
    return d


def run(a, d, env):
    now = d.now()
    day = _day(a, now)
    try:
        cfg = dtconfig.load(d.config_path, d.limits_path)
    except (dtconfig.DayTradeConfigError, OSError) as e:
        return {"ok": False, "error": "config_unreadable", "reason": f"{type(e).__name__}: {e}"[:300]}, 1
    records, ledger_info = _read_pot_ledger(a.ledger)
    daily = _read_daily(a.daily_ledger)
    views, aerr = None, None
    try:
        client = d.client if d.client is not None else _real_client(env)
        views = report.read_account(client, report.window_start(day), d.filter_builder)
    except report.AccountReadError as e:
        aerr = e
    except Exception as e:     # no keys, no alpaca-py: the type only
        aerr = report.AccountReadError(f"the account could not be read: {type(e).__name__}", type(e).__name__)
    try:
        spy_fn = d.spy if d.spy is not None else _real_spy(env)
        spy = {"available": True, **spy_fn(day.isoformat())}
    except Exception as e:
        spy = {"available": False, "date": day.isoformat(), "error_type": type(e).__name__}
    rec = report.build(records, cfg, day, now=now, ledger_info=ledger_info, account_views=views, account_error=aerr,
                       daily=daily, spy=spy)
    out_dir = Path(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    jpath, mpath = out_dir / f"{day.isoformat()}.json", out_dir / f"{day.isoformat()}.md"
    _write_atomic(jpath, json.dumps(rec, indent=2, allow_nan=False, default=str) + "\n")
    _write_atomic(mpath, report.render_markdown(rec))
    codes = [m["code"] for m in rec["reconcile"]["mismatches"]]
    out = {"ok": rec["ok"], "date": day.isoformat(), "json": _shown(jpath), "markdown": _shown(mpath),
           "mismatch_codes": codes, "mismatches": len(codes), "fills": rec["fill_count"],
           "realized_today": rec["pnl"]["realized_today"], "generated_at": rec["generated_at"]}
    return out, 0 if rec["ok"] else 1


@logged("daytrade_report", subcommands=())
def main(argv=None, env=None, out=None, deps=None):
    out = sys.stdout if out is None else out
    try:
        a = _parser().parse_args(argv)
        env = os.environ if env is None else env
        d = deps or Deps()
        d = Deps(now=d.now or (lambda: datetime.now(UTC)), client=d.client, filter_builder=d.filter_builder,
                 spy=d.spy, config_path=d.config_path, limits_path=d.limits_path)
        result, code = run(a, d, env)
    except UsageError as e:
        result, code = {"error": str(e)}, 2
    except Exception as e:     # a client's message may echo request details: the type only
        result, code = {"error": "unexpected error", "error_type": type(e).__name__}, 2
    print(json.dumps(result, allow_nan=False, default=str), file=out)
    return code


if __name__ == "__main__":
    sys.exit(main())
