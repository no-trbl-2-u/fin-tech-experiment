"""plan 23 chunk 23.4: a buyhold item takes `out` (the idle share rotates into a second symbol), as trend items do."""
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import grid  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from helpers import COSTS_PATH, relaxed_limits  # noqa: E402
from synth import weekdays, write_csv  # noqa: E402

# total_return of {buyhold, vol_target 0.05} on the made-up bars below, from the engine before `out` was read on buyhold
NO_OUT_TOTAL_RETURN = -0.24599190073409316


def _raw(t, with_bil=True):
    dates = weekdays(date(2018, 1, 2), 700)
    write_csv(t / "qqq.csv", dates, [100 + (i % 50) * 0.8 + i * 0.05 for i in range(len(dates))])
    write_csv(t / "bil.csv", dates, [90 + i * 0.001 for i in range(len(dates))])
    lim = relaxed_limits()
    lim.pop("daily_loss_stop_usd")
    lim["daily_loss_stop_pct"] = 50
    lim["index_etf_symbols"] = ["QQQ", "BIL"]
    (t / "limits.yaml").write_text(yaml.safe_dump(lim))
    csv = {"QQQ": str(t / "qqq.csv")}
    if with_bil:
        csv["BIL"] = str(t / "bil.csv")
    return {"symbols": ["QQQ"], "csv": csv, "benchmark": {"symbol": "QQQ", "csv": str(t / "qqq.csv")},
            "window": {"start": "2018-01-02", "end": dates[-1].isoformat()}, "holdout_years": 2,
            "strategies": [{"name": "buyhold", "vol_target": 0.05}], "dials": {"cost_multiplier": [1]},
            "limits": str(t / "limits.yaml"), "costs": COSTS_PATH, "loss_bootstrap": {"n": 1}}


def test_buyhold_out_rotates_and_fills_both_symbols(tmp_path, monkeypatch):
    raw = _raw(tmp_path)
    raw["strategies"][0]["out"] = "BIL"
    fills = Counter()
    orig = Ledger.append

    def spy(self, kind, payload, *a, **k):
        if kind == "fill":
            fills[payload.get("symbol")] += 1
        return orig(self, kind, payload, *a, **k)
    monkeypatch.setattr(Ledger, "append", spy)
    r = grid.run_grid(grid.load_spec(raw))
    assert r["results"][0]["combo"]["out"] == "BIL"
    assert fills["QQQ"] > 0 and fills["BIL"] > 0


def test_buyhold_out_must_be_in_csv(tmp_path):
    raw = _raw(tmp_path, with_bil=False)
    raw["strategies"][0]["out"] = "BIL"
    with pytest.raises(grid.GridError):
        grid.load_spec(raw)


def test_buyhold_without_out_is_unchanged(tmp_path):
    r = grid.run_grid(grid.load_spec(_raw(tmp_path)))
    assert "out" not in r["results"][0]["combo"]
    assert r["results"][0]["metrics"]["total_return"] == pytest.approx(NO_OUT_TOTAL_RETURN, abs=1e-12)


def test_crosscheck_specs_name_the_same_rule():
    root = Path(__file__).resolve().parent.parent
    a = grid.load_spec("docs/checkins/2026-12-18a-bil-crosscheck-rate-file.yaml", root=str(root))
    b = grid.load_spec("docs/checkins/2026-12-18b-bil-crosscheck-bil-bars.yaml", root=str(root))
    (_, _, out_a, *rest_a), (_, _, out_b, *rest_b) = a["strategies"][0], b["strategies"][0]
    assert rest_a == rest_b == [0.15, None, None] and out_a is None and out_b == "BIL"
    assert a["cash_rate"] and not b["cash_rate"] and a["start"] == b["start"] and a["end"] == b["end"]
