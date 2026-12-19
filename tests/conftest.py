import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


import pytest  # noqa: E402


def _calllog_to_tmp(module, tmp_path_factory, name):
    """Point one track's call log at a temp folder for one test: the module's CALLS_DIR, and the environment
    variable a child process reads it from. The patcher is the fixture's own, not the test's `monkeypatch`, so a
    test that calls `monkeypatch.undo()` does not put the real folder back."""
    try:
        import importlib
        calllog = importlib.import_module(module)
    except Exception:
        yield
        return
    with pytest.MonkeyPatch.context() as own:
        d = tmp_path_factory.mktemp(name)
        own.setattr(calllog, "CALLS_DIR", d)
        own.setenv(calllog.CALLS_DIR_ENV, str(d))
        yield


@pytest.fixture(autouse=True)
def _daytrade_calllog_to_tmp(tmp_path_factory):
    """A test that calls a day-trading script's main never writes the repo's real call log (plan 40.2)."""
    yield from _calllog_to_tmp("engine.daytrade.calllog", tmp_path_factory, "calllog")


@pytest.fixture(autouse=True)
def _crypto_calllog_to_tmp(tmp_path_factory):
    """A test that calls a crypto pot script's main never writes the repo's real crypto call log (plan 40.7)."""
    yield from _calllog_to_tmp("engine.cryptotrade.calllog", tmp_path_factory, "crypto_calllog")


@pytest.fixture(autouse=True)
def _spread_calllog_to_tmp(tmp_path_factory):
    """A test that calls an options pot script's main never writes the repo's real spread call log (plan 40.?osp-calls)."""
    yield from _calllog_to_tmp("engine.spreadtrade.calllog", tmp_path_factory, "spread_calllog")
