"""Result files carry the engine commit and the data hashes (plan spec 18, chunk 18.9, acceptance A9)."""
import hashlib
import json
import os
import sys
from datetime import date

import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import run_backtest as rb  # noqa: E402
import run_grid as rg  # noqa: E402

from engine import provenance  # noqa: E402
from helpers import COSTS_PATH, relaxed_limits  # noqa: E402
from synth import weekdays, write_csv  # noqa: E402

PIN_KEYS = {"engine_commit", "engine_dirty", "limits_version", "data_sha256"}


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def test_pins_name_the_commit_the_limits_and_each_csv(tmp_path):
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    a.write_text("date,open,high,low,close,volume\n2020-01-02,1,1,1,1,0\n")
    b.write_text("x\n")
    lim = tmp_path / "lim.yaml"
    lim.write_text("mode: paper\n")
    p = provenance.pins([str(a), str(b), str(a)], str(lim))
    assert set(p) == PIN_KEYS
    assert p["data_sha256"] == {str(a): sha(a), str(b): sha(b)}
    assert p["limits_version"] == "sha256:" + sha(lim)
    assert p["engine_commit"] == provenance.UNKNOWN or len(p["engine_commit"]) == 40
    assert p["engine_dirty"] in (True, False, None)


def test_unknown_commit_when_git_is_not_there(monkeypatch):
    monkeypatch.setattr(provenance, "_git", lambda *a: None)
    assert provenance.engine_commit() == provenance.UNKNOWN and provenance.engine_dirty() is None


def _env(tmp_path):
    ds = weekdays(date(2019, 1, 2), 500)
    write_csv(tmp_path / "spy.csv", ds, [100 + i * 0.05 + (i % 30) * 0.3 for i in range(len(ds))])
    lim = relaxed_limits()
    lim.pop("daily_loss_stop_usd")
    lim["daily_loss_stop_pct"] = 50
    (tmp_path / "lim.yaml").write_text(yaml.safe_dump(lim))
    return ds


def test_a_new_backtest_file_carries_the_pins(tmp_path):
    _env(tmp_path)
    out = tmp_path / "res" / "bt.json"
    assert rb.main(["--csv", str(tmp_path / "spy.csv"), "--strategy", "buyhold", "--start", "2019-01-02",
                    "--end", "2020-06-30", "--out", str(out), "--limits", str(tmp_path / "lim.yaml"),
                    "--costs", COSTS_PATH]) == 0
    r = json.loads(out.read_text())
    assert PIN_KEYS <= set(r)
    assert r["data_sha256"] == {str(tmp_path / "spy.csv"): sha(tmp_path / "spy.csv")}
    assert r["limits_version"] == "sha256:" + sha(tmp_path / "lim.yaml")


def test_a_new_grid_file_carries_the_pins(tmp_path):
    ds = _env(tmp_path)
    write_csv(tmp_path / "qqq.csv", ds, [50 + i * 0.07 for i in range(len(ds))])
    spec = {"symbols": ["QQQ"], "csv": {"QQQ": str(tmp_path / "qqq.csv")},
            "benchmark": {"symbol": "SPY", "csv": str(tmp_path / "spy.csv")},
            "window": {"start": "2019-01-02", "end": ds[-1].isoformat()}, "holdout_years": 2,
            "strategies": [{"name": "buyhold"}], "limits": str(tmp_path / "lim.yaml"), "costs": COSTS_PATH,
            "loss_bootstrap": {"n": 5}}
    # window end minus 2 years leaves too few sessions on 500 days; use a later end inside the made-up data
    spec["window"]["end"] = "2022-12-30"
    (tmp_path / "spec.yaml").write_text(yaml.safe_dump(spec))
    (tmp_path / "exp").mkdir()
    (tmp_path / "exp" / "0901-x.md").write_text("- id: 0901\n- status: shakedown\n- grid size: 1\n")
    assert rg.main(["--spec", str(tmp_path / "spec.yaml"), "--experiment", "0901", "--out", str(tmp_path / "g.json"),
                    "--experiments-dir", str(tmp_path / "exp")]) == 0
    r = json.loads((tmp_path / "g.json").read_text())
    assert PIN_KEYS <= set(r)
    assert r["data_sha256"] == {str(tmp_path / "qqq.csv"): sha(tmp_path / "qqq.csv"),
                                str(tmp_path / "spy.csv"): sha(tmp_path / "spy.csv")}
    assert r["limits_version"] == "sha256:" + sha(tmp_path / "lim.yaml")
