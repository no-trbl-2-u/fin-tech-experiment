"""The one-time run of the crypto range-breakout test, I-0002 (spec 36, chunk 36.9, A11). Past data only. No orders.

  python3 scripts/crypto_intraday_run.py --account 2000                      # the one real run (refuses a second)
  python3 scripts/crypto_intraday_run.py --account 2000 --dry-run            # a short window, a few coins, nothing final

Steps: the probe (BTC/USD 5-minute bars of one UTC day, then its first bar: refused or empty means stop, no fallback), the
universe (Alpaca's crypto asset list, drawn once and frozen, the delisted check), 5-minute bars dated on or before 2024-12-02,
each day's eligible coins from earlier data only, the six versions at 1x, 2x and 4x costs on every eligible coin (and the
BTC/USD and ETH/USD only runs at 1x and 2x), BTC held, the scorer, the past-quote sample and the report.

Real run: the window is fixed (BTC/USD's first 5-minute day plus 30 days of warm-up, on the dates of data/verified/spy_daily.csv,
to 2024-12-02). It writes under results/intraday/: the universe file, manifest-I-0002.json, report-I-0002.json, six attempt lines
(0.5% risk, 1x costs, all eligible coins; run I-0002) and, last, the guard file run-I-0002.done. It refuses to start when any of
those exists or when the attempt list already holds a line of run I-0002: the test is run once. A median of fewer than 3 eligible
coins a day stops it before any version is run (the floors are not changed to fit; the owner is needed).

--dry-run: a short window (--start, --end, --max-symbols, --sample-days), a cache of its own under
data/intraday/crypto/dry-run/<start>_<end>/, no universe file, no attempt line, no report, no manifest and no guard file; it
prints a summary. Bars are cached on disk (data/intraday/, git-ignored) and a second invocation does not fetch them again.

The pot is --account dollars, risk 0.5% a trade, the limits of config/limits.yaml read in memory with the crypto exemption
emptied, the costs of config/costs.yaml (read, never written). Keys (never printed) come from engine.envkeys and are used only for
the read-only asset list; crypto bars need none. Nothing here imports an order path.
"""
import argparse
import json
import os
import sys
import time as _time
from collections import Counter, namedtuple
from datetime import date, timedelta
from decimal import Decimal
from itertools import groupby
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import intraday_run as stock  # noqa: E402  (Pacer, PacedClient, Account, say: plan 29's one-command run)

from engine import data as engine_data  # noqa: E402
from engine import envkeys, governor, provenance  # noqa: E402
from engine.intraday import attempts, crypto_clock, crypto_floors, crypto_score, crypto_sim, crypto_universe  # noqa: E402
from engine.intraday import crypto_intake as intake  # noqa: E402
from engine.intraday import score, sim  # noqa: E402
from engine.intraday import universe as stock_universe  # noqa: E402

EXPERIMENT = crypto_score.RUN                              # "I-0002"
GATE_RISK = crypto_score.GATE_RISK                         # 0.5 (percent of the pot's equity)
VERSIONS = crypto_clock.VERSIONS                           # (name, range minutes, target R) x 6, the entry's order
BETA_COINS = crypto_score.BETA_COINS                       # BTC/USD and ETH/USD
SCOPE_ALL, SCOPE_BETA = "all", "btc_eth"
MANIFEST_NAME, REPORT_NAME, ATTEMPTS_NAME = f"manifest-{EXPERIMENT}.json", f"report-{EXPERIMENT}.json", "attempts.jsonl"
GUARD_NAME = f"run-{EXPERIMENT}.done"                      # written last: the proof the run finished
FINAL_NAMES = (MANIFEST_NAME, REPORT_NAME, GUARD_NAME)
REAL_FETCH_START, REAL_END = intake.HISTORY_START, intake.CUTOFF
DRY_DEFAULTS = {"start": date(2024, 11, 4), "end": date(2024, 11, 8), "max_symbols": 3, "sample_days": 3}
RATE_PER_MINUTE = stock.RATE_PER_MINUTE
SLOTS = crypto_clock.slots()
SLOT_INDEX = {t: i for i, t in enumerate(SLOTS)}
Mark = namedtuple("Mark", "close")                         # what the account's 5-minute marks read from a bar


class RunRefused(stock.RunRefused):
    """A request or a state the run refuses to start from. Nothing final was written."""


class Stopped(Exception):
    """The run stops before any version is run and needs the owner (too few coins clear the floors)."""


class PacedQuotes(stock.PacedClient):
    """The data client of plan 29's run, with the past-quotes call behind the same pacer and retry."""

    def get_crypto_quotes(self, req):
        return self._paced("get_crypto_quotes", req)


say = stock.say


# ---- guards and the window -----------------------------------------------------------------------------------------

def _guard_once(results):
    for n in FINAL_NAMES:
        if (results / n).exists():
            raise RunRefused(f"{results / n} exists: this test is run once (ADR-0054, {EXPERIMENT}); a rerun after a "
                             f"defect is a new dated entry, decided by the owner")
    path = results / ATTEMPTS_NAME
    if path.exists() and any(d["run"] == EXPERIMENT for d in attempts.read(path)):
        raise RunRefused(f"{path} already holds lines of run {EXPERIMENT}: this test is run once; a rerun after a defect "
                         f"is a new dated entry, decided by the owner")


def _sessions(spy_dates, first_5min, window, dry):
    """(baseline, SPY dates after it) for the window. Real: the first SPY date on or after BTC/USD's first 5-minute day plus
    30 days, to the window's end. Dry: the last SPY date before the start, then the SPY dates from the start to the end."""
    start, end = window
    if dry:
        before = [d for d in spy_dates if d < start]
        scored = [d for d in spy_dates if start <= d <= end]
        if not before or not scored:
            raise RunRefused(f"SPY's file has no date in {start}..{end} with an earlier one to start from")
        return before[-1], scored
    if first_5min is None:
        raise RunRefused("the probe did not give BTC/USD's first 5-minute date: the window cannot be set")
    earliest = first_5min + timedelta(days=crypto_floors.WARMUP_DAYS)
    inside = [d for d in spy_dates if earliest <= d <= end]
    if len(inside) < 2:
        raise RunRefused(f"fewer than two SPY dates between {earliest} and {end}: not enough after the 30-day warm-up")
    return inside[0], inside[1:]


def _utc_days(baseline, last):
    return [baseline + timedelta(days=n) for n in range(1, (last - baseline).days + 1)]


# ---- the probe ------------------------------------------------------------------------------------------------------

def _probe(ctx):
    """The first call of the run: one BTC/USD 5-minute request. Refused or empty: the answer goes to the manifest and the run
    stops, with no universe drawn and nothing else fetched (no fallback). `run_intake` probes again before it fetches."""
    rec = intake.probe(ctx["probe_client"], ctx["build"], ctx["now"])
    m = intake._read_manifest(ctx["folder"])
    m["probe"] = rec
    intake._write_manifest(ctx["folder"], m)
    if rec["answer"] != "served":
        raise intake.ProbeRefused(intake._probe_message(rec))
    say(f"probe: BTC/USD 5-minute bars of {rec['date']}: {rec['answer']} ({rec['bars']} bars)", ctx["pacer"])


# ---- the universe ---------------------------------------------------------------------------------------------------

def _universe(ctx):
    results = crypto_universe.folder_of(ctx["root"])
    existing = sorted(results.glob(f"{crypto_universe.PREFIX}*.json")) if results.exists() else []
    if existing:
        u = crypto_universe.verify_file(existing[0])
        say(f"universe: {existing[0].name} (drawn {u['date_drawn']}, {len(u['symbols'])} symbols), reused", ctx["pacer"])
        return u, existing[0]
    crypto_universe.check_draw(ctx["root"])
    trading = ctx["trading"]()
    assets = crypto_universe.fetch_assets(trading, ctx["assets_builder"])
    delisted = crypto_universe.check_delisted(assets, ctx["client"], ctx["build"])
    u = crypto_universe.build_universe(assets, ctx["today"], delisted)
    path = None
    if not ctx["dry"]:
        path = crypto_universe.write_universe(u, root=ctx["root"])
    say(f"universe: drawn {u['date_drawn']}, {len(u['symbols'])} coins kept of {u['counts']['listed']} listed "
        f"({u['counts']['kept_inactive']} inactive){'' if path else ' (dry run: held in memory, not written)'}", ctx["pacer"])
    return u, path


def _dry_symbols(symbols, limit):
    """At most `limit` coins: BTC/USD and ETH/USD first (the beside runs and BTC held need them), then the list's order."""
    first = [s for s in BETA_COINS if s in symbols]
    return (first + [s for s in symbols if s not in first])[:max(1, limit)]


# ---- the replay -----------------------------------------------------------------------------------------------------

def _trim(bars, trade):
    """The closes an account marks a trade by: the bars from its entry bar to its exit bar, and no others."""
    a, b = SLOT_INDEX[trade.entry_time], SLOT_INDEX[trade.exit_time]
    return {s: Mark(bars[s].close) for s in SLOTS[a:b + 1] if s in bars}


def _day_bars(rows):
    return {r.dt.time(): sim.Bar(r.open, r.high, r.low, r.close) for r in rows}


def replay(ctx, symbols, by_day, days):
    """Coin by coin (one stored file in memory at a time): for each day the coin is eligible, each version's replay of its
    bars. Returns (day results per (version, scope), candidates per (version, day), stats). A candidate is
    (rank, symbol, the trade's marks, trade); rank is the coin's place in that day's sizing order."""
    ranks = {d: {s: i for i, s in enumerate(v)} for d, v in by_day.items()}
    eligible_days = {}
    for d, v in by_day.items():
        for s in v:
            eligible_days.setdefault(s, set()).add(d)
    shapes = {rng: crypto_clock.day_shape(rng) for rng in crypto_clock.RANGE_MINUTES}
    results = {(name, scope): [] for name, _, _ in VERSIONS for scope in (SCOPE_ALL, SCOPE_BETA)}
    cands = {}
    stats = Counter()
    for sym in sorted(symbols):
        want = eligible_days.get(sym)
        if not want:
            continue
        rows = intake.load_5min(intake.path_of(sym, ctx["folder"]))
        for day, group in groupby(rows, key=lambda r: r.dt.date()):
            if day not in want:
                continue
            bars = _day_bars(group)
            stats["coin_days"] += 1
            cache = {}
            for name, rng, tgt in VERSIONS:
                try:
                    res = sim.simulate_day(bars, None, rng, tgt, day_shape=shapes[rng])
                except sim.SimError:
                    stats["bad_bars"] += 1
                    continue
                results[(name, SCOPE_ALL)].append(res)
                if sym in BETA_COINS:
                    results[(name, SCOPE_BETA)].append(res)
                if res.trade is not None:
                    key = (SLOT_INDEX[res.trade.entry_time], SLOT_INDEX[res.trade.exit_time])
                    if key not in cache:
                        cache[key] = _trim(bars, res.trade)
                    cands.setdefault((name, day), []).append((ranks[day][sym], sym, cache[key], res.trade))
        del rows
        say(f"replay: {sym} done", ctx["pacer"])
    return results, cands, stats


def run_accounts(ctx, results, cands, days):
    """One Account per (version, scope, cost multiplier): 6 x (all at 1x, 2x, 4x; BTC and ETH only at 1x, 2x)."""
    plan = ctx["plan"]
    accounts, halted = {}, {}
    for name, rng, tgt in VERSIONS:
        for scope, mults in ((SCOPE_ALL, crypto_sim.COST_MULTIPLIERS), (SCOPE_BETA, crypto_sim.GATE_MULTIPLIERS)):
            for m in mults:
                accounts[(name, scope, m)] = stock.Account(
                    name, crypto_score.rule(rng, tgt, m), plan["settings"][m], plan["costs"][m], ctx["limits"],
                    ctx["baseline"], ops=crypto_sim.OPS)
    for day in days:
        for name, _, _ in VERSIONS:
            todays = cands.get((name, day))
            if not todays:
                continue
            beta = [c for c in todays if c[1] in BETA_COINS]
            for key, acct in accounts.items():
                if key[0] != name:
                    continue
                cs = todays if key[1] == SCOPE_ALL else beta
                if cs:
                    acct.day(day, None, cs)
                    if acct.halt and key not in halted:
                        halted[key] = day
    return accounts, halted


def build_runs(ctx, accounts, halted, results):
    runs = []
    for key, acct in accounts.items():
        name, scope, m = key
        skips = dict(sim.tally(results[(name, scope)]))
        skips.update({k: acct.order_skips[k] for k in crypto_sim.ORDER_SKIPS})
        skips.update({k: acct.counts[k] for k in score.RUN_SKIPS})
        runs.append({"version": name, "scope": scope, "rule": acct.rule, "settings": acct.settings, "costs": acct.costs,
                     "baseline": ctx["baseline"], "dates": ctx["dates"], "trades": acct.trades, "skips": skips,
                     "max_position_pct": ctx["limits"]["max_position_pct"], "marks": acct.marks,
                     "halt_date": halted.get(key)})
    return runs


# ---- the run -------------------------------------------------------------------------------------------------------

def _accounts_plan(account, costs_path):
    plan = {"settings": {}, "costs": {}}
    for m in crypto_sim.COST_MULTIPLIERS:
        plan["settings"][m] = crypto_sim.run_settings(account, GATE_RISK, m)      # refuses a bad account
        plan["costs"][m] = crypto_sim.load_costs(costs_path, m)
    return plan


def _score(runs, spy, n_attempts, closes):
    """The experiment's score; BTC held is read apart so that a store without BTC/USD cannot stop the gate."""
    try:
        return crypto_score.score_experiment(runs, spy, n_attempts=n_attempts, held_closes=closes)
    except crypto_score.ScoreError as e:
        if closes is None:
            raise
        res = crypto_score.score_experiment(runs, spy, n_attempts=n_attempts)
        res["btc_held"] = {"status": "not computed", "gates": False, "reason": str(e)}
        return res


def _held_closes(folder):
    try:
        return crypto_score.day_closes(folder)
    except crypto_score.ScoreError:
        return None


def _run(a, client, trading_client, request_builder, assets_builder, quotes_builder, root, env_file, today, now, sleep,
         clock_fn, window):
    root = Path(root)
    dry = a.dry_run
    if not dry and any(x is not None for x in (a.start, a.end, a.max_symbols, a.sample_days)):
        raise RunRefused("--start, --end, --max-symbols and --sample-days belong to --dry-run: the real run's window is fixed")
    plan = _accounts_plan(a.account, root / "config" / "costs.yaml")               # refuses a bad account before anything
    results = crypto_universe.folder_of(root)
    if not dry:
        _guard_once(results)
    if dry:
        win = (a.start or DRY_DEFAULTS["start"], a.end or DRY_DEFAULTS["end"])
        max_symbols = a.max_symbols or DRY_DEFAULTS["max_symbols"]
        sample_days = a.sample_days or DRY_DEFAULTS["sample_days"]
    else:
        win, max_symbols, sample_days = window or (REAL_FETCH_START, REAL_END), None, intake.QUOTE_SAMPLE_DAYS
    folder = intake.folder_of(root)
    if dry:                                                  # one cache folder per window: never mixed with another's
        folder = folder / "dry-run" / f"{win[0]}_{win[1]}"
    intake.check_request(intake.PROBE_SYMBOL, win[0], win[1], folder, root)     # an end after the cutoff: refused here
    limits_path = root / "config" / "limits.yaml"
    limits = crypto_sim.load_limits(limits_path)
    pacer = stock.Pacer(a.rate, clock_fn or _time.monotonic, sleep or _time.sleep)
    nap = sleep or _time.sleep
    env = None
    if client is None:
        env = envkeys.with_env_file(os.environ, Path(env_file) if env_file else root / ".env")
        client = intake._alpaca_client(env)                  # crypto history needs no key; keys are used if set

    def trading():
        if trading_client is not None:
            return trading_client
        if envkeys.resolve(env if env is not None else os.environ) == (None, None):
            raise RunRefused(envkeys.MISSING)                # the read-only asset list is the one call that needs a key
        return stock_universe._alpaca_trading_client(env if env is not None else os.environ)

    ctx = {"root": root, "dry": dry, "folder": folder, "pacer": pacer, "limits": limits, "plan": plan, "now": now,
           "build": request_builder or intake._alpaca_request, "today": today or date.today(),
           "client": stock.PacedClient(client, pacer, 3, nap), "probe_client": stock.PacedClient(client, pacer, 0, nap),
           "quotes_client": PacedQuotes(client, pacer, 1, nap),
           "trading": trading, "assets_builder": assets_builder}
    say(f"{'dry run' if dry else 'real run ' + EXPERIMENT}: window {win[0]}..{win[1]}, pot ${a.account}, risk {GATE_RISK}%, "
        f"cache {folder.relative_to(root)}", pacer)

    _probe(ctx)
    u, upath = _universe(ctx)
    symbols = list(u["symbols"])
    if dry:
        symbols = _dry_symbols(symbols, max_symbols)
        say(f"dry run: {len(symbols)} of {len(u['symbols'])} coins: {', '.join(symbols)}", pacer)

    spy_path = root / "data" / "verified" / "spy_daily.csv"
    spy = engine_data.load_tuning_bars(str(spy_path))
    spy_dates = [b.date for b in spy]
    if dry:                                                  # the bars needed: the 30 days before the first replayed day
        baseline, dates = _sessions(spy_dates, None, win, True)                     # refuses before any request
        fetch_start = baseline - timedelta(days=crypto_floors.WARMUP_DAYS + 1)
    else:
        fetch_start = win[0]
    fetched = intake.run_intake(symbols, fetch_start, win[1], client=ctx["client"], request_builder=ctx["build"], root=root,
                                out_dir=folder, now=now)
    first = fetched["first_5min_date"].get(intake.PROBE_SYMBOL)
    say(f"bars: first BTC/USD 5-minute date {first}; {len(fetched['files'])} coins stored, {len(fetched['no_bars'])} with "
        f"no bars", pacer)

    if not dry:
        baseline, dates = _sessions(spy_dates, date.fromisoformat(first) if first else None, win, False)
    days = _utc_days(baseline, dates[-1])
    ctx.update(baseline=baseline, dates=dates)
    stored = [s for s in symbols if intake.path_of(s, folder).exists()]
    say(f"days: baseline {baseline}, {len(dates)} SPY dates ({dates[0]}..{dates[-1]}), {len(days)} UTC days replayed; "
        f"{len(stored)} coins with bars", pacer)

    summaries = crypto_floors.summaries_from_folder(stored, folder)
    by_day = crypto_floors.eligibility_by_day(summaries, days)
    counts = crypto_floors.eligible_counts(by_day)
    try:
        median = crypto_floors.check_median(by_day)
    except crypto_floors.FloorsError as e:
        if not dry:
            raise Stopped(f"{e}; the session writes a [needs-user-call] row in plan/AUDIT.md") from None
        median = crypto_floors.median_eligible(by_day)
        say(f"dry run: the median is {median:g}, under {crypto_floors.MIN_MEDIAN_ELIGIBLE}: a real run would stop here", pacer)
    inactive_syms, inactive_n = crypto_floors.inactive_ever_eligible(by_day, u["inactive_symbols"])
    say(f"eligibility: median {median:g} coins a day, range {min(counts.values())} to {max(counts.values())}; "
        f"{inactive_n} ever eligible and now inactive", pacer)

    day_results, cands, stats = replay(ctx, stored, by_day, days)
    accounts, halted = run_accounts(ctx, day_results, cands, days)
    runs = build_runs(ctx, accounts, halted, day_results)
    n_attempts = attempts.count(results / ATTEMPTS_NAME) + len(VERSIONS)
    result = _score(runs, spy, n_attempts, _held_closes(folder))

    coin_days = {}
    for d, v in by_day.items():
        for s in v:
            coin_days.setdefault(s, []).append(d)
    say(f"spread: past quotes, {sample_days} days a coin, {len(coin_days)} coins", pacer)
    measured = intake.measure_spread(ctx["quotes_client"], coin_days, quotes_builder, sample_days)
    costs1 = plan["costs"][1]
    report = crypto_score.build_report(
        result, eligible_counts=counts, inactive_ever_eligible={"symbols": inactive_syms, "count": inactive_n},
        measured_spread=measured, assumed_half_spread_bps=float(costs1.half_spread_bps))
    print()
    print("dry run (nothing final written)" if dry else EXPERIMENT)
    for line in crypto_score.report_lines(report):
        print(line)
    if dry:
        say(f"dry run done: {pacer.requests} requests ({pacer.pages} pages); no attempt line, report, universe file, "
            f"manifest or guard file written", pacer)
        return 0

    lines = crypto_score.attempt_results(result)
    if [r["version"] for r in lines] != [name for name, _, _ in VERSIONS]:
        raise RunRefused("the attempt results are not the six versions in order: nothing was written")
    pins = provenance.pins([spy_path, root / "config" / "costs.yaml"], limits_path)
    pins["data_sha256"] = {Path(k).relative_to(root).as_posix(): h for k, h in pins["data_sha256"].items()}
    files = fetched["files"]
    man = {"experiment": EXPERIMENT, "probe": fetched["probe"], "first_5min_date": first,
           "window": {"start": dates[0].isoformat(), "end": dates[-1].isoformat()}, "baseline": baseline.isoformat(),
           "universe": {"file": upath.name, "sha256": u["sha256"], "coins": len(u["symbols"])},
           "bar_files": {"count": len(files), "sha256": {n: r["sha256"] for n, r in sorted(files.items())},
                         "coins_without_bars": sorted(fetched["no_bars"])},
           "pins": pins, "requests": {"count": pacer.requests, "pages": pacer.pages}}
    final = {"dry_run": False, "command": "python3 scripts/crypto_intraday_run.py " + " ".join(sys.argv[1:]),
           "run_date": ctx["today"].isoformat(), "account": {"size": float(a.account), "risk_pct": float(GATE_RISK)},
           "probe": fetched["probe"], "first_5min_date": first, "baseline": baseline.isoformat(),
           "window": {"start": dates[0].isoformat(), "end": dates[-1].isoformat()},
           "universe": {"file": upath.name, "sha256": u["sha256"], "coins": len(u["symbols"]), "bias": u["bias"],
                        "counts": u["counts"], "delisted_check": u["delisted_check"],
                        "coins_with_bars": len(files), "coins_without_bars": sorted(fetched["no_bars"])},
           "replay": {"days": len(days), "coin_days_replayed": stats["coin_days"], "bad_bars": stats["bad_bars"],
                      "median_eligible_coins_a_day": median},
           "pins": pins, **report}
    # everything that can raise is done here, in memory, before the first file is written
    man_text = json.dumps(man, indent=2, sort_keys=True, allow_nan=False) + "\n"
    rep_text = json.dumps(score.report(final), indent=2, sort_keys=True, allow_nan=False) + "\n"
    for r in lines:
        attempts.line(r, run=EXPERIMENT, recorded=ctx["today"].isoformat())
    results.mkdir(parents=True, exist_ok=True)
    (results / MANIFEST_NAME).write_text(man_text, encoding="utf-8")
    (results / REPORT_NAME).write_text(rep_text, encoding="utf-8")
    written = attempts.append_run(results / ATTEMPTS_NAME, lines, run=EXPERIMENT, recorded=ctx["today"].isoformat())
    if attempts.count(results / ATTEMPTS_NAME) != n_attempts or len(written) != len(VERSIONS):
        raise RunRefused("the attempt list does not hold the six lines the Deflated Sharpe counted")
    (results / GUARD_NAME).write_text(f"{EXPERIMENT} run on {ctx['today'].isoformat()}; the test is run once\n", encoding="utf-8")
    say(f"done: {pacer.requests} requests ({pacer.pages} pages); {len(written)} attempt lines; report and manifest under "
        f"results/intraday/; experiment {'PASSES' if result['experiment_pass'] else 'fails'}", pacer)
    return 0


def main(argv=None, client=None, trading_client=None, request_builder=None, assets_request_builder=None, quotes_builder=None,
         root=ROOT, env_file=None, today=None, now=None, sleep=None, clock_fn=None, window=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--account", required=True, type=Decimal, help="the pot in dollars (no default)")
    ap.add_argument("--dry-run", action="store_true", help="a short window; writes no attempt line, report or universe file")
    ap.add_argument("--start", type=date.fromisoformat, help="dry run only: first replayed day")
    ap.add_argument("--end", type=date.fromisoformat, help="dry run only: last day (on or before 2024-12-02)")
    ap.add_argument("--max-symbols", type=int, help="dry run only: use at most this many coins (BTC and ETH first)")
    ap.add_argument("--sample-days", type=int, help="dry run only: past-quote days a coin")
    ap.add_argument("--rate", type=int, default=RATE_PER_MINUTE, help="requests a minute (the free tier allows 200)")
    a = ap.parse_args(argv)
    try:
        return _run(a, client, trading_client, request_builder, assets_request_builder, quotes_builder, root, env_file,
                    today, now, sleep, clock_fn, window)
    except intake.ProbeRefused as e:
        print(f"STOPPED: {e}", file=sys.stderr)
        return 2
    except stock.FetchStop as e:
        print(f"STOPPED: {e}", file=sys.stderr)
        return 3
    except Stopped as e:
        print(f"STOPPED: {e}", file=sys.stderr)
        return 4
    except (stock.RunRefused, intake.IntakeError, stock_universe.UniverseError, attempts.AttemptsError, crypto_score.ScoreError,
            sim.SimError, crypto_clock.ClockError, engine_data.DataError, governor.LimitsError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
