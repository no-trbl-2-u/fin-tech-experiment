"""The node tests of scripts/deploy-check-cloudflare.mjs run from pytest (spec 41, chunk 41.10, A20).

Same gate as tests/test_cockpit_node.py: Node missing is a failure on a CI run and a skip anywhere else. No network.
"""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NODE_FALLBACKS = ("/opt/node22/bin/node",)
TEST = ROOT / "scripts" / "__tests__" / "deploy-check-cloudflare.test.mjs"


def _node():
    node = shutil.which("node") or next((f for f in NODE_FALLBACKS if os.access(f, os.X_OK)), None)
    if node is None:
        if os.environ.get("CI"):
            pytest.fail("node is not installed (CI is set, so this fails and does not skip)", pytrace=False)
        pytest.skip("node is not installed")
    return node


def test_deploy_check_node_tests_pass():
    node = _node()
    r = subprocess.run([node, "--test", str(TEST)], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-1000:]


def test_deploy_check_script_is_wired_and_the_old_wrapper_is_gone():
    pkg = (ROOT / "package.json").read_text(encoding="utf-8")
    assert '"deploy:check": "node scripts/deploy-check-cloudflare.mjs"' in pkg
    assert not (ROOT / "scripts" / "deploy-none.mjs").exists()
