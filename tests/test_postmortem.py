"""Regime tags and the loss post-mortem (plan/18, chunk 18.12, acceptance A12).

Made-up curves only: no network, no market data, nothing in the holdout.
"""
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import loop_postmortem as lp  # noqa: E402

from engine import regime  # noqa: E402

QQQ_VT = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}
SKILL = (ROOT / ".claude" / "skills" / "daily-loop" / "SKILL.md").read_text(encoding="utf-8")


def days(n):
    out, d = [], date(2026, 12, 3)
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def path(values):
    return [[d, v] for d, v in zip(days(len(values)), values)]


def forward(values, bench):
    return {"forward_start": "2026-12-03", "last_date": days(len(values))[-1], "days": len(values),
            "benchmark": "SPY", "benchmark_curve": path(bench),
            "results": [{"rule": QQQ_VT, "current": True, "curve": path(values)},
                        {"rule": {"symbol": "SPY", "strategy": "buyhold"}, "current": False, "curve": path(bench)}]}


def test_a23_a_20_close_curve_tags_its_last_day_unknown_and_a_21_close_curve_does_not():
    # VOL_DAYS returns need VOL_DAYS + 1 closes (27.13, U3-D): the 21st close is the first tagged.
    assert regime.VOL_DAYS == 20 and regime.TREND_DAYS == 20
    vals = [100 * 1.001 ** i for i in range(21)]
    assert regime.tags(path(vals[:20]))[-1][1] == regime.UNKNOWN
    assert all(x[1] == regime.UNKNOWN for x in regime.tags(path(vals[:20])))
    t21 = regime.tags(path(vals))
    assert t21[-1][1] == "up-calm" and all(x[1] == regime.UNKNOWN for x in t21[:-1])


def test_a23_the_module_docstring_says_21_closes_not_20():
    doc = " ".join(regime.__doc__.split())
    assert "until there are 21 closes" in doc and "VOL_DAYS + 1" in doc
    assert "before there are TREND_DAYS closes" not in doc


def test_tags_are_unknown_early_then_trend_and_volatility():
    calm_up = [100 * 1.001 ** i for i in range(30)]
    t = regime.tags(path(calm_up))
    assert all(x[1] == "unknown" for x in t[:20]) and t[20][1] == "up-calm" and len(t) == 30
    wild_down = [100 * (0.97 if i % 2 else 1.02) ** 1 * (0.995 ** i) for i in range(30)]
    assert regime.tags(path(wild_down))[-1][1] == "down-volatile"


def test_worst_days_are_the_lowest_returns_with_the_benchmark_and_the_regime():
    v = [100, 101, 95, 96, 90, 91, 92]
    w = regime.worst_days(path(v), path([100] * 7), regime.tags(path([100] * 7)), n=2)
    assert [x["date"] for x in w] == [days(7)[4], days(7)[2]]
    assert w[0]["return"] == round(90 / 96 - 1, 6) and w[0]["benchmark_return"] == 0.0 and w[0]["regime"] == "unknown"


def _crash_curve():
    c, v = [], 100.0
    for i in range(40):
        v *= 1.0005
        c.append(v)
    c.append(v * 0.90)
    return path(c)


def test_a_crash_day_carries_the_tag_of_the_close_before_it():
    c = _crash_curve()
    t = regime.tags(c)
    assert t[-1][1] == "down-volatile" and t[-2][1] == "up-calm"          # the fall itself flips the tag
    w = regime.worst_days(c, c, t, 1)
    assert w[0]["date"] == c[-1][0] and w[0]["regime"] == "up-calm"
    e = regime.episodes(c, t)
    assert e[0]["trough"] == c[-1][0] and e[0]["regime_at_trough"] == "up-calm"


def test_episodes_from_peak_to_trough_to_recovery():
    v = [100, 110, 99, 105, 111, 111, 108.9, 109.5]
    eps = regime.episodes(path(v), [])
    d = days(len(v))
    assert eps == [{"peak": d[1], "trough": d[2], "recovered": d[4], "depth": 0.1, "sessions_down": 1,
                    "regime_at_trough": "unknown"},
                   {"peak": d[5], "trough": d[6], "recovered": None, "depth": round(1 - 108.9 / 111, 6),
                    "sessions_down": 1, "regime_at_trough": "unknown"}]          # a level high is the latest peak
    assert regime.episodes(path([100, 99.5, 101]), []) == []           # under 1%: no episode


def test_the_script_writes_the_file_and_the_next_run_reads_it(tmp_path, capsys):
    out = tmp_path / "log" / "postmortem.json"
    v = [100 + (i % 7) - (5 if i == 12 else 0) for i in range(25)]
    (tmp_path / "f.json").write_text(json.dumps(forward(v, [100 + i * 0.1 for i in range(25)])))
    assert lp.main(["--forward", str(tmp_path / "f.json"), "--out", str(out)]) == 0
    first = json.loads(out.read_text())
    assert first["label"] == "QQQ hold + vol target 15%" and len(first["regimes"]) == 25
    assert first["since_last"]["previous_date"] is None and first["worst_days"]
    v2 = v + [80, 81]                                                   # a new, deeper loss the next day
    (tmp_path / "f.json").write_text(json.dumps(forward(v2, [100 + i * 0.1 for i in range(27)])))
    assert lp.main(["--forward", str(tmp_path / "f.json"), "--out", str(out)]) == 0
    s = json.loads(out.read_text())["since_last"]
    assert s["previous_date"] == first["date"] and days(27)[25] in s["new_worst_days"] and s["deeper"] is True
    assert "since " + first["date"] in capsys.readouterr().out


def test_bad_input_is_exit_2_and_writes_nothing(tmp_path, capsys):
    out = tmp_path / "postmortem.json"
    f = forward([100, 101, 99], [100, 100, 100])
    f["results"][1]["current"] = True
    (tmp_path / "f.json").write_text(json.dumps(f))
    assert lp.main(["--forward", str(tmp_path / "f.json"), "--out", str(out)]) == 2
    assert not out.exists() and "2 rules are marked" in capsys.readouterr().err
    (tmp_path / "f.json").write_text(json.dumps(forward([100, 101, 99], [100, 100, 100])))
    out.write_text("not json")
    assert lp.main(["--forward", str(tmp_path / "f.json"), "--out", str(out)]) == 2
    assert out.read_text() == "not json"


def test_the_skill_runs_it_reads_the_last_file_and_commits_it():
    flat = " ".join(SKILL.split())
    cmd = re.search(r"`PY scripts/loop_postmortem\.py([^`]*)`", SKILL).group(1)
    assert "--forward <tmp>/forward.json" in cmd and "--out <pc>/log/postmortem.json" in cmd
    src = (ROOT / "scripts" / "loop_postmortem.py").read_text(encoding="utf-8")
    assert all(f'"{flag}"' in src for flag in re.findall(r"--[a-z-]+", cmd))
    assert "reads the last run's `<pc>/log/postmortem.json` first" in flat
    assert "no post-mortem today" in flat and "Commit the file with `log/` in step 7" in flat
    assert flat.index("loop_postmortem.py") < flat.index("6. **Decide.**")


# Chunk 25.13 (acceptance A22, finding P1-E): the last file is compared with only when it is the same rule
# and not newer; made-up curves.
def _run(tmp_path, v, rule=None, n=None):
    f = forward(v, [100 + i * 0.1 for i in range(len(v))])
    if rule is not None:
        f["results"][0]["rule"] = rule
    (tmp_path / "f.json").write_text(json.dumps(f))
    return lp.main(["--forward", str(tmp_path / "f.json"), "--out", str(tmp_path / "pm.json")])


def test_a_different_rule_in_the_last_file_is_not_compared(tmp_path):
    v = [100 + (i % 7) - (5 if i == 12 else 0) for i in range(25)]
    assert _run(tmp_path, v, {"symbol": "SPY", "strategy": "buyhold"}) == 0
    assert _run(tmp_path, v + [80, 81]) == 0                            # the rule in use is now QQQ
    s = json.loads((tmp_path / "pm.json").read_text())["since_last"]
    assert s["previous_date"] is None and s["deeper"] is None and days(27)[25] in s["new_worst_days"]


def test_a_same_day_rerun_keeps_the_earlier_since_last(tmp_path):
    v = [100 + (i % 7) - (5 if i == 12 else 0) for i in range(25)]
    assert _run(tmp_path, v) == 0
    assert _run(tmp_path, v + [80, 81]) == 0
    first = json.loads((tmp_path / "pm.json").read_text())
    assert first["since_last"]["new_worst_days"]
    assert _run(tmp_path, v + [80, 81]) == 0                            # the same forward file again
    again = json.loads((tmp_path / "pm.json").read_text())
    assert again["since_last"] == first["since_last"]


def test_an_older_forward_file_is_exit_2_and_leaves_the_stored_file(tmp_path, capsys):
    v = [100 + (i % 7) for i in range(30)]
    assert _run(tmp_path, v) == 0
    stored = (tmp_path / "pm.json").read_bytes()
    capsys.readouterr()
    assert _run(tmp_path, v[:20]) == 2
    assert (tmp_path / "pm.json").read_bytes() == stored
    assert "older" in capsys.readouterr().err


def test_an_undated_forward_file_never_overwrites_a_dated_post_mortem(tmp_path, capsys):
    v = [100 + (i % 7) for i in range(30)]
    assert _run(tmp_path, v) == 0
    stored = (tmp_path / "pm.json").read_bytes()
    assert json.loads(stored)["date"]
    f = forward([100.0], [100.0])                                        # forward_sim.py: 0 forward days
    f.update(last_date=None, days=0, benchmark_curve=[])
    for r in f["results"]:
        r["curve"] = []
    (tmp_path / "f.json").write_text(json.dumps(f))
    capsys.readouterr()
    assert lp.main(["--forward", str(tmp_path / "f.json"), "--out", str(tmp_path / "pm.json")]) == 2
    assert (tmp_path / "pm.json").read_bytes() == stored
    assert "last_date" in capsys.readouterr().err
