"""Plan 40 / spec 42 end to end, the records every track shares (placeholder chunk 40.?records-e2e).

  - buy and hold: the daily paper run's decision line carries `inputs` (42.5), written by the real `main()`.
  - every session track (stock, crypto, options): the stamp and trace command lines are the ones each skill prints, run
    with the skill's own flags (the model and task placeholders filled, the output moved to a temp folder, a transcript
    fixture given to the trace), and the files written pass `engine.analytics_shapes`.
Nothing is written to the repo's results/ or data/.
"""
import json
import os
import re
import shlex
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

from engine.analytics_shapes import validate  # noqa: E402
import session_stamp  # noqa: E402
import session_trace  # noqa: E402
from test_daily_paper_run import env, go, _decision  # noqa: E402,F401

TRANSCRIPT = ROOT / "tests" / "fixtures" / "session_trace" / "session-x.jsonl"
TRACKS = [("day-trader", "daytrade"), ("crypto-trader", "cryptotrade"), ("options-trader", "spreadtrade")]


def test_the_buy_and_hold_decision_line_carries_inputs_ending_in_the_weight(env):
    assert go(env) == 0
    d = _decision(env)
    assert isinstance(d["inputs"], list) and d["inputs"]
    last = d["inputs"][-1]
    assert set(last) == {"rule", "as_of", "window", "measured", "steps", "weight"}
    assert last["weight"] == d["targets"]["SPY"]


def skill_command(skill, script):
    """The skill's own `python3 scripts/<script>` line, as an argv without the interpreter and the script."""
    text = (ROOT / ".claude" / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
    (line,) = [ln for ln in text.splitlines() if ln.startswith(f"python3 scripts/{script}.py")]
    return shlex.split(line)[2:]


def move(argv, tmp, track):
    """The skill's flags, with its repo-relative paths made absolute and its output sent to the temp folder."""
    argv = list(argv)
    for i, a in enumerate(argv):
        if a in ("--skill", "--config"):
            argv[i + 1] = str(ROOT / argv[i + 1])
        elif a == "--out":
            argv[i + 1] = str(tmp / track / Path(argv[i + 1]).parent.name / Path(argv[i + 1]).name)
        elif argv[i] in ("MODEL_ID", "TASK_NAME"):
            argv[i] = "model-x" if a == "MODEL_ID" else "task-y"
    return argv


@pytest.mark.parametrize("skill,track", TRACKS)
def test_each_tracks_stamp_command_writes_a_valid_stamp(skill, track, tmp_path):
    argv = move(skill_command(skill, "session_stamp"), tmp_path, track)
    assert session_stamp.main(argv) == 0
    (f,) = (tmp_path / track / "stamps").glob("*.json")
    rec = json.loads(f.read_text(encoding="utf-8"))
    validate("stamp", rec)
    assert re.fullmatch(r"[0-9a-f]{64}", rec["skill_sha256"]) and re.fullmatch(r"[0-9a-f]{64}", rec["config_sha256"])
    assert rec["model"] != "unknown" or "--model" not in argv


@pytest.mark.parametrize("skill,track", TRACKS)
def test_each_tracks_trace_command_writes_a_valid_trace_from_a_transcript(skill, track, tmp_path):
    argv = move(skill_command(skill, "session_trace"), tmp_path, track) + ["--transcript", str(TRANSCRIPT)]
    assert session_trace.main(argv) == 0
    (f,) = (tmp_path / track / "traces").glob("*.json")
    rec = json.loads(f.read_text(encoding="utf-8"))
    validate("trace", rec)
    assert rec["status"] == "ok" and rec["tool_calls"] and rec["tokens"]
