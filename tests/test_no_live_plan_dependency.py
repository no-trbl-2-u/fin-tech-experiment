"""Plan/17, chunk 17.3, acceptance A3: no test result depends on what the owner or a loop has filed in a live plan file.

Two checks. The first reads the test sources: none reads `plan/CANDIDATES.md`, `plan/AUDIT.md` or `plan/ARCHIVE.md` from the
repo root. The second is the proof: it copies the repo to a temporary folder, adds made-up rows to those three files, and
runs every test file that names a plan file against the copy. A test that assumed the live file was empty would fail there.
The live files are never touched.
"""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).name
PLAN_FILES = ("CANDIDATES.md", "AUDIT.md", "ARCHIVE.md")
NAMES = re.compile(r"CANDIDATES\.md|AUDIT\.md|ARCHIVE\.md|ROOT\s*/\s*[\"']plan[\"']")
LIVE_READ = re.compile(r"(ROOT|REPO|bd\.ROOT)\s*/\s*[\"']plan[\"']")

MADE_UP = {
    "CANDIDATES.md": "\n### [ ] [score 9.1] A made-up candidate that no test may count on\n- proposed: 2026-12-06, by a test\n",
    "AUDIT.md": "\n### [ ] [needs-user-call] A made-up audit row that no test may count on\n- category: test\n",
    "ARCHIVE.md": "\n- 2026-12-06 · 99.9 · A made-up archive line that no test may count on · 0000000..0000000\n",
}


def source_files():
    return sorted(p for p in (ROOT / "tests").glob("test_*.py") if p.name != HERE)


def plan_reading_tests():
    return [p for p in source_files() if NAMES.search(p.read_text(encoding="utf-8"))]


def test_no_test_reads_a_live_plan_file_from_the_repo_root():
    readers = [p.name for p in source_files() if LIVE_READ.search(p.read_text(encoding="utf-8"))]
    assert not readers, f"these tests read the live plan folder: {', '.join(readers)}"


def test_the_tests_that_name_a_plan_file_are_found():
    names = {p.name for p in plan_reading_tests()}
    assert {"test_loop_idea.py", "test_pr_hold.py", "test_daily_loop_skill.py"} <= names


@pytest.mark.skipif(os.environ.get("FIN_PLAN_COPY_RUN") == "1", reason="already running inside the proof's copy")
def test_the_plan_reading_tests_pass_with_rows_added_to_the_live_plan_files(tmp_path):
    copy = tmp_path / "repo"
    ignore = shutil.ignore_patterns(".git", "data", "findings-dump", "research", "node_modules", "__pycache__",
                                    ".pytest_cache")
    shutil.copytree(ROOT, copy, ignore=ignore)
    for name in PLAN_FILES:
        target = copy / "plan" / name
        text = target.read_text(encoding="utf-8")
        target.write_text(text + MADE_UP[name], encoding="utf-8", newline="\n")
    files = [str(copy / "tests" / p.name) for p in plan_reading_tests()]
    assert files
    parallel = ["-n", "4"] if importlib.util.find_spec("xdist") else []     # same tests, same copy; only run side by side
    r = subprocess.run([sys.executable, "-I", "-m", "pytest", "-q", "-p", "no:cacheprovider", *parallel, *files], cwd=copy,
                       capture_output=True, text=True, timeout=600, env={**os.environ, "FIN_PLAN_COPY_RUN": "1"})
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]
