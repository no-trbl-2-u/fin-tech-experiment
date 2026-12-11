"""Plan spec 40, chunk 40.3: the session trace from a transcript (A4, A5, A6)."""
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import session_trace as st  # noqa: E402
from engine.analytics_shapes import validate  # noqa: E402

FIX = os.path.join(ROOT, "tests", "fixtures", "session_trace")
TRANSCRIPT = os.path.join(FIX, "session-x.jsonl")
SCRIPT = os.path.join(ROOT, "scripts", "session_trace.py")


def _run(*args, env=None):
    e = dict(os.environ)
    e.pop("CLAUDE_CODE_SESSION_ID", None)
    e.update(env or {})
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, env=e, cwd=ROOT)


def _fixture_strings():
    """Every string value in the fixture files (placeholders), plus the junk line."""
    found = set()

    def walk(v):
        if isinstance(v, str):
            found.add(v)
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    for dirpath, _, names in os.walk(FIX):
        for n in names:
            for raw in open(os.path.join(dirpath, n), encoding="utf-8"):
                try:
                    walk(json.loads(raw))
                except ValueError:
                    found.add(raw.strip())
    return found


def test_a4_counts_and_times_from_the_fixture():
    tr = st.trace_from_file(TRANSCRIPT)
    validate("trace", tr)
    assert tr["status"] == "ok" and tr["reason"] is None
    assert tr["wall_seconds"] == 100.0
    assert tr["tool_calls"] == {"Bash": 2, "Read": 1}
    assert tr["tool_times"] == {"Bash": {"count": 2, "total_seconds": 14.0, "longest_seconds": 9.0},
                                "Read": {"count": 1, "total_seconds": 1.0, "longest_seconds": 1.0}}
    assert tr["model_wait"] == {"count": 2, "median_seconds": 41.5, "longest_seconds": 81.0}
    assert tr["longest_idle_seconds"] == 80.0
    assert tr["failed_calls"] == 1 and tr["compactions"] == 1
    # one message on two lines counts once; the side-chain line counts nowhere
    assert tr["tokens"] == {"model-x": {"in": 30, "out": 13, "cache_read": 300, "cache_written": 50},
                            "model-y": {"in": 30, "out": 8, "cache_read": 300, "cache_written": 10}}
    assert tr["helpers"] == [{"model": "model-h", "in": 4, "out": 6}]


def test_a4_no_fixture_text_reaches_the_output(tmp_path):
    out = tmp_path / "trace" / "2026-12-11.json"
    r = _run("--transcript", TRANSCRIPT, "--out", str(out))
    assert r.returncode == 0
    written = out.read_text()
    probe = _run("--probe", "--transcript", TRANSCRIPT, "--now", "2026-12-11T14:05:00Z")
    shown = [written, r.stdout, r.stderr, probe.stdout, probe.stderr,
             _run("--transcript", TRANSCRIPT).stdout]
    texts = {s for s in _fixture_strings() if len(s) > 3}
    assert any(s.startswith("PLACEHOLDER") for s in texts)
    for blob in shown:
        for s in texts:
            if s in ("model-x", "model-y", "model-h", "Bash", "Read", "session-x", "tool_use", "tool_result",
                     "assistant", "user", "system", "queue-operation", "thinking", "text", "message",
                     "compact_boundary"):
                continue  # the names the trace is meant to hold, and the transcript's own vocabulary
            assert s not in blob, "fixture text reached the output: %r" % s[:20]
        assert "PLACEHOLDER" not in blob
    validate("trace", json.loads(written))


def test_a4_same_input_same_bytes(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    _run("--transcript", TRANSCRIPT, "--out", str(a))
    _run("--transcript", TRANSCRIPT, "--out", str(b))
    assert a.read_bytes() == b.read_bytes()


@pytest.mark.parametrize("case", ["missing", "empty", "garbage", "no_assistant", "directory"])
def test_a5_unreadable_transcript_is_no_record_and_exit_zero(tmp_path, case):
    p = tmp_path / "t.jsonl"
    if case == "missing":
        p = tmp_path / "nope.jsonl"
    elif case == "empty":
        p.write_text("")
    elif case == "garbage":
        p.write_text("{not json\n\x00\x01\n[1,2]\n")
    elif case == "no_assistant":
        p.write_text(json.dumps({"type": "user", "timestamp": "2026-12-11T14:00:00Z",
                                 "message": {"content": "PLACEHOLDER"}}) + "\n")
    else:
        p = tmp_path
    r = _run("--transcript", str(p))
    assert r.returncode == 0
    rec = json.loads(r.stdout)
    validate("trace", rec)
    assert rec["status"] == "no_record" and rec["reason"]
    assert rec["tool_calls"] == {} and rec["tokens"] == {} and rec["wall_seconds"] is None


def test_a5_no_transcript_found_anywhere(tmp_path):
    r = _run("--projects-dir", str(tmp_path), "--cwd", str(tmp_path), "--session-id", "none-such")
    assert r.returncode == 0
    assert json.loads(r.stdout)["status"] == "no_record"


def test_a5_an_unwritable_out_still_exits_zero(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    r = _run("--transcript", TRANSCRIPT, "--out", str(blocker / "sub" / "t.json"))
    assert r.returncode == 0 and "not written" in r.stderr


def _project(tmp_path, cwd):
    """A projects dir holding this fixture as the transcript of session-x for the working directory cwd."""
    folder = tmp_path / "projects" / st.project_folder(str(cwd))
    folder.mkdir(parents=True)
    shutil.copy(TRANSCRIPT, folder / "session-x.jsonl")
    return tmp_path / "projects", folder


def test_a6_probe_finds_the_session_by_id(tmp_path):
    projects, _ = _project(tmp_path, tmp_path)
    r = _run("--probe", "--projects-dir", str(projects), "--cwd", str(tmp_path), "--now", "2026-12-11T14:05:00Z",
             env={"CLAUDE_CODE_SESSION_ID": "session-x"})
    assert r.returncode == 0
    rep = json.loads(r.stdout)
    assert rep["found"] and rep["method"] == "session_id" and rep["session_id_in_env"]
    assert rep["readable"] and rep["trace_status"] == "ok" and rep["reason"] is None
    assert rep["assistant_messages"] == 3 and rep["lines"] == 13 and rep["timestamped_lines"] == 10
    assert rep["newest_line_age_seconds"] == 200.0 and rep["looks_live"] is True
    assert rep["subagent_files"] == 0  # the copy has no sub-agent folder beside it
    stale = json.loads(_run("--probe", "--projects-dir", str(projects), "--cwd", str(tmp_path),
                            "--now", "2026-12-12T14:05:00Z", "--session-id", "session-x").stdout)
    assert stale["looks_live"] is False


def test_a6_probe_falls_back_to_the_newest_file_and_flags_a_crowd(tmp_path):
    projects, folder = _project(tmp_path, tmp_path)
    shutil.copy(TRANSCRIPT, folder / "other.jsonl")
    os.utime(folder / "session-x.jsonl", (1000, 1000))
    now = os.path.getmtime(folder / "other.jsonl") + 5
    rep = st.probe(*st.locate(None, None, str(projects), str(tmp_path))[:1],
                   st.locate(None, None, str(projects), str(tmp_path))[1], str(folder), now)
    assert rep["method"] == "newest_in_project" and rep["found"]
    assert rep["other_fresh_transcripts"] == 0
    os.utime(folder / "session-x.jsonl", (now, now))
    assert st.probe(str(folder / "other.jsonl"), "newest_in_project", str(folder), now)["other_fresh_transcripts"] == 1


def test_a6_probe_without_a_transcript_says_so(tmp_path):
    r = _run("--probe", "--projects-dir", str(tmp_path), "--cwd", str(tmp_path))
    assert r.returncode == 0
    rep = json.loads(r.stdout)
    assert rep["found"] is False and rep["trace_status"] == "no_record" and rep["reason"]


def test_probe_finds_the_helper_files_of_the_fixture():
    rep = st.probe(TRANSCRIPT, "transcript_arg", None, 0.0)
    assert rep["subagent_files"] == 1 and rep["trace_status"] == "ok"


def test_project_folder_naming():
    assert st.project_folder("/home/user/my.repo") == "-home-user-my-repo"


def test_the_script_holds_no_other_track_name_and_no_network():
    src = open(SCRIPT, encoding="utf-8").read()
    for word in ("urllib", "requests", "socket", "http.client", "subprocess"):
        assert word not in src
    assert not re.search(r"daytrade|crypto", src)
