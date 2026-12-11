"""scripts/session_stamp.py writes a session's stamp (plan/40, chunk 40.8): valid shape, "unknown" for a missing value,
exit 0 always, nothing but --out written."""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "session_stamp.py"
sys.path.insert(0, str(ROOT))
from engine.analytics_shapes import validate  # noqa: E402


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, cwd=str(ROOT))


def test_stamp_is_valid_and_hashes_the_two_files(tmp_path):
    skill, cfg = tmp_path / "s.md", tmp_path / "c.yaml"
    skill.write_text("skill", encoding="utf-8")
    cfg.write_text("cfg", encoding="utf-8")
    out = tmp_path / "log" / "d.stamp.json"
    r = run("--skill", str(skill), "--config", str(cfg), "--model", "model-x", "--task", "task-y",
            "--started-utc", "2026-12-11T23:30:00Z", "--ended-utc", "2026-12-11T23:55:00Z", "--out", str(out))
    assert r.returncode == 0 and r.stdout == ""
    rec = json.loads(out.read_text(encoding="utf-8"))
    validate("stamp", rec)
    import hashlib
    assert rec["skill_sha256"] == hashlib.sha256(b"skill").hexdigest()
    assert rec["config_sha256"] == hashlib.sha256(b"cfg").hexdigest()
    assert (rec["model"], rec["task"]) == ("model-x", "task-y")
    assert rec["started_utc"] == "2026-12-11T23:30:00Z" and rec["ended_utc"] == "2026-12-11T23:55:00Z"
    assert run("--skill", str(skill), "--config", str(cfg), "--out", str(tmp_path / "again.json")).returncode == 0


def test_missing_values_are_unknown_and_exit_is_zero(tmp_path):
    r = run("--skill", str(tmp_path / "none.md"))
    assert r.returncode == 0
    rec = json.loads(r.stdout)
    validate("stamp", rec)
    assert rec["skill_sha256"] == rec["config_sha256"] == rec["model"] == rec["task"] == "unknown"
    assert rec["started_utc"] is None and rec["ended_utc"] is None


def test_bad_time_is_left_null_and_a_failed_write_still_exits_zero(tmp_path):
    r = run("--started-utc", "yesterday")
    assert r.returncode == 0 and json.loads(r.stdout)["started_utc"] is None and "left null" in r.stderr
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")
    r = run("--out", str(blocker / "sub" / "x.json"))
    assert r.returncode == 0 and "could not write" in r.stderr


def test_the_script_names_no_pot_and_makes_no_network_call():
    src = SCRIPT.read_text(encoding="utf-8")
    assert not re.search(r"daytrade|crypto|intraday|socket|urllib|requests|http", src, re.I)
