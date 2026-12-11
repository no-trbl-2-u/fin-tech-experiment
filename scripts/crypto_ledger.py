"""Carry the crypto day-trading pot's ledger between Claude sessions on its own branch (spec 37, chunk 37.7, A7).

  python3 scripts/crypto_ledger.py [--ledger PATH] [--remote NAME] pull
  python3 scripts/crypto_ledger.py [--ledger PATH] [--remote NAME] push

The pot's ledger (`data/cryptotrade/ledger.jsonl`) is git-ignored and a cloud session's disk is thrown away, so the
trading session and the flatten task, which run in different sessions, meet on the branch `crypto-ledger`
(`engine/cryptotrade/config.py`: `FIXED["ledger_branch"]`, which the pot's config file must equal), in the one
file `ledger.jsonl`. Plain code, git only: it never talks to Alpaca, reads no key and sends no order. It is the
same program as the stock pot's ledger script (spec 35) with the crypto pot's branch and path; it is copied, not
shared, because a module outside the stock pot's code may not import it (tests/test_daytrade_order.py) and the stock
script imports its config.

  pull   fetch the branch and bring the local file up to it. Nothing on the branch yet: nothing is written
         ("no_branch"). Local file missing or empty, or the branch's file a strict extension of it: the local file
         becomes the branch's and its head record is rewritten to match ("updated"). The same bytes: "same". The local
         file a strict extension of the branch's: nothing is written ("local_ahead"; `push` is the next step).
         Anything else is "diverged": exit 1 and nothing is written, because one of the two has records the other lacks.
  push   put the local file on the branch as one new commit. The check is the append-only rule: both hash chains
         verify, the local file ends with a newline and is a strict extension of the branch's. Nothing new: exit 0
         ("nothing_new"). Refused: exit 1, nothing pushed ("refused"). The push is never forced: when the branch moved
         since the fetch it is rejected ("push_rejected", exit 1), and the next step is `pull`.

Exit codes: 0 done or nothing to do; 1 refused or failed (the output says why); 2 a usage error or an unexpected
error. Output is one JSON object on stdout.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import ledger as ledger_mod  # noqa: E402
from engine.cryptotrade import config as cconfig  # noqa: E402
from engine.cryptotrade.calllog import logged  # noqa: E402

DEFAULT_LEDGER = ROOT / "data" / "cryptotrade" / "ledger.jsonl"      # data/cryptotrade/ is git-ignored
BRANCH = cconfig.FIXED["ledger_branch"]
FILE = "ledger.jsonl"
SOURCE = "crypto_ledger"


class UsageError(Exception):
    pass


class Failed(Exception):
    def __init__(self, outcome, reason):
        super().__init__(reason)
        self.outcome, self.reason = outcome, reason


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"usage: {message}")


def _parser():
    ap = _Parser(prog="crypto_ledger.py", description="Carry the crypto day-trading pot's ledger on its own branch.")
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER), help="the pot's ledger file")
    ap.add_argument("--remote", default="origin", help="the git remote that holds the branch")
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("pull", help="bring the local ledger up to the branch")
    sub.add_parser("push", help="put the local ledger on the branch (append-only, never forced)")
    return ap


def _git(args, cwd, data=None, check=True):
    p = subprocess.run(["git", *args], cwd=str(cwd), input=data, capture_output=True)
    if check and p.returncode != 0:
        raise Failed("git_failed", f"git {args[0]} failed (exit {p.returncode}): "
                                   f"{p.stderr.decode('utf-8', 'replace').strip()[:300]}")
    return p


def _remote_ledger(repo, remote):
    """(commit, bytes) of the branch's ledger; (None, b"") when the branch does not exist yet."""
    p = _git(["ls-remote", "--exit-code", "--heads", remote, BRANCH], repo, check=False)
    if p.returncode == 2:
        return None, b""
    if p.returncode != 0:
        raise Failed("git_failed", f"git ls-remote failed (exit {p.returncode}): "
                                   f"{p.stderr.decode('utf-8', 'replace').strip()[:300]}")
    _git(["fetch", "--no-tags", "--quiet", remote, BRANCH], repo)
    commit = _git(["rev-parse", "FETCH_HEAD"], repo).stdout.decode().strip()
    p = _git(["cat-file", "-e", f"{commit}:{FILE}"], repo, check=False)
    if p.returncode != 0:
        return commit, b""
    return commit, _git(["show", f"{commit}:{FILE}"], repo).stdout


def _local(path):
    return Path(path).read_bytes() if Path(path).is_file() else b""


def _records(b):
    return b.count(b"\n")


NO_NEW = "no new records"


def _chain_ok(data, label):
    """(ok, reason): the hash chain of these ledger bytes, checked in a temp file with no head record."""
    with tempfile.NamedTemporaryFile(delete=False) as t:
        t.write(data)
    try:
        try:
            ok, bad = ledger_mod.Ledger(t.name).verify()
        except Exception as e:      # noqa: BLE001
            return False, f"{label} ledger unreadable ({type(e).__name__})"
        return (True, "") if ok else (False, f"{label} ledger hash chain fails at seq {bad}")
    finally:
        os.unlink(t.name)


def _check_update(old, new_path):
    """(ok, reason): may the local ledger replace the branch's bytes `old`? Append-only, both chains whole."""
    try:
        ok, bad = ledger_mod.Ledger(str(new_path)).verify()        # with its head record: a cut tail fails
    except Exception as e:      # noqa: BLE001
        return False, f"local ledger unreadable ({type(e).__name__})"
    if not ok:
        return False, f"local ledger hash chain fails at seq {bad}"
    new = Path(new_path).read_bytes()
    if not new:
        return (False, "local ledger is empty but the branch has records") if old else (False, NO_NEW)
    if not new.endswith(b"\n"):
        return False, "local ledger does not end with a newline"
    if old:
        ok, why = _chain_ok(old, "remote")
        if not ok:
            return False, why
        if not new.startswith(old):
            return False, "local ledger is not an extension of the remote ledger (history rewritten)"
    if len(new) == len(old):
        return False, NO_NEW
    return True, "ok: appends %d record(s)" % (_records(new) - _records(old))


def pull(a, repo):
    commit, remote = _remote_ledger(repo, a.remote)
    local = _local(a.ledger)
    out = {"branch": BRANCH, "remote_commit": commit, "local_records": _records(local),
           "remote_records": _records(remote)}
    if commit is None:
        return {**out, "outcome": "no_branch", "written": False}, 0
    if local == remote:
        return {**out, "outcome": "same", "written": False}, 0
    if remote.startswith(local):
        ok, why = _chain_ok(remote, "remote")
        if not ok:
            raise Failed("remote_bad", why)
        Path(a.ledger).parent.mkdir(parents=True, exist_ok=True)
        tmp = Path(str(a.ledger) + ".pull")
        tmp.write_bytes(remote)
        os.replace(tmp, a.ledger)
        last = json.loads(remote.rstrip(b"\n").rsplit(b"\n", 1)[-1])     # the chain verified above
        ledger_mod._write_head(str(a.ledger), last["seq"], last["hash"])   # the head record follows the file
        return {**out, "outcome": "updated", "written": True, "local_records": _records(remote)}, 0
    if local.startswith(remote):
        return {**out, "outcome": "local_ahead", "written": False}, 0
    raise Failed("diverged", "the local ledger and the branch's each hold records the other lacks; nothing written")


def push(a, repo):
    commit, remote = _remote_ledger(repo, a.remote)
    local = _local(a.ledger)
    out = {"branch": BRANCH, "remote_commit": commit, "local_records": _records(local),
           "remote_records": _records(remote)}
    if not Path(a.ledger).is_file():
        if remote:
            raise Failed("refused", "no local ledger but the branch has records (run `pull` first)")
        return {**out, "outcome": "nothing_new", "pushed": False}, 0
    ok, why = _check_update(remote, a.ledger)
    if not ok:
        if why == NO_NEW:
            return {**out, "outcome": "nothing_new", "pushed": False}, 0
        raise Failed("refused", why)
    blob = _git(["hash-object", "-w", "--stdin"], repo, data=local).stdout.decode().strip()
    tree = _git(["mktree"], repo, data=f"100644 blob {blob}\t{FILE}\n".encode()).stdout.decode().strip()
    msg = f"crypto-ledger: {_records(local)} record(s), session push"
    args = ["commit-tree", tree, "-m", msg] + (["-p", commit] if commit else [])
    new = _git(args, repo).stdout.decode().strip()
    p = _git(["push", "--quiet", a.remote, f"{new}:refs/heads/{BRANCH}"], repo, check=False)
    if p.returncode != 0:
        raise Failed("push_rejected", "the push was refused (the branch moved, or this session may not write it): "
                                      f"{p.stderr.decode('utf-8', 'replace').strip()[:300]}")
    return {**out, "outcome": "pushed", "pushed": True, "commit": new, "why": why}, 0


@logged("crypto_ledger", subcommands=("pull", "push"))
def main(argv=None, out=None, repo=None):
    out = out or sys.stdout
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    command = None
    try:
        a = _parser().parse_args(argv)
        command = a.command
        res, code = (pull if a.command == "pull" else push)(a, repo or ROOT)
    except UsageError as e:
        res, code = {"outcome": "usage", "reason": str(e)}, 2
    except Failed as e:
        res, code = {"outcome": e.outcome, "reason": e.reason}, 1
    except Exception as e:      # noqa: BLE001  named by its type only
        res, code = {"outcome": "error", "reason": type(e).__name__}, 2
    out.write(json.dumps({"ok": code == 0, "command": command, "source": SOURCE, **res, "fetched_at": stamp}) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
