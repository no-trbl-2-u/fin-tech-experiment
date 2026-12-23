"""The options spread pot's close guard (spec 43, chunk 43.10, A10; ADR-0069 items 11 and 12).

  python3 scripts/spread_guard.py [--ledger PATH] [--dry]

Plain code, started by a scheduled Claude task each market day from the config's `guard_from` (15:15 New York) to the
close, independent of the trading session. It enforces the date, and the target and the stop of a unit the session left
open (the owner, 2026-12-23: a session that died on 2026-12-22 left nothing to watch them). It sends orders only through scripts/spread_order.py
(`refresh`, `close`, `cancel`, called as that script's own `main`), so the governor runs before the adapter and the
ledger is written first exactly as for the session. It has no order path of its own.

When it acts (New York time, on a market day; the market must be open):
  from guard_from to the close      it runs (below);
  before guard_from                 nothing is read or written, exit 0 ("too_early");
  not a market day, or the market is closed (after the close, a holiday)
                                    nothing is read or written, exit 0 ("not_in_window");
  the clock cannot be read          nothing is done, exit 1 ("failed").
--dry ignores the window (and says so), sends nothing, and writes one `dry_run` note only.

A run does, in this order:
  1. refresh     `spread_order.py refresh`: records what Alpaca did to the open orders, writes the marks note, reconciles
                 the ledger's held units with the account's `osp-` fills. (Not in --dry.)
  2. activities  reads the account's option activities (OPASN assignment, OPEXC exercise, OPEXP expiry) and matches each
                 to a leg symbol of an order of THIS pot. A match not seen before is written as an `assignment_seen`
                 note (the activity as read) and the pot halts from that record on (the pot's own rule); the halt
                 latch note follows. Nothing else is done about it: the pot has no stock path and the owner decides the
                 unwind. An option activity that names none of the pot's legs is reported, never booked. Activities
                 that cannot be read are exit 1: an assignment could not be ruled out.
  3. closes      each held unit that is due (its `exit_by` is today or past, or the mark of both legs' quotes read now has
                 reached its target or its stop, by spread_order's own rule), one `spread_order.py close` each, at the price the rule
                 below sets. A unit that cannot be closed (worthless, no fresh quotes, refused, a close order already
                 part-filled) gets a `guard_close_skipped` note naming why, and the guard goes on to the next unit. It
                 never loosens the governor and never edits an order's price after the fact. An unfilled close order
                 of the unit left from earlier (it lapses at the close) is cancelled by id, once, then the close is
                 sent anew.
  4. refresh     again when anything was sent, so the closing fills and the closing marks are in the ledger.
  5. guard_run   one `guard_run` note: date, at, what was due, closed, skipped, the activities and halts, the refreshes.

The close-price rule (`close_price`, no number in it but whole cents): the net price a share that crosses both legs'
quotes now, because a due exit wants the fill more than the last cent.
  debit unit   closing sells the bought leg and buys the sold leg back: price = long bid - short ask (what crossing
               brings in), rounded DOWN to whole cents.
  credit unit  closing buys the sold leg back and sells the bought leg: price = short ask - long bid (what crossing
               costs), rounded UP to whole cents.
  then kept inside 0.01 and width - 0.01 (the governor needs a net price above 0 and below the width; a price that
  would be outside is the nearest cent inside, and the note says the clamp happened).
  Not priced, so not closed, and said so: a leg with no quote, a stale quote (older than max_quote_age_s) or a crossed
  one (`no_quotes`); a debit unit whose crossing value is 0 or less and whose mark (net mid kept between 0 and the
  width) is 0 (`worthless_unit`: left to expire, its loss is capped at its entry debit; an expiry halts the pot).

Exit codes: 0 done with nothing left over (or nothing to do, or a dry run); 1 something needs the owner: a due unit not
closed, an assignment, exercise or expiry seen, activities or the ledger unreadable, a refresh that failed or found the
ledger and the account apart; 2 a usage error or an unexpected error. Output is one JSON object on stdout. A client
exception is named by its type only; keys are never read here, put in a record or printed. There is no option for an
account, an endpoint or real money: the broker is built with paper=True inside spread_order.
"""
import argparse
import dataclasses
import io
import json
import os
import sys
import time as _time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import spread_order  # noqa: E402  (the one way an order is sent; called as its own main)
from engine import envkeys, governor  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.spreadtrade import calllog  # noqa: E402
from engine.spreadtrade import config as sconfig  # noqa: E402
from engine.spreadtrade import pot  # noqa: E402
from engine.spreadtrade import quotes as qmod  # noqa: E402

UTC = timezone.utc
NY = ZoneInfo("America/New_York")
DEFAULT_LEDGER = ROOT / "data" / "spreadtrade" / "ledger.jsonl"      # data/spreadtrade/ is git-ignored (.gitignore, pinned by tests/test_spread_gitignore.py)
SOURCE = "spread_guard"
CENT = Decimal("0.01")
ACTIVITY_TYPES = ("OPASN", "OPEXC", "OPEXP")       # docs/ACCOUNT-FACTS.md: assignment, exercise, expiration
PAGE = 100                                          # one page of activities; a full page is reported as truncated


class UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"usage: {message}")


def _parser():
    ap = _Parser(prog="spread_guard.py", description=__doc__.split("\n")[0])
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER), help="the pot's ledger file")
    ap.add_argument("--dry", action="store_true", help="send nothing, write one dry_run note, ignore the window")
    return ap


# ---- what is injected in tests, and what is real ---------------------------------------------------------------------

@dataclass
class Deps:
    now: object = None            # () -> aware datetime
    market: object = None         # (now) -> {"is_open", "market_day", "date"}
    leg_quotes: object = None     # (symbols, now) -> {symbol: engine.spreadtrade.quotes.LegQuote}
    activities: object = None     # (types, since date, now) -> [activity dict] (read only)
    make_broker: object = None    # (ledger, limits, cfg, stop_path) -> a broker (handed to spread_order)
    sleep: object = None
    polls: int = spread_order.POLLS
    poll_wait: float = spread_order.POLL_WAIT_S
    config_path: object = sconfig.CONFIG_PATH
    limits_path: object = spread_order.LIMITS_PATH
    stop_path: object = spread_order.DEFAULT_STOP_PATH


def _fill_deps(d, env):
    def keys():  # pragma: no cover - needs keys
        key, secret = envkeys.resolve(env)
        if not key or not secret:
            raise RuntimeError("no keys")
        return key, secret

    def real_activities(types, since, now):  # pragma: no cover - needs alpaca-py and keys
        from alpaca.trading.client import TradingClient
        raw = TradingClient(*keys(), paper=True).get(
            "/account/activities", {"activity_types": ",".join(types), "after": since.isoformat(),
                                    "direction": "asc", "page_size": PAGE})
        return [dict(x) for x in raw]

    d = dataclasses.replace(d, now=d.now or (lambda: datetime.now(UTC)), activities=d.activities or real_activities,
                            sleep=d.sleep or _time.sleep)
    real = spread_order._fill_deps(_order_deps(d), env)     # the order script's own real clients, for what is None
    return dataclasses.replace(d, market=d.market or real.market, leg_quotes=d.leg_quotes or real.leg_quotes,
                               make_broker=d.make_broker or real.make_broker)


def _order_deps(d):
    """The same injected clients, handed to spread_order (it fills what is None with the real ones)."""
    return spread_order.Deps(now=d.now, market=d.market, leg_quotes=d.leg_quotes, make_broker=d.make_broker,
                             sleep=d.sleep, polls=d.polls, poll_wait=d.poll_wait, config_path=d.config_path,
                             limits_path=d.limits_path, stop_path=d.stop_path)


# ---- small helpers ---------------------------------------------------------------------------------------------------

def _stamp(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _write(ledger, kind, payload, path):
    """Append one record; True when it is on disk. Never raises. A fresh Ledger each time: spread_order's own instances
    append to the same file in between, and a Ledger keeps the chain's tail it saw when it was built."""
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Ledger(path).append(kind, payload)
        return True
    except Exception:
        return False


def _note(ledger, msg, payload, path):
    return _write(ledger, "note", {"msg": msg, **payload}, path)


def _plain(x):
    return format(x if isinstance(x, Decimal) else Decimal(str(x)), "f")


def _json_safe(v):
    if isinstance(v, dict):
        return {str(k): _json_safe(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_json_safe(x) for x in v]
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    return str(v)


def _call(d, env, argv):
    """Run one spread_order command in-process. (its JSON answer or None, exit code)."""
    buf = io.StringIO()
    code = spread_order.main(argv, env=env, out=buf, deps=_order_deps(d))
    try:
        return json.loads(buf.getvalue()), code
    except ValueError:
        return None, code


# ---- the close-price rule --------------------------------------------------------------------------------------------

def _bad_legs(cfg, long_q, short_q, now):
    """The names of the legs with no quote, a stale one or a crossed one."""
    return [name for name, q in (("long", long_q), ("short", short_q)) if q is None
            or {qmod.QUOTE_STALE, qmod.QUOTE_CROSSED} & set(qmod.leg_reasons(cfg, q, cfg.min_open_interest, now))]


def close_price(cfg, kind, width, long_q, short_q, now):
    """(price or None, code or None, detail dict) for closing a unit now. `long_q` is the bought leg's LegQuote and
    `short_q` the sold leg's, in both kinds. See the module's close-price rule. Pure."""
    width = Decimal(str(width))
    bad = _bad_legs(cfg, long_q, short_q, now)
    if bad:
        return None, "no_quotes", {"legs": bad}
    nq = qmod.net_quote(long_q, short_q, width, kind)
    if kind == "debit":
        cross = long_q.bid - short_q.ask
        raw = cross.quantize(CENT, rounding=ROUND_FLOOR)
        if cross <= 0 and nq.mark <= 0:
            return None, "worthless_unit", {"crossing": _plain(cross), "mark": _plain(nq.mark)}
    else:
        cross = short_q.ask - long_q.bid
        raw = cross.quantize(CENT, rounding=ROUND_CEILING)
    low, high = CENT, width - CENT
    price = min(max(raw, low), high)
    return price, None, {"crossing": _plain(cross), "net_mid": _plain(nq.net_mid), "mark": _plain(nq.mark),
                         "clamped": price != raw}


# ---- the ledger's view -------------------------------------------------------------------------------------------------

def _pot_records(ledger, cfg):
    return [r for r in ledger if isinstance(r.get("payload"), dict) and r["payload"].get("broker") == cfg.broker]


def _leg_owners(records):
    """{leg symbol: unit key} over every order the pot ever sent."""
    out = {}
    for r in records:
        p = r["payload"]
        if r["kind"] == "order" and p.get("unit"):
            for k in ("long_symbol", "short_symbol"):
                if p.get(k):
                    out[p[k]] = p["unit"]
    return out


def _first_order_date(records):
    for r in records:
        if r["kind"] == "order":
            try:
                return datetime.fromisoformat(r["ts_utc"].replace("Z", "+00:00")).astimezone(NY).date()
            except (ValueError, AttributeError):
                return None
    return None


def _activity_id(a):
    if a.get("id") not in (None, ""):
        return str(a["id"])
    return "|".join(str(a.get(k)) for k in ("activity_type", "date", "symbol", "qty"))


def _seen_ids(records):
    out = set()
    for r in records:
        p = r["payload"]
        if r["kind"] == "note" and p.get("msg") == "assignment_seen" and isinstance(p.get("activity"), dict):
            out.add(_activity_id(p["activity"]))
    return out


def _open_close_orders(records, unit):
    """[(client_order_id, qty, filled)] of this unit's close orders that are not final."""
    book = {}
    for r in records:
        p, kind = r["payload"], r["kind"]
        cid = p.get("client_order_id")
        if kind == "order" and p.get("intent") == "close" and p.get("unit") == unit:
            book[cid] = {"qty": int(p["qty"]), "filled": 0, "final": False}
        elif cid in book:
            if kind == "fill":
                book[cid]["filled"] += int(p["qty"])
                book[cid]["final"] = book[cid]["filled"] >= book[cid]["qty"]
            elif kind == "refusal" or (kind == "note" and p.get("msg") == "order_final"):
                book[cid]["final"] = True
    return [(c, e["qty"], e["filled"]) for c, e in book.items() if not e["final"]]


# ---- steps -------------------------------------------------------------------------------------------------------------

def _refresh(d, env, ledger_path):
    out, code = _call(d, env, ["--ledger", ledger_path, "refresh"])
    return {"code": code, "outcome": (out or {}).get("outcome"), "marks": (out or {}).get("marks"),
            "reconcile_agree": ((out or {}).get("reconcile") or {}).get("agree"),
            "loud": (out or {}).get("loud"), "error_type": (out or {}).get("error_type"),
            "ok": code == 0}


def _activities(a, d, cfg, ledger, now, res):
    """Read the option activities, match them to the pot's legs, write and halt on a new one. Fills res."""
    records = _pot_records(ledger, cfg)
    owners = _leg_owners(records)
    res["activities"] = act = {"read": False, "new": [], "other": [], "error_type": None}
    if not owners:
        act["reason"] = "no_orders"
        return
    since = (_first_order_date(records) or _ny(now)) - timedelta(days=1)
    try:
        got = d.activities(ACTIVITY_TYPES, since, now)
        if not isinstance(got, (list, tuple)):
            raise TypeError("activities")
        got = [_json_safe(dict(x)) for x in got]
    except Exception as e:
        act["error_type"] = type(e).__name__
        res["reasons"].append(f"activities_unreadable: the account's option activities could not be read "
                              f"({type(e).__name__}); an assignment, exercise or expiry cannot be ruled out")
        res["codes"].append("activities_unreadable")
        return
    act["read"] = True
    if len(got) >= PAGE:
        res["warnings"].append(f"activities: {len(got)} read, a full page; older ones may be missing")
    seen = _seen_ids(records)
    for x in got:
        if str(x.get("activity_type", "")).upper() not in ACTIVITY_TYPES:
            continue
        unit = owners.get(str(x.get("symbol") or ""))
        if unit is None:
            act["other"].append(x)
        elif _activity_id(x) not in seen:
            seen.add(_activity_id(x))
            act["new"].append({"unit": unit, "activity": x})
    if act["other"]:
        res["warnings"].append(f"{len(act['other'])} option activit(y/ies) name none of this pot's legs: not booked")
    for n in act["new"]:
        x = n["activity"]
        res["reasons"].append(f"assignment_seen: {x.get('activity_type')} on {x.get('symbol')} (unit {n['unit']}): "
                              "the pot is halted until the owner clears it")
        res["codes"].append("assignment_seen")
        if not a.dry:
            n["written"] = _note(ledger, "assignment_seen",
                                 {"broker": cfg.broker, "source": SOURCE, "unit": n["unit"], "activity": x,
                                  "activity_type": x.get("activity_type"), "symbol": x.get("symbol"),
                                  "at": _stamp(now)}, a.ledger)
    if act["new"] and not a.dry:
        state = pot.from_ledger(a.ledger, cfg, now)
        if state.ok:
            for kind, payload in state.latch_notes():
                _write(ledger, kind, payload, a.ledger)


def _ny(now):
    return now.astimezone(NY).date()


def _due_now(cfg, u, got, now):
    """Why the unit is due: spread_order's own rule, on the mark of the quotes just read. With no fresh, uncrossed
    quotes only the date can be judged (an old mark is never used to send an order)."""
    today, mark = _ny(now), None
    long_q, short_q = got.get(u.long_symbol), got.get(u.short_symbol)
    if not _bad_legs(cfg, long_q, short_q, now):
        mark = qmod.net_quote(long_q, short_q, Decimal(str(u.width)), u.net_side).mark
    return spread_order._due(dataclasses.replace(u, last_mark=mark), today), mark


def _skip(ledger, cfg, a, res, unit, code, detail, now):
    row = {"unit": unit.key, "outcome": "skipped", "code": code, "detail": detail}
    res["skipped"].append(row)
    res["reasons"].append(f"due_left: {unit.key} is due and was not closed: {code}")
    res["codes"].append("due_left")
    if not a.dry:
        _note(ledger, "guard_close_skipped", {"broker": cfg.broker, "source": SOURCE, "unit": unit.key,
                                              "code": code, "detail": detail, "exit_by": unit.exit_by,
                                              "at": _stamp(now)}, a.ledger)


def _close_due(a, d, env, cfg, ledger, now, res):
    state = pot.from_ledger(a.ledger, cfg, now)
    if not state.ok:
        res["reasons"].append(f"ledger_unreadable: the pot's ledger cannot be read ({state.reason}); nothing closed")
        res["codes"].append("ledger_unreadable")
        return
    for u in state.units:
        got, err = {}, None
        try:
            got = d.leg_quotes([u.long_symbol, u.short_symbol], now)
            if not isinstance(got, dict):
                raise TypeError("quotes")
        except Exception as e:
            got, err = {}, type(e).__name__
        why, mark = _due_now(cfg, u, got, now)
        if not why:
            if mark is None:
                res["warnings"].append(f"{u.key}: no fresh quotes, so its target and stop were not checked")
            continue
        res["due"].append(u.key)
        if err:
            _skip(ledger, cfg, a, res, u, "no_quotes", {"error_type": err}, now)
            continue
        price, code, detail = close_price(cfg, u.net_side, u.width, got.get(u.long_symbol), got.get(u.short_symbol), now)
        if price is None:
            _skip(ledger, cfg, a, res, u, code, detail, now)
            continue
        reason = "guard: " + "; ".join(
            {"exit_by": f"exit_by {u.exit_by} reached on {_ny(now).isoformat()}",
             "target": f"the mark {_plain(mark)} reached target_net {u.target_net}" if mark is not None else "",
             "stop": f"the mark {_plain(mark)} reached stop_net {u.stop_net}" if mark is not None else ""}[k]
            for k in why)
        argv = ["--ledger", a.ledger, "close", "--unit", u.key, "--limit-net", _plain(price), "--reason", reason,
                "--source", "guard"]
        if a.dry:
            argv.append("--dry")
        out, rc = _call(d, env, argv)
        codes = (out or {}).get("codes") or []
        if "close_pending" in codes and not a.dry:
            out, rc = _retry_after_cancel(d, env, cfg, ledger, a, u, argv, out, now, res)
            codes = (out or {}).get("codes") or []
        outcome = (out or {}).get("outcome") or "failed"
        row = {"unit": u.key, "price": _plain(price), "price_basis": detail, "qty": u.qty, "outcome": outcome,
               "client_order_id": (out or {}).get("client_order_id"), "codes": codes,
               "reasons": (out or {}).get("reasons") or []}
        if outcome in ("filled", "dry_run"):
            res["closed" if outcome == "filled" else "would_close"].append(row)
            if outcome == "filled":
                res["sent"] = True
        elif outcome in ("pending", "partial", "unknown", "not_filled"):
            res["sent"] = True if outcome != "not_filled" else res["sent"]
            res["pending"].append(row)
            res["reasons"].append(f"due_left: the close of {u.key} is {outcome}: {(out or {}).get('note', '')}".strip())
            res["codes"].append("due_left")
        else:
            res["skipped"].append(row)
            res["reasons"].append(f"due_left: {u.key} is due and the close was refused: {codes or outcome}")
            res["codes"].append("due_left")
            if not a.dry:
                _note(ledger, "guard_close_skipped", {"broker": cfg.broker, "source": SOURCE, "unit": u.key,
                                                      "code": (codes[0] if codes else outcome), "detail": row,
                                                      "exit_by": u.exit_by, "at": _stamp(now)}, a.ledger)


def _retry_after_cancel(d, env, cfg, ledger, a, u, argv, out, now, res):
    """An earlier close order of the unit is still open. Cancel it by id if it filled nothing, then close once more."""
    open_orders = _open_close_orders(_pot_records(ledger, cfg), u.key)
    cancelled = []
    for cid, _qty, filled in open_orders:
        if filled > 0:
            return out, 1                      # part filled: left to the session and the owner
        c, _rc = _call(d, env, ["--ledger", a.ledger, "cancel", "--client-order-id", cid])
        cancelled.append({"client_order_id": cid, "outcome": (c or {}).get("outcome")})
        if (c or {}).get("outcome") != "cancelled":
            res["cancels"].extend(cancelled)
            return out, 1
    res["cancels"].extend(cancelled)
    return _call(d, env, argv)


# ---- the run -------------------------------------------------------------------------------------------------------------

def _guard(a, d, env):
    now = d.now()
    res = {"command": "guard", "dry": bool(a.dry), "fetched_at": _stamp(now), "outcome": None, "sent": False,
           "due": [], "closed": [], "would_close": [], "pending": [], "skipped": [], "cancels": [],
           "activities": None, "refresh": [], "warnings": [], "reasons": [], "codes": []}
    try:
        cfg = sconfig.load(d.config_path)
        governor.load_limits(d.limits_path)
    except (sconfig.SpreadConfigError, governor.LimitsError, OSError) as e:
        res.update(outcome="failed", reasons=[f"config_unreadable: {type(e).__name__}: {e}"[:300]],
                   codes=["config_unreadable"])
        return res, 1
    t = now.astimezone(NY).time().replace(microsecond=0)
    res["now_ny"] = now.astimezone(NY).isoformat(timespec="seconds")
    res["guard_from"] = f"{cfg.guard_from:%H:%M}"
    market, merr = None, None
    try:
        market = d.market(now)
        if not isinstance(market, dict):
            raise TypeError("market")
    except Exception as e:
        merr = type(e).__name__
    if market is None:
        res.update(outcome="failed", reasons=[f"market_unreadable: the market clock could not be read ({merr}); "
                                              "nothing done"], codes=["market_unreadable"])
        return res, 1
    in_window = (market.get("date") == _ny(now).isoformat() and bool(market.get("market_day"))
                 and bool(market.get("is_open")) and t >= cfg.guard_from)
    if not in_window:
        if a.dry:
            res["time_gate_ignored"] = "dry run: the guard window is not waited for"
        elif t < cfg.guard_from and market.get("market_day") and market.get("date") == _ny(now).isoformat():
            res.update(outcome="too_early", note=f"the guard acts from {cfg.guard_from:%H:%M} New York to the close: "
                                                 "nothing was read or written")
            return res, 0
        else:
            res.update(outcome="not_in_window", note="not a market day, or the market is closed: nothing was read or "
                                                     "written")
            return res, 0
    ledger = Ledger(a.ledger)
    ok, bad = ledger.verify()
    if not ok:
        res.update(outcome="failed", reasons=[f"ledger_unreadable: the pot's ledger fails its hash check at seq {bad}; "
                                              "nothing was sent"], codes=["ledger_unreadable"])
        return res, 1
    if not a.dry:
        res["refresh"].append(_refresh(d, env, a.ledger))
    _activities(a, d, cfg, ledger, now, res)
    _close_due(a, d, env, cfg, ledger, now, res)
    if res["sent"] and not a.dry:
        res["refresh"].append(_refresh(d, env, a.ledger))
    for r in res["refresh"]:
        if not r["ok"]:
            res["reasons"].append("refresh_failed: " + (r.get("loud") or r.get("error_type") or "refresh did not "
                                                         "finish cleanly") + " (see the refresh result)")
            res["codes"].append("refresh_failed")
    res["outcome"] = "dry_run" if a.dry else "ran"
    body = {"broker": cfg.broker, "source": SOURCE, "date": _ny(now).isoformat(), "at": _stamp(now),
            "due": res["due"], "closed": res["closed"], "would_close": res["would_close"], "pending": res["pending"],
            "skipped": res["skipped"], "cancels": res["cancels"],
            "assignments": [n["activity"] | {"unit": n["unit"]} for n in (res["activities"] or {}).get("new", [])],
            "activities_read": bool((res["activities"] or {}).get("read")),
            "refresh": res["refresh"], "warnings": res["warnings"], "codes": sorted(set(res["codes"])),
            "outcome": "ok" if not res["codes"] else "needs_owner"}
    res["record_written"] = _note(ledger, "dry_run" if a.dry else "guard_run",
                                  {**body, "command": "guard"} if a.dry else body, a.ledger)
    res["codes"] = sorted(set(res["codes"]), key=res["codes"].index)
    return res, 1 if res["codes"] else 0


# ---- main ------------------------------------------------------------------------------------------------------------

@calllog.logged("spread_guard", subdir="guard")
def main(argv=None, env=None, out=None, deps=None):
    out = sys.stdout if out is None else out
    try:
        a = _parser().parse_args(argv)
        env = os.environ if env is None else env
        d = _fill_deps(deps or Deps(), env)
        result, code = _guard(a, d, env)
    except UsageError as e:
        result, code = {"error": str(e)}, 2
    except Exception as e:     # a client's message may echo request details: the type only
        result, code = {"error": "unexpected error", "error_type": type(e).__name__}, 2
    print(json.dumps(result, allow_nan=False, default=str), file=out)
    return code


if __name__ == "__main__":
    sys.exit(main())
