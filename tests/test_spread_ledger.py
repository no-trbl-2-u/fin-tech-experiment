"""Spec 43, chunk 43.10 (A10): the pot's ledger travels between sessions on the branch `spread-ledger`.

A bare git repository in a temp folder stands in for origin. No network, no keys, nothing is sent to Alpaca."""
import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import ledger as ledger_mod  # noqa: E402
import spread_ledger as dl  # noqa: E402

ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@example.invalid"}


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=str(cwd), check=True, capture_output=True).stdout.decode()


@pytest.fixture
def repos(tmp_path, monkeypatch):
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "--quiet", "--bare", str(origin))
    out = []
    for name in ("a", "b"):
        r = tmp_path / name
        git(tmp_path, "init", "--quiet", str(r))
        git(r, "remote", "add", "origin", str(origin))
        out.append(r)
    return out


def run(repo, cmd, ledger=None):
    buf = io.StringIO()
    ledger = ledger or repo / "data" / "ledger.jsonl"
    code = dl.main(["--ledger", str(ledger), cmd], out=buf, repo=repo)
    return code, json.loads(buf.getvalue())


def add(repo, n=1):
    path = repo / "data" / "ledger.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    led = ledger_mod.Ledger(str(path))
    for i in range(n):
        led.append("note", {"n": i})
    return path


def test_nothing_anywhere_is_a_clean_no_op(repos):
    a, _b = repos
    code, out = run(a, "pull")
    assert code == 0 and out["outcome"] == "no_branch" and out["written"] is False
    assert not (a / "data" / "ledger.jsonl").exists()
    code, out = run(a, "push")
    assert code == 0 and out["outcome"] == "nothing_new" and out["pushed"] is False


def test_push_creates_the_branch_and_a_second_session_pulls_it(repos):
    a, b = repos
    pa = add(a, 2)
    code, out = run(a, "push")
    assert code == 0 and out["outcome"] == "pushed" and out["local_records"] == 2
    code, out = run(b, "pull")
    pb = b / "data" / "ledger.jsonl"
    assert code == 0 and out["outcome"] == "updated" and pb.read_bytes() == pa.read_bytes()
    led = ledger_mod.Ledger(str(pb))
    assert led.verify()[0] and led.tail_state() == "checked"      # the head record came with it
    led.append("note", {"from": "b"})                              # and the chain goes on from there
    assert run(b, "push")[1]["outcome"] == "pushed"
    code, out = run(a, "pull")
    assert code == 0 and out["outcome"] == "updated" and pa.read_bytes() == pb.read_bytes()
    assert ledger_mod.Ledger(str(pa)).verify()[0] and ledger_mod.Ledger(str(pa)).tail_state() == "checked"
    assert run(a, "pull")[1]["outcome"] == "same"
    assert run(a, "push")[1]["outcome"] == "nothing_new"


def test_the_branch_holds_one_file_and_grows_by_commits(repos):
    a, _b = repos
    add(a, 1)
    run(a, "push")
    add(a, 1)
    run(a, "push")
    origin = a.parent / "origin.git"
    assert git(origin, "ls-tree", "--name-only", dl.BRANCH).split() == ["ledger.jsonl"]
    assert len(git(origin, "rev-list", dl.BRANCH).split()) == 2


def test_local_ahead_is_left_alone_by_pull(repos):
    a, _b = repos
    add(a, 1)
    run(a, "push")
    path = add(a, 1)
    before = path.read_bytes()
    code, out = run(a, "pull")
    assert code == 0 and out["outcome"] == "local_ahead" and out["written"] is False and path.read_bytes() == before


def test_two_sessions_that_both_wrote_are_refused_not_merged(repos):
    a, b = repos
    add(a, 1)
    run(a, "push")
    run(b, "pull")
    add(a, 1)
    pb = add(b, 1)                       # both add a record after the same start
    assert run(a, "push")[0] == 0
    before = pb.read_bytes()
    code, out = run(b, "push")
    assert code == 1 and out["outcome"] == "refused" and "not an extension" in out["reason"]
    code, out = run(b, "pull")
    assert code == 1 and out["outcome"] == "diverged" and pb.read_bytes() == before
    origin = a.parent / "origin.git"
    assert git(origin, "show", f"{dl.BRANCH}:ledger.jsonl").encode() == (a / "data" / "ledger.jsonl").read_bytes()


def test_a_branch_that_moved_after_the_fetch_rejects_the_push_and_is_never_forced(repos, monkeypatch):
    a, b = repos
    add(a, 1)
    run(a, "push")
    run(b, "pull")
    add(b, 1)
    real = dl._remote_ledger

    def stale(repo, remote):             # b reads the branch, then a pushes before b does
        got = real(repo, remote)
        monkeypatch.setattr(dl, "_remote_ledger", real)   # a's own push must not re-enter this hook
        add(a, 1)
        run(a, "push")
        return got
    monkeypatch.setattr(dl, "_remote_ledger", stale)
    code, out = run(b, "push")
    assert code == 1 and out["outcome"] == "push_rejected"
    src = (ROOT / "scripts" / "spread_ledger.py").read_text(encoding="utf-8")
    assert "--force" not in src and '"-f"' not in src and "+refs" not in src


def test_a_broken_local_ledger_is_not_pushed(repos):
    a, _b = repos
    path = add(a, 2)
    lines = path.read_bytes().split(b"\n")
    rec = json.loads(lines[0])
    rec["payload"] = {"n": 99}
    lines[0] = json.dumps(rec).encode()
    path.write_bytes(b"\n".join(lines))
    code, out = run(a, "push")
    assert code == 1 and out["outcome"] == "refused"
    assert subprocess.run(["git", "ls-remote", "--exit-code", "--heads", "origin", dl.BRANCH], cwd=str(a),
                          capture_output=True).returncode == 2


def test_no_local_ledger_with_records_on_the_branch_is_refused(repos):
    a, b = repos
    add(a, 1)
    run(a, "push")
    code, out = run(b, "push")
    assert code == 1 and out["outcome"] == "refused" and "pull" in out["reason"]


def test_usage_error_is_exit_two_and_no_broker_or_key_is_touched():
    buf = io.StringIO()
    assert dl.main(["merge"], out=buf) == 2 and json.loads(buf.getvalue())["outcome"] == "usage"
    src = (ROOT / "scripts" / "spread_ledger.py").read_text(encoding="utf-8")
    for word in ("alpaca", "APCA", "API_KEY", "environ"):
        assert word not in src.replace("talks to\nAlpaca", "").replace("never talks to Alpaca", ""), word


def test_branch_and_default_path_come_from_the_spread_config():
    from engine.spreadtrade import config as sconfig
    assert dl.BRANCH == sconfig.load().ledger_branch == "spread-ledger"
    assert dl.DEFAULT_LEDGER == ROOT / "data" / "spreadtrade" / "ledger.jsonl"
    src = (ROOT / "scripts" / "spread_ledger.py").read_text(encoding="utf-8")
    assert not [ln for ln in src.splitlines() if ln.startswith(("from engine.daytrade", "import engine.daytrade",
                                                                "from engine.cryptotrade", "import engine.cryptotrade"))]
    for other in ("daytrade-ledger", "crypto-ledger"):
        assert other not in src


def test_no_other_pots_branch_is_touched(repos):
    a, _b = repos
    add(a, 1)
    run(a, "push")
    origin = a.parent / "origin.git"
    assert git(origin, "branch", "--list").split() == ["spread-ledger"]
