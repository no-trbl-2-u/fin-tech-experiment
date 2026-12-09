import random
import time

import pytest

from engine.montecarlo import replay


def bench_curve(days=300, seed=1):
    rng = random.Random(seed)
    v, out = 100.0, [100.0]
    for _ in range(days - 1):
        v *= 1 + rng.gauss(0.0004, 0.012)
        out.append(v)
    return out


def half_down(vals):
    out = [vals[0]]
    for i in range(1, len(vals)):
        r = vals[i] / vals[i - 1] - 1
        out.append(out[-1] * (1 + (r / 2 if r < 0 else r)))
    return out


def test_same_seed_identical():
    b = bench_curve()
    s = half_down(b)
    assert replay(s, b, n=200, seed=5) == replay(s, b, n=200, seed=5)


def test_different_seed_differs():
    b = bench_curve()
    s = half_down(b)
    assert replay(s, b, n=200, seed=1) != replay(s, b, n=200, seed=2)


def test_identical_curves():
    b = bench_curve()
    r = replay(b, list(b), n=200)
    assert r["beat_return_rate"] == 1.0          # equal totals count (>=)
    assert r["gate_pass_rate"] == 0.0            # equal dd is never <= 0.75x dd (and dd 0 -> false)
    assert r["dd_ok_rate"] == 0.0
    assert r["return_gap_p50"] == 0.0


def test_half_loss_strategy_dd_ok():
    b = bench_curve()
    r = replay(half_down(b), b, n=300)
    assert r["beat_return_rate"] > 0.9
    assert r["dd_ok_rate"] > 0.8
    assert r["gate_pass_rate"] <= min(r["beat_return_rate"], r["dd_ok_rate"])
    assert r["strategy_dd_pct"]["p50"] < 0.75 * 0.5 + 0.5  # sanity: finite fraction


def test_validation():
    b = bench_curve(100)
    with pytest.raises(ValueError):
        replay(b, b[:-1])
    with pytest.raises(ValueError):
        replay(b[:21], b[:21], block=21)
    with pytest.raises(ValueError):
        replay(b, b, n=0)
    with pytest.raises(ValueError):
        replay(b, b, n=20001)
    with pytest.raises(ValueError):
        replay(b, b, block=0)
    with pytest.raises(ValueError):
        replay([0.0] + b[1:], b)
    with pytest.raises(ValueError):
        replay(b, [-1.0] + b[1:])


def test_percentiles_ordered_and_keys():
    b = bench_curve()
    r = replay(half_down(b), b, n=200)
    assert (r["n"], r["block"], r["seed"]) == (200, 21, 0)
    for k in ("strategy_return_pct", "benchmark_return_pct", "strategy_dd_pct"):
        assert r[k]["p5"] <= r[k]["p50"] <= r[k]["p95"]


def test_runtime():
    b = bench_curve(2000)
    t = time.time()
    replay(half_down(b), b, n=1000)
    assert time.time() - t < 5


def _beat_rate(pos, length=120, n=1500, seed=3):
    """The strategy trails the benchmark by a hair every day except one +20% day at return `pos`;
    the share of redraws where it beats the benchmark is the share that drew that day."""
    flat, strat = [100.0], [100.0]
    for k in range(length - 1):
        flat.append(flat[-1] * 1.0003)
        strat.append(strat[-1] * (1.2 if k == pos else 1.0))
    return replay(strat, flat, n=n, block=21, seed=seed)["beat_return_rate"]


def test_a25_edge_day_is_drawn_as_often_as_a_middle_day():
    first, mid = _beat_rate(0), _beat_rate(60)
    assert abs(first - mid) <= 0.05
    assert abs(_beat_rate(118) - mid) <= 0.05           # last return too
    assert _beat_rate(0) == _beat_rate(0)               # seeded run repeats
