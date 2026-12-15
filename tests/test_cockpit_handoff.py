"""The design handoff is intact and every board is ported or skipped (spec 41, chunk 41.?port, acceptance A?handoff).

The handoff in design/handoff/2026-12-14 is the UI's source of truth. This module guards three things: its files still
match the sha256 in manifest.json (ingest.mjs check), its port map says where each board went or why it is skipped
(port-map.mjs check, and a direct read of port.json), and its README names the three artifact links. The two node
checks follow the node gate of test_cockpit_node.py: node missing fails on a CI run (the CI environment variable is
set) and skips anywhere else.
"""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
HANDOFF = ROOT / "design" / "handoff" / "2026-12-14"
NODE_FALLBACKS = ("/opt/node22/bin/node",)
ARTIFACTS = (
    "claude.ai/artifact/XrFnaZQfNRwZ9Th8vJwcff",
    "claude.ai/artifact/VUsFJhSVbpkL3EkhAderWP",
    "claude.ai/artifact/UryZCordobbVWVCrWESXrD",
)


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


def _node_or_gate():
    node = find_node()
    if node is None:
        msg = "node is not installed: the design handoff's node checks cannot run"
        if os.environ.get("CI"):
            pytest.fail(msg + " (CI is set, so this fails and does not skip)", pytrace=False)
        pytest.skip(msg)
    return node


def _run_node(*args):
    node = _node_or_gate()
    return subprocess.run([node, *args], capture_output=True, text=True, cwd=ROOT, timeout=300)


def _port():
    return json.loads((HANDOFF / "port.json").read_text(encoding="utf-8"))


def _manifest_board_names():
    manifest = json.loads((HANDOFF / "manifest.json").read_text(encoding="utf-8"))
    return sorted({b["name"] for b in manifest["boards"]})


def test_handoff_files_match_manifest():
    r = _run_node("scripts/design/ingest.mjs", "check", "design/handoff/2026-12-14")
    assert r.returncode == 0, (r.stdout + r.stderr)[-4000:]


def test_port_map_check_passes():
    r = _run_node("scripts/design/port-map.mjs", "check")
    assert r.returncode == 0, (r.stdout + r.stderr)[-4000:]


def test_no_board_is_pending():
    boards = _port()["boards"]
    pending = [name for name, v in boards.items() if isinstance(v, dict) and "pending" in v]
    assert not pending, f"boards still pending in port.json: {', '.join(sorted(pending))}"


def test_every_board_is_ported_or_skipped_with_reason():
    for name, v in _port()["boards"].items():
        if isinstance(v, list):
            assert v and all(isinstance(f, str) and f.strip() for f in v), (
                f"board {name}: a ported board needs a non-empty list of file paths"
            )
        elif isinstance(v, dict):
            assert set(v) == {"skip"} and isinstance(v["skip"], str) and v["skip"].strip(), (
                f"board {name}: a skipped board needs a non-empty \"skip\" reason and nothing else"
            )
        elif isinstance(v, str):
            assert v.strip(), f"board {name}: a ported board needs a file path"
        else:
            pytest.fail(f"board {name}: want a file path, a list of them, or {{\"skip\": reason}}, got {v!r}")


def test_ported_files_exist_and_sit_under_cockpit_public():
    problems = []
    for name, v in _port()["boards"].items():
        files = [v] if isinstance(v, str) else v if isinstance(v, list) else []
        for f in files:
            if not f.startswith("cockpit/public/"):
                problems.append(f"board {name}: {f} is not under cockpit/public/")
            elif not (ROOT / f).is_file():
                problems.append(f"board {name}: {f} does not exist")
    assert not problems, "\n".join(problems)


def test_every_manifest_board_has_a_port_entry():
    mapped = _port()["boards"]
    missing = [n for n in _manifest_board_names() if n not in mapped]
    assert not missing, f"boards in manifest.json with no entry in port.json: {', '.join(missing)}"


def test_readme_names_the_three_artifacts():
    text = (HANDOFF / "README.md").read_text(encoding="utf-8")
    missing = [a for a in ARTIFACTS if a not in text]
    assert not missing, f"README.md does not name: {', '.join(missing)}"
