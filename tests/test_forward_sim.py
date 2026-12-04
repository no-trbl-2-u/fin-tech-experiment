import os
import sys
from datetime import date

import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import forward_sim as fs  # noqa: E402

from helpers import costs, relaxed_limits
from synth import weekdays, write_csv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def setup(tmp_path, last_n_forward=10):
    ds = weekdays(date(2025, 6, 2), 400)
    ds = [d for d in ds if d < fs.FORWARD_START][-300:] + [d for d in ds if d >= fs.FORWARD_START][:last_n_forward]
    for sym, k in (("SPY", 1.0), ("QQQ", 1.5)):
        write_csv(tmp_path / f"{sym}.csv", ds, [100 + k * i * 0.1 for i in range(len(ds))])
    (tmp_path / "c.yaml").write_text(yaml.safe_dump([{"symbol": "SPY", "strategy": "buyhold"},
                                                     {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 4}]))
    (tmp_path / "r.yaml").write_text("symbol: QQQ\nstrategy: buyhold\nset_on: 2026-12-04\nreason: x\n")
    (tmp_path / "lim.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    (tmp_path / "cost.yaml").write_text(yaml.safe_dump(costs()))
    return ds


def run(tmp_path, *extra, now="2027-06-01T00:00:00"):
    return fs.main(["--now", now, "--bars-dir", str(tmp_path), "--out", str(tmp_path / "o.json"), "--candidates",
                    str(tmp_path / "c.yaml"), "--rules", str(tmp_path / "r.yaml"), "--limits",
                    str(tmp_path / "lim.yaml"), "--costs", str(tmp_path / "cost.yaml"), *extra])


def test_scores_only_after_holdout(tmp_path):
    import json
    setup(tmp_path)
    assert run(tmp_path) == 0
    r = json.loads((tmp_path / "o.json").read_text())
    assert r["days"] == 10 and r["forward_start"] == "2026-12-03"
    assert [x["label"] for x in r["results"]] == ["QQQ hold", "SPY hold", "QQQ weekly 4"]
    assert r["results"][0]["current"] and not r["results"][1]["current"]
    for x in r["results"]:
        assert x["curve"][0][0] >= "2026-12-03"
    assert r["results"][0]["total_return"] > r["results"][1]["total_return"]
    spy = r["results"][1]                       # SPY hold is the benchmark, run the same way
    assert spy["total_return"] == spy["benchmark_return"]
    assert r["benchmark_curve"][0][0] == "2026-12-03"


def test_incomplete_bar_is_dropped(tmp_path):
    import json
    ds = setup(tmp_path, last_n_forward=3)
    last = ds[-1]
    assert run(tmp_path, now=f"{last.isoformat()}T15:00:00") == 0      # mid-session on the last day
    r = json.loads((tmp_path / "o.json").read_text())
    assert r["days"] == 2 and r["last_date"] == ds[-2].isoformat()


def test_no_forward_days_yet(tmp_path):
    import json
    setup(tmp_path, last_n_forward=0)
    assert run(tmp_path) == 0
    r = json.loads((tmp_path / "o.json").read_text())
    assert r["days"] == 0 and r["results"] == []


def test_repo_candidates_valid():
    c = fs.candidates(os.path.join(ROOT, "config", "candidates.yaml"), os.path.join(ROOT, "config", "paper_rules.yaml"))
    assert c[0][1] is True and len(c) >= 2
