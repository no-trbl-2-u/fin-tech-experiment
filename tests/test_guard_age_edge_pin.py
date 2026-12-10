"""Guard for footgun mutation-age-needs-an-edge-case: the age of a waiting order against its limit.

An age test far from the limit (2 and 45 minutes against 30) passes a divisor of 61 or 59. The pin in
tests/test_alpaca_adapter.py adds a case at 30 and 30.5 minutes. This file patches the adapter's age in memory
to a divisor of 61 and of 59, shows a far-from-limit-only test passes them (the trap), and fails if the pin
does not catch each. Made-up orders, a fake client, no network."""
import inspect

import pytest

import test_alpaca_adapter as ta
from engine.alpaca_adapter import AlpacaPaperBroker

PIN = "test_mu_z_waiting_order_age_is_in_minutes"


def _age_divided_by(div):
    return staticmethod(lambda ts, now: (now - ta.datetime.fromisoformat(ts)).total_seconds() / div)


def _far_from_the_limit_only(tmp_path):
    """The shape the footgun warns about: 2 and 45 minutes against a limit of 30, no edge case."""
    br, c, coid, t0 = ta._mu_z_pending(ta._mu_sub(tmp_path, "young"))
    assert br.refresh_pending(30, now=t0 + ta.timedelta(minutes=2)).stale == []
    br, c, coid, t0 = ta._mu_z_pending(ta._mu_sub(tmp_path, "old"))
    assert br.refresh_pending(30, now=t0 + ta.timedelta(minutes=45)).stale == [coid]


def test_the_pin_exists_and_passes_on_the_real_adapter(tmp_path):
    fn = getattr(ta, PIN, None)
    assert callable(fn), f"{PIN} is gone from tests/test_alpaca_adapter.py: the age edge case is unguarded"
    fn(tmp_path)


def test_the_pin_has_a_case_within_five_percent_of_the_limit():
    src = inspect.getsource(getattr(ta, PIN))
    assert "minutes=30, seconds=30" in src and "minutes=30)" in src, "the pin lost its 30 and 30.5 minute cases"


@pytest.mark.parametrize("div", [61.0, 59.0])
def test_a_test_far_from_the_limit_passes_a_wrong_divisor(tmp_path, monkeypatch, div):
    monkeypatch.setattr(AlpacaPaperBroker, "_age_min", _age_divided_by(div))
    _far_from_the_limit_only(tmp_path)                             # the trap: it goes unseen


@pytest.mark.parametrize("div", [61.0, 59.0])
def test_the_pin_fails_on_a_wrong_divisor(tmp_path, monkeypatch, div):
    monkeypatch.setattr(AlpacaPaperBroker, "_age_min", _age_divided_by(div))
    with pytest.raises(AssertionError):
        getattr(ta, PIN)(tmp_path)
