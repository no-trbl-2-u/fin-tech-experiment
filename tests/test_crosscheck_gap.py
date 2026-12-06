"""The QuantConnect cross-check gap script (plan spec 06, chunk 06.1, acceptance A3; ADR-0041).

Made-up result files and made-up QuantConnect numbers only. No network, no QuantConnect call, no date
inside the holdout (2024-12-03 to 2026-12-02) except where a test checks the refusal.
Contract: docs/specs/quantconnect-crosscheck.md.
"""
import json
import os
import sys

import pytest
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import crosscheck_gap as cg  # noqa: E402

LIMITS = {"max_return_gap_pts": 1.0, "max_drawdown_gap_pts": 3.0}


def result(cagr=0.12, dd=0.30, start="2016-01-04", end="2024-11-29"):
    return {"strategy": "buyhold", "symbol": "SPY", "start": start, "end": end,
            "metrics": {"strategy": {"cagr": cagr, "max_drawdown": dd, "start": start, "end": end},
                        "benchmark": {"cagr": 0.125, "max_drawdown": 0.31, "start": start, "end": end}}}


@pytest.fixture
def files(tmp_path):
    def make(res=None, limits=None):
        ours = tmp_path / "ours.json"
        ours.write_text(json.dumps(res if res is not None else result()), encoding="utf-8")
        cfg = tmp_path / "crosscheck.yaml"
        cfg.write_text(yaml.safe_dump(limits if limits is not None else LIMITS), encoding="utf-8")
        return str(ours), str(cfg)
    return make


def run(argv, capsys):
    code = cg.main(argv)
    out = capsys.readouterr()
    return code, out.out, out.err


# --- the config -------------------------------------------------------------------------------------------

def test_the_config_holds_the_owners_limits():
    d = yaml.safe_load(open(os.path.join(ROOT, "config", "crosscheck.yaml"), encoding="utf-8"))
    assert d == {"max_return_gap_pts": 1.0, "max_drawdown_gap_pts": 3.0}      # ADR-0041
    assert cg.load_limits(os.path.join(ROOT, "config", "crosscheck.yaml")) == LIMITS


# --- pass, block on return, block on drop ---------------------------------------------------------------

def test_pass_when_both_gaps_are_inside(files, capsys):
    ours, cfg = files()
    code, out, _ = run(["--ours", ours, "--qc-return", "12.5", "--qc-drawdown", "31.0", "--config", cfg], capsys)
    assert code == 0 and "PASS" in out and "BLOCK" not in out


def test_a_gap_equal_to_the_limit_passes():
    v = cg.check((12.0, 30.0), (13.0, 33.0), LIMITS)
    assert v["verdict"] == "PASS"
    assert v["return_gap_pts"] == pytest.approx(1.0) and v["drawdown_gap_pts"] == pytest.approx(3.0)


def test_block_on_return(files, capsys):
    ours, cfg = files()
    code, out, _ = run(["--ours", ours, "--qc-return", "13.5%", "--qc-drawdown", "30.0%", "--config", cfg], capsys)
    assert code == 1 and "BLOCK" in out and "return gap 1.50" in out and "drawdown gap" not in out


def test_block_on_drop(files, capsys):
    ours, cfg = files()
    code, out, _ = run(["--ours", ours, "--qc-return", "12.0", "--qc-drawdown", "26.5", "--config", cfg], capsys)
    assert code == 1 and "BLOCK" in out and "drawdown gap 3.50" in out and "return gap" not in out


def test_both_gaps_printed_and_both_reasons(files, capsys):
    ours, cfg = files()
    code, out, _ = run(["--ours", ours, "--qc-return", "10", "--qc-drawdown", "40", "--config", cfg], capsys)
    assert code == 1 and "return gap 2.00" in out and "drawdown gap 10.00" in out


def test_the_limits_come_from_the_config(files, capsys):
    ours, cfg = files(limits={"max_return_gap_pts": 2.0, "max_drawdown_gap_pts": 3.0})
    code, out, _ = run(["--ours", ours, "--qc-return", "13.5", "--qc-drawdown", "30", "--config", cfg], capsys)
    assert code == 0 and "PASS" in out


def test_quantconnect_statistics_json(files, tmp_path, capsys):
    ours, cfg = files()
    qc = tmp_path / "qc.json"
    qc.write_text(json.dumps({"statistics": {"Compounding Annual Return": "12.400%", "Drawdown": "30.900%",
                                             "Sharpe Ratio": "0.6"}}), encoding="utf-8")
    code, out, _ = run(["--ours", ours, "--qc-json", str(qc), "--config", cfg], capsys)
    assert code == 0 and "PASS" in out
    assert cg.qc_from_json({"Compounding Annual Return": "12.4%", "Drawdown": "-30.9%"}) == (12.4, 30.9)


def test_statistics_json_pasted_on_stdin(files, monkeypatch, capsys):
    import io
    ours, cfg = files()
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"Compounding Annual Return": "14.0%", "Drawdown": "30%"}'))
    code, out, _ = run(["--ours", ours, "--qc-json", "-", "--config", cfg], capsys)
    assert code == 1 and "return gap 2.00" in out


# --- bad input fails closed -----------------------------------------------------------------------------

@pytest.mark.parametrize("ret,dd", [("", "30"), ("abc", "30"), ("nan", "30"), ("12", "inf"), ("12", "130"),
                                    ("-150", "30")])
def test_a_bad_number_fails_closed(files, capsys, ret, dd):
    ours, cfg = files()
    code, out, err = run(["--ours", ours, "--qc-return", ret, "--qc-drawdown", dd, "--config", cfg], capsys)
    assert code == 2 and "REFUSED" in err and "PASS" not in out


@pytest.mark.parametrize("argv", [
    ["--qc-return", "12"],                                             # drawdown missing
    ["--qc-drawdown", "30"],                                           # return missing
    [],                                                                # nothing from QuantConnect
])
def test_missing_quantconnect_numbers_fail_closed(files, capsys, argv):
    ours, cfg = files()
    code, out, err = run(["--ours", ours, "--config", cfg] + argv, capsys)
    assert code == 2 and "REFUSED" in err and "PASS" not in out


def test_both_input_forms_at_once_fail_closed(files, tmp_path, capsys):
    ours, cfg = files()
    qc = tmp_path / "qc.json"
    qc.write_text('{"Compounding Annual Return": "12%", "Drawdown": "30%"}', encoding="utf-8")
    code, _, err = run(["--ours", ours, "--qc-json", str(qc), "--qc-return", "12", "--qc-drawdown", "30",
                        "--config", cfg], capsys)
    assert code == 2 and "REFUSED" in err


@pytest.mark.parametrize("text", ["not json", '{"statistics": {"Sharpe Ratio": "0.6"}}', "[]",
                                  '{"Compounding Annual Return": "12%"}'])
def test_bad_quantconnect_json_fails_closed(files, tmp_path, capsys, text):
    ours, cfg = files()
    qc = tmp_path / "qc.json"
    qc.write_text(text, encoding="utf-8")
    code, out, err = run(["--ours", ours, "--qc-json", str(qc), "--config", cfg], capsys)
    assert code == 2 and "REFUSED" in err and "PASS" not in out


@pytest.mark.parametrize("res", [{"strategy": "buyhold"}, {"metrics": {"strategy": {"cagr": "x", "max_drawdown": 0.3}}},
                                 {"metrics": {"strategy": {"cagr": 0.12}}}])
def test_a_bad_result_file_fails_closed(files, capsys, res):
    ours, cfg = files(res=res)
    code, _, err = run(["--ours", ours, "--qc-return", "12", "--qc-drawdown", "30", "--config", cfg], capsys)
    assert code == 2 and "REFUSED" in err


def test_a_missing_result_file_fails_closed(files, tmp_path, capsys):
    _, cfg = files()
    code, _, err = run(["--ours", str(tmp_path / "nope.json"), "--qc-return", "12", "--qc-drawdown", "30",
                        "--config", cfg], capsys)
    assert code == 2 and "REFUSED" in err


def test_a_result_touching_the_holdout_is_refused(files, capsys):
    ours, cfg = files(res=result(end="2025-06-30"))
    code, _, err = run(["--ours", ours, "--qc-return", "12", "--qc-drawdown", "30", "--config", cfg], capsys)
    assert code == 2 and "holdout" in err


@pytest.mark.parametrize("limits", [{}, {"max_return_gap_pts": 1.0}, {"max_return_gap_pts": 0, "max_drawdown_gap_pts": 3},
                                    {"max_return_gap_pts": -1, "max_drawdown_gap_pts": 3},
                                    {"max_return_gap_pts": "one", "max_drawdown_gap_pts": 3}])
def test_a_bad_limit_fails_closed(files, capsys, limits):
    ours, cfg = files(limits=limits)
    code, out, err = run(["--ours", ours, "--qc-return", "12", "--qc-drawdown", "30", "--config", cfg], capsys)
    assert code == 2 and "REFUSED" in err and "PASS" not in out


def test_a_missing_config_fails_closed(files, tmp_path, capsys):
    ours, _ = files()
    code, _, err = run(["--ours", ours, "--qc-return", "12", "--qc-drawdown", "30",
                        "--config", str(tmp_path / "none.yaml")], capsys)
    assert code == 2 and "REFUSED" in err


# --- it never calls QuantConnect --------------------------------------------------------------------------

def test_the_script_opens_no_network():
    src = open(os.path.join(ROOT, "scripts", "crosscheck_gap.py"), encoding="utf-8").read()
    for word in ("requests", "urllib", "http.client", "socket", "quantconnect.com"):
        assert word not in src
