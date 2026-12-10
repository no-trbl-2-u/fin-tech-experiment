"""engine.envkeys: which names hold the Alpaca paper keys, and the small .env reader.

Every value here is made up and lives in a dict or a temporary file.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import fetch_bars as cli  # noqa: E402

from engine import envkeys
from engine.alpaca_adapter import AdapterError, AlpacaPaperBroker
from engine.fetch import FetchError, fetch_daily_bars
from engine.ledger import Ledger

APCA = {"APCA_API_KEY_ID": "made-up-apca-id", "APCA_API_SECRET_KEY": "made-up-apca-secret"}
ALPACA = {"ALPACA_API_KEY": "made-up-alpaca-id", "ALPACA_API_SECRET": "made-up-alpaca-secret"}
VALUES = [*APCA.values(), *ALPACA.values()]


# ---- resolve ------------------------------------------------------------------------------------


def test_apca_pair_is_read_first_then_the_alpaca_pair():
    assert envkeys.resolve(APCA) == ("made-up-apca-id", "made-up-apca-secret")
    assert envkeys.resolve(ALPACA) == ("made-up-alpaca-id", "made-up-alpaca-secret")
    assert envkeys.resolve({**ALPACA, **APCA}) == ("made-up-apca-id", "made-up-apca-secret")


@pytest.mark.parametrize("env", [
    {},
    {"APCA_API_KEY_ID": "a"},
    {"ALPACA_API_SECRET": "b"},
    {"APCA_API_KEY_ID": "a", "ALPACA_API_SECRET": "b"},          # one name from each pair
    {"ALPACA_API_KEY": "a", "APCA_API_SECRET_KEY": "b"},
    {"APCA_API_KEY_ID": "", "APCA_API_SECRET_KEY": "b"},
    {"ALPACA_API_KEY": "a", "ALPACA_API_SECRET": "  "},
])
def test_no_whole_pair_means_no_keys_and_names_are_never_mixed(env):
    assert envkeys.resolve(env) == (None, None)


def test_a_half_set_first_pair_falls_through_to_a_whole_second_pair():
    env = {"APCA_API_KEY_ID": "half", **ALPACA}
    assert envkeys.resolve(env) == ("made-up-alpaca-id", "made-up-alpaca-secret")


def test_missing_text_names_both_pairs():
    for name in ("APCA_API_KEY_ID", "APCA_API_SECRET_KEY", "ALPACA_API_KEY", "ALPACA_API_SECRET"):
        assert name in envkeys.MISSING
    assert "ALPACA_API_BASE_URL" not in envkeys.MISSING


# ---- read_env_file ------------------------------------------------------------------------------


def write(tmp_path, text, name=".env"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def test_reader_parses_comments_blanks_quotes_and_export(tmp_path):
    p = write(tmp_path, "\n".join([
        "# a comment",
        "",
        "   ",
        "export ALPACA_API_KEY=\"made-up-alpaca-id\"",
        "ALPACA_API_SECRET = 'made-up-alpaca-secret'   ",
        "APCA_API_KEY_ID=made-up-apca-id # trailing note",
        "APCA_API_SECRET_KEY=made=up=with=equals",
        "not a line",
        "=novalue",
    ]) + "\n")
    assert envkeys.read_env_file(p) == {
        "ALPACA_API_KEY": "made-up-alpaca-id", "ALPACA_API_SECRET": "made-up-alpaca-secret",
        "APCA_API_KEY_ID": "made-up-apca-id", "APCA_API_SECRET_KEY": "made=up=with=equals"}


def test_a_quoted_value_followed_by_a_comment_comes_back_without_its_quotes(tmp_path):    # A53
    p = write(tmp_path, "\n".join([
        'ALPACA_API_KEY="made-up-id" # paper key',
        "ALPACA_API_SECRET='made-up-secret'\t# note",
        'APCA_API_KEY_ID="made # up" # note',
        "APCA_API_SECRET_KEY='made-up-two'   # note",
    ]) + "\n")
    assert envkeys.read_env_file(p) == {
        "ALPACA_API_KEY": "made-up-id", "ALPACA_API_SECRET": "made-up-secret",
        "APCA_API_KEY_ID": "made # up", "APCA_API_SECRET_KEY": "made-up-two"}


def test_reader_keeps_only_the_four_key_names(tmp_path):
    p = write(tmp_path, "\n".join([
        "GH_TOKEN=made-up-other-secret",
        "ALPACA_API_BASE_URL=https://made-up.invalid/live",
        "APCA_API_BASE_URL=https://made-up.invalid/live2",
        "ALPACA_API_KEY_EXTRA=made-up-near-miss",
        "alpaca_api_key=made-up-lower-case",
        "ALPACA_API_KEY=made-up-alpaca-id",
        "ALPACA_API_SECRET=made-up-alpaca-secret",
    ]))
    got = envkeys.read_env_file(p)
    assert got == ALPACA
    assert set(got) <= set(envkeys.NAMES)


def test_reader_handles_a_bom_crlf_and_a_missing_or_unreadable_file(tmp_path):
    p = tmp_path / ".env"
    p.write_bytes(b"\xef\xbb\xbfALPACA_API_KEY=made-up-alpaca-id\r\nALPACA_API_SECRET=made-up-alpaca-secret\r\n")
    assert envkeys.read_env_file(p) == ALPACA
    assert envkeys.read_env_file(tmp_path / "absent.env") == {}
    assert envkeys.read_env_file(tmp_path) == {}                      # a folder, not a file
    bad = tmp_path / "bad.env"
    bad.write_bytes(b"\xff\xfe\x00junk\nALPACA_API_KEY=\xff\n")
    assert envkeys.read_env_file(bad) in ({}, {"ALPACA_API_KEY": "�"})


# ---- with_env_file ------------------------------------------------------------------------------


def test_the_real_environment_always_wins_over_the_file(tmp_path):
    p = write(tmp_path, "APCA_API_KEY_ID=file-id\nAPCA_API_SECRET_KEY=file-secret\n"
                        "ALPACA_API_KEY=file-id-2\nALPACA_API_SECRET=file-secret-2\n")
    for env in (APCA, ALPACA):
        merged = envkeys.with_env_file(dict(env), p)
        assert envkeys.resolve(merged) == envkeys.resolve(env)
        assert "file-id" not in merged.values() and "file-id-2" not in merged.values()


def test_file_fills_in_only_when_the_environment_has_no_whole_pair(tmp_path):
    p = write(tmp_path, "OTHER=made-up-other-secret\nALPACA_API_KEY=made-up-alpaca-id\n"
                        "ALPACA_API_SECRET=made-up-alpaca-secret\n")
    env = {"PATH": "x"}
    merged = envkeys.with_env_file(env, p)
    assert envkeys.resolve(merged) == ("made-up-alpaca-id", "made-up-alpaca-secret")
    assert merged["PATH"] == "x" and "OTHER" not in merged
    assert env == {"PATH": "x"}                                       # the caller's mapping is not changed
    assert "ALPACA_API_KEY" not in os.environ or os.environ["ALPACA_API_KEY"] != "made-up-alpaca-id"


def test_a_half_pair_in_the_file_is_not_joined_to_a_half_pair_in_the_environment(tmp_path):
    p = write(tmp_path, "ALPACA_API_SECRET=file-secret\nAPCA_API_SECRET_KEY=file-secret-2\n")
    merged = envkeys.with_env_file({"ALPACA_API_KEY": "env-id", "APCA_API_KEY_ID": "env-id-2"}, p)
    assert envkeys.resolve(merged) == (None, None)


def test_no_file_leaves_the_environment_as_it_was(tmp_path):
    assert envkeys.resolve(envkeys.with_env_file({}, tmp_path / "absent.env")) == (None, None)


# ---- the callers --------------------------------------------------------------------------------


LIMITS = {"mode": "paper"}


def test_adapter_accepts_either_pair_and_still_refuses_a_mixed_one(tmp_path):
    class Client:
        pass
    for env in (APCA, ALPACA):
        AlpacaPaperBroker(Ledger(tmp_path / f"{len(env)}-{list(env)[0]}.jsonl"), LIMITS, 2000.0,
                          client=Client(), env=env)
    with pytest.raises(AdapterError) as e:
        AlpacaPaperBroker(Ledger(tmp_path / "m.jsonl"), LIMITS, 2000.0, client=Client(),
                          env={"APCA_API_KEY_ID": "made-up-apca-id", "ALPACA_API_SECRET": "made-up-alpaca-secret"})
    assert "ALPACA_API_KEY" in str(e.value) and "APCA_API_KEY_ID" in str(e.value)
    assert not any(v in str(e.value) for v in VALUES)


def test_adapter_still_refuses_anything_but_paper_with_the_new_names(tmp_path):
    for bad in (False, None, "true", 1):
        with pytest.raises(AdapterError):
            AlpacaPaperBroker(Ledger(tmp_path / "p.jsonl"), LIMITS, 2000.0, paper=bad, client=object(), env=ALPACA)
    with pytest.raises(AdapterError):
        AlpacaPaperBroker(Ledger(tmp_path / "p.jsonl"), {"mode": "live"}, 2000.0, client=object(), env=ALPACA)


def test_adapter_source_never_reads_a_base_url_and_pins_paper():
    import inspect

    import engine.alpaca_adapter as adapter
    import engine.fetch as fetch
    src = inspect.getsource(adapter)
    assert "TradingClient(key, secret, paper=True)" in src
    for module in (adapter, fetch, envkeys, cli):
        text = inspect.getsource(module)
        assert "url_override" not in text
        # A base-URL name may appear in prose, never as a quoted name the code could look up.
        assert 'BASE_URL"' not in text and "BASE_URL'" not in text
    assert not any("URL" in name for name in envkeys.NAMES)


def test_fetch_error_for_missing_keys_names_both_pairs_and_no_value():
    from datetime import date
    with pytest.raises(FetchError) as e:
        fetch_daily_bars("SPY", date(2024, 1, 2), date(2024, 1, 3),
                         env={"APCA_API_KEY_ID": "made-up-apca-id", "ALPACA_API_SECRET": "made-up-alpaca-secret"})
    text = str(e.value)
    assert all(n in text for n in envkeys.NAMES)
    assert not any(v in text for v in VALUES)


def test_fetch_cli_falls_back_to_the_env_file_and_prints_no_value(tmp_path, capsys, monkeypatch):
    """No keys in the environment: the script reads them from the file it is given. The client
    factory is replaced, so nothing here imports alpaca-py or touches the network."""
    import engine.fetch as fetch
    from test_fetch import SAMPLE, FakeData, rb
    seen = {}

    def factory(env):
        seen["keys"] = envkeys.resolve(env)
        seen["names"] = set(env) & {"OTHER", "ALPACA_API_BASE_URL"}
        return FakeData(SAMPLE)

    monkeypatch.setattr(fetch, "_alpaca_client", factory)
    for name in (*envkeys.NAMES, "OTHER", "ALPACA_API_BASE_URL"):    # a name set on the machine must not pass the check
        monkeypatch.delenv(name, raising=False)
    p = write(tmp_path, "OTHER=made-up-other-secret\nALPACA_API_BASE_URL=https://made-up.invalid/live\n"
                        "ALPACA_API_KEY=made-up-alpaca-id\nALPACA_API_SECRET=made-up-alpaca-secret\n")
    out = tmp_path / "f.csv"
    argv = ["--symbol", "SPY", "--start", "2024-01-01", "--end", "2024-12-31", "--out", str(out)]
    assert cli.main(argv, request_builder=rb, env_file=p) == 0
    assert seen == {"keys": ("made-up-alpaca-id", "made-up-alpaca-secret"), "names": set()}
    assert not any(n in os.environ for n in envkeys.NAMES)            # the process environment is not changed
    printed = "".join(capsys.readouterr())
    written = out.read_text() + (tmp_path / "f.meta.json").read_text()
    for v in (*VALUES, "made-up-other-secret", "made-up.invalid"):
        assert v not in printed and v not in written

    monkeypatch.setenv("APCA_API_KEY_ID", "env-id")                   # the environment wins
    monkeypatch.setenv("APCA_API_SECRET_KEY", "env-secret")
    assert cli.main([*argv[:-1], str(tmp_path / "g.csv")], request_builder=rb, env_file=p) == 0
    assert seen["keys"] == ("env-id", "env-secret")


def test_fetch_cli_without_keys_anywhere_refuses_naming_both_pairs(tmp_path, capsys, monkeypatch):
    for name in envkeys.NAMES:
        monkeypatch.delenv(name, raising=False)
    p = write(tmp_path, "OTHER=made-up-other-secret\nALPACA_API_KEY=made-up-alpaca-id\n")
    argv = ["--symbol", "SPY", "--start", "2024-01-01", "--end", "2024-12-31", "--out", str(tmp_path / "f.csv")]
    assert cli.main(argv, env_file=p) == 2
    err = capsys.readouterr().err
    assert "REFUSED" in err and all(n in err for n in envkeys.NAMES)
    assert "made-up" not in err


def test_the_paper_run_script_does_not_read_the_env_file():
    import inspect

    import daily_paper_run
    src = inspect.getsource(daily_paper_run)
    assert "with_env_file" not in src and "read_env_file" not in src
