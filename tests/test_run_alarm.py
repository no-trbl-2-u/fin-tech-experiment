"""31.3 (A8): scripts/run_alarm.py `failed` builds an issue for a scheduled run that failed or was cancelled."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import run_alarm  # noqa: E402

URL = "https://github.com/owner/repo/actions/runs/12345678901"


def run(tmp_path, jobs="sim=failure,persist=skipped", workflow="daily-sim", url=URL):
    t, b = tmp_path / "title.txt", tmp_path / "body.txt"
    rc = run_alarm.main(["failed", "--workflow", workflow, "--jobs", jobs, "--run-url", url,
                         "--title-out", str(t), "--body-out", str(b)])
    return rc, t, b


def test_a_failed_job_writes_the_files_and_exits_0(tmp_path):
    rc, t, b = run(tmp_path)
    assert rc == 0
    title = t.read_text()
    assert title.startswith("run alarm [ak-") and title.endswith("]: daily-sim failed")
    body = b.read_text()
    assert "- sim: failure" in body and "- persist: skipped" in body and URL in body


def test_all_success_or_skipped_exits_10_and_writes_nothing(tmp_path):
    for jobs in ("sim=success,persist=success", "sim=success,persist=skipped"):
        rc, t, b = run(tmp_path, jobs)
        assert rc == 10 and not t.exists() and not b.exists()


def test_a_cancelled_job_says_cancelled(tmp_path):
    rc, t, _ = run(tmp_path, "sim=success,persist=cancelled")
    assert rc == 0 and t.read_text().endswith("daily-sim cancelled")


def test_failure_wins_over_cancelled(tmp_path):
    rc, t, _ = run(tmp_path, "sim=cancelled,persist=failure")
    assert rc == 0 and t.read_text().endswith("daily-sim failed")


@pytest.mark.parametrize("kw", [
    {"jobs": "sim=oops"}, {"jobs": "sim"}, {"jobs": ""}, {"jobs": "si m=failure"}, {"jobs": "sim=failure,"},
    {"workflow": "daily sim"}, {"workflow": "../x"}, {"workflow": ""}])
def test_bad_input_exits_2_and_writes_nothing(tmp_path, kw):
    rc, t, b = run(tmp_path, **kw)
    assert rc == 2 and not t.exists() and not b.exists()


def test_a_missing_flag_exits_2(tmp_path):
    with pytest.raises(SystemExit) as e:
        run_alarm.main(["failed", "--workflow", "daily-sim", "--jobs", "sim=failure",
                        "--title-out", str(tmp_path / "t"), "--body-out", str(tmp_path / "b")])
    assert e.value.code == 2


def test_the_same_failure_on_two_days_has_one_key(tmp_path):
    _, t1, _ = run(tmp_path, url=URL)
    first = t1.read_text()
    other = tmp_path / "again"
    other.mkdir()
    _, t2, _ = run(other, "sim=failure,persist=failure", url="https://github.com/owner/repo/actions/runs/99999999999")
    assert first == t2.read_text()


def test_key_differs_by_workflow_and_by_word(tmp_path):
    keys = {run_alarm.alert_key("daily-sim", "failed"), run_alarm.alert_key("daily-sim", "cancelled"),
            run_alarm.alert_key("other", "failed")}
    assert len(keys) == 3


def test_a_secret_shaped_run_url_is_scrubbed(tmp_path):
    secret = "PKABCDEFGHIJKLMNOPQR"
    rc, _, b = run(tmp_path, url=f"https://example.com/x?k={secret} and 123456789012")
    assert rc == 0 and secret not in b.read_text() and "123456789012" not in b.read_text()


def test_github_output_is_written(tmp_path, monkeypatch):
    out = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    run(tmp_path)
    text = out.read_text()
    assert "has_alert=true" in text and "alert_key=ak-" in text


def test_it_runs_as_a_script(tmp_path):
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "run_alarm.py"), "failed", "--workflow", "daily-sim",
                        "--jobs", "sim=success,persist=success", "--run-url", URL,
                        "--title-out", str(tmp_path / "t"), "--body-out", str(tmp_path / "b")],
                       capture_output=True, text=True)
    assert r.returncode == 10


def test_secret_shaped_names_and_long_names_are_scrubbed_and_bounded(tmp_path):
    secret = "PKABCDEFGHIJKLMNOPQR"
    rc, t, b = run(tmp_path, jobs=f"{secret}=failure,{'a' * 5000}=failure", workflow="123456789012")
    text = t.read_text() + b.read_text()
    assert rc == 0 and secret not in text and "123456789012" not in text
    assert len(text) < 1500
