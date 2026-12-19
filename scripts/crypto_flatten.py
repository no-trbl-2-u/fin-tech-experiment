"""Flatten the crypto day-trading pot at the end of the UTC day (spec 37, chunk 37.7, A7; ADR-0056 item 3).

  python3 scripts/crypto_flatten.py [--ledger PATH] [--dry]

Plain code, started by a scheduled Claude task at 23:55 UTC, independent of the trading session. It cancels every open
`cdt-` order (the resting stop-limits included), confirms each cancel, then market-sells every `cdt-` coin on the
Alpaca PAPER account and writes what happened to the pot's ledger (the adapter's own order, cancel and fill records
under the broker name `alpaca_paper_cdt`, a `stop_cancelled` note for each stop it cancelled, and one `flatten_run`
note {cancelled, sold, left, at}; both are kind "note" with the name in `msg`, as engine/ledger.py allows no other kind). It touches nothing that does not carry the `cdt-` client order id: the stock
pot's `dt-` orders, the daily track's orders and any coin they hold are left alone (it cancels by id after the adapter
has read the order's own client_order_id, and it counts coins from the prefix's own fills). It never calls
cancel_stale. Long only, paper only: there is no option for an account, an endpoint, a key or real-money trading, and
the broker is built with paper=True in one place. No `--now` flag exists: the clock is a parameter of main() for tests.

When it acts (UTC; the crypto day is the UTC day; the flat-from time is the config's, 23:55):
  from flat_from (23:55) to 23:59:59        it flattens (below);
  from session_start (13:00) to flat_from  nothing is read or sent, nothing is written, exit 0 ("too_early");
  from 00:00 to session_start               it sends nothing (the day it should have closed is over) and only looks:
        "flat" (exit 0) or "left_open" (exit 1) with the symbols and quantities of any `cdt-` order or coin left.
Flattening: refuses first (exit 1, nothing cancelled, nothing sent) when the ledger fails its hash check, because
the sell could not be recorded after the stops were gone. The STOP flag does NOT stop it: cancels and sells only reduce
risk (D?cpt-adapter-sells-bypass-stop), and a flag set at the wrong moment must not leave coins open overnight. Then:
read the open `cdt-` orders (a read that fails is exit 1, nothing cancelled); cancel each by id and confirm each cancel
(a stop that filled meanwhile is a fill, recorded by following the order up); read the coins again (net of the buy fee in
the coin, from costs.yaml); market-sell each coin's full net quantity, floored to the coin's increment when the coin
list can be read; a remainder under the coin's min_order_size is dust: reported, not sold, not an error; follow the
sells with bounded polls so their fills reach the ledger; read again. A coin whose stop cancel is not confirmed is not
sold (the stop may still hold the coin) and is left, loudly. Exit 0 when nothing is left (dust aside), 1 when any
`cdt-` order is open or any coin is held above dust.

A probe left resting (chunk 37.23: a limit buy under a `cdt-probe-` client order id that Alpaca took and nobody
cancelled) is one of those open orders. It is cancelled like the rest, written as a `probe_cancelled` note, listed under
`probes_cancelled` (and in the flatten_run note), and marked `probe: true` where `would_cancel` or `left` lists it. A second run finds nothing and does nothing: no order, no
record, exit 0 ("nothing_to_do").

  --dry   read and print what would be cancelled and sold, send nothing, write nothing, and ignore the time window.

Exit codes: 0 flat, nothing to do, not time, or a dry run done; 1 something is left or the run could not do its job
(the output says why); 2 a usage error or an unexpected error. Output is one JSON object on stdout. A client exception
is named by its type only; keys are never read here, put in a record or printed.
"""
import argparse
import json
import sys
import time as _time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import ROUND_DOWN, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import governor  # noqa: E402
from engine.alpaca_adapter import DEFAULT_STOP_PATH, UNKNOWN, AlpacaPaperBroker, send_error_detail  # noqa: E402
from engine.broker import Pending, Rejection  # noqa: E402
from engine.cryptotrade import coins as ccoins  # noqa: E402
from engine.cryptotrade import config as cconfig  # noqa: E402
from engine.cryptotrade import refusing  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.cryptotrade.calllog import logged  # noqa: E402

UTC = timezone.utc
DEFAULT_LEDGER = ROOT / "data" / "cryptotrade" / "ledger.jsonl"      # data/cryptotrade/ is git-ignored
SOURCE = "crypto_flatten"
SETTLE_TRIES = 8              # how many times it looks again for a sell to land ...
SETTLE_SECONDS = 2.0          # ... and how long it waits between looks (14 s of waiting at most)
CANCEL_TRIES = 5              # confirm_cancel's reads of one order ...
CANCEL_SECONDS = 1.0          # ... and the wait between them
STALE_MINUTES = 30            # refresh_pending's staleness line; the flatten never cancels by age
PLACES = Decimal(1).scaleb(-9)
STOP_TYPES = ("stop", "stop_limit")
PROBE_PREFIX = "cdt-probe-"   # chunk 37.23: a probe of a refusing broker is a limit buy under this client order id


class UsageError(Exception):
    pass


class Failed(Exception):
    """The run cannot do its job. code is a stable word; nothing has been sent unless the result says so."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"usage: {message}")


def _parser():
    ap = _Parser(prog="crypto_flatten.py", description=__doc__.split("\n")[0])
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER), help="the pot's ledger file")
    ap.add_argument("--dry", action="store_true", help="print what would be cancelled and sold; send nothing")
    return ap


# ---- what is injected in tests, and what is real ---------------------------------------------------------------------

def default_broker(ledger, limits, cfg, stop_path):
    """The paper broker for the pot: paper=True always, the config's broker name in every record. Keys come from
    the environment inside the adapter, which refuses without a pair and never stores or prints them."""
    return AlpacaPaperBroker(ledger, limits, cfg.pot_usd, paper=True, stop_path=stop_path, broker_name=cfg.broker)


def default_coins(broker, cfg):
    """{symbol: CoinSpec} from Alpaca's asset list (read only), through the broker's own client."""
    return ccoins.fetch_coins(broker._client, cfg)


@dataclass
class Deps:
    now: object = None            # () -> aware datetime
    make_broker: object = None    # (ledger, limits, cfg, stop_path) -> a broker
    coins: object = None          # (broker, cfg) -> {symbol: CoinSpec}
    sleep: object = None          # (seconds) -> None
    config_path: object = cconfig.CONFIG_PATH
    limits_path: object = cconfig.LIMITS_PATH
    costs_path: object = cconfig.COSTS_PATH
    stop_path: object = DEFAULT_STOP_PATH


def _fill_deps(d):
    return Deps(now=d.now or (lambda: datetime.now(UTC)), make_broker=d.make_broker or default_broker,
                coins=d.coins or default_coins, sleep=d.sleep or _time.sleep, config_path=d.config_path,
                limits_path=d.limits_path, costs_path=d.costs_path, stop_path=d.stop_path)


# ---- small helpers ---------------------------------------------------------------------------------------------------

def _stamp(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_config(d):
    try:
        return (cconfig.load(d.config_path, d.limits_path, d.costs_path), governor.load_limits(d.limits_path))
    except (cconfig.CryptoTradeConfigError, governor.LimitsError, OSError) as e:
        raise Failed("config_unreadable", f"{type(e).__name__}: {e}"[:300])


def _phase(now, cfg):
    """'act' from flat_from to the end of the UTC day; 'look' from 00:00 to session_start; else 'too_early'."""
    t = now.astimezone(UTC).time()
    if t >= cfg.flat_from:
        return "act"
    if t < cfg.session_start:
        return "look"
    return "too_early"


def _read(broker, cfg, now):
    """(open cdt- orders, held coins), read fresh. A read that fails is Failed("read_failed")."""
    try:
        return (broker.open_orders_by_prefix(cfg.client_order_id_prefix, now=now),
                broker.crypto_positions_by_prefix(cfg.client_order_id_prefix, fee_taker_bps=str(cfg.fee_taker_bps), now=now))
    except Exception as e:
        raise Failed("read_failed", f"the account's cdt- orders or coins could not be read ({type(e).__name__})")


def _coin_specs(d, broker, cfg, res):
    try:
        specs = d.coins(broker, cfg)
        if not isinstance(specs, dict):
            raise TypeError("coins")
        return specs
    except Exception as e:
        res["warnings"].append(f"coin list unreadable ({type(e).__name__}): quantities floored to 9 places only, "
                               "dust not known")
        return {}


def _sellable(sym, net, specs):
    """(qty to sell or None, dust Decimal or None): net floored to the coin's increment when known; whatever is
    left under the coin's min_order_size (or all of it when it floors to nothing) is dust and is not sold."""
    spec = specs.get(sym)
    grain = spec.min_trade_increment if spec else PLACES
    qty = (net // grain * grain).quantize(PLACES, rounding=ROUND_DOWN) if grain > 0 else net
    floor = spec.min_order_size if spec else Decimal(0)
    if qty <= 0 or qty < floor:
        return None, net
    return qty, net - qty


def _cap_by_account(broker, sym, qty, specs):
    """(qty, {"qty_capped_by_account": {...}} or {}) (chunk 37.22): `qty` held down to what the account can still sell
    of the coin. None when that floors under the coin's minimum order. No change when the position list cannot be read
    or does not name the coin (never read as zero: a skipped sale would leave the coin held)."""
    try:
        acct = broker.crypto_qty_available().get(sym)
    except Exception:
        return qty, {}
    if acct is None:
        return qty, {}
    spec = specs.get(sym)
    grain = spec.min_trade_increment if spec else PLACES
    capped = min(qty, (acct // grain * grain) if grain > 0 else acct)
    if capped >= qty:
        return qty, {}
    cap = {"account": _s(acct), "computed": _s(qty)}
    out, _rest = _sellable(sym, capped, specs)
    return out, {"qty_capped_by_account": cap}


def _s(x):
    t = format(x, "f")
    return t.rstrip("0").rstrip(".") if "." in t else t


def _left(orders, positions, specs):
    """{"orders": [...], "positions": {sym: qty}, "dust": {sym: qty}}: positions above dust are what is left."""
    pos, dust = {}, {}
    for sym, p in sorted(positions.items()):
        qty, rest = _sellable(sym, p["net_qty"], specs)
        if qty is None:
            dust[sym] = _s(rest)
        else:
            pos[sym] = _s(qty)
            if rest > 0:
                dust[sym] = _s(rest)
    return {"orders": [{"order_id": o["order_id"], "client_order_id": o["client_order_id"], "symbol": o["symbol"],
                        "side": o["side"], "type": o["type"], "qty": o["qty"], "status": o["status"],
                        **({"probe": True} if _is_probe(o) else {})}
                       for o in orders], "positions": pos, "dust": dust}


def _is_probe(o):
    return str(o.get("client_order_id") or "").startswith(PROBE_PREFIX)


def _is_left(left):
    return bool(left["orders"] or left["positions"])


def _write(ledger, kind, payload):
    try:
        ledger.append(kind, payload)
        return True
    except Exception:
        return False


# ---- the run ---------------------------------------------------------------------------------------------------------

def _plan(orders, positions, specs):
    left = _left(orders, positions, specs)
    return {"would_cancel": left["orders"],
            "would_sell": [{"symbol": s, "qty": q} for s, q in left["positions"].items()], "dust": left["dust"]}


def _flatten(a, d):
    now = d.now()
    res = {"outcome": None, "dry": bool(a.dry), "fetched_at": _stamp(now), "flat_from": None, "sent": False,
           "cancelled": [], "probes_cancelled": [], "cancel_failed": [], "sold": [], "sell_failed": [], "dust": {}, "left": None,
           "warnings": [], "reasons": [], "codes": []}
    try:
        cfg, limits = _load_config(d)
        res["flat_from"] = f"{cfg.flat_from:%H:%M}"
        phase = _phase(now, cfg)
        res["phase"] = phase
        if phase == "too_early" and not a.dry:
            res["outcome"] = "too_early"
            return res, 0
        ledger = Ledger(a.ledger)
        try:             # report only: the flatten is the last line and sends its one sell per coin whatever this says
            rs = refusing.state([r for r in ledger if isinstance(r.get("payload"), dict)
                                 and r["payload"].get("broker") == cfg.broker], cfg.broker, now)
            if rs:
                res["broker_refusing"] = refusing.public(rs)
        except Exception:
            pass
        try:
            broker = d.make_broker(ledger, limits, cfg, d.stop_path)
        except Exception as e:
            raise Failed("broker_unavailable", f"the paper broker could not be built ({type(e).__name__}); nothing sent")
        orders, positions = _read(broker, cfg, now)
        specs = _coin_specs(d, broker, cfg, res)
        left = _left(orders, positions, specs)
        res["dust"] = left["dust"]
        if a.dry:
            res.update(_plan(orders, positions, specs))
            res.update(outcome="dry_run", would_refuse=[] if ledger.verify()[0] else ["ledger_unreadable"])
            if phase != "act":
                res["time_gate_ignored"] = "dry run: the flat-from window is not waited for"
            return res, 0
        if phase == "look":
            res["left"] = left
            res["outcome"] = "left_open" if _is_left(left) else "flat"
            if _is_left(left):
                res["reasons"].append("left_open: a cdt- order is open or a cdt- coin is held after the day's end")
                res["codes"].append("left_open")
            return res, 1 if _is_left(left) else 0
        if not orders and not left["positions"]:
            res["left"] = left
            res["outcome"] = "nothing_to_do"
            return res, 0
        if not ledger.verify()[0]:
            raise Failed("ledger_unreadable", "the pot's ledger fails its hash check: nothing could be recorded, so "
                                              "nothing is cancelled or sent")
        try:
            return _act(d, now, cfg, broker, ledger, orders, specs, res)
        except Failed:
            raise
        except Exception as e:     # whatever it was, say what was done so far
            raise Failed("unexpected_error", f"the run stopped on {type(e).__name__}; see sent, cancelled and sold")
    except Failed as e:
        res.update(outcome="failed", reasons=[f"{e.code}: {e.message}"], codes=[e.code])
        return res, 1


def _cancel(broker, d, cfg, now, ledger, orders, res):
    """Cancel each open cdt- order by id and confirm it. Returns the symbols whose cancel is not settled."""
    prefix = cfg.client_order_id_prefix
    blocked = set()
    for o in orders:
        oid, sym = o["order_id"], o["symbol"]
        if not str(o.get("client_order_id", "")).startswith(prefix):
            res["cancel_failed"].append({"order_id": oid, "reasons": ["not a cdt- order"]})     # belt and braces
            continue
        try:
            r = broker.cancel_order_by_id(oid, prefix)
        except Exception as e:
            res["cancel_failed"].append({"order_id": oid, "error_type": type(e).__name__})
            blocked.add(sym)
            continue
        if not r.result:     # refused: nothing was sent
            res["cancel_failed"].append({"order_id": oid, "reasons": list(r.reasons)})
            blocked.add(sym)
            continue
        try:
            c = broker.confirm_cancel(oid, tries=CANCEL_TRIES, wait_s=CANCEL_SECONDS, sleep=d.sleep)
        except Exception as e:
            res["cancel_failed"].append({"order_id": oid, "error_type": type(e).__name__})
            blocked.add(sym)
            continue
        if not c.confirmed:
            res["cancel_failed"].append({"order_id": oid, "status": c.status, "reasons": ["cancel not confirmed"]})
            blocked.add(sym)
        elif c.status == "canceled":
            res["cancelled"].append(oid)
            if _is_probe(o):      # a probe left resting (chunk 37.23): reported as one, and closed in the ledger
                res["probes_cancelled"].append({"order_id": oid, "client_order_id": o["client_order_id"], "symbol": sym})
                _write(ledger, "note", {"msg": "probe_cancelled", "broker": cfg.broker, "order_id": oid,
                                        "client_order_id": o["client_order_id"], "symbol": sym, "status": c.status,
                                        "by": SOURCE})
            if o.get("type") in STOP_TYPES:
                _write(ledger, "note", {"msg": "stop_cancelled", "broker": cfg.broker, "symbol": sym, "order_id": oid})
        else:     # filled (the stop sold), expired, rejected ...: nothing to cancel; refresh_pending books fills
            res.setdefault("not_cancelled_final", []).append({"order_id": oid, "status": c.status})
            if not r.ok and c.status != "filled":
                res["cancel_failed"].append({"order_id": oid, "status": c.status, "reasons": list(r.reasons)})
    return blocked


def _follow(broker, now):
    try:
        broker.refresh_pending(STALE_MINUTES, now=now)     # follows orders up; it never cancels
    except Exception:
        pass


def _answer(broker, coid, exc=None):
    """The broker's answer to a send that raised (chunk 37.20); all null when there is none. Never raises."""
    try:
        d = broker.send_detail(coid)
        return dict(d if d is not None else send_error_detail(exc) if exc is not None else
                    dict.fromkeys(("http_status", "broker_code", "request_id", "broker_message")))
    except Exception:
        return dict.fromkeys(("http_status", "broker_code", "request_id", "broker_message"))


def _flatten_why(now, cfg):
    """The exit reason of a flatten sell (spec 42, A7): the flat-from time is the config's, not typed here."""
    return {"kind": "flatten", "rule": f"flat_from {cfg.flat_from:%H:%M} UTC: sell every cdt- coin", "at": _stamp(now),
            "stop_price": None, "parent_client_order_id": None, "source": SOURCE}


def _act(d, now, cfg, broker, ledger, orders, specs, res):
    prefix = cfg.client_order_id_prefix
    date = now.astimezone(UTC).date().isoformat()
    res["sent"] = None            # something may leave from here on
    blocked = _cancel(broker, d, cfg, now, ledger, orders, res)
    _follow(broker, now)          # a stop that filled meanwhile becomes a fill record before the coins are counted
    _orders, positions = _read(broker, cfg, now)
    for n, (sym, p) in enumerate(sorted(positions.items()), start=1):
        qty, _rest = _sellable(sym, p["net_qty"], specs)
        cap = {}
        if qty is not None and sym not in blocked:
            qty, cap = _cap_by_account(broker, sym, qty, specs)
        if qty is None:
            if cap:
                res["sell_failed"].append({"symbol": sym, "qty": "0", "reasons": [
                    "nothing to sell: the account holds less than the coin's minimum order"], **cap})
            continue                                                          # dust: reported below
        if sym in blocked:
            res["sell_failed"].append({"symbol": sym, "qty": _s(qty), "reasons": ["a cdt- order for this coin is "
                                                                                  "still open: not sold"]})
            continue
        coid = f"{prefix}{date}-f-{n}-{uuid.uuid4()}"
        try:
            r = broker.submit_crypto_market_sell(sym, qty, coid, max_qty=p["net_qty"], why=_flatten_why(now, cfg))
        except Exception as e:
            res["sell_failed"].append({"symbol": sym, "qty": _s(qty), "error_type": type(e).__name__,
                                       "broker_answer": _answer(broker, coid, e), **cap})
            continue
        if isinstance(r, Rejection):
            res["sell_failed"].append({"symbol": sym, "qty": _s(qty), "reasons": [f"{r.source}: {w}" for w in r.reasons],
                                       **cap})
        else:
            res["sold"].append({"symbol": sym, "qty": _s(qty), "client_order_id": coid,
                                **({"status": r.status} if isinstance(r, Pending) else {}), **cap,
                                **({"broker_answer": _answer(broker, coid)}
                                   if isinstance(r, Pending) and r.status == UNKNOWN else {})})
    orders, positions = [], {}
    for i in range(SETTLE_TRIES):
        _follow(broker, now)
        orders, positions = _read(broker, cfg, now)
        if not orders and not _left([], positions, specs)["positions"]:
            break
        if res["sold"] or res["cancelled"]:
            if i < SETTLE_TRIES - 1:
                d.sleep(SETTLE_SECONDS)
        else:
            break
    res["left"] = left = _left(orders, positions, specs)
    res["dust"] = left["dust"]
    res["sent"] = bool(res["cancelled"] or res["sold"])
    res["outcome"] = "left_open" if _is_left(left) else "flattened"
    res["record_written"] = _write(ledger, "note", {
        "msg": "flatten_run", "source": SOURCE, "broker": cfg.broker, "date": date, "outcome": res["outcome"],
        "cancelled": res["cancelled"], "probes_cancelled": res["probes_cancelled"],
        "cancel_failed": res["cancel_failed"], "sold": res["sold"],
        "sell_failed": res["sell_failed"], "left": left, "at": _stamp(now)})
    if res["outcome"] == "left_open":
        res["reasons"].append("left_open: a cdt- order is still open or a cdt- coin is still held")
        res["codes"].append("left_open")
    return res, 0 if res["outcome"] == "flattened" else 1


# ---- main ------------------------------------------------------------------------------------------------------------

@logged("crypto_flatten", subcommands=())
def main(argv=None, env=None, out=None, deps=None):
    out = sys.stdout if out is None else out
    try:
        a = _parser().parse_args(argv)
        d = _fill_deps(deps or Deps())
        result, code = _flatten(a, d)
    except UsageError as e:
        result, code = {"error": str(e)}, 2
    except Exception as e:     # a client's message may echo request details: the type only
        result, code = {"error": "unexpected error", "error_type": type(e).__name__}, 2
    print(json.dumps(result, allow_nan=False, default=str), file=out)
    return code


if __name__ == "__main__":
    sys.exit(main())
