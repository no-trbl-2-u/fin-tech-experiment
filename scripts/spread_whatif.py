"""What could have been: the options spread pot's path at other limit numbers (spec 43, chunk 43.14, A14, ADR-0069
item 12, D?osp-whatif).

  python3 scripts/spread_whatif.py [--ledger PATH] [--config PATH] [--limits PATH] [--grid] [--json]

HYPOTHETICAL ARITHMETIC ON THE LEDGER. It reads the pot's ledger file and two config files and nothing else: no
network, no broker, no key, no clock but the one it is given. It writes nothing, changes no limit and feeds no gate,
rule, count, report figure or latch. Every line it prints says so.

What it replays. The ledger holds two kinds of trade idea: the spreads the pot really opened (a `decision`, its
`order` and `fill`s, its later close fills and the daily marks) and the shadow units, decisions that `open` refused
only for a limit (a `shadow_open` note, marked each day in the marks note's `shadow` part until the shadow unit ended
by its exit date). For each set of limit numbers the script runs the pot again over those ideas in the order they were
decided, using the pot's own `compute` (engine/spreadtrade/pot.py) on a made-up ledger, so cash, equity, the day's
loss, the de-risk and halt latches and the three rooms are the pot's, not a copy:

  - the contracts are sized again by the three rooms at the set's numbers (decision.size_spread), against the made-up
    pot's own equity, open risk and free cash, halved under that pot's de-risk latch;
  - an idea is skipped when that pot is halted or past its day stop, already holds or has pending the same unit, or
    no whole contract fits (a skip is counted by reason, never hidden);
  - an opened idea takes the real entry fills (price and time) and the real close fills of a real unit, scaled to
    the new contracts, or, for a shadow unit, the price its decision would have been sent at (its limit_net) and its
    closing mark; every day's value is the recorded mark. Fees scale with the contracts.

What the numbers are. The sets are the spec's design item 14: 2.5, 5 and 10 percent a spread; 50, 75 and 90 percent
in open spreads; 3, 6 and 10 percent day stop. By default each dial moves alone with the other two at the real
numbers (the config file's); --grid runs all 27 combinations. The real numbers are always the first line, and the
script checks that the replay at the real numbers gives the real pot's equity and cash to the cent on every day
(`matches_real`); a miss is printed loud. Limits of the method: it picks the same spreads the session picked, it
cannot know what the session would have picked with other numbers, a shadow unit is assumed to fill at its limit and
close at its mark, a real order that never filled is left out, and the order count limit is not replayed.

Exit codes: 0 printed; 1 the ledger or a config could not be read or fails verification; 2 a usage error.
"""
import argparse
import dataclasses
import itertools
import json
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from decimal import ROUND_FLOOR, Decimal
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import governor, safety  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.spreadtrade import calllog  # noqa: E402
from engine.spreadtrade import config as sconfig  # noqa: E402
from engine.spreadtrade import decision as dec  # noqa: E402
from engine.spreadtrade import pot  # noqa: E402

UTC = timezone.utc
NY = ZoneInfo("America/New_York")
DEFAULT_LEDGER = ROOT / "data" / "spreadtrade" / "ledger.jsonl"
LIMITS_PATH = ROOT / "config" / "limits.yaml"
SPREAD_PCTS = (2.5, 5, 10)          # percent of equity a spread may lose
OPEN_PCTS = (50, 75, 90)            # percent of equity all open spreads may lose together
DAY_STOP_PCTS = (3, 6, 10)          # percent of equity lost in a day that stops new spreads
BANNER = "HYPOTHETICAL"
ZERO, ONE, HALF = Decimal(0), Decimal(1), Decimal("0.5")


class UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"usage: {message}")


# ---- the sets of limit numbers ----------------------------------------------------------------------------------------

@dataclass(frozen=True)
class LimitSet:
    spread_pct: float
    open_pct: float
    stop_pct: float
    real: bool = False

    @property
    def label(self):
        return f"{self.spread_pct:g}% a spread, {self.open_pct:g}% open, {self.stop_pct:g}% day stop"

    def apply(self, cfg):
        return dataclasses.replace(cfg, spread_max_loss_pct=float(self.spread_pct),
                                   spread_open_risk_pct=float(self.open_pct), daily_loss_stop_pct=float(self.stop_pct))


def limit_sets(cfg, grid=False):
    """The real numbers first, then each other set: one dial moved at a time (default) or every combination."""
    rs, ro, rd = cfg.spread_max_loss_pct, cfg.spread_open_risk_pct, cfg.daily_loss_stop_pct
    out = [LimitSet(rs, ro, rd, real=True)]
    if grid:
        combos = itertools.product(SPREAD_PCTS, OPEN_PCTS, DAY_STOP_PCTS)
    else:
        combos = ([(v, ro, rd) for v in SPREAD_PCTS] + [(rs, v, rd) for v in OPEN_PCTS]
                  + [(rs, ro, v) for v in DAY_STOP_PCTS])
    seen = {(rs, ro, rd)}
    for s, o, d in combos:
        if (s, o, d) in seen:
            continue
        seen.add((s, o, d))
        out.append(LimitSet(s, o, d))
    return out


# ---- reading the ledger -------------------------------------------------------------------------------------------------

def _t(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(UTC)


def _stamp(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _dec(x):
    return x if isinstance(x, Decimal) else Decimal(str(x))


def _ny_day(t):
    return t.astimezone(NY).date()


@dataclass
class Cand:
    """One trade idea: a real unit or a shadow unit."""
    cid: str                      # a made-up id, unique to the idea; never an order id
    source: str                   # "real" | "shadow"
    key: str
    t_open: datetime              # when it was decided
    seq: int                      # the ledger position of that moment
    order: dict                   # the order payload (real) or the shadow_open payload (shadow)
    per_contract_loss: Decimal    # the most one contract can lose at the price it was sent at
    order_qty: int = 0            # real: contracts ordered
    seq_order: int = 0            # the ledger position of the order (real) or the shadow note
    opens: list = field(default_factory=list)      # (t, seq, qty, net_price, long_price, short_price, fee, filled_at)
    closes: list = field(default_factory=list)     # the same
    finals: list = field(default_factory=list)     # (t, seq, status)
    refused: bool = False
    seq_end: float = float("inf")
    last_value: Decimal = None
    marks: dict = field(default_factory=dict)      # marks-note index -> entry

    @property
    def filled(self):
        return sum(o[2] for o in self.opens)

    @property
    def closed(self):
        return sum(c[2] for c in self.closes)


@dataclass
class Feed:
    cands: list
    marks: list                   # (t, seq, payload) of each marks note
    through: list                 # (t, seq, kind, payload): owner latch clears and assignment notes, as recorded
    dates: list                   # every New York date with a fill, a marks note or a shadow_open in the ledger


def read_feed(records, cfg):
    """Pull the trade ideas, the marks and the pass-through notes out of `records` (dicts with seq, ts_utc, kind,
    payload). Reads the pot's records only (payload broker == cfg.broker)."""
    cands, by_cid, real_by_key, shadows = [], {}, {}, []
    decided, marks, through, days = {}, [], [], set()
    n = 0
    for r in records:
        p, kind = r.get("payload"), r.get("kind")
        if not isinstance(p, dict):
            continue
        t, seq = _t(r["ts_utc"]), int(r.get("seq", 0))
        msg = p.get("msg") if kind == "note" else None
        if kind == "note" and p.get("latch") == safety.HALT and p.get("broker", cfg.broker) == cfg.broker:
            if msg == safety.LATCH_CLEARED_NOTE:         # the owner's clear is replayed; a set is derived, not copied
                through.append((t, seq, kind, p))
            continue
        if p.get("broker") != cfg.broker:
            continue
        cid = p.get("client_order_id")
        if kind == "decision" and cid:
            decided[cid] = (t, seq)
        elif kind == "order" and p.get("intent") == "open":
            n += 1
            qty = int(_dec(p["qty"]))
            per = _dec(p["max_loss_usd"]) / qty
            t0, s0 = decided.get(cid, (t, seq))
            c = Cand(cid=f"wi-r{n}", source="real", key=p["unit"], t_open=t0, seq=s0, order=p,
                     per_contract_loss=per, order_qty=qty, seq_order=seq)
            cands.append(c)
            by_cid[cid] = c
            real_by_key.setdefault(c.key, []).append(c)
        elif kind == "fill":
            fee = _dec(p.get("fees_usd", 0))
            row = (t, seq, int(_dec(p["qty"])), _dec(p["net_price"]), p.get("long_price"), p.get("short_price"), fee,
                   p.get("filled_at"))
            days.add(_ny_day(t))
            if p.get("intent") == "open":
                c = by_cid.get(cid)
                if c is not None:
                    c.opens.append(row)
            else:
                for c in real_by_key.get(p.get("unit"), []):
                    if c.opens and c.closed < c.filled:
                        c.closes.append(row)
                        if c.closed >= c.filled:
                            c.seq_end = seq
                        break
        elif kind == "refusal" and cid in by_cid:
            by_cid[cid].refused = True
        elif kind == "note" and msg == "order_final" and cid in by_cid:
            by_cid[cid].finals.append((t, seq, p.get("status")))
        elif kind == "note" and msg == "assignment_seen":
            through.append((t, seq, kind, p))
        elif kind == "note" and msg == "shadow_open":
            n += 1
            per = _dec(p["max_loss_per_contract"])
            c = Cand(cid=f"wi-s{n}", source="shadow", key=p["unit"], t_open=t, seq=seq, order=p,
                     per_contract_loss=per, seq_order=seq)
            cands.append(c)
            shadows.append(c)
            days.add(_ny_day(t))
        elif kind == "note" and msg == "marks" and isinstance(p.get("units"), dict):
            i = len(marks)
            marks.append((t, seq, p))
            days.add(_ny_day(t))
            for key, e in p["units"].items():
                for c in cands:
                    if c.source == "real" and c.key == key and c.filled and c.seq_order < seq <= c.seq_end:
                        c.marks[i] = e
            sh = p.get("shadow")
            if isinstance(sh, dict):
                for key, e in sh.items():
                    if not isinstance(e, dict):
                        continue
                    live = [c for c in shadows if c.key == key and c.seq < seq <= c.seq_end]
                    if not live:
                        continue
                    c = live[-1]
                    c.marks[i] = e
                    if e.get("value") is not None:
                        c.last_value = _dec(e["value"])
                    if e.get("ended"):
                        price = c.last_value if c.last_value is not None else _dec(c.order["entry_net"])
                        c.opens.append((c.t_open, c.seq, 1, _dec(c.order["entry_net"]), None, None, ZERO, None))
                        c.closes.append((t, seq, 1, price, None, None, ZERO, None))
                        c.seq_end = seq
    keep = [c for c in cands if (c.source == "real" and c.filled > 0 and not c.refused) or c.source == "shadow"]
    for c in keep:
        if c.source == "shadow" and not c.opens:           # still open: the entry is its decision's price
            c.opens.append((c.t_open, c.seq, 1, _dec(c.order["entry_net"]), None, None, ZERO, None))
    return Feed(cands=keep, marks=marks, through=through, dates=sorted(days))


# ---- replaying the pot ---------------------------------------------------------------------------------------------------

def _alloc(total, cum_fractions):
    """Split `total` whole contracts over steps whose cumulative fractions are given: floor(total x cum + 1/2) at each
    step, the last step (cum 1) taking the rest."""
    out, done = [], 0
    for f in cum_fractions:
        upto = total if f >= ONE else int((total * f + HALF).to_integral_value(rounding=ROUND_FLOOR))
        out.append(max(0, upto - done))
        done = max(done, upto)
    return out


def _rec(t, seq, kind, payload):
    return {"ts_utc": t.astimezone(UTC).isoformat(), "kind": kind, "payload": payload, "_k": (t, seq)}


def _base_records(feed, cfg):
    """The records that do not depend on the limit numbers: the marks (each idea's entry under its own made-up id)
    and the owner's latch clears and assignments."""
    base = []
    for i, (t, seq, p) in enumerate(feed.marks):
        units = {c.cid: e for c in feed.cands for j, e in c.marks.items() if j == i}
        base.append(_rec(t, seq, "note", {"msg": "marks", "broker": cfg.broker, "at": p.get("at") or _stamp(t),
                                          "units": units}))
    for t, seq, kind, p in feed.through:
        base.append(_rec(t, seq, kind, dict(p)))
    return base


def _idea_records(c, qty, cfg):
    """The made-up order, fills and closes of idea `c` at `qty` contracts ordered. Returns [] when it would fill
    nothing."""
    filled_total = c.filled
    ratio = _dec(filled_total) / _dec(c.order_qty) if c.source == "real" else ONE
    alt_filled = int((_dec(qty) * ratio + HALF).to_integral_value(rounding=ROUND_FLOOR)) if c.source == "real" else qty
    if alt_filled <= 0:
        return []
    o = c.order
    side = o["net_side"]
    common = {"broker": cfg.broker, "unit": c.cid, "underlying": o["underlying"], "expiry": o["expiry"],
              "right": o["right"], "long_symbol": o["long_symbol"], "short_symbol": o["short_symbol"],
              "long_strike": o["long_strike"], "short_strike": o["short_strike"], "net_side": side}
    t0, s0 = c.t_open, c.seq
    out = [_rec(t0, s0, "order", {**common, "client_order_id": c.cid, "intent": "open", "qty": qty,
                                  "limit_net": o.get("limit_net"), "order_class": "mleg",
                                  "max_loss_usd": float(qty * c.per_contract_loss), "target_net": o.get("target_net"),
                                  "stop_net": o.get("stop_net"), "exit_by": o.get("exit_by")})]
    cum, run = [], 0
    for row in c.opens:
        run += row[2]
        cum.append(_dec(run) / _dec(filled_total))
    for row, q in zip(c.opens, _alloc(alt_filled, cum)):
        if q <= 0:
            continue
        t, seq, rq, px, lp, sp, fee, at = row
        out.append(_rec(t, seq + 0.1, "fill", {
            **common, "client_order_id": c.cid, "intent": "open", "qty": q, "net_price": float(px),
            "long_price": float(lp if lp is not None else px), "short_price": float(sp if sp is not None else 0),
            "fees_usd": float(fee / rq * q), "filled_at": at or _stamp(t)}))
    for t, seq, st in c.finals:
        out.append(_rec(t, seq, "note", {"msg": "order_final", "broker": cfg.broker, "client_order_id": c.cid,
                                         "status": st}))
    cum, run = [], 0
    for row in c.closes:
        run += row[2]
        cum.append(_dec(run) / _dec(filled_total) if c.source == "real" else ONE)
    for i, (row, q) in enumerate(zip(c.closes, _alloc(alt_filled, cum))):
        if q <= 0:
            continue
        t, seq, rq, px, lp, sp, fee, at = row
        close_id = f"{c.cid}-x{i}"
        base = {**common, "intent": "close", "client_order_id": close_id}
        out.append(_rec(t, seq + 0.05, "order", {**base, "qty": q, "limit_net": float(px), "order_class": "mleg",
                                                 "max_loss_usd": 0}))
        out.append(_rec(t, seq + 0.1, "fill", {**base, "qty": q, "net_price": float(px),
                                               "long_price": float(lp if lp is not None else px),
                                               "short_price": float(sp if sp is not None else 0),
                                               "fees_usd": float(fee / rq * q), "filled_at": at or _stamp(t)}))
    return out


def _ordered(recs):
    return [{k: v for k, v in r.items() if k != "_k"} for r in sorted(recs, key=lambda r: r["_k"])]


def _day_end(day, now):
    end = datetime.combine(day + timedelta(days=1), time(0), NY).astimezone(UTC) - timedelta(microseconds=1)
    return min(end, now)


def path_of(records, cfg, limits, dates, now):
    """[(date, equity)] at the end of each of `dates` (not after `now`), by the pot's own compute."""
    out = []
    for day in dates:
        if _day_end(day, now) < datetime.combine(day, time(0), NY).astimezone(UTC):
            continue                                  # the day has not begun at `now`
        s = pot.compute(records, cfg, _day_end(day, now), limits=limits)
        out.append((day, s.equity))
    return out


def simulate(feed, cfg, limits, lset, now, dates):
    """The pot at one set of limit numbers. Returns a dict (equity, cash, path, counts, skips)."""
    alt = lset.apply(cfg)
    recs = _base_records(feed, cfg)
    skips, opened, held_keys = {}, [], {}
    for c in sorted(feed.cands, key=lambda c: (c.t_open, c.seq)):
        state = pot.compute(_ordered(recs), alt, c.t_open, limits=limits)
        busy = {x.key for x in state.units} | {x.unit for x in state.pending}
        if any(held_keys.get(k) == c.key for k in busy):
            reason = "already_held"
        elif state.halt_latched:
            reason = "halt"
        elif state.stop_today:
            reason = "day_stop"
        else:
            f = governor.drawdown_limits(limits)["derisk_exposure_factor"] if state.derisk else 1
            qty = dec.size_spread(SimpleNamespace(max_loss_per_contract=c.per_contract_loss), state.equity,
                                  state.open_spread_risk_usd, state.free_cash, alt, float(f))
            reason = None if qty > 0 else "no_room"
        if reason:
            skips[reason] = skips.get(reason, 0) + 1
            continue
        made = _idea_records(c, qty, alt)
        if not made:
            skips["no_fill"] = skips.get("no_fill", 0) + 1
            continue
        recs.extend(made)
        held_keys[c.cid] = c.key
        opened.append((c, qty))
    final = pot.compute(_ordered(recs), alt, now, limits=limits)
    records = _ordered(recs)
    path = path_of(records, alt, limits, dates, now)
    peak, worst = Decimal(str(cfg.pot_usd)), 0.0
    for e in [e for _, e in path] + [final.equity]:
        peak = max(peak, e)
        worst = max(worst, float((peak - e) / peak * 100)) if peak > 0 else worst
    return {"label": lset.label, "real": lset.real, "spread_pct": lset.spread_pct, "open_pct": lset.open_pct,
            "stop_pct": lset.stop_pct, "equity": final.equity, "cash": final.cash, "path": path, "peak": peak,
            "max_drawdown_pct": worst,
            "opened": len(opened), "opened_real": sum(1 for c, _ in opened if c.source == "real"),
            "opened_shadow": sum(1 for c, _ in opened if c.source == "shadow"),
            "contracts": sum(q for _, q in opened), "skipped": dict(sorted(skips.items())),
            "halted": final.halt_latched, "derisk": final.derisk, "open_units": len(final.units)}


def run(records, cfg, limits, now, grid=False):
    """The whole report as a dict, from `records` (the ledger's records as dicts)."""
    feed = read_feed(records, cfg)
    real = pot.compute(records, cfg, now, limits=limits)
    real_path = path_of(records, cfg, limits, feed.dates, now)
    sets = []
    for s in limit_sets(cfg, grid):
        r = simulate(feed, cfg, limits, s, now, feed.dates)
        if s.real:
            same_days = [(a[0], a[1]) for a in r["path"]] == [(a[0], a[1]) for a in real_path]
            r["matches_real"] = bool(same_days and r["equity"] == real.equity and r["cash"] == real.cash)
        sets.append(r)
    for r in sets:
        r["vs_real_usd"] = r["equity"] - real.equity
    return {"hypothetical": True, "as_of": _stamp(now), "pot_usd": Decimal(str(cfg.pot_usd)),
            "real": {"equity": real.equity, "cash": real.cash, "peak": real.peak, "path": real_path,
                     "open_units": len(real.units), "ok": real.ok},
            "ideas": {"real": sum(1 for c in feed.cands if c.source == "real"),
                      "shadow": sum(1 for c in feed.cands if c.source == "shadow")},
            "sets": sets}


# ---- printing ---------------------------------------------------------------------------------------------------------------

def _m(x):
    return f"${_dec(x):,.2f}"


def _signed(x):
    x = _dec(x)
    return f"{'+' if x >= 0 else '-'}${abs(x):,.2f}"


def render(rep, grid=False):
    """The report as text. Every line starts with HYPOTHETICAL, except the one line of the real pot (REAL), which is
    there to read the rest against."""
    L = []
    h = f"{BANNER} |"
    L.append(f"{h} what could have been at other limit numbers: arithmetic on the ledger as of {rep['as_of']}; it "
             "changes no limit and no decision and feeds no gate, rule or count")
    L.append(f"{h} ideas replayed: {rep['ideas']['real']} spreads the pot really opened and {rep['ideas']['shadow']} "
             "shadow units (decisions refused only for a limit)")
    L.append(f"REAL (not hypothetical) | the real pot: equity {_m(rep['real']['equity'])}, cash "
             f"{_m(rep['real']['cash'])}, {rep['real']['open_units']} open units")
    for s in rep["sets"]:
        tag = "real numbers" if s["real"] else "other numbers"
        skip = ", ".join(f"{k} {v}" for k, v in s["skipped"].items()) or "none"
        line = (f"{h} {tag}: {s['label']}: equity {_m(s['equity'])} ({_signed(s['equity'] - rep['pot_usd'])} on the "
                f"pot, {_signed(s['vs_real_usd'])} against the real pot), max drawdown {s['max_drawdown_pct']:.1f}%, "
                f"opened {s['opened']} ({s['opened_real']} real, {s['opened_shadow']} shadow, {s['contracts']} "
                f"contracts), skipped: {skip}")
        if s["halted"]:
            line += ", HALTED at the end"
        L.append(line)
        if s["real"]:
            L.append(f"{h} replay at the real numbers matches the real pot to the cent: "
                     + ("yes" if s.get("matches_real") else "NO: do not trust this report"))
    if not grid and rep["sets"]:
        cols = [("real pot", rep["real"]["path"])] + [(f"{s['spread_pct']:g}/{s['open_pct']:g}/{s['stop_pct']:g}",
                                                       s["path"]) for s in rep["sets"]]
        days = sorted({d for _, p in cols for d, _ in p})
        L.append(f"{h} end-of-day equity by date (columns: a spread % / open spreads % / day stop %; first column is "
                 "the real pot, the rest hypothetical)")
        L.append(h + " " + "date".ljust(11) + "".join(n.rjust(16) for n, _ in cols))
        for d in days:
            row = "".join(_pad({a: b for a, b in p}.get(d)) for _, p in cols)
            L.append(h + " " + d.isoformat().ljust(11) + row)
    elif grid:
        L.append(f"{h} paths by day are in the --json output")
    return "\n".join(L)


def _pad(x):
    return (f"{_dec(x):,.2f}" if x is not None else "-").rjust(16)


def _jsonable(x):
    if isinstance(x, Decimal):
        return str(x)
    if isinstance(x, (date, datetime)):
        return x.isoformat()
    if isinstance(x, dict):
        return {k: _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    return x


# ---- main ---------------------------------------------------------------------------------------------------------------------

def _parser():
    ap = _Parser(prog="spread_whatif.py", description=__doc__.split("\n")[0])
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER), help="the pot's ledger file (read only)")
    ap.add_argument("--config", default=str(sconfig.CONFIG_PATH), help="the pot's config file (read only)")
    ap.add_argument("--limits", default=str(LIMITS_PATH), help="the shared limits file (read only)")
    ap.add_argument("--grid", action="store_true", help="every combination of the three dials, not one at a time")
    ap.add_argument("--json", action="store_true", help="the report as JSON")
    ap.add_argument("--now", default=None, help="the instant to replay to, ISO 8601 with a zone; default the clock")
    return ap


@calllog.logged("spread_whatif")
def main(argv=None, out=None, now=None):
    out = sys.stdout if out is None else out
    try:
        a = _parser().parse_args(argv)
    except UsageError as e:
        print(json.dumps({"error": str(e)}), file=out)
        return 2
    try:
        cfg = sconfig.load(a.config)
        limits = governor.load_limits(a.limits)
        at = _t(a.now) if a.now else (now or datetime.now(UTC))
        if not Path(a.ledger).exists():
            records = []
        else:
            led = Ledger(a.ledger)
            ok, bad = led.verify()
            if not ok:
                raise ValueError(f"ledger failed verification at seq {bad}")
            records = list(led)
        rep = run(records, cfg, limits, at, a.grid)
    except Exception as e:
        print(json.dumps({"hypothetical": True, "error": f"{type(e).__name__}: {e}"[:300]}), file=out)
        return 1
    print(json.dumps(_jsonable(rep), allow_nan=False) if a.json else render(rep, a.grid), file=out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
