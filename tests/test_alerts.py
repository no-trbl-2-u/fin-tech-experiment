import json
import os
import shutil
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


def _run_cli(tmp_path, mode, stop_path):
    """Run alerts.main on a clean run in ledger or summary mode; return (rc, title or None)."""
    t, b = tmp_path / "t.txt", tmp_path / "b.txt"
    if mode == "summary":
        sm = tmp_path / "s.json"
        sm.write_text(json.dumps({}))
        argv = ["--summary", str(sm)]
    else:
        led = tmp_path / "ledger.jsonl"
        write(led, [rec(1, "decision", {})])
        argv = ["--ledger", str(led)]
    if stop_path is not None:
        argv += ["--stop-path", str(stop_path)]
    rc = alerts.main(argv + ["--title-out", str(t), "--body-out", str(b)])
    return rc, (t.read_text() if t.exists() else None)


CLI_MODES = ["ledger", "summary"]


@pytest.mark.parametrize("mode", CLI_MODES)
def test_cli_stop_flag_present_is_reported(tmp_path, mode):
    flag = tmp_path / "STOP"
    flag.write_text("")
    rc, title = _run_cli(tmp_path, mode, flag)
    assert rc == 0 and "stop-flag" in title


@pytest.mark.parametrize("mode", CLI_MODES)
def test_cli_stop_flag_absent_is_not_reported(tmp_path, mode):
    rc, title = _run_cli(tmp_path, mode, tmp_path / "STOP")
    assert rc == alerts.NO_ALERT and title is None


@pytest.mark.parametrize("mode", CLI_MODES)
def test_cli_stop_flag_that_cannot_be_checked_is_reported(tmp_path, monkeypatch, mode):
    # Same simulation as the is_stopped test in tests/test_alpaca_adapter.py: the stat fails.
    from engine import stop
    flag = tmp_path / "STOP"
    real_stat = os.stat

    def deny(p, *args, **kwargs):
        if os.fspath(p) == str(flag):
            raise PermissionError
        return real_stat(p, *args, **kwargs)
    monkeypatch.setattr(stop.os, "stat", deny)
    assert not os.path.exists(flag)          # the old check would have said "no flag"
    rc, title = _run_cli(tmp_path, mode, flag)
    assert rc == 0 and "stop-flag" in title


@pytest.mark.parametrize("mode", CLI_MODES)
def test_cli_stop_flag_with_missing_parent_is_reported(tmp_path, mode):
    # is_stopped cannot tell when the flag's directory is missing, so it answers stopped.
    rc, title = _run_cli(tmp_path, mode, tmp_path / "nodir" / "STOP")
    assert rc == 0 and "stop-flag" in title


@pytest.mark.parametrize("mode", CLI_MODES)
def test_cli_empty_stop_path_is_reported(tmp_path, monkeypatch, mode):
    # --stop-path "" is a stop path that cannot be checked, not an omitted option: fail closed.
    monkeypatch.chdir(tmp_path)              # a real current directory with no flag in it
    rc, title = _run_cli(tmp_path, mode, "")
    assert rc == 0 and "stop-flag" in title


@pytest.mark.parametrize("mode", CLI_MODES)
def test_cli_without_stop_path_never_checks_the_flag(tmp_path, monkeypatch, mode):
    from engine import stop

    def boom(path):
        raise AssertionError("is_stopped called without --stop-path")
    monkeypatch.setattr(stop, "is_stopped", boom)
    monkeypatch.setattr(alerts, "is_stopped", boom, raising=False)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "STOP").write_text("")
    rc, title = _run_cli(tmp_path, mode, None)
    assert rc == alerts.NO_ALERT and title is None


def test_cli_summary_stop_flag_true_survives_an_absent_flag_file(tmp_path):
    sm = tmp_path / "s.json"
    sm.write_text(json.dumps({"stop_flag": True}))
    t, b = tmp_path / "t.txt", tmp_path / "b.txt"
    rc = alerts.main(["--summary", str(sm), "--stop-path", str(tmp_path / "STOP"),
                      "--title-out", str(t), "--body-out", str(b)])
    assert rc == 0 and "stop-flag" in t.read_text()


def test_stop_flag_body_says_it_may_be_uncheckable():
    body = alerts.build(alerts.summarize_ledger([], stop_flag=True))[1]
    assert "cannot be checked" in body


def test_alerts_script_runs_standalone_from_the_repo_root(tmp_path):
    # The workflow runs `python3 scripts/alerts.py` from the checkout root; engine must import.
    import subprocess
    t, b = tmp_path / "t.txt", tmp_path / "b.txt"
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "GITHUB_OUTPUT")}
    r = subprocess.run([sys.executable, "scripts/alerts.py", "--ledger", str(tmp_path / "none.jsonl"),
                        "--stop-path", str(tmp_path / "nodir" / "STOP"),
                        "--title-out", str(t), "--body-out", str(b)],
                       cwd=str(ROOT), env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "stop-flag" in t.read_text()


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
    assert "PAPER_RUN_ACTIVE" in json.dumps(hb["jobs"]["check"])
    assert "PAPER_RUN_ACTIVE" not in json.dumps(hb["jobs"]["watch"])    # 31.4: the watch is not gated
    assert "workflow_dispatch" in hb[True]  # PyYAML parses bare `on` as True


def test_outcome_unknown_send_and_not_received_close_alert():
    recs = [rec(1, "note", {"msg": "submit outcome unknown", "error": "TimeoutError", "client_order_id": "c-1"}),
            rec(2, "note", {"msg": "order_final", "status": "not_received", "client_order_id": "c-1"}),
            rec(3, "note", {"msg": "order_final", "status": "filled", "client_order_id": "c-2"})]
    s = alerts.summarize_ledger(recs)
    assert alerts.alert_kinds(s) == ["outcome-unknown", "not-received"]
    title, body, key = alerts.build(s)
    assert "outcome-unknown" in title and "not-received" in title
    assert "c-1" in body and "c-2" not in body
    assert alerts.build(alerts.summarize_ledger([recs[2]])) is None


# Chunk 25.18 (acceptance A30, finding P4-C): an order that ends rejected, expired or canceled alerts.
def _ended(seq, coid, status):
    return rec(seq, "note", {"msg": "order_final", "status": status, "client_order_id": coid,
                             "filled_qty": 0.0, "broker": "alpaca_paper"})


def _order(seq, coid, symbol):
    return rec(seq, "order", {"order": {"symbol": symbol, "side": "buy"}, "client_order_id": coid,
                              "broker": "alpaca_paper"})


@pytest.mark.parametrize("status", ["rejected", "expired", "canceled"])
def test_an_order_that_ends_badly_raises_order_ended_with_status_and_symbol(status):
    base = [_order(1, "c1", "QQQ")]
    s = alerts.summarize_ledger(base + [_ended(2, "c1", status)], base)
    assert alerts.alert_kinds(s) == ["order-ended"]
    title, body, _ = alerts.build(s)
    assert "order-ended" in title and status in body and "QQQ" in body


def test_a_filled_or_partial_order_raises_no_order_ended():
    base = [_order(1, "c1", "QQQ")]
    filled = alerts.summarize_ledger(base + [_ended(2, "c1", "filled")], base)
    assert alerts.build(filled) is None
    partial = alerts.summarize_ledger(base + [rec(2, "fill", {"symbol": "QQQ", "qty": 1, "price": 1.0,
                                                              "client_order_id": "c1", "status": "partially_filled"})],
                                      base)
    assert alerts.build(partial) is None


def test_an_ended_order_from_an_earlier_run_is_not_new():
    base = [_order(1, "c1", "QQQ"), _ended(2, "c1", "rejected")]
    assert alerts.build(alerts.summarize_ledger(base, base)) is None


def test_the_order_ended_key_is_the_same_on_two_runs_with_the_same_statuses():
    a = alerts.summarize_ledger([_order(1, "c1", "QQQ"), _ended(2, "c1", "rejected")])
    b = alerts.summarize_ledger([_order(1, "c9", "SPY"), _ended(2, "c9", "rejected"),
                                 _order(3, "c8", "SPY"), _ended(4, "c8", "rejected")])
    c = alerts.summarize_ledger([_order(1, "c1", "QQQ"), _ended(2, "c1", "expired")])
    assert alerts.alert_key(a) == alerts.alert_key(b) != alerts.alert_key(c)


def test_an_ended_order_with_no_order_record_still_alerts_with_an_unknown_symbol():
    s = alerts.summarize_ledger([_ended(1, "gone", "canceled")])
    assert alerts.alert_kinds(s) == ["order-ended"] and "unknown" in alerts.build(s)[1]


# Chunk 25.27 (acceptance A44, finding P4-L): an account number with letters and a token ending in == are scrubbed.
def _body_for(reason):
    return alerts.build({"refusals": [{"source": "adapter", "reasons": [reason]}]})[1]


@pytest.mark.parametrize("secret", ["PA3ABCD12345", "PA3X7Y8Z9W1Q", "ZZ9FAKE0000AB"])
def test_an_account_number_with_letters_and_digits_is_scrubbed(secret):
    body = _body_for(f"acct {secret} refused")
    assert secret not in body and "[redacted]" in body and "refused" in body


def test_a_token_ending_in_equals_signs_is_scrubbed():
    for tok in ("abcDEFghi-jkl_mnoPQRstuvWXYZ0123456789ab==", "x" * 40 + "=", "y" * 33 + "=="):
        body = _body_for(f"tok {tok} end")
        assert tok not in body and tok.rstrip("=") not in body and "=" not in body and "end" in body


def test_an_eight_digit_run_is_still_scrubbed_and_plain_words_survive():          # the pin
    body = _body_for("id 12345678 max_order_usd exceeded for QQQ on 2026-12-09")
    assert "12345678" not in body
    assert "max_order_usd exceeded for QQQ on 2026-12-09" in body


def test_all_three_secrets_in_one_refusal_show_none():
    body = _body_for("PA3ABCD12345 abcDEFghi-jkl_mnoPQRstuvWXYZ0123456789ab== 12345678")
    for bad in ("PA3ABCD12345", "WXYZ0123456789ab==", "12345678"):
        assert bad not in body


@pytest.mark.parametrize("text", ["account acct_PA3ABCD12345 refused", "acct_12345678", "xéPA3ABCD12345"])
def test_scrub_finds_ids_glued_to_underscores_or_non_ascii_letters(text):
    out = alerts.scrub(text)
    assert "PA3ABCD12345" not in out and "12345678" not in out


def test_the_order_ended_key_is_one_for_both_cancel_spellings():
    def s(status):
        return {"order_ended": [{"client_order_id": "c1", "status": status, "symbol": "SPY"}]}
    assert alerts.alert_key(s("cancelled")) == alerts.alert_key(s("canceled"))


def test_a4_a_reconcile_record_with_and_without_fills_builds_the_same_alert():
    diffs = [{"item": "cash", "ledger": 1.0, "broker": 2.0, "diff": 1.0}]
    old = alerts.summarize_ledger([rec(1, "reconcile", {"ok": False, "differences": diffs})])
    new = alerts.summarize_ledger([rec(1, "reconcile", {"ok": False, "differences": diffs, "fills": 7,
                                                        "ledger_cash": 1.0, "ledger_positions": {}})])
    assert old["reconcile"] == new["reconcile"]
    assert alerts.build(old) == alerts.build(new)
    ok_new = alerts.summarize_ledger([rec(1, "reconcile", {"ok": True, "differences": [], "fills": 7})])
    assert alerts.build(ok_new) is None


# ---- 25.20 (P4-F, P4-H, A32, A33; D58): fixed reason words ------------------------------------------

def run_cli(tmp_path, *args):
    import subprocess
    t, b = tmp_path / "t.txt", tmp_path / "b.txt"
    env = {k: v for k, v in os.environ.items() if k != "GITHUB_OUTPUT"}
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "alerts.py"), *args,
                        "--title-out", str(t), "--body-out", str(b)],
                       cwd=str(ROOT), env=env, capture_output=True, text=True)
    return r, t, b


@pytest.mark.parametrize("reason,kind,heading", [
    ("ledger-not-saved", "ledger-not-saved", "Ledger not saved"),
    ("run-cancelled", "run-cancelled", "Run cancelled"),
])
def test_a32_a_reason_word_builds_an_alert_that_says_it(tmp_path, reason, kind, heading):
    r, t, b = run_cli(tmp_path, "--reason", reason, "--experiment", "0001")
    assert r.returncode == 0, r.stderr
    assert kind in t.read_text()
    assert heading in b.read_text()


def test_a32_with_no_reason_and_nothing_wrong_no_alert_is_built(tmp_path):
    r, t, b = run_cli(tmp_path, "--experiment", "0001")
    assert r.returncode == alerts.NO_ALERT
    assert not t.exists() and not b.exists()


def test_a32_run_failed_reason_is_the_same_alert_as_the_failed_flag(tmp_path):
    r1, t1, _ = run_cli(tmp_path, "--reason", "run-failed", "--experiment", "0001")
    r2, t2, _ = run_cli(tmp_path, "--failed", "--experiment", "0001")
    assert r1.returncode == r2.returncode == 0
    assert t1.read_text() == t2.read_text()


def test_a32_a_reason_outside_the_fixed_words_is_refused(tmp_path):
    r, t, _ = run_cli(tmp_path, "--reason", "it broke: key PKABCDEFGHIJKLMNOP")
    assert r.returncode == 2
    assert not t.exists()


def test_a32_the_reasons_change_the_key_and_the_same_reasons_share_one():
    base = alerts.summarize_ledger([], reasons=["ledger-not-saved"], experiment="0001")
    again = alerts.summarize_ledger([], reasons=["ledger-not-saved"], experiment="0001")
    other = alerts.summarize_ledger([], reasons=["run-cancelled"], experiment="0001")
    assert alerts.alert_key(base) == alerts.alert_key(again) != alerts.alert_key(other)


def test_a33_an_expected_ledger_that_did_not_arrive_raises_ledger_missing(tmp_path):
    r, t, b = run_cli(tmp_path, "--ledger", str(tmp_path / "incoming" / "ledger.jsonl"),
                      "--expect-ledger", "--experiment", "0001")
    assert r.returncode == 0, r.stderr
    assert "ledger-missing" in t.read_text()
    assert "Ledger missing" in b.read_text()


def test_a33_a_missing_ledger_on_a_run_that_did_not_run_is_no_alert(tmp_path):
    r, t, _ = run_cli(tmp_path, "--ledger", str(tmp_path / "incoming" / "ledger.jsonl"), "--experiment", "0001")
    assert r.returncode == alerts.NO_ALERT
    assert not t.exists()


def test_a33_an_expected_ledger_that_is_there_and_clean_is_no_alert(tmp_path):
    led = tmp_path / "ledger.jsonl"
    write(led, [rec(1, "decision", {})])
    r, t, _ = run_cli(tmp_path, "--ledger", str(led), "--expect-ledger", "--experiment", "0001")
    assert r.returncode == alerts.NO_ALERT


def test_a33_expect_ledger_also_holds_in_summary_mode(tmp_path):
    s = tmp_path / "s.json"
    s.write_text("{}")
    r, t, _ = run_cli(tmp_path, "--summary", str(s), "--ledger", str(tmp_path / "none.jsonl"), "--expect-ledger")
    assert r.returncode == 0
    assert "ledger-missing" in t.read_text()


# Chunk 25.23 (acceptance A37, finding P4-I, D60): the heartbeat runs on weekdays and flags a newest ledger
# record older than 4 days, not one that is 4 days old.
def _heartbeat():
    return yaml.safe_load((ROOT / ".github/workflows/heartbeat.yml").read_text())


def test_heartbeat_runs_on_weekdays_with_a_four_day_limit():
    hb = _heartbeat()
    assert hb[True]["schedule"] == [{"cron": "17 14 * * 1-5"}]
    assert hb["jobs"]["check"]["env"]["MAX_AGE_DAYS"] == "4"


def _run_heartbeat_check(tmp_path, age_seconds):
    """Run the check step's script against a ledger whose last record is `age_seconds` old; a stub `gh`
    records its calls. Returns the lines `gh` was called with."""
    import datetime as dt
    import subprocess
    import os
    import stat
    hb = _heartbeat()
    step = [s for s in hb["jobs"]["check"]["steps"] if s.get("name", "").startswith("Check the last ledger")][0]
    work = tmp_path / "w"
    work.mkdir()
    if age_seconds is not None:
        ts = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(seconds=age_seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")
        (work / "ledger.jsonl").write_text(json.dumps({"ts_utc": ts}) + "\n")
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    gh = bin_ / "gh"
    gh.write_text('#!/bin/sh\necho "$@" >> "$GH_LOG"\n')
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    log = tmp_path / "gh.log"
    env = dict(os.environ, PATH=f"{bin_}:{os.environ['PATH']}", GH_LOG=str(log),
               MAX_AGE_DAYS=hb["jobs"]["check"]["env"]["MAX_AGE_DAYS"], GH_TOKEN="x")
    r = subprocess.run(["bash", "-c", step["run"]], cwd=work, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return log.read_text().splitlines() if log.exists() else []


@pytest.mark.parametrize("age_days,flagged", [(1, False), (3.9, False), (3.99, False), (4.01, True), (4.5, True), (9, True)])
def test_heartbeat_age_check(tmp_path, age_days, flagged):
    calls = _run_heartbeat_check(tmp_path, int(age_days * 86400))
    assert any(c.startswith("issue create") for c in calls) is flagged


def test_heartbeat_flags_a_missing_ledger(tmp_path):
    calls = _run_heartbeat_check(tmp_path, None)
    assert any(c.startswith("issue create") for c in calls)


# Chunk 31.4 (A11, D145, D146): heartbeat job `watch` reads the daily-sim branch and the PC loop's decision file.
def test_heartbeat_watch_job_shape_and_check_job_unchanged():
    import hashlib
    hb = _heartbeat()
    assert set(hb["jobs"]) == {"check", "watch"}
    watch = hb["jobs"]["watch"]
    assert "if" not in watch and "permissions" not in watch and watch["env"]["MAX_AGE_DAYS"] == "4"
    assert watch["steps"][0]["with"] == {"fetch-depth": 0}
    text = (ROOT / ".github/workflows/heartbeat.yml").read_text()
    check = text[text.index("\n  check:\n"):text.index("\n  watch:\n")]
    assert hashlib.sha1(check.encode()).hexdigest() == "7814304d4d63a0110940b2f57d9ddea71aff05cb"  # ADR-0059: alert lookup by the bot author
    assert json.dumps(watch).count("run_alarm.py stale") == 1 and "--max-days" in json.dumps(watch)


def _git(cwd, *args):
    import subprocess
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True,
                   capture_output=True, text=True)


def _watch_repo(tmp_path, sim=None, loop=None, loop_file=True):
    """A throwaway repository whose refs/remotes/origin/* hold a daily-sim and a paper-config branch."""
    r = tmp_path / "repo"
    r.mkdir()
    _git(r, "init", "-q", "-b", "main")
    (r / "f").write_text("x")
    _git(r, "add", "f")
    _git(r, "commit", "-qm", "main")
    if sim:
        env_date = {"GIT_COMMITTER_DATE": sim, "GIT_AUTHOR_DATE": sim}
        import subprocess
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "sim"],
                       cwd=r, check=True, env=dict(os.environ, **env_date))
        _git(r, "update-ref", "refs/remotes/origin/daily-sim", "HEAD")
        _git(r, "reset", "-q", "--hard", "HEAD~1")
    if loop is not None:
        _git(r, "checkout", "-q", "-b", "pc")
        if loop_file:
            (r / "log").mkdir()
            (r / "log" / "decisions.jsonl").write_text(loop)
            _git(r, "add", "log")
        _git(r, "commit", "-q", "--allow-empty", "-m", "loop")
        _git(r, "update-ref", "refs/remotes/origin/paper-config", "HEAD")
        _git(r, "checkout", "-q", "main")
    return r


def _watch_read(r, step_id, tmp_path, fake_git=False, fail_only=None):
    import subprocess
    step = [s for s in _heartbeat()["jobs"]["watch"]["steps"] if s.get("id") == step_id][0]
    out = tmp_path / f"out-{step_id}"
    env = dict(os.environ, GITHUB_OUTPUT=str(out))
    if fake_git:
        bin_ = tmp_path / "bin"
        bin_.mkdir(exist_ok=True)
        g = bin_ / "git"
        real = shutil.which("git")
        if fail_only:   # fail one subcommand, pass the rest to the real git
            g.write_text(f'#!/bin/sh\n[ "$1" = "{fail_only}" ] && exit 128\nexec {real} "$@"\n')
        else:
            g.write_text("#!/bin/sh\nexit 128\n")
        g.chmod(0o755)
        env["PATH"] = f"{bin_}:{env['PATH']}"
    p = subprocess.run(["bash", "-c", step["run"]], cwd=r, env=env, capture_output=True, text=True)
    return p.returncode, (out.read_text().strip() if out.exists() else "")


def test_watch_reads_the_newest_daily_sim_commit_time(tmp_path):
    r = _watch_repo(tmp_path, sim="2026-12-04T21:30:00+00:00")
    rc, out = _watch_read(r, "sim", tmp_path)
    # git 2.47 and later print UTC as Z, older git as +00:00: compare the instant, and run_alarm reads both
    assert rc == 0 and out.startswith("last=")
    from datetime import datetime
    assert datetime.fromisoformat(out[5:].replace("Z", "+00:00")) == datetime.fromisoformat("2026-12-04T21:30:00+00:00")


def test_watch_reads_the_date_of_the_last_decision_line_even_when_an_older_line_is_corrupt(tmp_path):
    text = 'not json\n{"date": "2026-12-03", "action": "kept"}\n{"date": "2026-12-05", "action": "kept"}\n'
    r = _watch_repo(tmp_path, loop=text)
    rc, out = _watch_read(r, "loop", tmp_path)
    assert rc == 0 and out == "last=2026-12-05"


def test_watch_missing_branch_or_file_is_no_record(tmp_path):
    r = _watch_repo(tmp_path)
    assert _watch_read(r, "sim", tmp_path) == (0, "last=")
    assert _watch_read(r, "loop", tmp_path) == (0, "last=")
    r2 = _watch_repo(tmp_path / "b", loop="", loop_file=False) if (tmp_path / "b").mkdir() is None else None
    assert _watch_read(r2, "loop", tmp_path / "b") == (0, "last=")


@pytest.mark.parametrize("step_id", ["sim", "loop"])
def test_watch_a_git_failure_fails_the_job_not_no_record(tmp_path, step_id):
    r = _watch_repo(tmp_path)
    rc, out = _watch_read(r, step_id, tmp_path, fake_git=True)
    assert rc != 0 and "last=" not in out


def test_watch_a_failing_git_show_fails_the_job_not_no_record(tmp_path):
    text = '{"date": "2026-12-05", "action": "kept"}\n'
    r = _watch_repo(tmp_path, loop=text)
    assert _watch_read(r, "loop", tmp_path) == (0, "last=2026-12-05")
    (tmp_path / "out-loop").unlink()
    rc, out = _watch_read(r, "loop", tmp_path, fake_git=True, fail_only="show")
    assert rc != 0 and "last=" not in out
