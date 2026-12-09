"""Helpers for persisting the run ledger to the 'paper-ledger' git branch (ADR-0016).

This module only judges files; the git checkout, commit and push happen in the workflow
(.github/workflows/paper-run.yml). It never runs git and never touches the network.

prepare_update(old_path, new_path) -> (ok, reason)
  old_path: the ledger as stored on the branch (None or missing = first run).
  new_path: the ledger this run produced.
  ok only if (a) the old file's hash chain verifies, (b) the new file's hash chain
  verifies, and (c) the new file is a STRICT extension of the old one: the old file's
  bytes are an exact prefix of the new file's and the new file has at least one more
  record. An equal file is refused ("no new records") so the workflow does not make an
  empty commit; the caller may treat that reason as a clean no-op. An EMPTY new file with a
  non-empty stored ledger is refused ("new ledger is empty", exit 1), as a shorter file is
  (27.8); empty with nothing stored stays "no new records".
  Limit: truncation of the stored ledger that happened before this check cannot be
  seen from the files alone (ledger.py says the same); the branch's git history is the
  second witness.

Run as `python -m engine.ledger_branch OLD NEW`: exit 0 ok, 1 refused, 3 nothing new.
"""
import os
import sys

from engine.ledger import Ledger

NO_NEW = "no new records"


def _verify(path, label):
    try:
        ok, bad = Ledger(path).verify()
    except Exception as e:
        return False, f"{label} ledger unreadable ({type(e).__name__})"
    if not ok:
        return False, f"{label} ledger hash chain fails at seq {bad}"
    return True, ""


def _bytes(path):
    with open(path, "rb") as f:
        return f.read()


def prepare_update(old_path, new_path):
    if not new_path or not os.path.exists(new_path):
        return False, "new ledger file is missing"
    ok, why = _verify(new_path, "new")
    if not ok:
        return False, why
    new = _bytes(new_path)
    if not new:
        if old_path and os.path.exists(old_path) and os.path.getsize(old_path) > 0:
            return False, "new ledger is empty but the remote ledger has records (a run that lost its ledger?)"
        return False, NO_NEW
    if not new.endswith(b"\n"):
        return False, "new ledger does not end with a newline"
    old = b""
    if old_path and os.path.exists(old_path):
        ok, why = _verify(old_path, "remote")
        if not ok:
            return False, why
        old = _bytes(old_path)
    if old and not new.startswith(old):
        return False, "new ledger is not an extension of the remote ledger (history rewritten)"
    if len(new) == len(old):
        return False, NO_NEW
    return True, "ok: appends %d record(s)" % (new.count(b"\n") - old.count(b"\n"))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print("usage: python -m engine.ledger_branch OLD NEW", file=sys.stderr)
        return 2
    ok, reason = prepare_update(argv[0], argv[1])
    print(reason)
    if ok:
        return 0
    return 3 if reason == NO_NEW else 1


if __name__ == "__main__":
    sys.exit(main())
