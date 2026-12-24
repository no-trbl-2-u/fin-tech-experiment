"""scripts/session_pr_check.py: a session pull request holds every file it must land. No network."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import session_pr_check as spc  # noqa: E402

D = "2026-12-23"
NOTES = {"daytrade": "daytrade-sessions", "cryptotrade": "crypto-sessions", "spreadtrade": "spread-sessions"}


def session(track="daytrade", tag=""):
    r = f"results/{track}"
    return {f"docs/experiments/{NOTES[track]}/{D}{tag}.md": "# Session\nAll five records were written.",
            f"{r}/{D}.json": json.dumps({"session_date": D}), f"{r}/{D}.md": "# Day",
            f"{r}/analytics/{D}.json": json.dumps({"date": D, "day": {"date": D}}),
            f"{r}/calls/{D}.jsonl": '{"a": 1}\n{"a": 2}\n', f"{r}/candidates/{D}.jsonl": '{"a": 1}\n',
            f"{r}/stamps/{D}.json": '{"model": "unknown"}', f"{r}/traces/{D}.json": '{"status": "ok"}'}


def run(files, added=None):
    return spc.check(list(files) if added is None else added, files.get)


@pytest.mark.parametrize("track", spc.TRACKS)
def test_a_whole_session_is_ok(track):
    assert run(session(track)) == ("ok", [])


@pytest.mark.parametrize("path", list(session()))
def test_any_one_missing_file_is_named(path):
    files = session()
    del files[path]
    word, problems = run(files)
    assert word == "incomplete" and len(problems) == 1 and problems[0].startswith(path)


@pytest.mark.parametrize("record,said", [
    ("candidates", "Written: analytics, calls, stamp, trace. Not written: candidates (none was run)."),
    ("stamp", "No stamp today, the script failed."), ("trace", "The trace was not written; it timed out."),
    ("calls", "Not written: the call log.")])
def test_a_gap_the_note_explains_is_ok_and_excuses_only_that_record(record, said):
    files = session()
    files[f"docs/experiments/daytrade-sessions/{D}.md"] = said
    del files[f"results/daytrade/{spc.RECORDS[record][0].format(d=D)}"]
    assert run(files) == ("ok", [])
    other = "analytics"
    del files[f"results/daytrade/{spc.RECORDS[other][0].format(d=D)}"]
    assert run(files)[0] == "incomplete"


def test_the_day_report_cannot_be_explained_away():
    files = session()
    files[f"docs/experiments/daytrade-sessions/{D}.md"] = "Not written: the report. No report today."
    del files[f"results/daytrade/{D}.json"]
    assert run(files)[0] == "incomplete"


@pytest.mark.parametrize("path,text,why", [
    (f"results/daytrade/{D}.json", "{", "not valid JSON"),
    (f"results/daytrade/{D}.json", '{"session_date": "2026-12-22"}', "is for 2026-12-22"),
    (f"results/daytrade/calls/{D}.jsonl", '{"a": 1}\nnope\n', "not valid JSON"),
    (f"results/daytrade/calls/{D}.jsonl", "[1]\n", "not a JSON object"),
    (f"results/daytrade/traces/{D}.json", " ", "is empty"),
    (f"docs/experiments/daytrade-sessions/{D}.md", "", "missing or empty")])
def test_a_broken_file_is_a_problem(path, text, why):
    word, problems = run({**session(), path: text})
    assert word == "incomplete" and any(why in p for p in problems)


def test_a_dry_session_needs_no_analytics_stamp_or_trace():
    files = session("spreadtrade", "-dry")
    for sub in ("analytics", "stamps", "traces"):
        del files[f"results/spreadtrade/{sub}/{D}.json"]
    assert run(files) == ("ok", [])
    del files[f"results/spreadtrade/calls/{D}.jsonl"]
    assert run(files)[0] == "incomplete"


def test_the_closing_tasks_have_their_own_files():
    calls = '{"a": 1}\n'
    assert run({f"results/cryptotrade/calls/flatten/{D}.jsonl": calls}) == ("ok", [])
    assert run({f"results/spreadtrade/calls/guard/{D}.jsonl": calls}) == ("ok", [])
    word, problems = run({f"results/daytrade/calls/flatten/{D}.jsonl": calls})
    assert word == "incomplete" and len(problems) == 2


def test_other_pull_requests_are_skipped():
    files = session()
    assert run(files, added=["scripts/x.py", f"docs/experiments/other/{D}.md", "results/grid-0001.json"]) == ("skip", [])
    assert run(files, added=[]) == ("skip", [])


def test_a_later_pull_request_with_one_forgotten_file_is_ok():
    assert run(session(), added=[f"results/daytrade/traces/{D}.json"]) == ("ok", [])


def fake_gh(files, fail=None):
    def gh(args):
        url = next(a for a in args if a.startswith("repos/"))
        if "/files?" in url:
            return json.dumps([[{"filename": f, "status": "added"} for f in files]]).encode()
        if "/contents/" in url:
            path = url.split("/contents/")[1].split("?")[0]
            if path == fail:
                raise spc.pri.GhError("gh failed (exit 1): gh: Server Error (HTTP 502)")
            if path not in files:
                raise spc.pri.GhError("gh failed (exit 1): gh: Not Found (HTTP 404)")
            return files[path].encode()
        return json.dumps({"head": {"sha": "abc"}, "base": {"sha": "b", "ref": "main"}, "changed_files": len(files),
                           "user": {"login": "x"}}).encode()
    return gh


def test_the_command(capsys):
    files = session()
    assert spc.main(["7", "--expect-head", "abc"], fake_gh(files)) == 0
    assert capsys.readouterr().out == "ok\n"
    gone = f"results/daytrade/traces/{D}.json"
    del files[gone]
    assert spc.main(["7"], fake_gh(files)) == 0
    out = capsys.readouterr()
    assert out.out == "incomplete\n" and gone in out.err


def test_a_github_failure_is_no_answer_and_never_a_missing_file(capsys):
    assert spc.main(["7"], fake_gh(session(), fail=f"results/daytrade/{D}.json")) == 1
    assert spc.main(["7", "--expect-head", "old"], fake_gh(session())) == 1
    assert capsys.readouterr().out == ""
