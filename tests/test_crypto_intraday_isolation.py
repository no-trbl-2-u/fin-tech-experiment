"""Spec 36, chunk 36.8 (A10, ADR-0047 applied, ADR-0053): the daily loop, the dashboards, the paper run, the day-trading scripts
and the workflows read nothing of the crypto test, and its attempt lines stay off the daily registry.

Static reading of the daily-path and day-trading files and of every workflow (no `data/intraday/crypto` path, no
`results/intraday/*crypto*` file, no module this spec adds), static reading of the new modules and scripts (no order path;
writes only the two folders), and a run test that six attempt lines written to a temp list leave a copy of the daily registry
byte for byte unchanged. Every file list is a glob taken at test time and asserted non-empty. No network, no keys.
"""
import ast
import glob
import hashlib
import importlib
import json
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_crypto_score import SPY_DOWN, six  # noqa: E402
from test_intraday_isolation import ALLOWED_FOLDERS, imported_modules, order_violations, write_violations  # noqa: E402

from engine import trials  # noqa: E402
from engine.intraday import attempts, crypto_score  # noqa: E402

# The daily track and the day-trading track (plan 35 decision 6, plan 29 A15): the loop, the evidence bar, the forward
# simulation, the dashboards, the daily paper run, the day-trading scripts and engine, the skills and every workflow.
# The crypto test's own two scripts are left out by name (they are what must not be read), and so is the stock intraday run
# (its glob that ignores the crypto universe file has to name that file).
SCAN_GLOBS = (
    "scripts/*.py", "scripts/*.mjs", "engine/*.py", "engine/daytrade/*.py",
    ".claude/skills/daily-loop/*.md", ".claude/skills/checkin-dashboard/*.md", ".claude/skills/day-trader/*.md",
    ".claude/skills/pr-review/*.md", ".github/workflows/*.yml",
)
LEFT_OUT = ("scripts/crypto_intraday_fetch.py", "scripts/crypto_intraday_run.py", "scripts/intraday_run.py")
MUST_HAVE = ("scripts/loop_scorecard.py", "scripts/loop_decision.py", "scripts/forward_sim.py", "scripts/build_dashboard.py",
             "scripts/daily_paper_run.py", "scripts/daytrade_order.py", "scripts/daytrade_report.py", "engine/paper_rules.py",
             "engine/trials.py", "engine/daytrade/pot.py", ".github/workflows/daily-sim.yml",
             ".github/workflows/paper-run.yml", ".github/workflows/daytrade-flatten.yml")

# What names the crypto test: its bar folder, any crypto file of results/intraday/, its run word and entry, its scripts, and the
# modules this spec adds (`engine.intraday.crypto_*`, or `from engine.intraday import crypto_score`).
CRYPTO_NAMES = re.compile(
    r"data\s*[/\\]\s*intraday\s*[/\\]\s*crypto|results\s*[/\\]\s*intraday\s*[/\\][^\s\"'`]*crypto"
    r"|universe-crypto|crypto_intraday|intraday-crypto-test|\bI-0002\b|(?:report|manifest)-I-0002"
    r"|engine[./\\]intraday[./\\]crypto|from\s+engine\.intraday\s+import\s+[^\n]*\bcrypto_"
    r"|\bcrypto_(?:intake|universe|floors|clock|sim|score)\b")

NEW_MODULE_GLOBS = ("engine/intraday/crypto_*.py", "scripts/crypto_intraday_*.py")
NEW_MUST_HAVE = ("engine/intraday/crypto_intake.py", "engine/intraday/crypto_universe.py", "engine/intraday/crypto_floors.py",
                 "engine/intraday/crypto_clock.py", "engine/intraday/crypto_sim.py", "engine/intraday/crypto_score.py",
                 "scripts/crypto_intraday_fetch.py")


def resolve(globs):
    out = set()
    for g in globs:
        out |= {Path(p) for p in glob.glob(str(ROOT / g)) if Path(p).is_file()}
    return sorted(out)


def scanned_files():
    files = [p for p in resolve(SCAN_GLOBS) if p.relative_to(ROOT).as_posix() not in LEFT_OUT]
    rel = {p.relative_to(ROOT).as_posix() for p in files}
    missing = [m for m in MUST_HAVE if m not in rel]
    assert not missing, f"files not found (renamed?): {missing}"
    return files


def new_files():
    files = resolve(NEW_MODULE_GLOBS)
    rel = {p.relative_to(ROOT).as_posix() for p in files}
    missing = [m for m in NEW_MUST_HAVE if m not in rel]
    assert not missing, f"new modules not found (renamed?): {missing}"
    return files


def crypto_mentions(text):
    return [(n, line.strip()) for n, line in enumerate(text.splitlines(), 1) if CRYPTO_NAMES.search(line)]


# ---- fails first: a planted mention in a copy of a daily-path file is caught ----

PLANTS = ('P = "data/intraday/crypto/BTC-USD_5min.csv"\n', 'P = "results/intraday/universe-crypto-2026-12-11.json"\n',
          'P = "results/intraday/report-I-0002.json"\n', "from engine.intraday import crypto_score\n",
          "import engine.intraday.crypto_sim\n", "from engine.intraday import sim, crypto_floors\n",
          'RUN = "I-0002"\n', 'S = "scripts/crypto_intraday_run.py"\n',
          'P = "docs/experiments/intraday-crypto-test-2026-12-11.md"\n')


def test_a_planted_mention_in_a_copy_of_a_daily_path_file_is_caught(tmp_path):
    for src in ("scripts/loop_scorecard.py", "scripts/daytrade_report.py", "scripts/build_dashboard.py"):
        clean = tmp_path / "clean.py"
        shutil.copy(ROOT / src, clean)
        assert crypto_mentions(clean.read_text(encoding="utf-8")) == [], src
        for plant in PLANTS:
            bad = tmp_path / "bad.py"
            bad.write_text(clean.read_text(encoding="utf-8") + "\n" + plant, encoding="utf-8")
            assert crypto_mentions(bad.read_text(encoding="utf-8")), (src, plant)
    wf = tmp_path / "w.yml"
    wf.write_text("steps:\n  - run: python3 scripts/crypto_intraday_run.py --account 2000\n", encoding="utf-8")
    assert crypto_mentions(wf.read_text(encoding="utf-8"))
    wf.write_text("steps:\n  - run: ls data/intraday/crypto\n", encoding="utf-8")
    assert crypto_mentions(wf.read_text(encoding="utf-8"))


def test_the_pattern_does_not_flag_the_daily_crypto_sleeve_or_the_stock_intraday_names():
    for ok in ("crypto_exempt_symbols", "asset_class='crypto'", "_alpaca_crypto_client(env)", "results/intraday/report-I-0001.json",
               "data/intraday/dry-run", "universe-2026-12-10.json", "from engine.intraday import sim", "data/verified/btc_usd_daily.csv"):
        assert crypto_mentions(ok) == [], ok


# ---- the real tree ----

@pytest.mark.parametrize("path", scanned_files(), ids=lambda p: p.relative_to(ROOT).as_posix())
def test_daily_and_day_trading_files_and_workflows_read_nothing_of_the_crypto_test(path):
    assert crypto_mentions(path.read_text(encoding="utf-8")) == []


def test_the_scanned_lists_are_not_vacuous():
    files = scanned_files()
    rel = {p.relative_to(ROOT).as_posix() for p in files}
    assert len(resolve((".github/workflows/*.yml",))) >= 5
    assert any(r.startswith("engine/daytrade/") for r in rel) and any(r.startswith("scripts/loop_") for r in rel)
    assert any(r.endswith(".yml") for r in rel) and any(r.endswith(".md") for r in rel)
    assert len(files) > 60
    assert len(new_files()) >= len(NEW_MUST_HAVE)


def test_no_daily_path_file_imports_a_module_this_spec_adds():
    new = {p.stem for p in new_files()}
    for p in scanned_files():
        if p.suffix != ".py":
            continue
        for m in imported_modules(p.read_text(encoding="utf-8")):
            assert m.split(".")[-1] not in new, f"{p.relative_to(ROOT)} imports {m}"


# ---- the new modules and scripts: no order path, only their two folders ----

@pytest.mark.parametrize("path", new_files(), ids=lambda p: p.relative_to(ROOT).as_posix())
def test_new_module_imports_no_order_path(path):
    assert order_violations(path.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("path", [p for p in new_files() if p.parent.name == "intraday"], ids=lambda p: p.name)
def test_new_engine_module_writes_only_its_two_folders(path):
    assert write_violations(path.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("path", [p for p in new_files() if p.parent.name == "scripts"], ids=lambda p: p.name)
def test_new_script_writes_only_its_two_folders_and_names_no_protected_file_to_write(path):
    text = path.read_text(encoding="utf-8")
    for v in write_violations(text):
        assert v.endswith("names limits.yaml"), v                              # a read of the limits file is allowed
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            assert "trials.jsonl" not in node.value and not node.value.startswith(("log/", "docs/", "plan/")), node.value


def test_the_new_modules_import_cleanly_and_leave_alpaca_py_out_of_sys_modules():
    mods = [f"engine.intraday.{p.stem}" if p.parent.name == "intraday" else p.stem for p in new_files()]
    code = ("import sys, importlib; sys.path.insert(0, %r); sys.path.insert(0, %r)\n"
            "for m in %r:\n    importlib.import_module(m)\n"
            "bad = sorted(m for m in sys.modules if m == 'alpaca' or m.startswith('alpaca.'))\n"
            "assert not bad, bad\n" % (str(ROOT), str(ROOT / "scripts"), mods))
    out = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT), capture_output=True, text=True)
    assert out.returncode == 0, out.stderr[-800:]
    for p in resolve(("engine/intraday/crypto_*.py",)):
        importlib.import_module(f"engine.intraday.{p.stem}")


# ---- run test: six attempt lines never reach the daily registry ----

def _daily_registry(path):
    lines = [trials.line("grid", {"fast": n, "slow": 50}, ("2016-01-04", "2024-12-02"), run="grid-0003", recorded="2026-12-01")
             for n in (10, 20, 30)]
    trials.append(path, lines)
    return lines


def _six_results():
    res = crypto_score.score_experiment(six(), SPY_DOWN, n_attempts=12)
    got = crypto_score.attempt_results(res)
    assert len(got) == 6 and all(r["attempt"] for r in got)
    return got


def test_six_attempt_lines_leave_a_copy_of_the_daily_registry_byte_for_byte_unchanged(tmp_path):
    reg = tmp_path / "log" / "trials.jsonl"
    reg.parent.mkdir()
    before_lines = _daily_registry(reg)
    before = reg.read_bytes()
    counts = trials.counts(trials.read(reg))
    real = ROOT / "log" / "trials.jsonl"
    real_before = hashlib.sha256(real.read_bytes()).hexdigest() if real.exists() else None

    path = tmp_path / "results" / "intraday" / "attempts.jsonl"
    written = attempts.append_run(path, _six_results(), run=crypto_score.RUN, recorded=date(2026, 12, 11).isoformat())

    assert len(written) == 6 and {d["source"] for d in written} == {"intraday"} and {d["run"] for d in written} == {"I-0002"}
    assert all(d["rule"]["asset_class"] == "crypto" and d["rule"]["cost_multiplier"] == 1 for d in written)
    assert attempts.count(path) == 6
    assert reg.read_bytes() == before                                       # the copy is untouched
    assert trials.counts(trials.read(reg)) == counts and trials.read(reg) == before_lines
    assert not (tmp_path / "log" / "attempts.jsonl").exists() and sorted(p.name for p in reg.parent.iterdir()) == ["trials.jsonl"]
    if real_before is not None:
        assert hashlib.sha256(real.read_bytes()).hexdigest() == real_before


def test_the_daily_registry_refuses_an_attempt_line_and_the_list_refuses_a_registry_line(tmp_path):
    written = attempts.append_run(tmp_path / "results" / "intraday" / "attempts.jsonl", _six_results(), run="I-0002")
    for d in written:
        with pytest.raises(trials.TrialsError, match="source"):
            trials.check(d)
    daily = trials.line("grid", {"fast": 10, "slow": 50}, ("2016-01-04", "2024-12-02"), run="grid-0003")
    with pytest.raises(attempts.AttemptsError, match="source"):
        attempts.check(daily)
    with pytest.raises(trials.TrialsError):
        trials.append(tmp_path / "log" / "trials.jsonl", written[:1])
    assert not (tmp_path / "log" / "trials.jsonl").exists() or (tmp_path / "log" / "trials.jsonl").read_bytes() == b""


def test_the_crypto_attempt_list_path_cannot_be_the_daily_registry(tmp_path):
    for bad in (tmp_path / "log" / "trials.jsonl", tmp_path / "results" / "attempts.jsonl", tmp_path / "attempts.jsonl"):
        with pytest.raises(attempts.AttemptsError):
            attempts.append_run(bad, _six_results(), run="I-0002")
        assert not bad.exists()


def test_from_results_dir_returns_the_same_lines_with_the_crypto_result_files_present_as_absent(tmp_path):
    src = ROOT / "results"
    plain, withc = tmp_path / "plain" / "results", tmp_path / "with" / "results"
    for dst in (plain, withc):
        dst.mkdir(parents=True)
        for p in sorted(src.iterdir()):
            if p.is_file() and p.suffix == ".json":
                shutil.copy(p, dst / p.name)
    assert any(p.name.startswith("grid-") for p in plain.iterdir())
    for folder in (withc, withc / "intraday"):
        folder.mkdir(exist_ok=True)
        for name in ("report-I-0002.json", "manifest-I-0002.json", "universe-crypto-2026-12-11.json", "run-I-0002.done"):
            (folder / name).write_text(json.dumps({"experiment": "I-0002", "versions": {}}), encoding="utf-8")
    attempts.append_run(withc / "intraday" / "attempts.jsonl", _six_results(), run="I-0002")
    assert trials.from_results_dir(str(withc), recorded="2026-12-11") == trials.from_results_dir(str(plain), recorded="2026-12-11")
    assert trials.counts(trials.from_results_dir(str(withc), recorded="2026-12-11")) == \
        trials.counts(trials.from_results_dir(str(plain), recorded="2026-12-11"))


def test_the_two_allowed_folders_are_the_only_ones_the_writers_use():
    assert ALLOWED_FOLDERS == (("data", "intraday"), ("results", "intraday"))
