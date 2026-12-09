"""Guard for footgun pending-body-text: runs the node test that checks skills/next/land.md and
scripts/plan/pending.mjs agree on where a loop's defaults go. No network, no git, no broker call."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def test_land_md_and_pending_parser_agree():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed: the node test was not run")
    r = subprocess.run([node, "--test", "scripts/__tests__/pending-body-text.test.mjs"],
                       cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
