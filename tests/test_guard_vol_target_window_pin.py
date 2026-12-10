"""Guard for footgun vol-target-window-pin-needs-prefix: a VolTarget test on exactly `lookback + 1` closes cannot tell a
window one bar too long from the right one, because the slice clamps at 0. The series needs an outlier before the window.

Made-up closes only. `window_weight` is the rule written out with a window of `lookback + 1 + extra` closes; the real
`VolTarget.scale` must equal it at extra=0 on a series with a prefix, and the series must separate extra=0 from -1 and +1,
so the pin catches a window that is one bar too long or too short. The same helper shows the short series cannot.
"""
import math
import statistics
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from engine.strategies import BuyAndHold, Context, VolTarget  # noqa: E402
from synth import make_bars, weekdays  # noqa: E402

NOW = datetime(2030, 1, 1, tzinfo=timezone.utc)
LOOKBACK = 21
STEP = 0.01
TARGET = 0.05


def window_weight(closes, extra=0, lookback=LOOKBACK, target=TARGET, step=STEP, periods=252):
    """The rule by hand on the last `lookback + 1 + extra` closes (the slice clamps at 0, as the real one does)."""
    w = closes[max(0, len(closes) - (lookback + 1 + extra)):]
    rets = [w[i] / w[i - 1] - 1 for i in range(1, len(w))]
    vol = statistics.stdev(rets) * math.sqrt(periods)
    return math.floor(min(1.0, target / vol) / step + 1e-9) * step


def calm(n, start=100.0):
    out = [start]
    for i in range(n - 1):
        out.append(out[-1] * (1 + (0.002 + 0.0004 * i) * (1 if i % 2 else -1)))
    return out


def with_prefix(lookback=LOOKBACK):
    """An outlier return one bar before the window, then a calm window: closes[-lookback - 2] -> closes[-lookback - 1]."""
    tail = calm(lookback + 1)
    head = calm(10)
    jump = head[-1] * 1.25
    scale = jump / tail[0]
    return head + [c * scale for c in tail]


def real_weight(closes):
    bars = make_bars(weekdays(date(2024, 1, 1), len(closes)), closes)
    return VolTarget(BuyAndHold("SPY"), target=TARGET, lookback=LOOKBACK, step=STEP).scale(bars, Context(NOW, False, True))


def test_the_prefix_series_tells_the_window_length_apart():
    s = with_prefix()
    right = window_weight(s, 0)
    assert window_weight(s, 1) < right - 0.1                   # one bar too long reaches the outlier
    assert window_weight(s, -1) != right                       # one bar too short drops the first return


def test_a_series_of_exactly_lookback_plus_one_closes_cannot():
    s = calm(LOOKBACK + 1)
    assert window_weight(s, 0) == window_weight(s, 1) == window_weight(s, 5)   # the trap: all the same


def test_the_real_vol_target_uses_exactly_lookback_plus_one_closes():
    s = with_prefix()
    assert real_weight(s) == pytest.approx(window_weight(s, 0))
    assert real_weight(s) != pytest.approx(window_weight(s, 1))
    assert real_weight(s) != pytest.approx(window_weight(s, -1))


def test_a_one_bar_too_long_window_would_fail_the_pin():
    """Broken copy: the same class with a window one bar longer. The pin above must see it."""
    class Long(VolTarget):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self.lookback += 1                                 # slices one more close, and needs one more

    bars = make_bars(weekdays(date(2024, 1, 1), len(with_prefix())), with_prefix())
    broken = Long(BuyAndHold("SPY"), target=TARGET, lookback=LOOKBACK, step=STEP).scale(bars, Context(NOW, False, True))
    assert broken != pytest.approx(window_weight(with_prefix(), 0))
