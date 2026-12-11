"""Which coins are eligible on a UTC day, from earlier data only (spec 36, chunk 36.3, A4; D?cdt-universe).

The floors are fixed in the spec before any bar is seen (confidence 40: guesses, not tuned):
- WARMUP_DAYS: a coin needs at least 30 full prior UTC days of 5-minute bars (its first bar is on or before day - 30);
- MIN_COVERAGE: at least 95% of the 8,640 five-minute slots of those 30 days have a bar;
- TOP_N: of the coins that clear the two floors above and traded at all (median daily dollar volume above zero over
  those 30 days; close x volume summed over the day's bars, a day with no bar counting as zero), the 5 with the
  largest median are eligible that day.

The owner chose the top-5 rule on 2026-12-11 (question dialog) in place of the spec's fixed $250,000 a day, after the
dry run found that on Alpaca's own venue no coin reached it (late 2024 medians: XRP about $204k, BTC about $188k, ETH
about $98k, every other coin under $50k). `docs/experiments/intraday-crypto-test-2026-12-11.md` records the change.

Only days before `day` are read: a summary dated `day` or later is ignored by every function here, so a bar of
the day itself, or of any later day, cannot change a coin's eligibility. Eligibility is worked out every day. A
median of fewer than 3 eligible coins a day stops the run before any version runs (check_median); the floors are not
then changed to fit.

summaries[symbol] = {date: (dollar_volume, bar_count)} from day_summaries(bars). eligible_coins returns the
coins in sizing order (larger median dollar volume first, then A to Z), which the replay uses when two coins trigger
on the same bar.
"""
import statistics
from datetime import timedelta

from engine.intraday import crypto_intake as intake

WARMUP_DAYS = 30
MIN_COVERAGE = 0.95
TOP_N = 5                                            # owner, 2026-12-11: the 5 largest by prior median dollar volume
SLOTS_PER_DAY = intake.SLOTS                         # 288
MIN_MEDIAN_ELIGIBLE = 3


class FloorsError(ValueError):
    """The run must stop: too few coins clear the floors."""


def day_summaries(bars):
    """{date: (dollar volume, bar count)} of a coin's 5-minute bars (objects with .dt, .close, .volume)."""
    out = {}
    for b in bars:
        d = b.dt.date()
        dollars, n = out.get(d, (0.0, 0))
        out[d] = (dollars + b.close * b.volume, n + 1)
    return out


def check_day(summary, day):
    """How one coin stands on `day`, from the summaries of days before it only."""
    window = [day - timedelta(days=k) for k in range(WARMUP_DAYS, 0, -1)]      # day-30 .. day-1
    earlier = [d for d in summary if d < day]
    warm = bool(earlier) and min(earlier) <= window[0]
    dollars = [summary[d][0] if d in summary else 0.0 for d in window]
    median = statistics.median(dollars)
    coverage = sum(summary[d][1] for d in window if d in summary) / (WARMUP_DAYS * SLOTS_PER_DAY)
    reasons = []
    if not warm:
        reasons.append("warm_up")
    if median <= 0:
        reasons.append("no_volume")
    if coverage < MIN_COVERAGE:
        reasons.append("coverage")
    return {"eligible": not reasons, "warm": warm, "median_dollar_volume": median, "coverage": coverage,
            "reasons": reasons}


def eligible_coins(summaries, day):
    """The symbols eligible on `day`: of the coins that clear check_day, the TOP_N with the largest median dollar
    volume over the 30 prior days, in sizing order (larger median first, then A to Z)."""
    got = []
    for sym, summary in summaries.items():
        r = check_day(summary, day)
        if r["eligible"]:
            got.append((-r["median_dollar_volume"], sym))
    return [sym for _m, sym in sorted(got)[:TOP_N]]


def eligibility_by_day(summaries, days):
    """{day: [symbols in sizing order]} for each day asked."""
    return {d: eligible_coins(summaries, d) for d in days}


def eligible_counts(by_day):
    """{ISO date: number of eligible coins}, the figure the report records each day."""
    return {d.isoformat(): len(v) for d, v in sorted(by_day.items())}


def median_eligible(by_day):
    if not by_day:
        raise FloorsError("no days to count")
    return statistics.median(len(v) for v in by_day.values())


def check_median(by_day):
    """Return the median eligible count a day; raise FloorsError when it is under MIN_MEDIAN_ELIGIBLE."""
    m = median_eligible(by_day)
    if m < MIN_MEDIAN_ELIGIBLE:
        raise FloorsError(f"the median number of eligible coins a day is {m:g}, under {MIN_MEDIAN_ELIGIBLE}: the run "
                          "stops before any version is run, and the floors are not changed to fit (needs the owner)")
    return m


def inactive_ever_eligible(by_day, inactive_symbols):
    """Coins that were eligible on some day and are listed inactive now: (sorted symbols, count). Reported."""
    ever = set()
    for v in by_day.values():
        ever.update(v)
    got = sorted(ever & set(inactive_symbols))
    return got, len(got)


def summaries_from_folder(symbols, folder):
    """Load each coin's stored file (hash and validation as on any load) and summarise it; a coin with no file is
    left out."""
    out = {}
    for sym in symbols:
        p = intake.path_of(sym, folder)
        if p.exists():
            out[sym] = day_summaries(intake.load_5min(p))
    return out
