import json
import os
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import alerts  # noqa: E402


def rec(seq, kind, payload):
    return {"seq": seq, "kind": kind, "payload": payload}


def write(path, records):
    path.write_text("".join(json.dumps(r) + "\n" for r in records))


def test_no_alert_when_clean():
    s = alerts.summarize_ledger([rec(1, "decision", {})])
    assert alerts.build(s) is None


def test_failure_alert():
    s = alerts.summarize_ledger([], failed=True, experiment="0001")
    title, body, key = alerts.build(s)
    assert key in title and "failure" in title
    assert "Run failed" in body


def test_refusals_and_reconcile_only_new_records():
    base = [rec(1, "refusal", {"source": "governor", "reasons": ["old"]})]
    new = base + [rec(2, "refusal", {"source": "governor", "reasons": ["max_order_usd exceeded"]}),
                  rec(3, "reconcile", {"ok": False, "differences": [
                      {"item": "cash", "ledger": 1.0, "broker": 2.0, "diff": 1.0}]}),
                  rec(4, "reconcile", {"ok": True, "differences": []})]
    s = alerts.summarize_ledger(new, base)
    assert len(s["refusals"]) == 1 and len(s["reconcile"]) == 1
    title, body, _ = alerts.build(s)
    assert "refusal" in title and "reconcile-mismatch" in title
    assert "max_order_usd exceeded" in body and "old" not in body


def test_key_stable_across_counts_and_differs_by_category():
    a = alerts.summarize_ledger([rec(1, "refusal", {"source": "governor", "reasons": ["x"]})])
    b = alerts.summarize_ledger([rec(1, "refusal", {"source": "governor", "reasons": ["y"]}),
                                 rec(2, "refusal", {"source": "governor", "reasons": ["z"]})])
    c = alerts.summarize_ledger([rec(1, "refusal", {"source": "stop", "reasons": ["x"]})])
    assert alerts.alert_key(a) == alerts.alert_key(b) != alerts.alert_key(c)


def test_stop_flag(tmp_path):
    flag = tmp_path / "STOP"
    flag.write_text("")
    s = alerts.summarize_ledger([], stop_flag=flag.exists())
    assert "stop-flag" in alerts.build(s)[0]


def test_secrets_scrubbed():
    s = {"failed": True, "failures": ["bad PKABCDEFGHIJKLMNOP1234 acct 123456789 tok " + "a" * 40],
         "refusals": [{"source": "adapter", "reasons": ["ghp_" + "x" * 30]}]}
    _, body, _ = alerts.build(s)
    for bad in ("PKABCDEFGHIJKLMNOP1234", "123456789", "a" * 40, "ghp_"):
        assert bad not in body
    assert "[redacted]" in body


def test_body_bounded():
    s = {"refusals": [{"source": "g", "reasons": ["r" * 1000]} for _ in range(50)]}
    _, body, _ = alerts.build(s)
    assert "and 40 more" in body and len(body) < 6000


def test_cli_ledger_mode(tmp_path, monkeypatch):
    gh = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(gh))
    base, led = tmp_path / "base.jsonl", tmp_path / "led.jsonl"
    write(base, [rec(1, "note", {})])
    write(led, [rec(1, "note", {}), rec(2, "refusal", {"source": "governor", "reasons": ["r"]})])
    t, b = tmp_path / "t.txt", tmp_path / "b.txt"
    rc = alerts.main(["--ledger", str(led), "--baseline", str(base), "--title-out", str(t),
                      "--body-out", str(b)])
    assert rc == 0 and t.read_text().startswith(alerts.TITLE_PREFIX)
    assert "has_alert=true" in gh.read_text() and "alert_key=ak-" in gh.read_text()


def test_cli_no_alert_writes_no_files(tmp_path):
    led = tmp_path / "led.jsonl"
    write(led, [rec(1, "note", {})])
    t, b = tmp_path / "t.txt", tmp_path / "b.txt"
    rc = alerts.main(["--ledger", str(led), "--title-out", str(t), "--body-out", str(b)])
    assert rc == alerts.NO_ALERT and not t.exists() and not b.exists()


def test_cli_missing_ledger_with_failure(tmp_path):
    t, b = tmp_path / "t.txt", tmp_path / "b.txt"
    rc = alerts.main(["--ledger", str(tmp_path / "none.jsonl"), "--failed", "--title-out", str(t),
                      "--body-out", str(b)])
    assert rc == 0 and "failure" in t.read_text()


def test_cli_summary_mode_and_bad_input(tmp_path):
    sm = tmp_path / "s.json"
    sm.write_text(json.dumps({"stop_flag": True}))
    t, b = tmp_path / "t.txt", tmp_path / "b.txt"
    assert alerts.main(["--summary", str(sm), "--title-out", str(t), "--body-out", str(b)]) == 0
    sm.write_text("not json")
    assert alerts.main(["--summary", str(sm), "--title-out", str(t), "--body-out", str(b)]) == 2


@pytest.mark.parametrize("name", ["paper-run.yml", "heartbeat.yml", "tests.yml"])
def test_workflows_parse(name):
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / name).read_text())
    assert wf["jobs"]


def test_workflow_permissions_and_gate():
    pr = yaml.safe_load((ROOT / ".github/workflows/paper-run.yml").read_text())
    assert pr["permissions"] == {"contents": "read"}
    assert pr["jobs"]["alert"]["permissions"]["issues"] == "write"
    assert "issues" not in pr["jobs"]["run"].get("permissions", {})
    hb = yaml.safe_load((ROOT / ".github/workflows/heartbeat.yml").read_text())
    assert hb["permissions"] == {"contents": "read", "issues": "write"}
    assert "PAPER_RUN_ACTIVE" in json.dumps(hb)
    assert "workflow_dispatch" in hb[True]  # PyYAML parses bare `on` as True
