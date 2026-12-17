"""The runner of the options spread past-data test (plan 44, chunk 44.10, A10; Design items 5 to 12).

`replay` drives `engine.broker.SimBroker.submit_spread` over daily bars with the written rule (`engine.spreadtest.rule`) and
returns one run: a daily equity curve, the spreads it opened, what it skipped. `run_experiment` is the one real run: it checks
every refusal first, writes each attempt to the list BEFORE its version runs, replays each version at 1x and 2x costs and
the limits table, scores it (`engine.spreadtest.score`), writes the report and the table, and writes the guard file last.

Nothing here reads a data file except `load_bars` (the raw bars of `data/options/raw/`, through the tuning loader that cuts at
2024-12-02) and `load_pot`/`load_options` (config files). `replay` and `run_experiment` take their bars as arguments, so a
test injects made-up bars and a temp results folder. It writes only under the results folder it is given, which must end in
`results/spreadtest`. It places no order: the broker is the simulator.

Isolation: this module imports none of `engine.spreadtrade`, `engine.cryptotrade` or `engine.daytrade`. The pot's numbers
(5% a spread, 75% in open spreads, 10% day stop, $2,000) are read from `config/options_spread.yaml` as text, and handed to
the governor in memory; `config/limits.yaml` is read and never written.

Day by day, for the window (the first date every ETF has `min_closes` closes, to the last bar):
  1. begin the session of each ETF that has a bar; fill yesterday's decisions at this open (exits first, then opens);
  2. mark the closes; the pot's equity at the close is the curve's point;
  3. decide for tomorrow: the exits due (any day) and, on the last session of the week, one spread an ETF with none open.
A spread's contracts are the most whole contracts whose most possible loss fits three rooms: 5% of equity, 75% of equity less
the open risk, and free cash, the first two halved under de-risk. A new spread whose expiry falls after the last bar is not
opened (it could not settle inside the window). Engineering readings the spec leaves open are marked "reading" below.
"""
import copy
import json
import math
import os
from collections import Counter
from datetime import date
from decimal import ROUND_FLOOR, Decimal
from pathlib import Path

import yaml

from engine import data as engine_data
from engine import governor, holdout, safety
from engine import options as opt
from engine.broker import Rejection, SimBroker, SpreadFill, SpreadOrder
from engine.ledger import Ledger
from engine.spreadtest import attempts, rule, score

RUN = attempts.RUN
ETFS = ("SPY", "QQQ", "IWM")
POT_CONFIG = Path("config") / "options_spread.yaml"      # the pot's numbers: read as text, never imported
GUARD_NAME = f"run-{RUN}.done"
REPORT_NAME = f"report-{RUN}.json"
TABLE_NAME = f"limits-table-{RUN}.json"
ATTEMPTS_NAME = "attempts.jsonl"
FINAL_NAMES = (REPORT_NAME, TABLE_NAME, GUARD_NAME)
POT_KEYS = ("pot_usd", "spread_max_loss_pct", "spread_open_risk_pct", "daily_loss_stop_pct")
LIMIT_DIALS = {"spread_max_loss_pct": (2.5, 5, 10), "spread_open_risk_pct": (50, 75, 90),
               "daily_loss_stop_pct": (3, 6, 10)}
ZERO_COSTS = {"half_spread_bps": 0.0, "slippage_bps": 0.0, "commission_usd": 0.0, "short_term_tax_rate": 0.0}
COST_KEYS = ("leg_half_width_usd", "leg_half_width_frac")
MODEL_PRICED = "model-priced, not evidence"
MAX_RETRIES = 3                  # reading: a refused size is tried this many contracts smaller, then the open is skipped


class RunRefused(ValueError):
    """A run this module refuses to start. Nothing is written."""


# ---- config and bars --------------------------------------------------------------------------------------------

def load_pot(path):
    """The pot's four numbers from a yaml file shaped like config/options_spread.yaml (read as text: never imported)."""
    try:
        with open(path, encoding="utf-8") as f:
            d = yaml.safe_load(f)
    except (OSError, yaml.YAMLError) as e:
        raise RunRefused(f"cannot read the pot's limits {path}: {e}") from None
    if not isinstance(d, dict):
        raise RunRefused(f"{path}: must be a mapping")
    out = {}
    for k in POT_KEYS:
        v = d.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
            raise RunRefused(f"{path}: {k} must be a positive number")
        out[k] = v
    for k in POT_KEYS[1:]:
        if out[k] > 100:
            raise RunRefused(f"{path}: {k} is a percentage, 100 at most")
    return out


def require_measured_costs(options_cfg):
    """The two measured cost numbers of the spread fill (`spread.leg_half_width_usd` and `.leg_half_width_frac`, chunk 44.6)
    must be in the options config, positive and finite. Without them the run is refused: its costs would be a guess."""
    sp = options_cfg.get("spread") if isinstance(options_cfg, dict) else None
    if not isinstance(sp, dict):
        raise RunRefused("config/options.yaml has no `spread` block: the measured leg half-widths (44.6) are absent")
    for k in COST_KEYS:
        v = sp.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
            raise RunRefused(f"config/options.yaml spread.{k} is absent or not a positive number: the cost is not measured")
    return {k: sp[k] for k in COST_KEYS}


def scaled_options(options_cfg, multiplier):
    """A copy of the options config with every cost multiplied by `multiplier` (reading: the fill half spread, both measured
    leg half-widths where there, and every fee line; the volatility numbers are not costs and stay)."""
    if isinstance(multiplier, bool) or not isinstance(multiplier, (int, float)) or not math.isfinite(multiplier) or multiplier <= 0:
        raise RunRefused("the cost multiplier must be a positive number")
    cfg = copy.deepcopy(options_cfg)
    cfg["half_spread"] = cfg["half_spread"] * multiplier
    cfg["fees"] = {k: v * multiplier for k, v in cfg["fees"].items()}
    if isinstance(cfg.get("spread"), dict):
        for k in COST_KEYS:
            if k in cfg["spread"]:
                cfg["spread"][k] = cfg["spread"][k] * multiplier
    return cfg


def build_limits(base_limits, pot, **override):
    """The governor's limits for the pot, in memory: the limits file's numbers with the pot's spread and day-stop numbers
    on top (`override` swaps any of the three for a limits-table row). The file itself is not touched."""
    lim = copy.deepcopy(base_limits)
    lim.pop("daily_loss_stop_usd", None)             # exactly one daily-stop key
    use = {**{k: pot[k] for k in POT_KEYS[1:]}, **override}
    lim["spread_max_loss_pct"] = use["spread_max_loss_pct"]
    lim["spread_open_risk_pct"] = use["spread_open_risk_pct"]
    lim["daily_loss_stop_pct"] = use["daily_loss_stop_pct"]
    return lim


def load_bars(folder, symbols=ETFS):
    """{symbol: bars} of `<folder>/<sym>_daily.csv`, raw only: each file's meta must say `adjustment: raw` and its last date
    must be on or before 2024-12-02. Loaded through the tuning loader, which cuts at the same date."""
    out = {}
    for sym in symbols:
        csv = Path(folder) / f"{sym.lower()}_daily.csv"
        try:
            with open(csv.with_name(f"{sym.lower()}_daily.meta.json"), encoding="utf-8") as f:
                meta = json.load(f)
        except (OSError, ValueError) as e:
            raise RunRefused(f"{sym}: no readable meta file beside {csv}: {e}") from None
        try:
            opt.require_unadjusted(meta)
        except opt.OptionsError as e:
            raise RunRefused(f"{sym}: {e}") from None
        last = meta.get("last_date")
        if not isinstance(last, str) or last > holdout.TUNING_END.isoformat():
            raise RunRefused(f"{sym}: the meta's last_date {last!r} is after {holdout.TUNING_END}")
        try:
            out[sym] = engine_data.load_tuning_bars(str(csv), symbol=sym)
        except engine_data.DataError as e:
            raise RunRefused(f"{sym}: {e}") from None
    return out


def _check_bars(bars):
    if not isinstance(bars, dict) or not bars:
        raise RunRefused("bars: must be a mapping of symbol to bars")
    for sym, seq in bars.items():
        if not seq:
            raise RunRefused(f"{sym}: no bars")
        prev = None
        for b in seq:
            if b.symbol != sym:
                raise RunRefused(f"{sym}: a bar of {b.symbol}")
            if b.date > holdout.TUNING_END:
                raise RunRefused(f"{sym}: a bar dated {b.date}, after the last tuning day {holdout.TUNING_END}")
            if prev is not None and b.date <= prev:
                raise RunRefused(f"{sym}: bars must ascend by date")
            prev = b.date


def window_of(bars, params):
    """(baseline, dates): the baseline is the first session on which every ETF has `params.min_closes` closes (the curve
    starts there with the pot); `dates` are the sessions after it. Raises RunRefused when there are too few."""
    cal = sorted({b.date for seq in bars.values() for b in seq})
    ready = max(seq[params.min_closes - 1].date for seq in bars.values() if len(seq) >= params.min_closes) \
        if all(len(seq) >= params.min_closes for seq in bars.values()) else None
    if ready is None:
        raise RunRefused(f"every ETF needs {params.min_closes} bars before the window can start")
    after = [d for d in cal if d > ready]
    if len(after) < 2:
        raise RunRefused("fewer than two sessions after the window's start")
    return ready, after


# ---- one replay -------------------------------------------------------------------------------------------------

def _reason_key(reasons):
    text = " ".join(reasons).lower()
    for needle, key in (("daily loss stop", "daily_stop"), ("halt", "halt"), ("permanent stop", "permanent_stop"),
                        ("free cash", "free_cash"), ("spread_max_loss_pct", "room_one_spread"),
                        ("spread_open_risk_pct", "room_open_risk"), ("net fill price", "net_outside_width"),
                        ("one tick", "under_one_tick"), ("no model price", "no_model_price"),
                        ("max_orders_per_day", "max_orders")):
        if needle in text:
            return key
    return "other"


def _contracts(loss_per_contract, equity, open_risk, free_cash, pot_limits, factor):
    """The most whole contracts whose most possible loss fits the three rooms, 0 when not even one fits (Decimal, so an exact
    fit counts, as plan 43's sizing does)."""
    d = lambda x: x if isinstance(x, Decimal) else Decimal(repr(float(x)))     # noqa: E731
    per, eq, f = d(loss_per_contract), d(equity), d(factor)
    if per <= 0 or eq <= 0 or f <= 0:
        return 0
    room = min(eq * d(pot_limits["spread_max_loss_pct"]) / 100 * f,
               eq * d(pot_limits["spread_open_risk_pct"]) / 100 * f - d(open_risk),
               d(free_cash))
    if room < per:
        return 0
    return int((room / per).to_integral_value(rounding=ROUND_FLOOR))


def rule_dict(params, pot, multiplier):
    """The `rule` of an attempt line: the version's dials, the pot's numbers and the cost multiplier."""
    return {"version": params.version, "kind": params.kind, "etfs": list(ETFS), "trend_days": params.trend_days,
            "target_days": params.target_days, "min_days": params.min_days, "max_days": params.max_days,
            "delta": params.delta, "gain_frac": params.gain_frac, "loss_frac": params.loss_frac,
            "exit_sessions": params.exit_sessions, "vol_window_days": params.vol_window_days,
            "pot_usd": pot["pot_usd"], "spread_max_loss_pct": pot["spread_max_loss_pct"],
            "spread_open_risk_pct": pot["spread_open_risk_pct"], "daily_loss_stop_pct": pot["daily_loss_stop_pct"],
            "cost_multiplier": multiplier}


def replay(version, bars, options_cfg, base_limits, pot, multiplier, ledger_path, **override):
    """One replay of version "C" or "D" at a cost multiplier. `bars` is {ETF: bars}, `pot` the pot's four numbers (`override`
    swaps one of the three limit numbers, for the limits table). The simulator's ledger is written at `ledger_path`. Returns
    a run dict for `engine.spreadtest.score`."""
    _check_bars(bars)
    params = rule.params_from_options(version, options_cfg)
    baseline, dates = window_of(bars, params)
    limits = build_limits(base_limits, pot, **override)
    use = {**pot, **override}
    ledger = Ledger(ledger_path)
    sf = safety.Safety(ledger, limits)
    broker = SimBroker(pot["pot_usd"], limits, ZERO_COSTS, ledger, safety=sf, options=scaled_options(options_cfg, multiplier))
    factor = governor.drawdown_limits(limits)["derisk_exposure_factor"]
    syms = tuple(bars)
    idx = {s: {b.date: i for i, b in enumerate(bars[s])} for s in syms}
    cal = sorted({b.date for s in syms for b in bars[s]})
    last = cal[-1]
    skips, opened, trades = Counter(), {}, []
    curve, halt_date = [], None
    pend_exits, pend_opens = [], []
    halt_file = safety.latch_path(ledger.path, safety.HALT)

    def close_out(key, d, reason, pnl):
        rec = opened.pop(key)
        trades.append({**rec, "close_date": d.isoformat(), "reason": reason, "pnl_usd": pnl})

    for i, d in enumerate(cal):
        today = {s: bars[s][idx[s][d]] for s in syms if d in idx[s]}
        for b in today.values():
            broker.begin_session(b)
        live = broker.spread_units()
        for key in [k for k in opened if k not in live]:        # a unit the broker settled at expiry
            close_out(key, d, "settled", None)
        if i > 0:
            signal = cal[i - 1]
            for ex in pend_exits:                                # exits first: they free the rooms
                u = broker.spread_units().get(ex.unit)
                if u is None or u["underlying"] not in today:
                    continue
                res = broker.submit_spread(SpreadOrder(
                    intent="close", underlying=u["underlying"], expiry=u["expiry"], right=u["right"],
                    long_symbol=u["long_symbol"], short_symbol=u["short_symbol"], long_strike=u["long_strike"],
                    short_strike=u["short_strike"], qty=u["contracts"], net_side=u["net_side"], signal_date=signal))
                if isinstance(res, SpreadFill):
                    close_out(ex.unit, d, ex.reason, res.realised_pnl)
                else:
                    skips[f"close_refused:{_reason_key(res.reasons)}"] += 1
            for dec in pend_opens:
                if dec.underlying not in today:
                    skips["no_bar_at_fill"] += 1
                    continue
                if any(u["underlying"] == dec.underlying for u in broker.spread_units().values()):
                    skips["already_held"] += 1
                    continue
                eq = broker.equity()
                f = factor if sf.peek_derisk(eq) else 1.0
                qty = _contracts(dec.max_loss_per_contract, eq, broker.open_spread_risk_usd(), broker.free_cash(), use, f)
                if qty < 1:
                    skips["zero_qty"] += 1
                    continue
                tries = 0
                while qty >= 1 and tries <= MAX_RETRIES:
                    tries += 1
                    res = broker.submit_spread(SpreadOrder(
                        intent="open", underlying=dec.underlying, expiry=dec.expiry.isoformat(), right=dec.right,
                        long_symbol=dec.long_symbol, short_symbol=dec.short_symbol, long_strike=dec.long_strike,
                        short_strike=dec.short_strike, qty=qty, net_side=dec.kind, signal_date=dec.signal_date))
                    if isinstance(res, SpreadFill):
                        opened[res.unit] = {"underlying": dec.underlying, "kind": dec.kind, "right": dec.right,
                                            "width": dec.width, "open_date": d.isoformat(), "contracts": qty,
                                            "entry_net": res.net_price, "expiry": dec.expiry.isoformat(),
                                            "fees_usd": res.fee}
                        break
                    key = _reason_key(res.reasons)
                    if key not in ("free_cash", "room_one_spread", "room_open_risk"):
                        skips[f"open_refused:{key}"] += 1
                        break
                    qty -= 1                                   # a room a contract too small: one fewer
                else:
                    skips["open_refused:rooms"] += 1
        pend_exits, pend_opens = [], []
        for b in today.values():
            broker.mark_close(b)
        if d >= baseline:
            curve.append((d, float(broker.equity())))
            if halt_date is None and os.path.lexists(halt_file):
                halt_date = d.isoformat()
            if i + 1 < len(cal):
                seen = {s: bars[s][:idx[s][d] + 1] for s in today}
                units = {k: u for k, u in broker.spread_units().items() if u["underlying"] in seen}
                pend_exits = rule.exit_decisions(units, seen, d, cal, params)
                if rule.last_session_of_week(d, cal[i + 1]):
                    eq = broker.equity()
                    f = factor if sf.peek_derisk(eq) else 1.0
                    room = eq * use["spread_max_loss_pct"] / 100 * f
                    held = {u["underlying"] for u in broker.spread_units().values()}
                    for s in syms:
                        if s not in seen:
                            continue
                        if s in held:
                            skips["already_held"] += 1
                            continue
                        dec = rule.decide(s, seen[s], d, params, room, week_end=True)
                        if dec is None:
                            skips["no_decision"] += 1
                        elif dec.expiry > last:
                            skips["expiry_past_window"] += 1
                        else:
                            pend_opens.append(dec)
    for key in list(opened):
        close_out(key, last, "open_at_end", None)
    if not curve or curve[0][0] != baseline:
        raise RunRefused("the window produced no curve")
    return {"version": version, "multiplier": multiplier, "rule": rule_dict(params, use, multiplier),
            "baseline": baseline, "dates": dates, "curve": curve, "trades": trades, "skips": dict(skips),
            "halt_date": halt_date, "ledger": ledger.path}


# ---- the experiment ---------------------------------------------------------------------------------------------

def _guard(results_dir, guard_path):
    if guard_path is None:
        raise RunRefused("a run needs its guard file path: it is run once")
    results = Path(results_dir).resolve()
    g = Path(guard_path).resolve()
    if g.parent != results or g.name != GUARD_NAME:
        raise RunRefused(f"the guard file is {results / GUARD_NAME}, not {guard_path}")
    for n in FINAL_NAMES:
        if (results / n).exists():
            raise RunRefused(f"{results / n} exists: this test is run once ({RUN}); a rerun after a defect is a new "
                             f"dated entry, decided by the owner")
    path = results / ATTEMPTS_NAME
    if path.exists() and any(d["run"] == RUN for d in attempts.read(path)):
        raise RunRefused(f"{path} already holds lines of run {RUN}: this test is run once; a rerun after a defect is a "
                         f"new dated entry, decided by the owner")
    return g


def check_guard(results_dir):
    """Refuse, before anything is read, when the run has been made or begun (see `run_experiment`). Writes nothing and
    makes no folder. Returns the guard file's path."""
    results = Path(results_dir)
    return _guard(results, results / GUARD_NAME)


def _plain(x):
    if isinstance(x, dict):
        return {str(k): _plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plain(v) for v in x]
    if isinstance(x, Decimal):
        return float(x)
    if hasattr(x, "isoformat"):
        return x.isoformat()
    return x


def _write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(_plain(obj), f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


def limit_variants(pot):
    """The sets of limit numbers of the table: the pot's own, and each dial moved alone to each other value of LIMIT_DIALS."""
    base = {k: pot[k] for k in LIMIT_DIALS}
    out = [dict(base)]
    for dial, values in LIMIT_DIALS.items():
        for v in values:
            if v != base[dial]:
                out.append({**base, dial: v})
    return out


def run_experiment(*, results_dir, bars, spy_bars, options_cfg, base_limits, pot, guard_path, recorded, label=None,
                   versions=rule.VERSIONS, multipliers=score.GATE_MULTIPLIERS, table=True):
    """The one run. Refuses first (a guard file path not given, a guard or final file there, the list already holding the
    run, bars after 2024-12-02, the measured costs absent, a `results_dir` that does not end in results/spreadtest), then
    writes each version's attempt line, replays each version at each multiplier (and the limits table at 1x), scores,
    writes the report and the table, and writes the guard file last. `recorded` is the run's date, YYYY-MM-DD. Returns
    {"result", "table"}."""
    results = Path(results_dir)
    if tuple(results.resolve().parts[-2:]) != ("results", "spreadtest"):
        raise RunRefused("the results folder must end in results/spreadtest")
    guard = _guard(results, guard_path)
    _check_bars(bars)
    _check_bars({"SPY": spy_bars})
    require_measured_costs(options_cfg)
    base = rule.params_from_options(versions[0], options_cfg)
    baseline, dates = window_of(bars, base)
    window = {"start": baseline.isoformat(), "end": dates[-1].isoformat()}
    os.makedirs(results, exist_ok=True)
    path = results / ATTEMPTS_NAME
    lines = [attempts.line(v, rule_dict(rule.params_from_options(v, options_cfg), pot, 1), window,
                           {"multiplier": 1, "half_spread": options_cfg["half_spread"],
                            "spread": options_cfg["spread"], "fees": options_cfg["fees"]},
                           run=RUN, recorded=recorded) for v in versions]
    attempts.append_run(path, lines)                         # before any version runs
    n_attempts = attempts.count(path)
    ledgers = results / "ledgers"
    os.makedirs(ledgers, exist_ok=True)
    gate_runs = [replay(v, bars, options_cfg, base_limits, pot, m, ledgers / f"{v}-{m}x.jsonl")
                 for v in versions for m in multipliers]
    result = score.score_experiment(gate_runs, spy_bars, n_attempts, label=label)
    rows = []
    if table:
        for v in versions:
            for k, lim in enumerate(limit_variants(pot)):
                run = replay(v, bars, options_cfg, base_limits, pot, 1, ledgers / f"{v}-table-{k}.jsonl", **lim)
                rows.append(score.limits_row(run, spy_bars, lim))
    tab = score.limits_table(rows)
    _write_json(results / REPORT_NAME, {"experiment": RUN, "recorded": recorded, "window": window, **result})
    _write_json(results / TABLE_NAME, {"experiment": RUN, **tab})
    with open(guard, "x", encoding="utf-8") as f:
        f.write(f"{RUN} run on {recorded}; a second run is refused\n")
    return {"result": result, "table": tab}
