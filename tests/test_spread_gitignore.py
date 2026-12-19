"""Plan 40.?osp-ignore: the options pot's ledger and session-record folders are git-ignored; the day report is not.

Uses `git check-ignore` when git and a checkout are there, else reads .gitignore line by line. No network."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

IGNORED = [
    "data/spreadtrade/ledger.jsonl",
    "data/spreadtrade/decisions/SPY-1.json",
    "results/spreadtrade/calls/2026-12-19.jsonl",
    "results/spreadtrade/calls/guard/2026-12-19.jsonl",
    "results/spreadtrade/candidates/2026-12-19.jsonl",
    "results/spreadtrade/analytics/2026-12-19.json",
    "results/spreadtrade/stamps/2026-12-19.json",
    "results/spreadtrade/traces/2026-12-19.json",
    "results/spreadtrade/departures/2026-12-19.jsonl",      # 40.?osp-departures
]
TRACKABLE = ["results/spreadtrade/2026-12-19.json", "results/spreadtrade/2026-12-19.md"]


def _git_works():
    if not shutil.which("git") or not (ROOT / ".git").exists():
        return False
    return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--git-dir"], capture_output=True).returncode == 0


def _ignored(path):
    r = subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", path], capture_output=True)
    return r.returncode == 0


def _patterns():
    return [x.strip() for x in (ROOT / ".gitignore").read_text().splitlines() if x.strip() and not x.startswith("#")]


@pytest.mark.skipif(not _git_works(), reason="no git checkout")
@pytest.mark.parametrize("path", IGNORED)
def test_git_ignores_the_pots_ledger_and_records(path):
    assert _ignored(path), path


@pytest.mark.skipif(not _git_works(), reason="no git checkout")
@pytest.mark.parametrize("path", TRACKABLE)
def test_git_does_not_ignore_the_day_report(path):
    assert not _ignored(path), path


def test_gitignore_lists_each_folder():
    pats = _patterns()
    for p in ("data/spreadtrade/", "results/spreadtrade/calls/", "results/spreadtrade/candidates/",
              "results/spreadtrade/analytics/", "results/spreadtrade/stamps/", "results/spreadtrade/traces/",
              "results/spreadtrade/departures/"):
        assert p in pats, p
    assert not any(x in pats for x in ("results/spreadtrade/", "results/spreadtrade/*", "results/spreadtrade"))
