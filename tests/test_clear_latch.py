"""The owner-only clear script for a latched halt or permanent stop (24.7, D26, A14).

Made-up ledgers in pytest's temporary folder. No network, no broker.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import clear_latch  # noqa: E402

from engine.ledger import Ledger
from engine.safety import HALT, PERMANENT_STOP, Safety, latch_path
from helpers import relaxed_limits


@pytest.fixture
def halted(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    sf = Safety(led, relaxed_limits())
    sf.observe(10_000.0, 0.0)
    sf.observe(7_000.0, 0.0)
    assert sf.is_latched(HALT)
    return led.path


class _Tty:
    def __init__(self, tty=True):
        self._tty = tty

    def isatty(self):
        return self._tty


@pytest.fixture(autouse=True)
def operator(monkeypatch):
    """An operator at a terminal who types the latch name; tests override this where they need to."""
    monkeypatch.setattr(sys, "stdin", _Tty(True))
    monkeypatch.setattr("builtins.input", lambda prompt="": HALT)


def owner_root(tmp_path):
    root = tmp_path / "repo"
    root.mkdir(exist_ok=True)
    (root / ".owner").write_text("", encoding="utf-8")
    return root


def run(argv, root, env=None):
    return clear_latch.main(argv, owner_root=root, env={} if env is None else env)


def test_it_refuses_without_an_owner_file(halted, tmp_path, capsys):
    root = tmp_path / "other"
    root.mkdir()
    assert run(["--ledger", halted, "--latch", HALT, "--reason", "r"], root) == 2
    assert Safety(Ledger(halted), relaxed_limits()).is_latched(HALT)
    assert "owner" in capsys.readouterr().out


@pytest.mark.parametrize("var", ["CI", "GITHUB_ACTIONS"])
def test_it_refuses_on_a_runner(halted, tmp_path, var):
    assert run(["--ledger", halted, "--latch", HALT, "--reason", "r"], owner_root(tmp_path), {var: "true"}) == 2
    assert Safety(Ledger(halted), relaxed_limits()).is_latched(HALT)


def test_it_refuses_without_a_reason_or_for_a_missing_ledger(halted, tmp_path):
    root = owner_root(tmp_path)
    assert run(["--ledger", halted, "--latch", HALT, "--reason", " "], root) == 2
    assert run(["--ledger", str(tmp_path / "none.jsonl"), "--latch", HALT, "--reason", "r"], root) == 2
    assert not os.path.exists(str(tmp_path / "none.jsonl"))
    assert Safety(Ledger(halted), relaxed_limits()).is_latched(HALT)


def test_it_refuses_a_ledger_that_fails_verification(halted, tmp_path):
    with open(halted, "a", encoding="utf-8") as f:
        f.write("junk\n")
    assert run(["--ledger", halted, "--latch", HALT, "--reason", "r"], owner_root(tmp_path)) == 2
    assert os.path.exists(latch_path(halted, HALT))


def test_the_owner_clears_a_halt_with_a_note_and_the_file_goes(halted, tmp_path, capsys):
    assert run(["--ledger", halted, "--latch", HALT, "--reason", "checked the account"], owner_root(tmp_path)) == 0
    assert not os.path.lexists(latch_path(halted, HALT))
    assert Safety(Ledger(halted), relaxed_limits()).is_latched(HALT) is False
    led = Ledger(halted)
    assert led.verify() == (True, None)
    assert any(r["payload"].get("msg") == "safety_latch_cleared" and r["payload"]["reason"] == "checked the account"
               for r in led)
    assert "cleared" in capsys.readouterr().out


def test_clearing_one_latch_leaves_the_other(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    sf = Safety(led, relaxed_limits(permanent_stop_usd=2000))
    sf.observe(10_000.0, 0.0)
    sf.observe(0.0, 2500.0)
    assert sf.is_latched(HALT) and sf.is_latched(PERMANENT_STOP)
    assert run(["--ledger", led.path, "--latch", HALT, "--reason", "r"], owner_root(tmp_path)) == 0
    fresh = Safety(Ledger(led.path), relaxed_limits())
    assert fresh.is_latched(HALT) is False and fresh.is_latched(PERMANENT_STOP) is True


def test_clearing_a_latch_that_is_not_set_is_refused(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    led.append("note", {"msg": "x"})
    assert run(["--ledger", led.path, "--latch", HALT, "--reason", "r"], owner_root(tmp_path)) == 2


def _refused(halted, root, env=None):
    assert run(["--ledger", halted, "--latch", HALT, "--reason", "r"], root, env) == 2
    assert Safety(Ledger(halted), relaxed_limits()).is_latched(HALT)


def test_it_refuses_for_a_contributor(halted, tmp_path):
    _refused(halted, owner_root(tmp_path), {"NEXUS_CONTRIBUTOR": "1"})


def test_it_refuses_when_owner_mode_is_off_in_local_settings(halted, tmp_path):
    root = owner_root(tmp_path)
    (root / ".nexus").mkdir()
    (root / ".nexus" / "local.json").write_text('{"ownerMode": false}', encoding="utf-8")
    _refused(halted, root)


def test_it_refuses_without_a_tty(halted, tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "stdin", _Tty(False))
    _refused(halted, owner_root(tmp_path))


def test_it_refuses_when_the_typed_name_is_wrong(halted, tmp_path, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda prompt="": "yes")
    _refused(halted, owner_root(tmp_path))
