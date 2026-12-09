"""`.gitignore` keeps local simulation output out of git, but not `.env.example` (plan/09, chunk
09.5, acceptance A6).

Asks git itself (`git check-ignore`) rather than parsing the file, so the test tracks whatever
git actually decides. Skips if `git` is missing.
"""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def _is_ignored(path: str) -> bool:
    result = subprocess.run(
        ["git", "check-ignore", "-q", path],
        cwd=ROOT,
        capture_output=True,
    )
    return result.returncode == 0


@pytest.mark.parametrize("path", [".env", ".env.local"])
def test_env_files_stay_ignored(path):
    assert _is_ignored(path)


def test_env_example_is_not_ignored():
    assert not _is_ignored(".env.example")


@pytest.mark.parametrize("path", ["data/forward/SPY.csv", "results/forward/x.json"])
def test_local_simulation_output_is_ignored(path):
    assert _is_ignored(path)


def test_intraday_bars_are_ignored():
    assert _is_ignored("data/intraday/SPY_5min.csv")
    assert _is_ignored("data/intraday/manifest.json")
