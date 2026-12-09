"""Price-only regime tags and the loss post-mortem (plan/18, chunk 18.12, acceptance A12).

Pure functions on curves of [date, value] pairs: no file, no network. Spec: docs/specs/loop-log.md,
"Regime tags and the loss post-mortem".

A day's regime comes from the benchmark's prices alone (no news, no other data, ADR-0012):
- trend: "up" when the close is at or above the mean of the last TREND_DAYS closes, else "down";
- volatility: "volatile" when the annualised spread of the last VOL_DAYS daily returns is at least
  VOLATILE, else "calm".
The tag is "<trend>-<volatility>", or "unknown" until there are 21 closes: VOL_DAYS returns need VOL_DAYS + 1
closes, so a curve of 20 closes tags its last day unknown and the 21st close is the first one tagged.
"""
import math

TREND_DAYS = 20
VOL_DAYS = 20
VOLATILE = 0.20              # annualised: SPY's long-run daily spread is about 0.17-0.19
WORST_N = 5
MIN_EPISODE = 0.01           # a drawdown under 1% is not an episode
UNKNOWN = "unknown"
REGIMES = ("up-calm", "up-volatile", "down-calm", "down-volatile")   # every tag but UNKNOWN


def tags(curve):
    """[[date, tag], ...], one per point of `curve`."""
    vals = [v for _, v in curve]
    out = []
    for i, (d, v) in enumerate(curve):
        if i + 1 < TREND_DAYS or i < VOL_DAYS:
            out.append([d, UNKNOWN])
            continue
        window = vals[i + 1 - TREND_DAYS:i + 1]
        trend = "up" if v >= math.fsum(window) / len(window) else "down"
        rets = [vals[j] / vals[j - 1] - 1 for j in range(i + 1 - VOL_DAYS, i + 1)]
        m = math.fsum(rets) / len(rets)
        sd = math.sqrt(math.fsum((r - m) ** 2 for r in rets) / (len(rets) - 1))
        out.append([d, f"{trend}-{'volatile' if sd * math.sqrt(252) >= VOLATILE else 'calm'}"])
    return out


def worst_days(curve, bench, regimes, n=WORST_N):
    """The `n` days with the lowest return of `curve`, worst first: date, return, the benchmark's, regime.
    The regime is the tag of the close before the day, the regime the day began in (a day's own fall can
    change its own tag)."""
    tag = dict((d, t) for d, t in regimes)
    bmap = dict((d, v) for d, v in bench)
    days = []
    for (d0, a), (d, b) in zip(curve, curve[1:]):
        br = None if d0 not in bmap or d not in bmap else round(bmap[d] / bmap[d0] - 1, 6)
        days.append({"date": d, "return": round(b / a - 1, 6), "benchmark_return": br, "regime": tag.get(d0, UNKNOWN)})
    return sorted(days, key=lambda x: (x["return"], x["date"]))[:n]


def episodes(curve, regimes, minimum=MIN_EPISODE):
    """Each drawdown of `curve` of at least `minimum`: peak, trough, recovered (date or null), depth, sessions
    from peak to trough, and the regime on the trough day. Oldest first."""
    tag = dict((d, t) for d, t in regimes)
    out, peak, pk_d, trough, tr_d = [], None, None, None, None

    def close(rec):
        if peak is not None and trough is not None and 1 - trough / peak >= minimum:
            ds = [d for d, _ in curve]
            out.append({"peak": pk_d, "trough": tr_d, "recovered": rec, "depth": round(1 - trough / peak, 6),
                        "sessions_down": ds.index(tr_d) - ds.index(pk_d), "regime_at_trough": tag.get(ds[ds.index(tr_d) - 1], UNKNOWN)})

    for d, v in curve:
        if peak is None or v >= peak:
            if trough is not None:
                close(d)
            peak, pk_d, trough, tr_d = v, d, None, None
        elif trough is None or v < trough:
            trough, tr_d = v, d
    if trough is not None:
        close(None)
    return out


def postmortem(curve, bench, previous=None):
    """The post-mortem of one rule's curve against the benchmark's: regimes (from the benchmark), worst days,
    episodes, and `since_last` against `previous` (the last post-mortem, or None)."""
    regimes = tags(bench)
    worst = worst_days(curve, bench, regimes)
    eps = episodes(curve, regimes)
    since = {"previous_date": None, "new_worst_days": [d["date"] for d in worst], "new_episodes": len(eps),
             "deepest_now": max((e["depth"] for e in eps), default=0.0), "deepest_before": None, "deeper": None}
    if previous:
        old = {d["date"] for d in previous.get("worst_days") or []}
        old_eps = {e["peak"] for e in previous.get("episodes") or []}
        before = max((e["depth"] for e in previous.get("episodes") or []), default=0.0)
        since.update(previous_date=previous.get("date"), new_worst_days=[d["date"] for d in worst if d["date"] not in old],
                     new_episodes=len([e for e in eps if e["peak"] not in old_eps]), deepest_before=before,
                     deeper=since["deepest_now"] > before)
    return {"regimes": regimes, "worst_days": worst, "episodes": eps, "since_last": since}
