"""Flatten the day-trading pot before the close (spec 35, chunk 35.7, A10; ADR-0049 decision 5).

  python3 scripts/daytrade_flatten.py [--ledger PATH] [--dry]

Plain code, started by a schedule (`.github/workflows/daytrade-flatten.yml`), independent of any Claude session.
It cancels every open `dt-` order (a bracket's stop and target legs included), then sells every `dt-` position, on the
Alpaca PAPER account, and writes what happened to the pot's ledger (the adapter's own order, cancel and fill records
under the broker name `alpaca_paper_dt`, and one `flatten_run` note). It touches nothing that does not carry the
`dt-` client order id: the daily track's orders and shares are left alone (the adapter lists, cancels and sells by
prefix only, and this script checks every id again before it cancels). Whole shares, long only, paper only: there is
no option for an account, an endpoint, a key or real-money trading, and the broker is built with paper=True in one place.

When it acts (the script decides; the schedule only wakes it, and may wake it at the wrong hour in the other
daylight-saving state or early or late):
  the market clock is read; the day must be today's New York date and a market day;
  closed day (a weekend, a holiday)                      nothing is read or sent, exit 0 ("market_closed");
  before the flat-by time of today's close               nothing is read or sent, exit 0 ("too_early"). The
        flat-by time is the config's: 15:50 on a 16:00 close, 10 minutes before an early 13:00 close (12:50);
  from the flat-by time until the close                  it flattens (below);
  at or after the close                                  it sends nothing (a market order after the bell would
        wait for tomorrow's open) and only looks: exit 1 ("left_after_close") when any `dt-` order is open or any
        `dt-` position is held, else exit 0 ("flat").
Flattening: refuses first (exit 1, nothing cancelled, nothing sent, the bracket legs stay) when the STOP flag is set
or the ledger fails its hash check, because the sell would be refused or unrecorded after the legs were gone. Then:
read orders and positions (a read that fails is exit 1 and nothing is cancelled); cancel parents, then any leg still
open; wait for the cancels to land (the account holds the shares for a leg until it is gone); read the positions
again; sell each whole position as a market sell with the id `dt-<date>-f-<n>-<uuid>`; follow the orders up so their
fills reach the ledger; follow them to the end (below); read again. Exit 0 when nothing is left, exit 1 when any `dt-` order is open or any
`dt-` position is held. A second run finds nothing and does nothing: no order, no record, exit 0 ("nothing_to_do").

Following the sells (A?dt-flatten-waits): a sell that is still working is not "left open" while the window is open.
After the sells are sent it looks again every SETTLE_SECONDS, bringing the ledger up to date each time, until no `dt-`
order is open (every sell is filled, cancelled or rejected) or the window ends (the close of the day, which is also
when a market order would stop being useful), whichever is first, and judges then.

An exit that is not 0 also writes one `flatten_alert` note to the pot's ledger (fixed words and counts only: the
outcome, the codes, how many orders and positions are left). `scripts/daytrade_alerts.py` turns it into the issue,
one key for every day, so the next failure adds a comment (the workflow's alert job and the scheduled task both use it).

  --dry   read and print what would be cancelled and sold, send nothing, write nothing, and ignore the flat-by time
          (it says so). A closed day is still "market_closed".

Exit codes: 0 flat, nothing to do, not time, or a dry run done; 1 something is left or the run could not do its job
(the output says why); 2 a usage error or an unexpected error. Output is one JSON object on stdout. A client
exception is named by its type only; keys are never read here, put in a record or printed.
"""
import argparse
import json
import os
import sys
import time as _time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import governor  # noqa: E402
from engine.alpaca_adapter import ALREADY_CLOSED, DEFAULT_STOP_PATH, AdapterError, AlpacaPaperBroker  # noqa: E402
from engine.broker import Rejection  # noqa: E402
from engine.daytrade import config as dtconfig  # noqa: E402
from engine.daytrade.calllog import logged  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.stop import is_stopped  # noqa: E402

UTC = timezone.utc
NY = ZoneInfo("America/New_York")
DEFAULT_LEDGER = ROOT / "data" / "daytrade" / "ledger.jsonl"      # data/daytrade/ is git-ignored
SOURCE = "daytrade_flatten"
SETTLE_TRIES = 8              # how many times it looks again for a cancel or a sell to land ...
SETTLE_SECONDS = 2.0          # ... and how long it waits between looks (16 s at most in all)
FOLLOW_SECONDS = 2.0          # the look-again step while a sent sell is still working (to the close at most)
STALE_MINUTES = 30            # refresh_pending's staleness line; the flatten never cancels by age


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
    ap = _Parser(prog="daytrade_flatten.py", description=__doc__.split("\n")[0])
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER), help="the pot's ledger file")
    ap.add_argument("--dry", action="store_true", help="print what would be cancelled and sold; send nothing")
    return ap


# ---- what is injected in tests, and what is real ---------------------------------------------------------------------

def default_broker(ledger, limits, cfg, stop_path):
    """The paper broker for the pot: paper=True always, the config's broker name in every record. Keys come from
    the environment inside the adapter, which refuses without a pair and never stores or prints them."""
    return AlpacaPaperBroker(ledger, limits, cfg.pot_usd, paper=True, stop_path=stop_path, broker_name=cfg.broker)


@dataclass
class Deps:
    now: object = None            # () -> aware datetime
    clock: object = None          # () -> engine.daytrade.data.clock's dict
    make_broker: object = None    # (ledger, limits, cfg, stop_path) -> a broker
    sleep: object = None          # (seconds) -> None
    config_path: object = dtconfig.CONFIG_PATH
    limits_path: object = dtconfig.LIMITS_PATH
    stop_path: object = DEFAULT_STOP_PATH


def _fill_deps(d, env):
    """Real defaults for what a caller did not inject. The data context (alpaca-py) is built only when asked for."""
    def real_clock():
        from engine.daytrade import data
        return data.clock(data.build_context(env))
    return Deps(now=d.now or (lambda: datetime.now(UTC)), clock=d.clock or real_clock,
                make_broker=d.make_broker or default_broker, sleep=d.sleep or _time.sleep,
                config_path=d.config_path, limits_path=d.limits_path, stop_path=d.stop_path)


# ---- small helpers ---------------------------------------------------------------------------------------------------

def _stamp(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_config(d):
    try:
        return dtconfig.load(d.config_path, d.limits_path), governor.load_limits(d.limits_path)
    except (dtconfig.DayTradeConfigError, governor.LimitsError, OSError) as e:
        raise Failed("config_unreadable", f"{type(e).__name__}: {e}"[:300])


def _close_of(info):
    return {"16:00": dtconfig.REGULAR_CLOSE, "13:00": dtconfig.EARLY_CLOSE}.get(info.get("close"))


def _gate(d, now, cfg):
    """('market_closed' | 'too_early' | 'act' | 'after_close', details). Raises Failed when the clock cannot say."""
    try:
        info = d.clock()
        if not isinstance(info, dict):
            raise TypeError("clock")
    except Exception as e:     # a client's message may echo request details: the type only
        raise Failed("clock_unreadable", f"the market clock could not be read ({type(e).__name__}); nothing sent")
    ny = now.astimezone(NY)
    if info.get("date") != ny.date().isoformat():
        raise Failed("clock_wrong_day", "the market clock answered for another day; nothing sent")
    if not info.get("market_day"):
        return "market_closed", {"date": info["date"]}
    close = _close_of(info)
    if close is None:
        raise Failed("unknown_close", f"today's close is {info.get('close')!r}, not 16:00 or 13:00; nothing sent")
    flat_by = cfg.flat_by_for(close)
    details = {"date": info["date"], "now_ny": ny.strftime("%H:%M:%S"), "close": f"{close:%H:%M}",
               "flat_by": f"{flat_by:%H:%M}", "early_close": close == dtconfig.EARLY_CLOSE}
    if ny.time() >= close:
        return "after_close", details
    if not info.get("is_open"):
        raise Failed("market_not_open", "the market clock says the market is not open between the flat-by time "
                                        "and the close; nothing sent")
    if ny.time() < flat_by:
        return "too_early", details
    return "act", details


def _snapshot(broker, prefix, now):
    """(open orders, positions) of the prefix, read fresh. AdapterError and the rest propagate."""
    return broker.open_orders_by_prefix(prefix, now=now), broker.positions_by_prefix(prefix, now=now)


def _left(orders, positions):
    return {"orders": [o["order_id"] for o in orders],
            "order_ids": [o["client_order_id"] for o in orders if not o.get("is_leg")],
            "positions": {s: p["qty"] for s, p in positions.items()}}


def _mine(o, prefix):
    """Belt and braces: the adapter lists by prefix only; an order whose own id (a leg's parent's) does not start
    with it is never touched here."""
    owner = o.get("parent_client_order_id") if o.get("is_leg") else o.get("client_order_id")
    return isinstance(owner, str) and owner.startswith(prefix)


def _write_note(ledger, payload):
    try:
        ledger.append("note", payload)
        return True
    except Exception:
        return False


# ---- the run ---------------------------------------------------------------------------------------------------------

def _read(broker, prefix, now):
    try:
        return _snapshot(broker, prefix, now)
    except Exception as e:
        # an AdapterError's text is the adapter's own (a full page, a list that could not be read, by type only), so it
        # is kept; any other exception is named by type alone, in case it echoes request details (#285: no cause known)
        why = f"{type(e).__name__}: {e}" if isinstance(e, AdapterError) else type(e).__name__
        raise Failed("read_failed", f"the account's dt- orders or positions could not be read ({why})")


def _plan(orders, positions):
    return {"would_cancel": [{"order_id": o["order_id"], "client_order_id": o["client_order_id"],
                              "symbol": o["symbol"], "leg": o["is_leg"], "status": o["status"]} for o in orders],
            "would_sell": [{"symbol": s, "qty": p["qty"]} for s, p in sorted(positions.items())]}


def _settle(broker, d, prefix, now, done, follow=False):
    """Look again until done(orders, positions) holds or the tries run out. Returns the last (orders, positions)."""
    snap = None
    for i in range(SETTLE_TRIES):
        if follow:
            try:
                broker.refresh_pending(STALE_MINUTES, now=now)
            except Exception:
                pass
        snap = _read(broker, prefix, now)
        if done(*snap) or i == SETTLE_TRIES - 1:
            break
        d.sleep(SETTLE_SECONDS)
    return snap


def _window_end(res, now):
    """The aware time the flat-by window ends: today's close in New York (the gate has put it in res as HH:MM)."""
    hh, mm = (int(x) for x in str(res["close"]).split(":"))
    return now.astimezone(NY).replace(hour=hh, minute=mm, second=0, microsecond=0)


def _follow(broker, d, prefix, res):
    """Follow the sells just sent to a final state (filled, cancelled, rejected) or to the window's end, whichever is
    first. Done when no dt- order is open: whatever is held then is not going to be sold by an order that is
    still working, so the run can judge. Returns the last successful (orders, positions), or None when no look
    succeeded. A look that fails is counted (res["follow_read_errors"]) and tried again on the next tick, inside the
    same budget: the sells are still followed. The tries are bounded by the window as well as by the clock, so a
    clock that stands still cannot make this wait for ever."""
    end = _window_end(res, d.now())
    budget = max((end - d.now()).total_seconds(), 0.0)      # what a stand-still clock may still wait in all
    waited = 0.0
    snap = None
    res["follow_read_errors"] = 0
    while True:
        now = d.now()
        try:
            broker.refresh_pending(STALE_MINUTES, now=now)
        except Exception:
            pass
        try:
            snap = _snapshot(broker, prefix, now)
            if not snap[0]:
                break
        except Exception:
            res["follow_read_errors"] += 1
        if now >= end or waited >= budget:
            break
        step = min(FOLLOW_SECONDS, (end - now).total_seconds())
        d.sleep(step)
        waited += step
    return snap


def _cancel(broker, d, prefix, now, res):
    """Cancel every open dt- order: parents first, then any leg still open. Records what happened in res."""
    for want_leg in (False, True):
        orders = _read(broker, prefix, now)[0]
        for o in orders:
            if o["is_leg"] != want_leg or o["status"] == "pending_cancel":
                continue
            if not _mine(o, prefix):
                res["skipped_foreign"].append(o["order_id"])
                continue
            try:
                r = broker.cancel_by_id(o["order_id"], prefix, now=now)
            except Exception as e:
                res["cancel_failed"].append({"order_id": o["order_id"], "error_type": type(e).__name__})
                continue
            if r.ok and r.result == ALREADY_CLOSED:     # the other leg's cancel took it: not a failure
                res["already_closed"].append(o["order_id"])
            elif r.ok:
                res["cancelled"].append(o["order_id"])
            else:
                res["cancel_failed"].append({"order_id": o["order_id"], "reasons": list(r.reasons)})
    _settle(broker, d, prefix, now, lambda orders, _p: not orders)     # the legs hold the shares until they are gone


def _flatten_why(now, flat_by):
    """The exit reason of a flatten sell (spec 42, A8). `flat_by` is the "HH:MM" the gate read from the config
    for today's close (the early close has its own), so no time is typed here."""
    return {"kind": "flatten", "rule": f"flat_by {flat_by} New York: sell every dt- position", "at": _stamp(now),
            "stop_price": None, "parent_client_order_id": None, "source": SOURCE}


def _sell(broker, prefix, now, cfg, positions, session_date, res):
    for n, (sym, p) in enumerate(sorted(positions.items()), start=1):
        coid = f"{prefix}{session_date}-f-{n}-{uuid.uuid4()}"
        qty = p["qty"]
        if qty != int(qty):
            res["sell_failed"].append({"symbol": sym, "qty": qty, "reasons": ["not a whole number of shares"]})
            continue
        try:
            r = broker.sell_by_prefix(sym, int(qty), p["avg_entry_price"], coid, prefix, now=now,
                                      why=_flatten_why(now, res.get("flat_by")))
        except Exception as e:
            res["sell_failed"].append({"symbol": sym, "qty": qty, "error_type": type(e).__name__})
            continue
        if isinstance(r, Rejection):
            res["sell_failed"].append({"symbol": sym, "qty": qty, "reasons": [f"{r.source}: {w}" for w in r.reasons]})
        else:
            res["sold"].append({"symbol": sym, "qty": int(qty), "client_order_id": coid})


def _after_close(broker, cfg, now, res):
    orders, positions = _read(broker, cfg.client_order_id_prefix, now)
    res["left"] = _left(orders, positions)
    if orders or positions:
        res["outcome"] = "left_after_close"
        res["codes"].append("left_after_close")
        return 1
    res["outcome"] = "flat"
    return 0


def _alert_note(a, d, res):
    """The record a non-zero exit leaves for the issue: fixed words and counts only, never text from a log or a client."""
    left = res.get("left") or {}
    return {"msg": "flatten_alert", "source": SOURCE, "date": d.now().astimezone(NY).date().isoformat(),
            "outcome": res.get("outcome"), "codes": list(res.get("codes") or []),
            "left_orders": len(left.get("orders") or []), "left_positions": len(left.get("positions") or {}),
            "cancel_failed": len(res.get("cancel_failed") or []), "sell_failed": len(res.get("sell_failed") or [])}


def _flatten(a, d):
    """_run, and a flatten_alert record in the pot's ledger when it exits non-zero (a dry run writes nothing)."""
    res, code = _run(a, d)
    if code != 0 and not a.dry:
        try:
            Ledger(a.ledger).append("note", _alert_note(a, d, res))
            res["alert_written"] = True
        except Exception:
            res["alert_written"] = False
    return res, code


def _run(a, d):
    now = d.now()
    res = {"outcome": None, "dry": bool(a.dry), "fetched_at": _stamp(now), "sent": False, "cancelled": [],
           "cancel_failed": [], "already_closed": [], "skipped_foreign": [], "sold": [], "sell_failed": [], "reasons": [], "codes": []}
    try:
        cfg, limits = _load_config(d)
        prefix = cfg.client_order_id_prefix
        phase, details = _gate(d, now, cfg)
        res.update(details)
        if phase == "market_closed":
            res["outcome"] = "market_closed"
            return res, 0
        if phase == "too_early" and not a.dry:
            res["outcome"] = "too_early"
            return res, 0
        if phase == "too_early":
            res["time_gate_ignored"] = "dry run: the flat-by time is not waited for"
        ledger = Ledger(a.ledger)
        try:
            broker = d.make_broker(ledger, limits, cfg, d.stop_path)
        except Exception as e:
            raise Failed("broker_unavailable", f"the paper broker could not be built ({type(e).__name__}); nothing sent")
        if phase == "after_close":
            return res, _after_close(broker, cfg, now, res)
        orders, positions = _read(broker, prefix, now)
        res["found"] = _plan(orders, positions)
        if a.dry:
            blockers = []
            if is_stopped(d.stop_path):
                blockers.append("stop_flag")
            if not ledger.verify()[0]:
                blockers.append("ledger_unreadable")
            res.update(outcome="dry_run", would_refuse=blockers)
            return res, 0
        if not orders and not positions:
            res["outcome"] = "nothing_to_do"
            return res, 0
        if is_stopped(d.stop_path):
            raise Failed("stop_flag", "the STOP flag is set (or unreadable): the sells would be refused, so the "
                                      "bracket legs are left in place; nothing sent")
        if not ledger.verify()[0]:
            raise Failed("ledger_unreadable", "the pot's ledger fails its hash check: nothing could be recorded, so "
                                              "nothing is cancelled or sent")
        try:
            return _act(a, d, now, cfg, broker, ledger, res)
        except Failed:
            raise
        except Exception as e:     # whatever it was, say what was done so far
            raise Failed("unexpected_error", f"the run stopped on {type(e).__name__}; see sent, cancelled and sold")
    except Failed as e:
        res.update(outcome="failed", reasons=[f"{e.code}: {e.message}"], codes=[e.code])
        return res, 1


def _act(a, d, now, cfg, broker, ledger, res):
    prefix = cfg.client_order_id_prefix
    session_date = now.astimezone(NY).date().isoformat()
    res["sent"] = None            # something may leave from here on
    _cancel(broker, d, prefix, now, res)
    orders, positions = _read(broker, prefix, now)
    _sell(broker, prefix, now, cfg, positions, session_date, res)
    snap = _follow(broker, d, prefix, res)
    res["sent"] = bool(res["cancelled"] or res["sold"])
    if snap is None:      # not one look succeeded: nothing is known about what is left, so never "flattened"
        res["outcome"] = "failed"
        res["left"] = None
        res["reasons"].append("follow_read_failed: the account's dt- orders and positions could not be read after the "
                              f"sells were sent ({res['follow_read_errors']} tries); sells may still be open")
        res["codes"].append("follow_read_failed")
    else:
        orders, positions = snap
        res["left"] = _left(orders, positions)
        res["outcome"] = "left_open" if (orders or positions) else "flattened"
    note = {"msg": "flatten_run", "source": SOURCE, "broker": cfg.broker, "date": session_date,
            "outcome": res["outcome"], "cancelled": res["cancelled"], "already_closed": res["already_closed"],
            "cancel_failed": res["cancel_failed"],
            "sold": res["sold"], "sell_failed": res["sell_failed"], "left": res["left"]}
    res["record_written"] = _write_note(ledger, note)
    if res["outcome"] == "left_open":
        res["reasons"].append("left_open: a dt- order is still open or a dt- position is still held")
        res["codes"].append("left_open")
    return res, 0 if res["outcome"] == "flattened" else 1


# ---- main ------------------------------------------------------------------------------------------------------------

@logged("daytrade_flatten", subcommands=())
def main(argv=None, env=None, out=None, deps=None):
    out = sys.stdout if out is None else out
    try:
        a = _parser().parse_args(argv)
        env = os.environ if env is None else env
        d = _fill_deps(deps or Deps(), env)
        result, code = _flatten(a, d)
    except UsageError as e:
        result, code = {"error": str(e)}, 2
    except Exception as e:     # a client's message may echo request details: the type only
        result, code = {"error": "unexpected error", "error_type": type(e).__name__}, 2
    print(json.dumps(result, allow_nan=False, default=str), file=out)
    return code


if __name__ == "__main__":
    sys.exit(main())
