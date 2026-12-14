"""The node tests of cockpit/ run from pytest (spec 41, chunk 41.1).

`node --test` runs every cockpit/test/*.test.mjs. Node missing is a failure on a CI run (the CI environment variable is
set) and a skip anywhere else, so a CI run never passes with the cockpit's tests unrun.
"""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "cockpit" / "test"
NODE_FALLBACKS = ("/opt/node22/bin/node",)


def find_node(env=None, fallbacks=NODE_FALLBACKS):
    """The node binary, or None."""
    path = (env or os.environ).get("PATH")
    found = shutil.which("node", path=path)
    if found:
        return found
    for f in fallbacks:
        if os.access(f, os.X_OK):
            return f
    return None


def on_ci(env=None):
    return bool((env or os.environ).get("CI"))


def _node_or_gate(env=None, fallbacks=NODE_FALLBACKS):
    node = find_node(env, fallbacks)
    if node is None:
        msg = "node is not installed: the cockpit's node tests cannot run"
        if on_ci(env):
            pytest.fail(msg + " (CI is set, so this fails and does not skip)", pytrace=False)
        pytest.skip(msg)
    return node


def test_node_tests_exist():
    assert sorted(TESTS.glob("*.test.mjs")), "cockpit/test has no *.test.mjs"


def test_cockpit_node_tests_pass():
    node = _node_or_gate()
    files = sorted(str(p) for p in TESTS.glob("*.test.mjs"))
    r = subprocess.run([node, "--test", *files], capture_output=True, text=True, cwd=ROOT, timeout=300)
    assert r.returncode == 0, (r.stdout + r.stderr)[-4000:]


def test_missing_node_fails_on_ci_and_skips_off_ci():
    """The gate itself: no node on a CI run fails, off CI it skips."""
    empty = {"PATH": ""}
    assert find_node(empty, fallbacks=()) is None
    with pytest.raises(pytest.fail.Exception):
        _node_or_gate({"PATH": "", "CI": "true"}, fallbacks=())
    with pytest.raises(pytest.skip.Exception):
        _node_or_gate({"PATH": ""}, fallbacks=())
