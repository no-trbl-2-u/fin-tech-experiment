"""Clear a latched drawdown halt or permanent stop. Owner only (24.7, D26, ADR-0038).

  python3 scripts/clear_latch.py --ledger results/paper/ledger.jsonl --latch halt --reason "checked the account"

A latch is set while its file is there or the ledger holds a safety_latch_set note for it with no later
safety_latch_cleared note, so a runner that has only the pushed ledger still sees it. This script appends the
clear note and removes the file. For the paper-run branch: run it on the PC against the ledger from the
paper-ledger branch, and push that ledger. It never runs from a workflow or the loop: it refuses when CI or
GITHUB_ACTIONS is set, or when the checkout has no untracked `.owner` file (the same test as scripts/owner.mjs,
including NEXUS_CONTRIBUTOR=1 and ownerMode false in .nexus/local.json). It also needs a terminal on stdin and
the operator to type the latch name at a prompt, so no agent shell can clear a halt.
It refuses a ledger that is missing or fails verification, a latch that is not set, and an empty reason.
Exit 0 cleared, 2 refused. Contract: docs/specs/governor.md, "Latches and drawdown limits".
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.ledger import Ledger, LedgerError  # noqa: E402
from engine.safety import LATCH_KINDS, Safety, SafetyError  # noqa: E402


def primary_root(cwd=ROOT):
    """The folder holding the common .git (a worktree's primary checkout), as scripts/owner.mjs reads it."""
    try:
        out = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=str(cwd),
                             capture_output=True, text=True, check=True).stdout.strip()
        return Path(out).parent
    except (OSError, subprocess.CalledProcessError):
        return None


def flags_allow_owner(root, env):
    """NEXUS_CONTRIBUTOR=1 or {"ownerMode": false} in .nexus/local.json switch owner mode off (as owner.mjs)."""
    if env.get("NEXUS_CONTRIBUTOR") == "1":
        return False
    try:
        v = json.loads((Path(root) / ".nexus" / "local.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True
    return not (isinstance(v, dict) and v.get("ownerMode") is False)


def is_owner(root, env=None):
    env = os.environ if env is None else env
    if root is None or not (Path(root) / ".owner").is_file():
        return False
    if not flags_allow_owner(root, env):
        return False
    try:        # a committed .owner counts for no one
        r = subprocess.run(["git", "ls-files", "--", ".owner"], cwd=str(root), capture_output=True, text=True,
                           check=True)
        return r.stdout.strip() == ""
    except (OSError, subprocess.CalledProcessError):
        return False


def main(argv=None, owner_root=None, env=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--latch", required=True, choices=LATCH_KINDS)
    ap.add_argument("--reason", required=True, help="why the owner is clearing it (kept in the ledger)")
    a = ap.parse_args(argv)
    env = os.environ if env is None else env
    if env.get("CI") or env.get("GITHUB_ACTIONS"):
        print("refused: this script is owner only and does not run on a runner")
        return 2
    root = Path(owner_root) if owner_root is not None else primary_root()
    if owner_root is not None:
        ok = (root / ".owner").is_file() and flags_allow_owner(root, env)   # a given root: its file and flags
    else:
        ok = is_owner(root, env)
    if not ok:
        print("refused: this checkout is not the owner's (no untracked .owner file)")
        return 2
    if not sys.stdin.isatty():
        print("refused: a clear needs a terminal (stdin is not a TTY)")
        return 2
    try:
        typed = input(f"Type the latch name ({a.latch}) to confirm clearing it: ")
    except (EOFError, OSError):
        typed = ""
    if typed.strip() != a.latch:
        print("refused: the typed name does not match the latch")
        return 2
    if not a.reason.strip():
        print("refused: a clear needs a reason")
        return 2
    if not os.path.isfile(a.ledger):
        print(f"refused: no ledger at {a.ledger}")
        return 2
    ledger = Ledger(a.ledger)
    if ledger.verify()[0] is not True:
        print("refused: the ledger fails verification")
        return 2
    try:
        cleared = Safety(ledger, {}).clear(a.latch, a.reason)
    except (SafetyError, LedgerError, OSError) as e:
        print(f"refused: {e}")
        return 2
    if not cleared:
        print(f"refused: {a.latch} is not latched")
        return 2
    print(f"cleared {a.latch}: note appended to {a.ledger}, file removed. Push the ledger to the paper-ledger branch.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
