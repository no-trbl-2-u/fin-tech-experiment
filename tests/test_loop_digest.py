"""The kept digest (plan/31, chunk 31.5, acceptance A12; D148): one line a day of the scorecard's own numbers.

Made-up scorecards in a temporary folder; no network, no git, no market data.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "loop_digest.py"
sys.path.insert(0, str(ROOT / "scripts"))

CARD = {
    "schema": 3,
    "forward": {"forward_start": "2026-12-03", "last_date": "2026-12-09", "days": 5, "benchmark": "SPY"},
    "totals": {"decisions": 2, "kept": 1, "changes_made": 1, "changes_scored": 1, "changes_helped": 1,
               "changes_not_tracked": 0, "changes_not_scored_yet": 0, "forward_days": 5, "too_few_days": True},
    "luck": {"rule": {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26}, "label": "QQQ weekly 26",
             "rule_note": None, "forward_days": 5, "rules_tried": 156, "forward_return": 0.21,
             "forward_return_per_year": None, "backtest_return_per_year": 0.18, "gap_per_year": None,
             "verdict": None, "t_statistic": None, "critical_value": None, "months_needed": None,
             "months_needed_floor": None, "sentence": "too early to say"},
    "changes": [{"date": "2026-12-04", "reason": "must not be copied"}],
    "baselines": {"label": "QQQ weekly 26", "entries": [
        {"id": "spy-trend", "label": "SPY 10-month trend", "status": "ran", "return": 0.1, "rule_return": 0.21,
         "ahead": True, "note": None},
        {"id": "btc-trend", "label": "BTC/USD 200-day trend", "status": "not built", "return": None,
         "rule_return": 0.21, "ahead": None, "note": "not built"}]},
    "ai_trader": {"tracked": True, "label": "AI trader", "days": 5, "forward_return": 0.02, "ahead": False,
                  "fills": 3},
}

HAND_LINE = (
    '{"date":"2026-12-09","schema":1,"forward_days":5,"too_few_days":true,"rule":"QQQ weekly 26",'
    '"totals":{"decisions":2,"kept":1,"changes_made":1,"changes_scored":1,"changes_helped":1},'
    '"luck":{"rules_tried":156,"forward_return":0.21,"forward_return_per_year":null,'
    '"backtest_return_per_year":0.18,"gap_per_year":null,"verdict":null,"t_statistic":null,'
    '"critical_value":null,"months_needed":null,"months_needed_floor":null},'
    '"baselines":[{"id":"spy-trend","return":0.1,"rule_return":0.21,"ahead":true},'
    '{"id":"btc-trend","return":null,"rule_return":0.21,"ahead":null}],'
    '"ai_trader":{"tracked":true,"ahead":false}}\n')


def run(tmp, card, date="2026-12-09", raw=None):
    sc = tmp / "scorecard.json"
    if raw is not None:
        sc.write_bytes(raw)
    else:
        sc.write_text(json.dumps(card), encoding="utf-8")
    out = tmp / "log" / "scorecard.jsonl"
    p = subprocess.run([sys.executable, str(SCRIPT), "--scorecard", str(sc), "--out", str(out), "--date", date],
                       capture_output=True, text=True)
    return p, out


def test_a12_the_made_up_scorecard_gives_the_hand_line_and_makes_the_folder(tmp_path):
    p, out = run(tmp_path, CARD)
    assert p.returncode == 0, p.stderr
    assert out.read_bytes() == HAND_LINE.encode("utf-8")
    assert "2026-12-09" in p.stdout


def test_a12_a_second_run_with_the_same_date_exits_10_and_leaves_the_bytes(tmp_path):
    run(tmp_path, CARD)
    out = tmp_path / "log" / "scorecard.jsonl"
    before = out.read_bytes()
    other = dict(CARD, luck=dict(CARD["luck"], forward_return=0.5))
    p, _ = run(tmp_path, other)
    assert p.returncode == 10 and out.read_bytes() == before


def test_a12_a_new_date_appends_a_second_line_after_the_first(tmp_path):
    run(tmp_path, CARD)
    p, out = run(tmp_path, CARD, date="2026-12-10")
    assert p.returncode == 0
    lines = out.read_text(encoding="utf-8").splitlines()
    assert [json.loads(x)["date"] for x in lines] == ["2026-12-09", "2026-12-10"]
    assert lines[0] + "\n" == HAND_LINE


def test_a12_a_scorecard_without_schema_exits_2_and_writes_nothing(tmp_path):
    card = {k: v for k, v in CARD.items() if k != "schema"}
    p, out = run(tmp_path, card)
    assert p.returncode == 2 and "loop_digest: bad input:" in p.stderr and "schema" in p.stderr
    assert not out.exists() and not out.parent.exists()


@pytest.mark.parametrize("raw", [b"not json", b"[1, 2]", b"", b"\xff\xfe"])
def test_a12_a_scorecard_that_is_not_a_json_object_exits_2(tmp_path, raw):
    p, out = run(tmp_path, None, raw=raw)
    assert p.returncode == 2 and not out.exists()


def test_a12_a_missing_scorecard_file_exits_2(tmp_path):
    p = subprocess.run([sys.executable, str(SCRIPT), "--scorecard", str(tmp_path / "none.json"),
                        "--out", str(tmp_path / "d.jsonl"), "--date", "2026-12-09"], capture_output=True, text=True)
    assert p.returncode == 2 and not (tmp_path / "d.jsonl").exists()


def test_a12_a_bad_date_exits_2(tmp_path):
    p, out = run(tmp_path, CARD, date="12/09/2026")
    assert p.returncode == 2 and not out.exists()


def test_a12_a_digest_whose_last_line_is_corrupt_or_has_no_newline_exits_2_and_is_unchanged(tmp_path):
    out = tmp_path / "log" / "scorecard.jsonl"
    out.parent.mkdir()
    for content in (HAND_LINE.encode() + b'{"date": "2026-12-08", "sch', HAND_LINE.encode().rstrip(b"\n"),
                    HAND_LINE.encode() + b"garbage\n", b'{"no_date": 1}\n'):
        out.write_bytes(content)
        p, _ = run(tmp_path, CARD, date="2026-12-10")
        assert p.returncode == 2, content
        assert out.read_bytes() == content


def test_a12_a_missing_section_or_key_reads_null_and_nothing_is_recomputed(tmp_path):
    card = {"schema": 3, "totals": {"decisions": 1, "forward_days": 0}, "luck": {"label": None}}
    p, out = run(tmp_path, card)
    assert p.returncode == 0, p.stderr
    line = json.loads(out.read_text(encoding="utf-8"))
    assert list(line) == ["date", "schema", "forward_days", "too_few_days", "rule", "totals", "luck",
                          "baselines", "ai_trader"]
    assert line["schema"] == 1 and line["forward_days"] == 0 and line["too_few_days"] is None
    assert line["rule"] is None and line["baselines"] is None and line["ai_trader"] == {"tracked": None, "ahead": None}
    assert line["totals"] == {"decisions": 1, "kept": None, "changes_made": None, "changes_scored": None,
                              "changes_helped": None}
    assert set(line["luck"].values()) == {None}


def test_a12_empty_baselines_stay_an_empty_list_and_other_keys_are_not_copied(tmp_path):
    card = dict(CARD, baselines={"entries": []})
    p, out = run(tmp_path, card)
    line = json.loads(out.read_text(encoding="utf-8"))
    assert line["baselines"] == []
    text = out.read_text(encoding="utf-8")
    for never in ("must not be copied", "sentence", "too early", "reason", "changes\""):
        assert never not in text


def test_a12_the_scorecard_the_real_script_writes_is_readable(tmp_path):
    import loop_digest
    line = loop_digest.digest(CARD, "2026-12-09")
    assert json.dumps(line, separators=(",", ":"), ensure_ascii=False) + "\n" == HAND_LINE
