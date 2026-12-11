import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _daytrade_calllog_to_tmp(tmp_path_factory, monkeypatch):
    """A test that calls a day-trading script's main never writes the repo's real call log (plan 40.2)."""
    try:
        from engine.daytrade import calllog
    except Exception:
        return
    monkeypatch.setattr(calllog, "CALLS_DIR", tmp_path_factory.mktemp("calllog"))
