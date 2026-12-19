"""Spec 37, chunk 37.10 (A10): the crypto day-trading pot and everything else stay apart (ADR-0056).

  1. Static, stock side: the daily loop, the evidence bar, the paper run, the dashboards, the stock day-trader scripts and
     engine/daytrade, plan 36's past-data run (engine/intraday/*, scripts/crypto_intraday_*.py) and every workflow neither
     import engine.cryptotrade nor name data/cryptotrade, crypto-ledger, alpaca_paper_cdt, crypto_daytrade.yaml, a crypto
     pot script or a "cdt-" id.
  2. Static, crypto side: the crypto pot's code does not import engine.daytrade (or a stock day-trader script), names no
     stock-pot, plan 36 or daily-registry file as a string, and no write call reaches limits.yaml, costs.yaml, daytrade.yaml,
     data/daytrade, results/intraday or log/trials.jsonl.
  3. Behavioural: each pot's state ignores the other's ledger records; the adapter's prefix reads keep "dt-" and "cdt-"
     orders apart; the stock day-trader still refuses a coin.
  4. No workflow runs a crypto pot script (the crypto tasks are scheduled Claude tasks, not Actions minutes).

Every file list is a glob taken at test time and asserted non-empty. A planted violation is caught first (the scanners are
proved to bite). No network, no keys.
"""
import ast
import dataclasses
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from engine import alpaca_adapter as aa
from engine import ledger as ledger_mod
from engine.cryptotrade import config as cconfig
from engine.cryptotrade import pot as cpot
from engine.daytrade import config as dconfig
from engine.daytrade import decision as ddecision
from engine.daytrade import pot as dpot
from helpers import relaxed_limits

ROOT = Path(__file__).resolve().parent.parent
UTC = timezone.utc

CRYPTO_BROKER, CRYPTO_PREFIX, CRYPTO_BRANCH = "alpaca_paper_cdt", "cdt-", "crypto-ledger"
STOCK_BROKER, STOCK_PREFIX, STOCK_BRANCH = "alpaca_paper_dt", "dt-", "daytrade-ledger"


def resolve(globs, skip=()):
    out = set()
    for g in globs:
        out |= {p for p in ROOT.glob(g) if p.is_file() and "__pycache__" not in p.parts}
    return sorted(p for p in out if p.relative_to(ROOT).as_posix() not in skip)


def rel(p):
    return p.relative_to(ROOT).as_posix()


# ---- the two file sets ---------------------------------------------------------------------------------------------

# Everything that is not the crypto pot: the daily loop and paper run (scripts/, engine/), the stock day-trader
# (engine/daytrade, scripts/daytrade_*.py), the dashboards, plan 36's run (engine/intraday/*, scripts/crypto_intraday_*.py,
# scripts/intraday_*.py), the skills of the other tracks and every workflow.
CRYPTO_POT_SCRIPTS = ("scripts/crypto_order.py", "scripts/crypto_flatten.py", "scripts/crypto_ledger.py",
                      "scripts/crypto_report.py", "scripts/crypto_data.py", "scripts/crypto_analytics.py",
                      "scripts/crypto_estimate.py", "scripts/crypto_shadow.py")
OTHER_GLOBS = ("scripts/*.py", "scripts/*.mjs", "scripts/cloud/*", "engine/*.py", "engine/daytrade/*.py",
               "engine/intraday/*.py", ".claude/skills/*/*.md", ".github/workflows/*.yml")
OTHER_MUST_HAVE = ("scripts/daily_paper_run.py", "scripts/build_dashboard.py", "scripts/export_curves.py",
                   "scripts/loop_scorecard.py", "scripts/daytrade_order.py", "scripts/daytrade_flatten.py",
                   "scripts/daytrade_ledger.py", "scripts/daytrade_report.py", "scripts/crypto_intraday_run.py",
                   "scripts/crypto_intraday_fetch.py", "engine/daytrade/pot.py", "engine/daytrade/decision.py",
                   "engine/intraday/sim.py", "engine/intraday/crypto_sim.py", "engine/paper_rules.py", "engine/trials.py",
                   "engine/dt_filter.py", "engine/alpaca_adapter.py", ".claude/skills/daily-loop/SKILL.md",
                   ".claude/skills/checkin-dashboard/SKILL.md", ".claude/skills/day-trader/SKILL.md",
                   ".github/workflows/daily-sim.yml", ".github/workflows/paper-run.yml",
                   ".github/workflows/daytrade-flatten.yml")
# The one named exception (owner chose the named-exception shape on 2026-12-11 for the stock reader; the crypto session
# agreed the same on 2026-12-11; plan 38 chunk 38.4, ADR-0059): the weekly review reads the crypto pot's ledger to add
# the week up. It belongs to neither track, it only reads, and test_the_weekly_coin_reader_is_the_only_exception_and_it_
# only_reads (below) pins that. Nothing else outside the crypto track may name the pot.
WEEKLY_COIN_READER = ("scripts/weekly/coin_track.py",)
# The second named exception (owner, 2026-12-14, round 17 question 27, plan 41 chunk 41.1, ADR-0066): the cockpit
# limits script reads the crypto pot's config through its own loader (engine.cryptotrade.config.load) and nothing
# else of the pot. tests/test_cockpit_limits_isolation.py parses it and fails on any other import or any write but
# cockpit/public/limits.json.
COCKPIT_READER = ("scripts/cockpit_limits.py",)
NAMED_READERS = WEEKLY_COIN_READER + COCKPIT_READER
SKILL_OF_THE_POT = ".claude/skills/crypto-trader/"       # the crypto pot's own skill, left out of the stock side

CRYPTO_POT_GLOBS = ("engine/cryptotrade/*.py", "scripts/crypto_order.py", "scripts/crypto_flatten.py",
                    "scripts/crypto_ledger.py", "scripts/crypto_report.py", "scripts/crypto_data.py",
                    "scripts/crypto_analytics.py", "scripts/crypto_estimate.py", "scripts/crypto_shadow.py")
CRYPTO_POT_MUST_HAVE = ("engine/cryptotrade/pot.py", "engine/cryptotrade/config.py", "engine/cryptotrade/decision.py",
                        "engine/cryptotrade/report.py", "engine/cryptotrade/coins.py", "engine/cryptotrade/data.py",
                        "scripts/crypto_order.py", "scripts/crypto_flatten.py", "scripts/crypto_ledger.py",
                        "scripts/crypto_report.py")      # crypto_data.py and the skill are covered when present


def other_files():
    skip = set(CRYPTO_POT_SCRIPTS) | set(NAMED_READERS)
    files = [p for p in resolve(OTHER_GLOBS, skip) if not rel(p).startswith(SKILL_OF_THE_POT)]
    names = {rel(p) for p in files}
    missing = [m for m in OTHER_MUST_HAVE if m not in names]
    assert not missing, f"files not found (renamed?): {missing}"
    return files


def crypto_pot_files():
    files = resolve(CRYPTO_POT_GLOBS)
    names = {rel(p) for p in files}
    missing = [m for m in CRYPTO_POT_MUST_HAVE if m not in names]
    assert not missing, f"files not found (renamed?): {missing}"
    return files


def crypto_skill():
    return [p for p in resolve((SKILL_OF_THE_POT + "*.md",))]


# ---- 1. what names the crypto pot --------------------------------------------------------------------------------------

# Its code, data folder, results folder, ledger branch, broker, config, scripts and client order id prefix. A decision id such
# as "D?cdt-universe" (plan 36's own) is not a prefix: the prefix is matched only as a quoted string start.
CRYPTO_POT_NAMES = re.compile(
    r"engine[./\\]cryptotrade|data\s*[/\\]\s*cryptotrade|results\s*[/\\]\s*cryptotrade|config[/\\]crypto_daytrade"
    r"|crypto-ledger|crypto_ledger_branch|alpaca_paper_cdt|crypto_daytrade|from\s+engine\s+import\s+[^\n]*\bcryptotrade\b"
    r"|\bcrypto_(?:order|flatten|ledger|report|data|estimate|shadow)\b|crypto-trader|[\"']cdt-")


def pot_mentions(text):
    return [(n, line.strip()) for n, line in enumerate(text.splitlines(), 1) if CRYPTO_POT_NAMES.search(line)]


PLANTS = ('P = "data/cryptotrade/ledger.jsonl"\n', 'B = "alpaca_paper_cdt"\n', 'import engine.cryptotrade.pot\n',
          "from engine.cryptotrade import pot\n", "from engine import cryptotrade\n", 'C = "config/crypto_daytrade.yaml"\n',
          'BR = "crypto-ledger"\n', 'S = "scripts/crypto_order.py"\n', 'X = "cdt-1"\n', "run: python3 scripts/crypto_report.py\n",
          "use the crypto-trader skill\n", 'R = "results/cryptotrade"\n')


def test_a_planted_mention_in_a_copy_of_an_other_track_file_is_caught(tmp_path):
    for src in ("scripts/daily_paper_run.py", "scripts/daytrade_report.py", "engine/intraday/crypto_sim.py"):
        clean = (ROOT / src).read_text(encoding="utf-8")
        assert pot_mentions(clean) == [], src
        for plant in PLANTS:
            assert pot_mentions(clean + "\n" + plant), (src, plant)


def test_the_name_pattern_does_not_flag_plan_36_or_the_daily_crypto_sleeve():
    for ok in ("D?cdt-universe", "D?cdt-day-shape-argument", "crypto_exempt_symbols", "asset_class='crypto'",
               "data/intraday/crypto/BTC-USD_5min.csv", "scripts/crypto_intraday_run.py", "from engine.intraday import crypto_sim",
               "results/intraday/report-I-0002.json", "data/verified/btc_usd_daily.csv", "_alpaca_crypto_client(env)"):
        assert pot_mentions(ok) == [], ok


# The daily run's account filter must name the pot's client order id prefix to take its orders out (37.10): only that.
PREFIX_ONLY = {"engine/dt_filter.py"}
PREFIX_MENTION = re.compile(r"[\"']cdt-")


@pytest.mark.parametrize("path", other_files(), ids=rel)
def test_other_tracks_read_nothing_of_the_crypto_pot(path):
    found = pot_mentions(path.read_text(encoding="utf-8"))
    if rel(path) in PREFIX_ONLY:
        found = [(n, line) for n, line in found if CRYPTO_POT_NAMES.search(PREFIX_MENTION.sub("", line))]
    assert found == []


def test_the_daily_run_takes_the_crypto_pot_orders_out():
    from engine import dt_filter
    assert CRYPTO_PREFIX in dt_filter.PREFIXES and STOCK_PREFIX in dt_filter.PREFIXES
    assert dt_filter.CRYPTO_PREFIX == CRYPTO_PREFIX


def imported_modules(source):
    """Every module a Python source imports, as dotted names (a `from engine import cryptotrade` yields engine.cryptotrade)."""
    out = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            out |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            out.add(node.module)
            out |= {f"{node.module}.{a.name}" for a in node.names}
    return out


def imports_crypto_pot(source):
    return sorted(m for m in imported_modules(source)
                  if m.split(".")[:2] == ["engine", "cryptotrade"] or m.split(".")[0] in
                  {"crypto_order", "crypto_flatten", "crypto_ledger", "crypto_report", "crypto_data", "crypto_estimate", "crypto_shadow"}
                  or m.startswith("scripts.crypto_") and m.split(".")[1] in
                  {"crypto_order", "crypto_flatten", "crypto_ledger", "crypto_report", "crypto_data", "crypto_estimate", "crypto_shadow"})


def test_the_import_scanner_catches_each_import_form():
    for src in ("import engine.cryptotrade.pot", "from engine.cryptotrade import pot", "from engine import cryptotrade",
                "from engine.cryptotrade.pot import compute", "import crypto_order", "from crypto_report import main",
                "from scripts import crypto_ledger as x".replace("scripts import crypto_ledger", "scripts.crypto_ledger import f")):
        assert imports_crypto_pot(src), src
    assert imports_crypto_pot("from engine.intraday import crypto_sim\nimport crypto_intraday_run\nfrom engine import daytrade") == []


@pytest.mark.parametrize("path", [p for p in other_files() if p.suffix == ".py"], ids=rel)
def test_other_tracks_import_nothing_of_the_crypto_pot(path):
    assert imports_crypto_pot(path.read_text(encoding="utf-8")) == []


def test_the_other_track_list_is_not_vacuous():
    files = other_files()
    names = {rel(p) for p in files}
    assert len(files) > 100
    assert any(n.startswith("engine/daytrade/") for n in names) and any(n.startswith("engine/intraday/") for n in names)
    assert any(n.startswith("scripts/daytrade_") for n in names) and any(n.endswith(".mjs") for n in names)
    assert len(resolve((".github/workflows/*.yml",))) >= 5
    assert not any(n.startswith("engine/cryptotrade/") for n in names)
    assert not (set(CRYPTO_POT_SCRIPTS) & names)
    assert "scripts/crypto_intraday_run.py" in names                         # plan 36's run is scanned, by name


def test_the_weekly_coin_reader_is_the_only_exception_and_it_only_reads():
    # Every Python file under a scripts subfolder is checked here (other_files() takes only scripts/*.py): the one named
    # reader may name the pot, no other nested file may, so a second reader cannot hide one folder down.
    nested = [p for p in ROOT.glob("scripts/**/*.py") if p.parent != ROOT / "scripts" and "__pycache__" not in p.parts]
    assert nested and set(WEEKLY_COIN_READER) <= {rel(p) for p in nested}
    naming = {rel(p) for p in nested if pot_mentions(p.read_text(encoding="utf-8")) or imports_crypto_pot(p.read_text(encoding="utf-8"))}
    assert naming == set(WEEKLY_COIN_READER)
    # the named exceptions are exactly two files, one top-level (the cockpit's), one nested (the weekly's)
    assert set(NAMED_READERS) == {"scripts/weekly/coin_track.py", "scripts/cockpit_limits.py"}
    assert pot_mentions((ROOT / COCKPIT_READER[0]).read_text(encoding="utf-8"))      # it is the exception for a reason
    # the script that calls it keeps the pot's names out
    assert pot_mentions((ROOT / "scripts/weekly_review.py").read_text(encoding="utf-8")) == []
    writers = {"engine.ledger", "engine.ledger_branch", "engine.safety", "engine.alpaca_adapter", "engine.broker",
               "engine.cryptotrade.decision", "engine.cryptotrade.data", "engine.cryptotrade.coins", "subprocess",
               "shutil", "requests", "urllib", "http"}
    reads_only = {"engine.cryptotrade.config", "engine.cryptotrade.pot", "engine.cryptotrade.report",
                  "engine.cryptotrade.departures"}      # 40.?crypto-departures: a pure record check
    for name in WEEKLY_COIN_READER:
        path = ROOT / name
        assert path.is_file(), name
        src = path.read_text(encoding="utf-8")
        tree = ast.parse(src)
        mods = imported_modules(src)
        assert sorted(m for m in mods if m in writers or m.split(".")[0] in writers
                      or m.split(".")[-1].startswith("crypto_")) == []
        assert {m for m in mods if m.startswith("engine.cryptotrade.") and m.count(".") == 2} == reads_only
        assert imports_stock_pot(src) == []
        report_calls = []
        for n in ast.walk(tree):
            if isinstance(n, ast.Call):
                f = n.func
                called = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
                assert called not in WRITE_METHODS | {"write_text", "write_bytes", "_write_head", "append", "unlink",
                                                      "mkdir", "system", "Popen", "run", "urlopen"}, (name, called, n.lineno)
                if called == "open":
                    mode = n.args[1].value if len(n.args) > 1 and isinstance(n.args[1], ast.Constant) else "r"
                    for k in n.keywords:
                        if k.arg == "mode" and isinstance(k.value, ast.Constant):
                            mode = k.value.value
                    assert set(mode) <= set("rbt"), (name, mode, n.lineno)
                if called == "build_report":
                    report_calls.append(n)
        # the account is never read: the day report is built with broker_orders=None
        assert report_calls and all(len(c.args) == 7 and isinstance(c.args[6], ast.Constant) and c.args[6].value is None
                                    for c in report_calls)
        assert "from_ledger" not in src         # the pot's own file reader is not used: the ledger text comes from the caller


def test_a_probe_naming_the_pot_in_another_script_would_be_caught(tmp_path):
    """The exception is one file: the same name in any other scripts file is what the guard above refuses."""
    assert pot_mentions('BR = "crypto-ledger"\n') and pot_mentions("import engine.cryptotrade.pot\n")
    assert imports_crypto_pot("from engine.cryptotrade import pot")
    for other in ("scripts/weekly_review.py", "scripts/weekly/stock_track.py"):
        text = (ROOT / other).read_text(encoding="utf-8")
        assert pot_mentions(text) == [] and imports_crypto_pot(text) == [], other
        assert pot_mentions(text + '\nBR = "crypto-ledger"\n')


# ---- no workflow runs a crypto pot script -------------------------------------------------------------------------------

def test_no_workflow_runs_a_crypto_pot_script():
    workflows = resolve((".github/workflows/*.yml",))
    assert len(workflows) >= 5
    script = re.compile(r"crypto_(?:order|flatten|ledger|report|data|estimate|shadow)\b|cryptotrade|crypto-trader|\bcdt-|alpaca_paper_cdt")
    for w in workflows:
        text = w.read_text(encoding="utf-8")
        assert not script.search(text), f"{rel(w)} names the crypto pot"
        assert not re.search(r"scripts/crypto_(?!intraday)", text), rel(w)


# ---- 2. the crypto pot's code reads and writes only its own ---------------------------------------------------------------

STOCK_MODULES = {"engine.daytrade", "engine.dt_filter", "daytrade_order", "daytrade_data", "daytrade_flatten",
                 "daytrade_ledger", "daytrade_report"}


def imports_stock_pot(source):
    out = []
    for m in imported_modules(source):
        parts = m.split(".")
        if parts[:2] == ["engine", "daytrade"] or m in STOCK_MODULES or parts[0].startswith("daytrade_") \
                or (parts[0] == "scripts" and len(parts) > 1 and parts[1].startswith("daytrade_")):
            out.append(m)
    return sorted(out)


# A string the crypto code must not hold as a literal (a path it could read or write): the stock pot's files, plan 36's results
# folder and the daily attempt registry. limits.yaml and costs.yaml may be named (it reads them); it may not write them.
FOREIGN_STRINGS = re.compile(r"data\s*[/\\]\s*daytrade|results\s*[/\\]\s*daytrade|results\s*[/\\]\s*intraday|data\s*[/\\]\s*intraday"
                             r"|trials\.jsonl|log\s*[/\\]\s*trials|(?<!crypto_)daytrade\.yaml"
                             r"|config\s*[/\\]\s*daytrade\b|daytrade_ledger"
                             # spec 43 (43.15): the options spread pot's names are as foreign to the crypto pot as the stock pot's
                             r"|engine[./\\]spreadtrade|data\s*[/\\]\s*spreadtrade|results\s*[/\\]\s*spreadtrade|options_spread"
                             r"|spread-ledger|alpaca_paper_osp|\bspread_(?:order|guard|ledger|report|whatif|cost_sample)\b"
                             r"|options-trader|^osp-")
# The stock pot's ids may be named once, in config.py's guard that refuses a crypto config equal to them.
STOCK_IDS = re.compile(r"alpaca_paper_dt|daytrade-ledger|[\"']dt-[\"']")
STOCK_IDS_ALLOWED_IN = ("engine/cryptotrade/config.py",)
PROTECTED_CONFIG = re.compile(r"limits(?:\.shakedown)?\.yaml|costs\.yaml|daytrade\.yaml|crypto_daytrade\.yaml|paper_rules\.yaml")
PROTECTED_WRITE = re.compile(r"data\s*[/\\]\s*daytrade|results\s*[/\\]\s*intraday|trials\.jsonl|log\s*[/\\]\s*trials"
                             r"|limits(?:\.shakedown)?\.yaml|costs\.yaml|(?<!crypto_)daytrade\.yaml|intraday_costs\.yaml")
PROTECTED_IDENT = re.compile(r"limits|costs|trials|daytrade|intraday", re.I)
WRITE_METHODS = {"write_text", "write_bytes", "replace", "rename", "unlink", "touch", "mkdir", "rmdir", "truncate", "write",
                 "writelines", "copy", "copy2", "copyfile", "copytree", "move", "rmtree", "remove", "removedirs", "makedirs",
                 "symlink_to", "hardlink_to", "dump", "append", "append_run"}
OPEN_NAMES = {"open"}


def _docstrings(tree):
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                ids.add(id(first.value))
    return ids


def string_literals(source):
    """[(line, text)] of every string literal in the code, docstrings left out."""
    tree = ast.parse(source)
    skip = _docstrings(tree)
    return [(n.lineno, n.value) for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip]


def _mode_writes(call):
    mode = None
    if len(call.args) > 1 and isinstance(call.args[1], ast.Constant):
        mode = call.args[1].value
    for kw in call.keywords:
        if kw.arg == "mode" and isinstance(kw.value, ast.Constant):
            mode = kw.value.value
    return isinstance(mode, str) and any(c in mode for c in "wax+")


def _names_in(node):
    out = []
    for n in ast.walk(node):
        if isinstance(n, ast.Name):
            out.append(n.id)
        elif isinstance(n, ast.Attribute):
            out.append(n.attr)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str):
            out.append(n.value)
    return out


def protected_aliases(tree):
    """Module-level names assigned from an expression that names a protected file (LIMITS_PATH = ROOT / "config" / "limits.yaml")."""
    out = set()
    for node in tree.body:
        if isinstance(node, ast.Assign):
            if any(PROTECTED_WRITE.search(s) for s in _names_in(node.value) if isinstance(s, str)):
                out |= {t.id for t in node.targets if isinstance(t, ast.Name)}
    return out


def write_violations(source):
    """Write calls (a write-mode open, a path write, replace, mkdir, shutil, os.remove ...) whose target expression names a
    protected file: by string, by a module name bound to one, or by an identifier that says limits/costs/trials/daytrade/intraday."""
    tree = ast.parse(source)
    aliases = protected_aliases(tree)
    bad = []
    for call in ast.walk(tree):
        if not isinstance(call, ast.Call):
            continue
        f = call.func
        sink = False
        if isinstance(f, ast.Name) and f.id in OPEN_NAMES and _mode_writes(call):
            sink = True
        elif isinstance(f, ast.Attribute) and f.attr in WRITE_METHODS:
            if f.attr == "replace":          # os.replace and Path.replace(target) move a file; str.replace and dataclasses.replace do not
                sink = (isinstance(f.value, ast.Name) and f.value.id == "os") or (len(call.args) == 1 and not call.keywords)
            else:
                sink = True
        elif isinstance(f, ast.Attribute) and f.attr == "open" and any(
                isinstance(a, ast.Constant) and isinstance(a.value, str) and any(c in a.value for c in "wax+") for a in call.args):
            sink = True
        if not sink:
            continue
        expr_names = _names_in(call)
        if isinstance(f, ast.Attribute):
            expr_names += _names_in(f.value)
        for s in expr_names:
            if (PROTECTED_WRITE.search(s) or s in aliases or (PROTECTED_IDENT.search(s) and s.isidentifier())):
                bad.append((call.lineno, s))
    return bad


def test_the_crypto_scanners_catch_planted_violations():
    assert imports_stock_pot("from engine.daytrade import pot")
    assert imports_stock_pot("import engine.daytrade.config")
    assert imports_stock_pot("from engine import daytrade")
    assert imports_stock_pot("import daytrade_order")
    assert imports_stock_pot("from engine import dt_filter")
    assert imports_stock_pot("from engine.cryptotrade import pot\nimport json") == []
    for src in ('open("data/daytrade/ledger.jsonl", "a")', 'Path("results/intraday/x.json").write_text("")',
                'open("log/trials.jsonl", "w")', 'LIM = ROOT / "config" / "limits.yaml"\nLIM.write_text("x")',
                'import os\nos.replace(tmp, "config/costs.yaml")', 'p = "config/daytrade.yaml"\nopen(p, "w")',
                'import shutil\nshutil.copy(a, "config/limits.yaml")', 'def f(limits_path):\n    open(limits_path, "w")',
                'attempts.append_run("results/intraday/a.jsonl", r)', 'trials.append(path, [x])'):
        assert write_violations(src), src
    for ok in ('open("config/limits.yaml", encoding="utf-8")', 'open(path, "rb")', 'Path("results/cryptotrade/a.json").write_text("")',
               'open("data/cryptotrade/ledger.jsonl", "a")', 'def load(limits_path):\n    return open(limits_path).read()',
               'p = ROOT / "config" / "limits.yaml"\nd = yaml.safe_load(p.read_text())'):
        assert write_violations(ok) == [], ok
    assert [s for _n, s in string_literals('"""doc data/daytrade"""\nX = "data/daytrade/x"') if FOREIGN_STRINGS.search(s)] == \
        ["data/daytrade/x"]
    for spread in ("data/spreadtrade/ledger.jsonl", "alpaca_paper_osp", "osp-1", "spread-ledger", "scripts/spread_order.py"):
        assert FOREIGN_STRINGS.search(spread), spread


@pytest.mark.parametrize("path", crypto_pot_files(), ids=rel)
def test_crypto_pot_code_imports_nothing_of_the_stock_pot(path):
    assert imports_stock_pot(path.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("path", crypto_pot_files(), ids=rel)
def test_crypto_pot_code_names_no_stock_pot_plan36_or_registry_path(path):
    lits = string_literals(path.read_text(encoding="utf-8"))
    assert [(n, s) for n, s in lits if FOREIGN_STRINGS.search(s)] == []
    if rel(path) not in STOCK_IDS_ALLOWED_IN:
        assert [(n, s) for n, s in lits if STOCK_IDS.search(s)] == []


@pytest.mark.parametrize("path", crypto_pot_files(), ids=rel)
def test_crypto_pot_code_writes_no_protected_file(path):
    assert write_violations(path.read_text(encoding="utf-8")) == []


def test_crypto_pot_file_list_is_not_vacuous_and_its_skill_when_present_runs_no_stock_script():
    files = crypto_pot_files()
    assert len(files) >= 10 and any(rel(p).startswith("engine/cryptotrade/") for p in files)
    for md in crypto_skill():                      # absent while the skill is not written: nothing to read
        text = md.read_text(encoding="utf-8")
        assert not re.search(r"python3?\s+scripts/daytrade_\w+\.py", text), rel(md)
        assert not re.search(r"engine[./]daytrade|daytrade-ledger|alpaca_paper_dt|data/daytrade", text), rel(md)
        assert not re.search(r"python3?\s+scripts/(?:crypto_intraday_|intraday_)\w+\.py", text), rel(md)


PROTECTED_FILES = ("config/limits.yaml", "config/costs.yaml", "config/daytrade.yaml", "config/intraday_costs.yaml",
                   "log/trials.jsonl")


def _digests():
    return {f: (hashlib.sha256((ROOT / f).read_bytes()).hexdigest() if (ROOT / f).exists() else None) for f in PROTECTED_FILES}


def test_loading_the_crypto_config_and_computing_its_pot_leaves_the_protected_files_and_folders_unchanged(tmp_path):
    before = _digests()
    folders = {d: sorted(p.name for p in (ROOT / d).iterdir()) if (ROOT / d).exists() else None
               for d in ("data/daytrade", "results/intraday", "results/daytrade", "log")}
    cfg = cconfig.load()
    state = cpot.from_ledger(tmp_path / "none.jsonl", cfg, datetime(2026, 12, 11, 15, tzinfo=UTC))
    assert state.ok
    assert _digests() == before
    assert {d: sorted(p.name for p in (ROOT / d).iterdir()) if (ROOT / d).exists() else None for d in folders} == folders


# ---- 3. ids kept apart -----------------------------------------------------------------------------------------------------

def test_the_two_pots_have_different_prefixes_brokers_branches_and_ledgers():
    c, s = cconfig.load(), dconfig.load()
    assert (c.broker, c.client_order_id_prefix, c.ledger_branch) == (CRYPTO_BROKER, CRYPTO_PREFIX, CRYPTO_BRANCH)
    assert (s.broker, s.client_order_id_prefix, s.ledger_branch) == (STOCK_BROKER, STOCK_PREFIX, STOCK_BRANCH)
    assert c.broker != s.broker and c.client_order_id_prefix != s.client_order_id_prefix
    assert c.ledger_branch != s.ledger_branch
    cp, sp = c.client_order_id_prefix, s.client_order_id_prefix
    assert not cp.startswith(sp) and not sp.startswith(cp)
    assert not c.broker.startswith(s.broker) and not s.broker.startswith(c.broker)
    # the ledgers are different files
    order_src = (ROOT / "scripts" / "crypto_order.py").read_text(encoding="utf-8")
    assert "data/cryptotrade" in order_src.replace('" / "', "/") or '"cryptotrade"' in order_src
    assert str(ROOT / "data" / "cryptotrade" / "ledger.jsonl") != str(ROOT / "data" / "daytrade" / "ledger.jsonl")


def test_the_adapter_matches_a_prefix_with_startswith_and_a_dt_prefix_catches_no_cdt_id():
    src = (ROOT / "engine" / "alpaca_adapter.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_prefix_orders")
    assert any(isinstance(n, ast.Attribute) and n.attr == "startswith" for n in ast.walk(fn))
    assert not any(isinstance(n, ast.Compare) and any(isinstance(o, ast.In) for o in n.ops) and "prefix" in ast.dump(n)
                   for n in ast.walk(fn))                       # no substring match
    for cdt_id in ("cdt-1", "cdt-2026-12-11-BTC-1", "cdt-x"):
        assert not cdt_id.startswith(STOCK_PREFIX)
    for dt_id in ("dt-1", "dt-2026-12-11-AAPL-1"):
        assert not dt_id.startswith(CRYPTO_PREFIX)


ENV = {"APCA_API_KEY_ID": "dummy-id-for-tests", "APCA_API_SECRET_KEY": "dummy-secret-for-tests"}


class FakeClient:
    def __init__(self):
        self.acct = NS(equity="10000", cash="10000", last_equity="10000")
        self.orders = []

    def get_account(self):
        return self.acct

    def get_all_positions(self):
        return []

    def get_orders(self, filter=None):
        return list(self.orders)


def broker(tmp_path):
    cl = FakeClient()
    br = aa.AlpacaPaperBroker(ledger_mod.Ledger(tmp_path / "l.jsonl"), relaxed_limits(), 10_000, client=cl, env=ENV,
                              stop_path=tmp_path / "NOSTOP")
    br._filter_builder = lambda **k: NS(**k)      # the real filter is an alpaca-py class; never import it in-process
    return br, cl


def od(oid, coid, side, qty, px, sym, status="filled", legs=None, group_id=None):
    return NS(id=oid, client_order_id=coid, side=NS(value=side), filled_qty=qty, filled_avg_price=px, status=NS(value=status),
              symbol=sym, asset_class=NS(value="crypto" if "/" in sym else "us_equity"), qty=qty, type=NS(value="market"),
              legs=legs, group_id=group_id, group_role=None)


def mixed_orders():
    stock_leg = od("sl1", "5f0c-leg-stock", "sell", "0", None, "SPY", status="new")
    return [
        od("1", "dt-a", "buy", "10", "100", "SPY", legs=[stock_leg]),
        od("2", "dt-b", "buy", "3", "20", "BTC/USD"),                      # a stock-pot order on a coin symbol: the stock pot's
        od("3", "cdt-a", "buy", "0.5", "100", "BTC/USD"),
        od("4", "cdt-b", "buy", "0", None, "ETH/USD", status="new"),
        od("5", "cdt-c", "sell", "0.1", "110", "BTC/USD"),
        od("6", "cdt-d", "buy", "7", "50", "SPY"),                         # a stock symbol under the crypto prefix
    ]


def test_dt_prefix_reads_ignore_cdt_orders_and_the_crypto_prefix_ignores_dt_orders(tmp_path):
    br, cl = broker(tmp_path)
    cl.orders = mixed_orders()
    stock = br.positions_by_prefix(STOCK_PREFIX)
    assert set(stock) == {"SPY", "BTC/USD"}                                # dt-a (SPY) and dt-b only
    assert stock["SPY"] == {"qty": 10.0, "avg_entry_price": 100.0}
    assert stock["BTC/USD"] == {"qty": 3.0, "avg_entry_price": 20.0}       # nothing of cdt-a / cdt-c in it
    only_cdt = [o for o in cl.orders if o.client_order_id.startswith("cdt-")]
    cl.orders = only_cdt
    assert br.positions_by_prefix(STOCK_PREFIX) == {}
    assert br.open_orders_by_prefix(STOCK_PREFIX) == []
    cl.orders = mixed_orders()
    crypto = br.crypto_positions_by_prefix(CRYPTO_PREFIX)
    assert set(crypto) == {"BTC/USD"}                                      # the SPY under cdt- is ignored, dt-b is not here
    assert crypto["BTC/USD"]["gross_qty"] == Decimal("0.4") and crypto["BTC/USD"]["net_qty"] == Decimal("0.4")
    cl.orders = [o for o in mixed_orders() if o.client_order_id.startswith("dt-")]
    assert br.crypto_positions_by_prefix(CRYPTO_PREFIX) == {}
    assert br.open_orders_by_prefix(CRYPTO_PREFIX) == []
    cl.orders = [o for o in mixed_orders() if o.client_order_id.startswith("dt-")]
    assert set(br.crypto_positions_by_prefix(STOCK_PREFIX)) == {"BTC/USD"}   # the query by the stock prefix is its own


def test_open_orders_by_prefix_keeps_the_two_apart_legs_included(tmp_path):
    br, cl = broker(tmp_path)
    leg_c = od("lc", "leg-uuid-c", "sell", "0", None, "BTC/USD", status="new", group_id="g-c")
    leg_d = od("ld", "leg-uuid-d", "sell", "0", None, "SPY", status="new", group_id="g-d")
    cl.orders = [od("1", "cdt-a", "buy", "0", None, "BTC/USD", status="new", legs=[leg_c], group_id="g-c"),
                 od("2", "dt-a", "buy", "0", None, "SPY", status="new", legs=[leg_d], group_id="g-d")]
    assert {o["order_id"] for o in br.open_orders_by_prefix(STOCK_PREFIX)} == {"2", "ld"}
    assert {o["order_id"] for o in br.open_orders_by_prefix(CRYPTO_PREFIX)} == {"1", "lc"}
    # a leg listed on its own is attributed to its parent's prefix by group_id, never to the other
    cl.orders = [od("1", "cdt-a", "buy", "0", None, "BTC/USD", status="new", group_id="g-c"), leg_c,
                 od("2", "dt-a", "buy", "0", None, "SPY", status="new", group_id="g-d"), leg_d]
    assert {o["order_id"] for o in br.open_orders_by_prefix(STOCK_PREFIX)} == {"2", "ld"}
    assert {o["order_id"] for o in br.open_orders_by_prefix(CRYPTO_PREFIX)} == {"1", "lc"}


def test_a_prefix_that_is_the_other_pots_suffix_does_not_match_by_substring(tmp_path):
    """BUG GUARD: "dt-" is a suffix of "cdt-". A substring or endswith match would let the stock pot see crypto orders."""
    br, cl = broker(tmp_path)
    cl.orders = [od("1", "cdt-a", "buy", "1", "10", "SPY"), od("2", "xdt-a", "buy", "1", "10", "SPY")]
    assert br.positions_by_prefix(STOCK_PREFIX) == {}
    assert br.open_orders_by_prefix(STOCK_PREFIX) == []
    assert br.crypto_positions_by_prefix(STOCK_PREFIX) == {}


# ---- each pot's state ignores the other's records ----------------------------------------------------------------------------

NOW = datetime(2026, 12, 10, 21, 0, tzinfo=UTC)         # a Thursday, 16:00 New York


def stock_records():
    b = STOCK_BROKER
    t = "2026-12-10T14:40:00+00:00"
    return [
        {"seq": 1, "ts_utc": t, "kind": "order", "payload": {
            "broker": b, "client_order_id": "dt-1", "sent_as": "bracket",
            "order": {"symbol": "AAA", "side": "buy", "qty": 20, "est_price": 20.0, "order_type": "market",
                      "asset_class": "us_equity", "signal_date": None}, "stop_price": 19.5, "target_price": 21.0}},
        {"seq": 2, "ts_utc": t, "kind": "fill", "payload": {
            "broker": b, "client_order_id": "dt-1", "symbol": "AAA", "side": "buy", "qty": 20, "price": 20.0,
            "order_id": "o-1", "status": "filled"}},
        {"seq": 3, "ts_utc": "2026-12-10T15:30:00+00:00", "kind": "fill", "payload": {
            "broker": b, "client_order_id": "dt-1", "symbol": "AAA", "side": "sell", "qty": 20, "price": 21.0,
            "order_id": "o-2", "status": "filled", "leg": "take_profit"}},
        {"seq": 4, "ts_utc": "2026-12-10T16:00:00+00:00", "kind": "order", "payload": {
            "broker": b, "client_order_id": "dt-2", "sent_as": "bracket",
            "order": {"symbol": "BBB", "side": "buy", "qty": 10, "est_price": 50.0, "order_type": "market",
                      "asset_class": "us_equity", "signal_date": None}, "stop_price": 49.0, "target_price": 52.0}},
        {"seq": 5, "ts_utc": "2026-12-10T16:00:00+00:00", "kind": "fill", "payload": {
            "broker": b, "client_order_id": "dt-2", "symbol": "BBB", "side": "buy", "qty": 10, "price": 50.0,
            "order_id": "o-3", "status": "filled"}},
    ]


def crypto_records():
    b = CRYPTO_BROKER
    return [
        {"seq": 1, "ts_utc": "2026-12-10T13:05:00+00:00", "kind": "order", "payload": {
            "broker": b, "client_order_id": "cdt-1", "order": {"symbol": "BTC/USD", "side": "buy", "qty": "0.01"},
            "stop_price": "49000", "target_price": "52000"}},
        {"seq": 2, "ts_utc": "2026-12-10T13:05:00+00:00", "kind": "fill", "payload": {
            "broker": b, "client_order_id": "cdt-1", "symbol": "BTC/USD", "side": "buy", "qty": "0.01", "price": "50000"}},
        {"seq": 3, "ts_utc": "2026-12-10T13:06:00+00:00", "kind": "note", "payload": {
            "msg": "stop_placed", "broker": b, "client_order_id": "cdt-1s", "symbol": "BTC/USD", "stop_price": "49000"}},
        {"seq": 4, "ts_utc": "2026-12-10T14:00:00+00:00", "kind": "refusal", "payload": {
            "broker": b, "client_order_id": "cdt-9", "reasons": ["x"]}},
        {"seq": 5, "ts_utc": "2026-12-10T15:00:00+00:00", "kind": "note", "payload": {
            "msg": "safety_latch_set", "latch": "halt", "broker": b}},
        {"seq": 6, "ts_utc": "2026-12-10T15:30:00+00:00", "kind": "fill", "payload": {
            "broker": b, "client_order_id": "cdt-2", "symbol": "BTC/USD", "side": "sell", "qty": "0.00995", "price": "10000"}},
    ]


def renumber(recs):
    return [{**r, "seq": i} for i, r in enumerate(sorted(recs, key=lambda r: r["ts_utc"]), 1)]


def test_the_stock_pot_ignores_crypto_records():
    cfg = dataclasses.replace(dconfig.load(), max_trades_per_day=3)
    alone = dpot.compute(stock_records(), cfg, NOW)
    mixed = dpot.compute(renumber(stock_records() + crypto_records()), cfg, NOW)
    assert alone.ok and len(alone.positions) == 1 and alone.realized_total == 20.0
    assert mixed == alone
    assert not mixed.halt_latched and not mixed.halt_note_standing                  # the crypto halt note is not its own
    only = dpot.compute(crypto_records(), cfg, NOW)
    assert only == dpot.compute([], cfg, NOW)                                       # a ledger of crypto alone is a fresh pot


def test_the_crypto_pot_ignores_stock_records():
    cfg = cconfig.load()
    crypto = crypto_records()[:2] + crypto_records()[2:3]                            # a buy, its stop; no halt, no wild sell
    alone = cpot.compute(crypto, cfg, NOW)
    mixed = cpot.compute(renumber(crypto + stock_records()), cfg, NOW)
    assert alone.ok and len(alone.positions) == 1 and alone.positions[0].symbol == "BTC/USD"
    assert mixed == alone
    assert cpot.compute(stock_records(), cfg, NOW) == cpot.compute([], cfg, NOW)    # stock alone: a fresh pot
    halted = cpot.compute(crypto_records()[:2] + [{"seq": 3, "ts_utc": "2026-12-10T15:00:00+00:00", "kind": "note",
                                                  "payload": {"msg": "safety_latch_set", "latch": "halt",
                                                              "broker": STOCK_BROKER}}], cfg, NOW)
    assert not halted.halt_latched                                                   # the stock pot's halt note is not its own


def test_the_pots_filter_on_broker_so_a_foreign_broker_record_never_counts():
    cfg_s = dataclasses.replace(dconfig.load(), max_trades_per_day=3)
    foreign = [r for r in crypto_records() if r["kind"] != "note"][:2]              # a crypto order and fill
    assert dpot.compute(foreign, cfg_s, NOW) == dpot.compute([], cfg_s, NOW)
    flipped = json.loads(json.dumps(stock_records()))
    for r in flipped:
        r["payload"]["broker"] = CRYPTO_BROKER                                       # stock-shaped records under the crypto broker
    assert dpot.compute(flipped, cfg_s, NOW) == dpot.compute([], cfg_s, NOW)


# ---- the stock day-trader still refuses a coin ---------------------------------------------------------------------------------

def _decision(symbol, now):
    t = (now - timedelta(seconds=30)).isoformat()
    return {"symbol": symbol, "entry": 100.0, "stop": 99.0, "target": 102.0, "reason": "range breakout on volume",
            "inputs": [{"kind": "bars", "ref": "5min bars", "time": t}], "written_at": t}


def test_the_stock_day_trader_still_refuses_a_coin():
    now = datetime(2026, 12, 10, 15, 0, tzinfo=UTC)
    assert ddecision.parse(_decision("SPY", now), now).symbol == "SPY"               # the control: the same decision passes
    for coin in ("BTC/USD", "ETH/USD", "BTC-USD", "BTCUSD", "btc/usd", "BTC/USDT", "SOL/USD"):
        with pytest.raises(ddecision.DecisionError) as e:
            ddecision.parse(_decision(coin, now), now)
        assert any(p.startswith("symbol:") for p in e.value.problems), (coin, e.value.problems)
