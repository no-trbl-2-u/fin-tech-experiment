"""The one-time run of the intraday opening-range test, I-0001 (spec 29, chunk 29.10, A16). Past data only. No orders.

  python3 scripts/intraday_run.py --account 2000 --risks 0.5 0.25                  # the one real run (refuses a second)
  python3 scripts/intraday_run.py --account 2000 --risks 0.5 0.25 --dry-run       # a short window, nothing final written

Steps: the SIP probe (refused or empty: stop, no fallback to any other feed), the universe (drawn once, frozen), daily
and 5-minute SIP bars dated on or before 2024-12-02, the morning scan, the six versions at 1x and 2x costs and at 0.5%
and 0.25% risk (plus comparison runs at the plain config/costs.yaml values), the scorer and the report.

Real run: the window is fixed (2016-01-04, or the first session with SPY 5-minute SIP bars if later, to 2024-12-02; the
first 20 sessions warm up the scan). It writes under results/intraday/: the universe file, manifest-I-0001.json,
report-I-0001.json and, last, six attempt lines (0.5% risk at 1x costs; the 0.25% runs are never attempts). It refuses to
start when any of those exists: the test is run once.

--dry-run: a short window (--start, --end, --max-days, --max-symbols), a cache of its own under data/intraday/dry-run/<start>_<end>/,
no universe file, no attempt line, no report, no manifest; it prints a summary. Bars are cached on disk (data/intraday/,
git-ignored) and a second invocation does not fetch them again.

Keys (never printed) come from engine.envkeys: the environment first, else <repo root>/.env. The only calls are bar reads
and the asset-list read; nothing here imports an order path.
"""
import argparse
import contextlib
import csv
import hashlib
import io
import json
import math
import os
import sys
import time as _time
from bisect import bisect_left
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import broker, envkeys, governor, holdout, provenance  # noqa: E402
from engine import data as engine_data  # noqa: E402
from engine.fetch import Row, _num, _write_pair, meta_path  # noqa: E402
from engine.intraday import attempts, clock, intake, scan, score, sim, universe  # noqa: E402

EXPERIMENT = attempts.RUN                                  # "I-0001"
FEED = intake.DEFAULT_FEED                                 # sip; there is no flag for another feed
ADJUSTMENT = intake.ADJUSTMENT
REAL_START, REAL_END = date(2016, 1, 4), holdout.TUNING_END
WARMUP_SESSIONS = 20                                       # the scan's history; these sessions are not scored
VERSIONS = tuple((f"ORB-{m:02d}-{t}R", m, t) for m in (5, 15, 30) for t in (1, 2))   # the entry's grid, in order
COST_KINDS = ("1", "2", "plain")                           # 1x and 2x of the larger-of costs; plain costs.yaml (beside)
DAILY_BATCH = 10                                           # symbols to a multi-symbol daily request
DAY_NAMES = scan.STAGE1_KEEP                               # the stage-1 names whose 5-minute bars a day needs
RATE_PER_MINUTE = 180                                      # under the free tier's 200 a minute
DRY_DEFAULTS = {"start": date(2024, 11, 4), "end": date(2024, 12, 2), "max_days": 5, "max_symbols": 200}
DRY_HISTORY_DAYS = 60                                      # calendar days of daily bars before a dry window
PAGE_BARS = 10_000
AT_OPEN = (sim.GAP_STOP, sim.FLAT, sim.FLAT_MISSING_BAR)     # exits priced at a bar's open, known when it opens
STAGE1_NAME = f"stage1-{EXPERIMENT}.jsonl"
FINAL_NAMES = (f"manifest-{EXPERIMENT}.json", f"report-{EXPERIMENT}.json", "attempts.jsonl")
T0 = _time.monotonic()


class RunRefused(Exception):
    """A request or a state the run refuses to start from. Nothing final was written."""


class FetchStop(Exception):
    """A bar request failed after its retries. Bars stored so far are kept; start the command again to resume.
    `rejected` is True for a client-side rejection (HTTP 4xx other than 429); `error_type` names the exception."""
    rejected = False
    error_type = None


def _client_rejection(e):
    code = getattr(e, "status_code", None) or getattr(getattr(e, "response", None), "status_code", None)
    return isinstance(code, int) and 400 <= code < 500 and code != 429


def say(msg, pacer=None):
    n = f" [{pacer.requests} requests]" if pacer is not None else ""
    print(f"[{(_time.monotonic() - T0) / 60:6.1f} min]{n} {msg}", flush=True)


# ---- pacing and retries ---------------------------------------------------------------------------------------

class Pacer:
    """Spaces requests at `per_minute`; a response of several pages is charged for each page."""

    def __init__(self, per_minute=RATE_PER_MINUTE, clock=_time.monotonic, sleep=_time.sleep):
        self.gap, self.clock, self.sleep = 60.0 / per_minute, clock, sleep
        self.next, self.requests, self.pages = None, 0, 0

    def wait(self):
        now = self.clock()
        if self.next is not None and now < self.next:
            self.sleep(self.next - now)
            now = self.clock()
        self.next = max(now, self.next or now) + self.gap
        self.requests += 1
        self.pages += 1

    def charge(self, pages):
        if pages > 1:
            self.next += (pages - 1) * self.gap
            self.pages += pages - 1


class PacedClient:
    """The data client behind a pacer and a retry. `retries=0` re-raises the provider's own exception (the probe
    records its type). Otherwise a failure is retried, then FetchStop names the exception type only."""

    def __init__(self, client, pacer, retries=3, sleep=_time.sleep):
        self.client, self.pacer, self.retries, self.sleep = client, pacer, retries, sleep

    def get_stock_bars(self, req):
        return self._paced("get_stock_bars", req)

    def get_crypto_bars(self, req):
        """Spec 36, chunk 36.2: the crypto history call, behind the same pacer and retry as the stock one."""
        return self._paced("get_crypto_bars", req)

    def _paced(self, method, req):
        for attempt in range(self.retries + 1):
            self.pacer.wait()
            try:
                res = getattr(self.client, method)(req)
            except Exception as e:
                if self.retries == 0:
                    raise
                if attempt < self.retries:
                    self.sleep(min(2 ** (attempt + 1), 30))
                    continue
                stop = FetchStop(f"a bar request failed {self.retries + 1} times ({type(e).__name__}); the run stops "
                                 f"here and can be started again: the bars already stored are kept")
                stop.rejected, stop.error_type = _client_rejection(e), type(e).__name__
                raise stop from None
            data = getattr(res, "data", res)
            n = sum(len(v) for v in data.values()) if isinstance(data, dict) else 0
            self.pacer.charge(max(1, math.ceil(n / PAGE_BARS)))
            return res


class Replay:
    """A client that answers a request with bars already fetched, so the intake's own writers can be reused."""

    def __init__(self, symbol, series):
        self.symbol, self.series = symbol, series

    def get_stock_bars(self, req):
        return type("R", (), {"data": {self.symbol: self.series}})()


def _no_request(*a, **k):
    return None


@contextlib.contextmanager
def _early_closes_read_once():
    """The intake asks the calendar for its early-close days on every file it writes or loads (tens of thousands of
    times in this run, 50 ms each). Read the whole window once and answer each call from that; the original is put
    back on exit. A range outside it goes to the calendar as before."""
    orig = intake.early_close_days
    lo, hi = date(2016, 1, 1), intake.CUTOFF
    whole = orig(lo, hi)

    def memo(first, last):
        if lo <= first and last <= hi:
            return {d for d in whole if first <= d <= last}
        return orig(first, last)

    intake.early_close_days = memo
    try:
        yield
    finally:
        intake.early_close_days = orig


# ---- the cache folder -----------------------------------------------------------------------------------------

def _load_manifest(folder, window):
    m = intake._read_manifest(folder)
    m.setdefault("no_daily_bars", {})
    m.setdefault("day_bundles", {})
    if m.get("window") not in (None, window):
        raise RunRefused(f"{folder} holds bars for another window ({m['window']}), not {window}: use another "
                         f"cache folder, or remove this one by hand if it is yours to remove")
    m["window"] = window
    return m


def _save(folder, m):
    intake._write_manifest(folder, m)


def _daily_path(folder, sym):
    return Path(folder) / f"{intake._stem(sym, '1Day')}.csv"


def _adopt_daily(folder, m, sym):
    """A daily file that is on disk but not in the manifest (a stop between the two writes): record it."""
    p = _daily_path(folder, sym)
    if p.name in m["files"]:
        return
    meta = intake._meta_for(p)
    m["files"][p.name] = {"sha256": meta["csv_sha256"], "rows": meta["row_count"], "symbol": sym, "timeframe": "1Day",
                          "feed": meta.get("feed", FEED), "adjustment": meta.get("adjustment", ADJUSTMENT),
                          "first": meta["first_date"], "last": meta["last_date"]}


# ---- daily bars ------------------------------------------------------------------------------------------------

def _bars(res):
    return getattr(res, "data", res)


def fetch_dailies(ctx, symbols):
    """Daily SIP bars of each symbol, in multi-symbol batches, one file each. Stored files and symbols already
    recorded as having no bars are not asked for again."""
    folder, m, client = ctx["folder"], ctx["manifest"], ctx["client"]
    todo = []
    for s in symbols:
        if _daily_path(folder, s).exists():
            _adopt_daily(folder, m, s)
        elif s not in m["no_daily_bars"]:
            todo.append(s)
    say(f"daily bars: {len(symbols) - len(todo)} of {len(symbols)} symbols already stored; fetching {len(todo)} in "
        f"batches of {DAILY_BATCH}", ctx["pacer"])
    start, end = ctx["daily_start"], ctx["data_end"]
    for i in range(0, len(todo), DAILY_BATCH):
        batch = todo[i:i + DAILY_BATCH]
        for s in batch:
            intake.check_request(s, start, end, "1Day", FEED, folder, ctx["root"])
        try:
            by = _bars(client.get_stock_bars(ctx["build"](batch, start, end, "1Day", FEED, ADJUSTMENT)))
        except FetchStop:                  # the batch keeps failing: one symbol at a time, so one bad name cannot stop it
            by = {}
            for s in batch:
                try:
                    by.update(_bars(client.get_stock_bars(ctx["build"]([s], start, end, "1Day", FEED, ADJUSTMENT))))
                except FetchStop as e:
                    if not e.rejected:
                        raise
                    m.setdefault("daily_fetch_refused", {})[s] = e.error_type
                    m["no_daily_bars"][s] = f"the request was rejected ({e.error_type})"
        for s in batch:
            if s in m["no_daily_bars"]:
                continue
            try:
                meta = intake._write_daily(Replay(s, by.get(s, [])), _no_request, s, start, end, FEED,
                                           _daily_path(folder, s), ctx["now"])
            except intake.IntakeError as e:
                m["no_daily_bars"][s] = str(e)[:160]
                continue
            m["files"][_daily_path(folder, s).name] = {
                "sha256": meta["csv_sha256"], "rows": meta["row_count"], "symbol": s, "timeframe": "1Day",
                "feed": FEED, "adjustment": ADJUSTMENT, "first": meta["first_date"], "last": meta["last_date"]}
        if (i // DAILY_BATCH) % 25 == 24 or i + DAILY_BATCH >= len(todo):
            _save(folder, m)
            say(f"daily bars: {min(i + DAILY_BATCH, len(todo))} of {len(todo)} fetched", ctx["pacer"])
    _save(folder, m)


# ---- the morning scan, stage 1 over the whole universe ------------------------------------------------------------

class _SymbolDaily:
    """A reader for scan.stage1 over one symbol's daily rows: only rows dated before the day, and that day's open."""

    def __init__(self, symbol, rows):
        self.symbol, self.rows, self.dates = symbol, rows, [r.date for r in rows]

    def daily_prior(self, symbol, day):
        k = bisect_left(self.dates, day)
        return self.rows[max(0, k - scan.HISTORY):k]

    def day_open(self, symbol, day):
        k = bisect_left(self.dates, day)
        return self.rows[k].open if k < len(self.dates) and self.dates[k] == day else None


def _stage1_key(ctx, symbols, days):
    listing = sorted((n, r["sha256"]) for n, r in ctx["manifest"]["files"].items())
    blob = json.dumps([str(ctx["daily_start"]), str(ctx["data_end"]), [str(d) for d in days], sorted(symbols), listing],
                      sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def stage1_all(ctx, symbols, days, blocked):
    """For every scored day, the stage-1 names (at most 20) with the prior rows the stage-2 reader needs. Each
    (symbol, day) goes through scan.stage1 on its own; only the final cut to the 20 largest gaps is made here, by
    the scan's own order (gap, then A to Z). Cached in data/intraday/ under a key of the inputs."""
    path, key = Path(ctx["folder"]) / STAGE1_NAME, _stage1_key(ctx, symbols, days)
    if path.exists():
        with open(path, encoding="utf-8") as f:
            if json.loads(f.readline()).get("key") == key:
                say("stage 1: the cached scan of the daily bars is current", ctx["pacer"])
                return path
    scored = set(days)
    best = {d: [] for d in days}
    seen = 0
    for n, s in enumerate(symbols):
        p = _daily_path(ctx["folder"], s)
        if not p.exists():
            continue
        rows = intake.load_daily(p)
        seen += 1
        reader = _SymbolDaily(s, rows)
        for i in range(scan.HISTORY, len(rows)):
            r = rows[i]
            if r.date not in scored or not r.open > rows[i - 1].close:        # no gap up: stage 1 would drop it
                continue
            s1 = scan.stage1(r.date, [s], reader, blocked)
            if s1.symbols:
                lst = best[r.date]
                lst.append((-s1.info[s][0], s, r.open, rows[i - scan.HISTORY:i]))
                if len(lst) > 2 * DAY_NAMES:
                    lst.sort(key=lambda c: (c[0], c[1]))
                    del lst[DAY_NAMES:]
        if n % 1000 == 999:
            say(f"stage 1: {n + 1} of {len(symbols)} symbols read", ctx["pacer"])
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps({"key": key, "days": len(days), "symbols_read": seen}) + "\n")
        for d in days:
            top = sorted(best[d], key=lambda c: (c[0], c[1]))[:DAY_NAMES]
            f.write(json.dumps({"day": d.isoformat(), "names": [
                {"symbol": c[1], "open": c[2], "gap": -c[0],
                 "prior": [[r.date.isoformat(), r.open, r.high, r.low, r.close, r.volume] for r in c[3]]}
                for c in top]}) + "\n")
    os.replace(tmp, path)
    say(f"stage 1: {seen} symbol files read, cached", ctx["pacer"])
    return path


def read_stage1(path):
    """Yield (day, {symbol: (open, [Row of the 20 prior sessions])}) in order, one day in memory at a time."""
    with open(path, encoding="utf-8") as f:
        f.readline()
        for line in f:
            rec = json.loads(line)
            yield date.fromisoformat(rec["day"]), {
                n["symbol"]: (n["open"], [Row(date.fromisoformat(r[0]), *r[1:]) for r in n["prior"]])
                for n in rec["names"]}


# ---- 5-minute bars, one file a day for the day's names ---------------------------------------------------------------

def _bundle_path(folder, day):
    return Path(folder) / "5min-days" / f"{day.isoformat()}.csv"


def write_bundle(folder, day, per_symbol, empty, now):
    path = _bundle_path(folder, day)
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(("symbol",) + intake.HEADER_5MIN)
    n = 0
    for sym in sorted(per_symbol):
        for r in per_symbol[sym][0]:
            w.writerow([sym, r.dt.strftime("%Y-%m-%d %H:%M"), _num(r.open), _num(r.high), _num(r.low), _num(r.close),
                        _num(r.volume)])
            n += 1
    data = buf.getvalue().encode("utf-8")
    meta = {"source": "alpaca-py StockHistoricalDataClient.get_stock_bars", "date": day.isoformat(), "feed": FEED,
            "adjustment": ADJUSTMENT, "timeframe": "5Min", "symbols": sorted(per_symbol), "empty_symbols": sorted(empty),
            "notes": {s: per_symbol[s][1] for s in sorted(per_symbol) if per_symbol[s][1]}, "row_count": n,
            "fetched_at_utc": (now or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "csv_sha256": hashlib.sha256(data).hexdigest()}
    _write_pair(str(path), data, meta_path(str(path)), (json.dumps(meta, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    return meta["csv_sha256"]


def load_bundle(folder, day):
    """{symbol: [intake.Bar]} for one day, after the hash and the intake's own validation. Fails closed."""
    path = _bundle_path(folder, day)
    meta = intake._meta_for(path)
    data = intake._check_hash(path, meta)
    reader = csv.reader(io.StringIO(data.decode("utf-8"), newline=""))
    if next(reader, None) != ["symbol", *intake.HEADER_5MIN]:
        raise intake.IntakeError(f"{path}: wrong header")
    out, n = {}, 0
    for line in reader:
        try:
            dt = datetime.strptime(line[1], "%Y-%m-%d %H:%M")
            vals = [float(x) for x in line[2:]]
        except (ValueError, IndexError):
            raise intake.IntakeError(f"{path}: unparseable row")
        if dt.date() != day:
            raise intake.IntakeError(f"{path}: a bar dated {dt.date()} in the file of {day}")
        out.setdefault(line[0], []).append(intake.Bar(dt, *vals))
        n += 1
    if n != meta.get("row_count"):
        raise intake.IntakeError(f"{path}: row_count in the meta file is {meta.get('row_count')}, the file has {n}")
    for sym, rows in out.items():
        intake.validate_5min(rows, label=f"{path} {sym}")
    return out


def fetch_day_bars(ctx, names_by_day):
    """5-minute SIP bars of each day's stage-1 names: one multi-symbol request a day. Stored days are skipped."""
    folder, m, client = ctx["folder"], ctx["manifest"], ctx["client"]
    todo = [d for d in names_by_day if names_by_day[d] and not _bundle_path(folder, d).exists()]
    say(f"5-minute bars: {sum(1 for d in names_by_day if names_by_day[d]) - len(todo)} days already stored; "
        f"fetching {len(todo)}", ctx["pacer"])
    for k, d in enumerate(todo):
        syms = sorted(names_by_day[d])
        for s in syms:
            intake.check_request(s, d, d, "5Min", FEED, folder, ctx["root"])
        res = client.get_stock_bars(ctx["build"](syms, d, d, "5Min", FEED, ADJUSTMENT))
        by = getattr(res, "data", res)
        per, empty = {}, []
        for s in syms:
            try:
                rows, notes = intake._fetch_5min(Replay(s, by.get(s, [])), _no_request, s, d, d, FEED)
            except intake.IntakeError:
                empty.append(s)
                continue
            per[s] = (rows, notes)
        m["day_bundles"][d.isoformat()] = write_bundle(folder, d, per, empty, ctx["now"])
        if k % 50 == 49 or k + 1 == len(todo):
            _save(folder, m)
            say(f"5-minute bars: {k + 1} of {len(todo)} days fetched", ctx["pacer"])
    for d in names_by_day:
        if not names_by_day[d]:
            continue
        meta = intake._meta_for(_bundle_path(folder, d))
        have = set(meta.get("symbols", [])) | set(meta.get("empty_symbols", []))
        if have != set(names_by_day[d]):
            raise RunRefused(f"the stored 5-minute bundle of {d} holds {sorted(have)}, but the day's stage-1 names are "
                             f"{sorted(names_by_day[d])}: it was made for other names; remove it by hand if it is yours")
        m["day_bundles"].setdefault(d.isoformat(), meta["csv_sha256"])
    _save(folder, m)


# ---- one account: sizing, the governor, the day's fills ------------------------------------------------------------------

def _turning_points(seq):
    """Only the points where a series changes direction (the first and last kept): the drawdown is unchanged."""
    out = []
    for v in seq:
        if out and v == out[-1]:
            continue
        if len(out) >= 2 and (out[-1] - out[-2]) * (v - out[-1]) > 0:
            out[-1] = v
        else:
            out.append(v)
    return out


# What an Account needs from its asset class: the sizing and governor call, the fill price, the fee of a buy and of a sell,
# a trade's net P&L, the day's slots and the order-skip names. The stock one is the default; crypto_sim.OPS is the crypto one
# (spec 36, chunk 36.5). Every stock number is unchanged: a stock fee is the flat commission.
STOCK_OPS = SimpleNamespace(
    plan_order=lambda *a, **k: sim.plan_order(*a, **k), fill_price=lambda *a, **k: sim.fill_price(*a, **k),
    buy_fee=lambda costs, qty, fill: costs.commission_usd, sell_fee=lambda costs, qty, fill: costs.commission_usd,
    trade_net=lambda rec, costs: score._trade_pnl(rec, costs)[0], slots=lambda close: clock.slots(close),
    order_skips=sim.ORDER_SKIPS)


class Account:
    """One run: a version at one risk setting and one cost kind, on its own virtual account. Each day it sizes the
    day's trades in entry order from the account's equity and cash at that moment, asks the governor, and settles."""

    def __init__(self, version, rule, settings, costs, limits, baseline, ops=STOCK_OPS):
        self.version, self.rule, self.settings, self.costs, self.limits = version, rule, settings, costs, limits
        self.ops = ops
        self.size = settings.account_size
        self.eq = self.peak = self.size
        self.derisk = self.halt = self.perm = False
        self.trades, self.marks = [], [(baseline, float(self.size))]
        self.order_skips = Counter({k: 0 for k in ops.order_skips})
        self.counts = Counter({"daily_stop": 0, "halt": 0})

    def _extra(self, equity, realized):
        out = {"today_loss_usd": float(max(Decimal(0), -realized)),
               "cumulative_loss_usd": float(max(Decimal(0), self.size - equity)),
               "derisk": self.derisk, "halt_latched": self.halt, "permanent_stop_latched": self.perm}
        if self.peak > 0:
            out["peak_equity"] = float(self.peak)
        return out

    def day(self, day, close, cands):
        """`cands`: [(rank, symbol, bars {slot: sim.Bar}, sim.Trade)] of the day. Updates equity, marks and counts."""
        c = self.costs
        eq0, cash, realized, orders_today = self.eq, self.eq, Decimal(0), 0
        live, done = [], []
        for rank, sym, bars, t in sorted(cands, key=lambda x: (x[3].entry_time, x[0])):
            # a position is free for this entry only when its exit is known at this open: an earlier bar, or an exit made
            # at an open (a gap through the stop, the flat bar). A stop or target hit inside a bar is not known yet.
            for p in [p for p in live if p["exit_time"] < t.entry_time
                      or (p["exit_time"] == t.entry_time and p["outcome"] in AT_OPEN)]:
                cash += p["n"] * p["xf"] - self.ops.sell_fee(c, p["n"], p["xf"])
                realized += p["net"]
                orders_today += 1
                live.remove(p)
            equity = eq0 + realized
            r = self.ops.plan_order(sym, t.entry, t.stop, self.settings, c, equity, cash, orders_today,
                                    self._extra(equity, realized), self.limits)
            if r.skip is not None:
                self.order_skips[r.skip] += 1
                if r.decision is not None:
                    why = r.decision.reasons
                    self.counts["daily_stop"] += any(x.startswith("daily loss stop") for x in why)
                    self.counts["halt"] += any(x.startswith("drawdown halt") for x in why)
                continue
            ef, xf = self.ops.fill_price("buy", t.entry, c), self.ops.fill_price("sell", t.exit, c)
            rec = {"date": day, "symbol": sym, "shares": r.shares, "trade": t, "equity": equity}
            cash -= r.shares * ef + self.ops.buy_fee(c, r.shares, ef)
            orders_today += 1
            p = {"n": r.shares, "ef": ef, "xf": xf, "net": self.ops.trade_net(rec, c), "entry_time": t.entry_time,
                 "exit_time": t.exit_time, "outcome": t.outcome, "bars": bars, "last": t.entry}
            live.append(p)
            done.append(p)
            self.trades.append(rec)
        if done:
            self._marks(day, close, eq0, done)
        self.eq = eq0 + sum((p["net"] for p in done), Decimal(0))
        self._latches()

    def _marks(self, day, close, eq0, done):
        """Equity at each 5-minute close from the first entry to the last exit, positions marked at the bar's close
        (entry costs paid, exit costs not yet), reduced to its turning points."""
        slots = self.ops.slots(close)
        a = min(p["entry_time"] for p in done)
        b = max(p["exit_time"] for p in done)
        seq = [float(eq0)]
        for slot in slots[slots.index(a):slots.index(b) + 1]:
            e = eq0
            for p in done:
                if slot >= p["exit_time"]:
                    e += p["net"]
                elif slot >= p["entry_time"]:
                    bar = p["bars"].get(slot)
                    p["last"] = bar.close if bar is not None else p["last"]
                    e += p["n"] * (sim._dec(p["last"]) - p["ef"]) - self.ops.buy_fee(self.costs, p["n"], p["ef"])
            seq.append(float(e))
        seq.append(float(eq0 + sum((p["net"] for p in done), Decimal(0))))
        self.marks += [(day, v) for v in _turning_points(seq)[1:]]

    def _latches(self):
        """The ADR-0038 latches, as engine.safety keeps them: de-risk on at 15% below the peak and off at 10%, the
        halt and the permanent stop stay on once tripped (nothing here clears them)."""
        self.peak = max(self.peak, self.eq)
        lim = governor.drawdown_limits(self.limits)
        dd = governor.drawdown_pct(float(self.eq), float(self.peak))
        if not self.derisk and dd >= lim["derisk_drawdown_pct"]:
            self.derisk = True
        elif self.derisk and dd <= lim["derisk_resume_pct"]:
            self.derisk = False
        if dd >= lim["halt_drawdown_pct"]:
            self.halt = True
        if self.size - self.eq >= self.limits["permanent_stop_usd"]:
            self.perm = True


class _DayReader:
    """What stage 2 may read for one day: the stage-1 names' prior daily rows and open, and each name's 09:30 bar."""

    def __init__(self, names, bars):
        self.names, self.bars = names, bars

    def daily_prior(self, symbol, day):
        return list(self.names[symbol][1])

    def day_open(self, symbol, day):
        return self.names[symbol][0]

    def opening_bar(self, symbol, day):
        want = datetime.combine(day, clock.OPEN)
        return next((b for b in self.bars.get(symbol, []) if b.dt == want), None)


def plain_costs(path):
    base = broker.load_costs(path)
    return sim.CostSet(*(sim._decimal(base[k], k) for k in broker.SCALED_KEYS), 1)


def replay(ctx, stage1_path, days, closes, blocked):
    """Day by day: the scan, the six versions, every account. Only one day's bars are in memory."""
    plan = ctx["accounts_plan"]
    accounts = {key: Account(key[0], plan["rules"][key], plan["settings"][key], plan["costs"][key], ctx["limits"],
                             ctx["baseline"]) for key in plan["settings"]}
    day_results = {name: [] for name, _, _ in VERSIONS}
    stats = Counter()
    drops = Counter()
    for (day, names), want in zip(read_stage1(stage1_path), days):
        if day != want:
            raise RunRefused(f"the cached scan is out of step at {day} (expected {want}); remove {stage1_path.name}")
        stats["days_scored"] += 1
        stats["stage1_names"] += len(names)
        bundle = load_bundle(ctx["folder"], day) if names else {}
        s2 = scan.stage2(day, list(names), _DayReader(names, bundle), blocked)
        picks = s2.picks[:scan.TOP]
        drops.update(s2.dropped)
        stats["days_with_picks"] += bool(picks)
        stats["picks"] += len(picks)
        close = closes[day]
        bars = {}
        for p in picks:
            bars[p.symbol] = {b.dt.time(): sim.Bar(b.open, b.high, b.low, b.close) for b in bundle.get(p.symbol, [])}
        for name, rng, tgt in VERSIONS:
            cands = []
            for rank, p in enumerate(picks):
                try:
                    res = sim.simulate_day(bars[p.symbol], close, rng, tgt)
                except sim.SimError:
                    stats["bad_bars"] += 1
                    continue
                day_results[name].append(res)
                if res.trade is not None:
                    cands.append((rank, p.symbol, bars[p.symbol], res.trade))
            for key, acct in accounts.items():
                if key[0] == name:
                    acct.day(day, close, cands)
        if stats["days_scored"] % 250 == 0:
            say(f"replay: {stats['days_scored']} of {len(days)} sessions", ctx["pacer"])
    return accounts, day_results, stats, drops


# ---- results ------------------------------------------------------------------------------------------------------------

def build_runs(ctx, accounts, day_results, closes):
    runs, plain = [], {}
    for key, acct in accounts.items():
        name, risk, kind = key
        skips = dict(sim.tally(day_results[name]))
        skips.update({k: acct.order_skips[k] for k in sim.ORDER_SKIPS})
        skips.update({k: acct.counts[k] for k in score.RUN_SKIPS})
        run = {"version": name, "rule": acct.rule, "settings": acct.settings, "costs": acct.costs,
               "baseline": ctx["baseline"], "session_closes": closes, "trades": acct.trades, "skips": skips,
               "max_position_pct": ctx["limits"]["max_position_pct"], "marks": acct.marks}
        if kind == "plain":
            plain.setdefault(name, {})[f"{acct.settings.risk_pct}%"] = run
        else:
            runs.append(run)
    return runs, plain


def _slim(r):
    """A scored run without its daily return series (the attempt list holds the 0.5% / 1x ones)."""
    return {k: v for k, v in r.items() if k not in ("daily_returns", "returns")}


def _print_summary(result, plain, dry):
    tag = "dry run (nothing final written)" if dry else EXPERIMENT
    print(f"\n{tag}: {len(result['versions'])} versions, attempts counted for the Deflated Sharpe: {result['n_attempts']}")
    for name, v in result["versions"].items():
        for k, r in v["runs"].items():
            f, s = r["figures"], r["strategy"]
            ret = f"{s['total_return'] * 100:+.2f}%" if s else "n/a"
            spy = f"{r['benchmark']['total_return'] * 100:+.2f}%" if r["benchmark"] else "n/a"
            print(f"  {name} {k:>9}  trades {f['trades']:>5}  return {ret:>9}  SPY {spy:>9}  "
                  f"limbs {'pass' if r['verdict'] and r['verdict']['gate_pass'] else 'fail'}")
        dsr = v["deflated_sharpe"]
        print(f"  {name}  Deflated Sharpe {'n/a' if dsr is None else format(dsr, '.3f')}  "
              f"{'PASSES' if v['passes'] else 'fails'}: {'; '.join(v['reasons']) or 'all limbs, both costs, bar met'}")
    print(f"  experiment {'passes' if result['experiment_pass'] else 'fails'} (read at 0.5% risk; 0.25% beside, never gated)")


# ---- the run -----------------------------------------------------------------------------------------------------

def _guard_once(results):
    for n in FINAL_NAMES:
        if (results / n).exists():
            raise RunRefused(f"{results / n} exists: this test is run once (ADR-0047, I-0001); a rerun after a defect "
                             f"is a new dated entry, decided by the owner")


def _probe(ctx):
    folder, m = ctx["folder"], ctx["manifest"]
    rec = intake.probe(ctx["probe_client"], ctx["build"], FEED, ctx["now"])
    m["probe"] = rec
    _save(folder, m)
    if rec["answer"] != "served":
        raise intake.ProbeRefused(intake._probe_message(rec))
    if intake.PROBE_SYMBOL not in m["first_5min_date"]:
        try:
            got = intake._bars_of(ctx["probe_client"], ctx["build"](intake.PROBE_SYMBOL, intake.HISTORY_START,
                                  intake.CUTOFF, "5Min", FEED, ADJUSTMENT, 1), intake.PROBE_SYMBOL)
            m["first_5min_date"][intake.PROBE_SYMBOL] = intake._ny(got[0].timestamp).date().isoformat() if got else None
        except Exception as e:
            m["first_5min_date"][intake.PROBE_SYMBOL] = None
            rec["first_date_error_type"] = type(e).__name__
        _save(folder, m)
    say(f"probe: SPY 5-minute bars of {rec['date']} on feed {FEED}: {rec['answer']} ({rec['bars']} bars); first SPY "
        f"5-minute date {m['first_5min_date'].get(intake.PROBE_SYMBOL)}", ctx["pacer"])
    return rec


def _universe(ctx, a):
    results = universe.folder_of(ctx["root"])
    existing = universe.stock_files(results)           # not the crypto test's universe-crypto-*.json (spec 36)
    if existing:
        u = universe.verify_file(existing[0])
        say(f"universe: {existing[0].name} (drawn {u['date_drawn']}, {len(u['symbols'])} symbols), reused", ctx["pacer"])
        return u, existing[0]
    universe.check_draw(ctx["root"])
    trading = ctx["trading"]()
    assets = universe.fetch_assets(trading, ctx["assets_builder"])
    delisted = universe.check_delisted(assets, ctx["probe_client"], ctx["build"])
    u = universe.build_universe(assets, ctx["today"], delisted)
    path = None
    if not ctx["dry"]:
        path = universe.write_universe(u, root=ctx["root"])
    say(f"universe: drawn {u['date_drawn']}, {len(u['symbols'])} symbols kept of {u['counts']['listed']} listed"
        f"{'' if path else ' (dry run: held in memory, not written)'}", ctx["pacer"])
    return u, path


def _sessions(ctx, spy, first5):
    dates = [b.date for b in spy]
    if ctx["dry"]:
        start, end = ctx["window"]
        scored = [d for d in dates if start <= d <= end][:ctx["max_days"]]
        before = [d for d in dates if d < start]
        if not scored or not before:
            raise RunRefused(f"SPY's file has no session in {start}..{end} with an earlier one to start from")
        return before[-1], scored, start - timedelta(days=DRY_HISTORY_DAYS), end
    start, end = ctx["window"]
    daily_start = max(start, first5) if first5 else start
    sess = [d for d in dates if daily_start <= d <= end]
    if len(sess) <= WARMUP_SESSIONS:
        raise RunRefused(f"only {len(sess)} sessions between {daily_start} and {end}: not enough after the "
                         f"{WARMUP_SESSIONS}-session warm-up")
    return sess[WARMUP_SESSIONS - 1], sess[WARMUP_SESSIONS:], daily_start, end


def _accounts_plan(account, risks, costs_path, intraday_path):
    plan = {"settings": {}, "costs": {}, "rules": {}}
    costs = {"1": sim.load_costs(costs_path, intraday_path, 1), "2": sim.load_costs(costs_path, intraday_path, 2),
             "plain": plain_costs(costs_path)}
    for name, rng, tgt in VERSIONS:
        for risk in risks:
            for kind in COST_KINDS:
                mult = 2 if kind == "2" else 1
                st = sim.run_settings(account, risk, mult)
                key = (name, st.risk_pct, kind)
                plan["settings"][key], plan["costs"][key] = st, costs[kind]
                plan["rules"][key] = {"range_minutes": rng, "target_r": tgt, "risk_pct": float(st.risk_pct),
                                      "cost_multiplier": mult}
    return plan


def _run(a, client, trading_client, request_builder, assets_builder, root, env_file, today, now, sleep, clock_fn, window):
    root = Path(root)
    dry = a.dry_run
    if not dry and any(x is not None for x in (a.start, a.end, a.max_days, a.max_symbols)):
        raise RunRefused("--start, --end, --max-days and --max-symbols belong to --dry-run: the real run's window is fixed")
    risks = [Decimal(str(r)) for r in a.risks]
    if len(set(risks)) != len(risks):
        raise RunRefused("--risks names a setting twice")
    if not dry and Decimal("0.5") not in risks:
        raise RunRefused("the real run reads the pass mark at 0.5% risk: --risks must include 0.5")
    clock.require_calendar()
    results = universe.folder_of(root)
    if not dry:
        _guard_once(results)
    if dry:
        win = (a.start or DRY_DEFAULTS["start"], a.end or DRY_DEFAULTS["end"])
        max_days, max_symbols = a.max_days or DRY_DEFAULTS["max_days"], a.max_symbols or DRY_DEFAULTS["max_symbols"]
    else:
        win, max_days, max_symbols = window or (REAL_START, REAL_END), None, None
    folder = intake.folder_of(root)
    if dry:                                                  # one cache folder per window: never mixed with another's
        folder = folder / "dry-run" / f"{win[0]}_{win[1]}"
    intake.check_request(intake.PROBE_SYMBOL, win[0], win[1], "1Day", FEED, folder, root)   # end after the cutoff: refused
    limits_path, costs_path = root / "config" / "limits.yaml", root / "config" / "costs.yaml"
    intraday_path = root / "config" / "intraday_costs.yaml"
    limits = governor.load_limits(limits_path)
    accounts_plan = _accounts_plan(a.account, risks, costs_path, intraday_path)       # refuses a bad account or risk
    pacer = Pacer(a.rate, clock_fn or _time.monotonic, sleep or _time.sleep)
    env = None
    if client is None:
        env = envkeys.with_env_file(os.environ, Path(env_file) if env_file else root / ".env")
        if envkeys.resolve(env) == (None, None):
            raise RunRefused(envkeys.MISSING)
        client = intake._alpaca_client(env)
    nap = sleep or _time.sleep

    def trading():
        if trading_client is not None:
            return trading_client
        return universe._alpaca_trading_client(env)

    ctx = {"root": root, "dry": dry, "window": win, "max_days": max_days, "folder": folder, "pacer": pacer,
           "build": request_builder or intake._alpaca_request, "now": now, "today": today or date.today(),
           "client": PacedClient(client, pacer, 3, nap), "probe_client": PacedClient(client, pacer, 0, nap),
           "trading": trading, "assets_builder": assets_builder, "limits": limits}
    say(f"{'dry run' if dry else 'real run ' + EXPERIMENT}: window {win[0]}..{win[1]}, account ${a.account}, risks "
        f"{[str(r) for r in risks]}%, feed {FEED}, cache {folder.relative_to(root)}", pacer)
    ctx["manifest"] = _load_manifest(folder, {"start": str(win[0]), "end": str(win[1]), "dry": dry})
    _probe(ctx)
    u, upath = _universe(ctx, a)
    syms = list(u["symbols"])
    if dry and len(syms) > max_symbols:
        step = math.ceil(len(syms) / max_symbols)
        syms = syms[::step][:max_symbols]
        say(f"dry run: {len(syms)} of {len(u['symbols'])} universe symbols (every {step}th)", pacer)

    spy_path, rf_path = root / "data" / "verified" / "spy_daily.csv", root / "data" / "long" / "rf_daily.csv"
    spy = engine_data.load_tuning_bars(str(spy_path))
    rf = engine_data.load_rate_csv(str(rf_path))
    first5 = ctx["manifest"]["first_5min_date"].get(intake.PROBE_SYMBOL)
    baseline, scored, daily_start, data_end = _sessions(ctx, spy, date.fromisoformat(first5) if first5 else None)
    ctx.update(baseline=baseline, daily_start=daily_start, data_end=data_end)
    early = intake.early_close_days(baseline, scored[-1])
    closes = {d: intake._close_of(d, early) for d in scored}
    say(f"sessions: baseline {baseline}, {len(scored)} scored ({scored[0]}..{scored[-1]}); daily bars from {daily_start}",
        pacer)

    blocked = scan.blocked_from_limits(limits_path)
    ctx["accounts_plan"] = accounts_plan
    fetch_dailies(ctx, syms)
    s1path = stage1_all(ctx, syms, scored, blocked)
    names_by_day = {d: [] for d in scored}
    for d, names in read_stage1(s1path):
        names_by_day[d] = list(names)
    fetch_day_bars(ctx, names_by_day)
    del names_by_day
    accounts, day_results, stats, drops = replay(ctx, s1path, scored, closes, blocked)

    runs, plain = build_runs(ctx, accounts, day_results, closes)
    n_attempts = attempts.count(results / "attempts.jsonl") + len(VERSIONS)
    result = score.score_experiment(runs, spy, n_attempts=n_attempts, rf=rf)
    plain_scored = {v: {k: _slim(score.score_run(r, spy, rf)) for k, r in by.items()} for v, by in plain.items()}
    _print_summary(result, plain_scored, dry)
    if dry:
        say(f"dry run done: {pacer.requests} requests ({pacer.pages} pages); no attempt line, report or manifest written",
            pacer)
        return 0

    lines = [r for v in result["versions"].values() for r in v["runs"].values() if r["attempt"] and r["cost_multiplier"] == 1]
    if [r["version"] for r in lines] != [name for name, _, _ in VERSIONS]:
        raise RunRefused("the attempt results are not the six versions in order: nothing was written")
    for v in result["versions"].values():
        v["runs"] = {k: _slim(r) for k, r in v["runs"].items()}
    pins = provenance.pins([spy_path, rf_path], limits_path)
    pins["data_sha256"] = {Path(p).relative_to(root).as_posix(): h for p, h in
                           ((p, pins["data_sha256"][str(p)]) for p in (spy_path, rf_path))}
    files = ctx["manifest"]["files"]
    man = {"experiment": EXPERIMENT, "probe": ctx["manifest"]["probe"], "first_5min_date": first5,
           "window": {"start": scored[0].isoformat(), "end": scored[-1].isoformat()}, "baseline": baseline.isoformat(),
           "universe": {"file": upath.name, "sha256": u["sha256"], "symbols": len(syms)},
           "daily_files": {"count": len(files), "sha256": {n: r["sha256"] for n, r in sorted(files.items())},
                           "symbols_without_bars": len(ctx["manifest"]["no_daily_bars"])},
           "day_bundles": {"count": len(ctx["manifest"]["day_bundles"]), "sha256": dict(sorted(ctx["manifest"]["day_bundles"].items()))},
           "stage1_cache": {"file": STAGE1_NAME, "sha256": hashlib.sha256((folder / STAGE1_NAME).read_bytes()).hexdigest()},
           "pins": pins, "requests": {"count": pacer.requests, "pages": pacer.pages}}
    rep = {"experiment": EXPERIMENT, "dry_run": False, "command": "python3 scripts/intraday_run.py " + " ".join(sys.argv[1:]),
           "run_date": ctx["today"].isoformat(), "account": {"size": float(a.account), "risks_pct": [float(r) for r in risks]},
           "probe": ctx["manifest"]["probe"], "first_5min_date": first5, "warmup_sessions": WARMUP_SESSIONS,
           "baseline": baseline.isoformat(), "window": {"start": scored[0].isoformat(), "end": scored[-1].isoformat()},
           "universe": {"file": upath.name, "sha256": u["sha256"], "symbols": len(u["symbols"]), "bias": u["bias"],
                        "delisted_check": u["delisted_check"], "symbols_with_daily_bars": len(files)},
           "scan": {**{k: stats[k] for k in ("days_scored", "days_with_picks", "stage1_names", "picks", "bad_bars")},
                    "stage2_dropped": {k: drops[k] for k in ("no_bar", "gap", "no_volume")}},
           "pins": pins, "result": result, "comparison_plain_costs": plain_scored,
           "notes": ["daily_returns and returns are left out of the runs here: the six attempt lines hold the returns "
                     "of the 0.5% / 1x runs", "the plain-cost runs use config/costs.yaml alone, 1x, and are reported only",
                     "the 0.25% runs are not attempts and never gate"]}
    # everything that can raise is done here, in memory, before the first file is written
    score._guard(results / FINAL_NAMES[0])
    man_text = json.dumps(man, indent=2, sort_keys=True, allow_nan=False) + "\n"
    rep_text = json.dumps(score.report(rep), indent=2, sort_keys=True, allow_nan=False) + "\n"
    for r in lines:
        attempts.line(r, recorded=ctx["today"].isoformat())
    results.mkdir(parents=True, exist_ok=True)
    (results / FINAL_NAMES[0]).write_text(man_text, encoding="utf-8")
    (results / FINAL_NAMES[1]).write_text(rep_text, encoding="utf-8")
    written = attempts.append_run(results / FINAL_NAMES[2], lines, recorded=ctx["today"].isoformat())
    if attempts.count(results / FINAL_NAMES[2]) != n_attempts or len(written) != len(VERSIONS):
        raise RunRefused("the attempt list does not hold the six lines the Deflated Sharpe counted")
    say(f"done: {pacer.requests} requests ({pacer.pages} pages); {len(written)} attempt lines; report and manifest under "
        f"results/intraday/; experiment {'PASSES' if result['experiment_pass'] else 'fails'}", pacer)
    return 0


def main(argv=None, client=None, trading_client=None, request_builder=None, assets_request_builder=None, root=ROOT,
         env_file=None, today=None, now=None, sleep=None, clock_fn=None, window=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--account", required=True, type=Decimal, help="the virtual account in dollars (no default)")
    ap.add_argument("--risks", required=True, nargs="+", help="risk per trade in percent of equity: 0.5 and/or 0.25")
    ap.add_argument("--dry-run", action="store_true", help="a short window; writes no attempt line, report or manifest")
    ap.add_argument("--start", type=date.fromisoformat, help="dry run only: first scored day")
    ap.add_argument("--end", type=date.fromisoformat, help="dry run only: last day (on or before 2024-12-02)")
    ap.add_argument("--max-days", type=int, help="dry run only: score at most this many sessions")
    ap.add_argument("--max-symbols", type=int, help="dry run only: use at most this many universe symbols")
    ap.add_argument("--rate", type=int, default=RATE_PER_MINUTE, help="requests a minute (the free tier allows 200)")
    a = ap.parse_args(argv)
    try:
        with _early_closes_read_once():
            return _run(a, client, trading_client, request_builder, assets_request_builder, root, env_file, today,
                        now, sleep, clock_fn, window)
    except intake.ProbeRefused as e:
        print(f"STOPPED: {e}", file=sys.stderr)
        return 2
    except FetchStop as e:
        print(f"STOPPED: {e}", file=sys.stderr)
        return 3
    except (RunRefused, intake.IntakeError, universe.UniverseError, attempts.AttemptsError, score.ScoreError,
            sim.SimError, scan.ScanError, clock.ClockError, engine_data.DataError, governor.LimitsError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
