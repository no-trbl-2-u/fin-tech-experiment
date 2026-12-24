"""Spec 43, chunk 43.15 (A15): the options spread pot and everything else stay apart (ADR-0069).

  1. Static, other side: the daily loop, the paper run, the stock day-trading pot, the crypto pot, plan 36's run, the weekly
     review, the cockpit, their scripts, skills and workflows neither import engine.spreadtrade nor name this pot's data,
     results, ledger branch, broker, config, scripts, skill, session notes or "osp-" id. The named exceptions are listed
     below one by one, each with its reason.
  2. Static, pot side: engine/spreadtrade, scripts/spread_*.py, the skill and the config import nothing of the other pots and
     name none of their data, ledgers, brokers, configs, scripts or prefixes as something to act on.
  3. Behavioural: each pot's state ignores the other pots' ledger records, in both directions; the account prefix reads keep
     "dt-", "cdt-" and "osp-" orders apart.

Every file list is a glob taken at test time and asserted non-empty; .claude/worktrees, .git, node_modules and the other
pots' data folders are never walked. A planted violation is caught first. No network, no keys, no order.
"""
import ast
import dataclasses
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from engine import alpaca_adapter as aa
from engine import dt_filter
from engine import ledger as ledger_mod
from engine.cryptotrade import config as cconfig
from engine.cryptotrade import pot as cpot
from engine.daytrade import config as dconfig
from engine.daytrade import pot as dpot
from engine.spreadtrade import config as sconfig
from engine.spreadtrade import pot as spot
from helpers import relaxed_limits
from test_crypto_trade_isolation import crypto_records, renumber, stock_records

ROOT = Path(__file__).resolve().parent.parent
UTC = timezone.utc

SPREAD_BROKER, SPREAD_PREFIX, SPREAD_BRANCH = "alpaca_paper_osp", "osp-", "spread-ledger"
STOCK_BROKER, STOCK_PREFIX = "alpaca_paper_dt", "dt-"
CRYPTO_BROKER, CRYPTO_PREFIX = "alpaca_paper_cdt", "cdt-"
SKIP_PARTS = {"__pycache__", ".git", ".claude/worktrees", "node_modules", ".venv"}


def rel(p):
    return p.relative_to(ROOT).as_posix()


def resolve(globs, skip=()):
    out = set()
    for g in globs:
        for p in ROOT.glob(g):
            r = rel(p)
            if p.is_file() and not (set(p.parts) & {"__pycache__", "node_modules", ".git"}) \
                    and not r.startswith(".claude/worktrees/") and r not in skip:
                out.add(p)
    return sorted(out)


# ---- the two file sets ---------------------------------------------------------------------------------------------

POT_SCRIPTS = ("scripts/spread_order.py", "scripts/spread_guard.py", "scripts/spread_ledger.py",
               "scripts/spread_report.py", "scripts/spread_whatif.py", "scripts/spread_cost_sample.py",
               "scripts/spread_analytics.py")
POT_SKILL = ".claude/skills/options-trader/"
POT_GLOBS = ("engine/spreadtrade/*.py", "scripts/spread_*.py")
POT_TEXT_GLOBS = (POT_SKILL + "*.md", "config/options_spread.yaml")
POT_MUST_HAVE = ("engine/spreadtrade/config.py", "engine/spreadtrade/pot.py", "engine/spreadtrade/decision.py",
                 "engine/spreadtrade/quotes.py") + POT_SCRIPTS

# Everything that is not this pot. Tests are not scanned (they must name the pot to test it).
OTHER_GLOBS = ("scripts/*.py", "scripts/**/*.py", "scripts/*.mjs", "scripts/cloud/*", "engine/*.py",
               "engine/daytrade/*.py", "engine/cryptotrade/*.py", "engine/intraday/*.py", ".claude/skills/*/*.md",
               ".claude/commands/*.md", ".github/workflows/*.yml", "cockpit/src/**/*", "cockpit/scripts/**/*",
               "cockpit/schema.sql", "cockpit/wrangler.jsonc")
OTHER_MUST_HAVE = ("scripts/daily_paper_run.py", "scripts/build_dashboard.py", "scripts/weekly_review.py",
                   "scripts/weekly/coin_track.py", "scripts/weekly/stock_track.py", "scripts/cockpit_limits.py",
                   "scripts/daytrade_order.py", "scripts/crypto_order.py", "scripts/crypto_intraday_run.py",
                   "engine/daytrade/pot.py", "engine/cryptotrade/pot.py", "engine/intraday/sim.py", "engine/paper_rules.py",
                   "engine/trials.py", "engine/dt_filter.py", "engine/governor.py", "engine/alpaca_adapter.py",
                   "engine/broker.py", ".claude/skills/daily-loop/SKILL.md", ".claude/skills/day-trader/SKILL.md",
                   ".claude/skills/crypto-trader/SKILL.md", ".claude/skills/weekly-review/SKILL.md",
                   ".github/workflows/daily-sim.yml", ".github/workflows/paper-run.yml")


def other_files():
    skip = set(POT_SCRIPTS)
    files = [p for p in resolve(OTHER_GLOBS, skip) if not rel(p).startswith(POT_SKILL)
             and p.suffix in {".py", ".mjs", ".md", ".yml", ".yaml", ".ts", ".tsx", ".js", ".sql", ".jsonc", ".json", ""}]
    names = {rel(p) for p in files}
    missing = [m for m in OTHER_MUST_HAVE if m not in names]
    assert not missing, f"files not found (renamed?): {missing}"
    return files


def pot_files():
    files = resolve(POT_GLOBS)
    names = {rel(p) for p in files}
    missing = [m for m in POT_MUST_HAVE if m not in names]
    assert not missing, f"files not found (renamed?): {missing}"
    return files


def pot_text_files():
    return resolve(POT_TEXT_GLOBS)


# ---- the named exceptions (every one listed, with its reason) -------------------------------------------------------

# The one file outside the pot that names its prefix. spec 43 Design item 1, chunk 43.11: engine/dt_filter.py takes the
# "osp-" orders out of the daily run's view of the account. It may hold the prefix string and nothing else of the pot.
PREFIX_ONLY = {"engine/dt_filter.py": "the daily run takes the pot's orders out of its view of the shared account (43.11)"}
# The shared modules that carry the pot's generic spread functions (a two-leg order as one unit of risk, plan 43.3, 43.7).
# They are scanned like every other file: they hold the functions below and name nothing of the pot (no module, folder,
# branch, broker, config, script or prefix); the pot passes its own prefix and limits in.
SHARED_CARRIERS = {
    "engine/governor.py": {"check_spread", "spread_key"},
    "engine/alpaca_adapter.py": {"submit_spread", "spread_units_by_prefix", "spread_request_fields"},
    "engine/broker.py": set(),          # the plain broker interface: holds no spread function, named in the spec's carrier list
}
# Plans 38 and 41 give the weekly review and the cockpit their own named readers of this pot. The weekly review's is one
# file (plan 38, the options chunk; the owner's call of 2026-12-17, ADR-0069): it reads the pot's ledger and day files
# read only and adds the week up as a fourth track. It imports only the pot's config and state modules (never an order
# script, the adapter, a quote or decision module) and writes nothing; tests/test_weekly_review.py pins that. The cockpit's
# (plan 41, the options chunks) take the pot's numbers through its config loader, or name its ledger branch to read it.
WEEKLY_OPTIONS_READER = {"scripts/weekly/options_track.py":
                         "the weekly review adds the pot's week up as its fourth track, read only (plan 38, ADR-0069)"}
COCKPIT_OPTIONS_READERS = {
    "scripts/cockpit_limits.py": "plan 41: the cockpit's limits file takes the pot's numbers through its config loader only (tests/test_cockpit_limits_isolation.py)",
    "cockpit/src/routes.js": "plan 41: the cockpit's read-only route table names the pot's ledger branch, spread-ledger, and no other part of the pot (cockpit/test/routes.test.mjs)",
}
# The session records check (ADR-0071) names the pot's results folder to look for its files in a pull request.
RECORDS_CHECK = {"scripts/session_pr_check.py":
                 "the auto-merge workflow asks it whether a session's pull request holds its files, read only (ADR-0071)"}
NAMED_READERS_OF_THE_POT = {**WEEKLY_OPTIONS_READER, **COCKPIT_OPTIONS_READERS, **RECORDS_CHECK}

# What names the pot: its code, data and results folders, ledger branch, broker, config, scripts, skill, session notes and
# client order id prefix. "spread_*" scripts are matched by name, so a bid-ask "half_spread_bps" is not flagged.
SPREAD_POT_NAMES = re.compile(
    r"engine[./\\]spreadtrade|\bspreadtrade\b|data\s*[/\\]\s*spreadtrade|results\s*[/\\]\s*spreadtrade"
    r"|config[/\\]options_spread|options_spread\.yaml|spread-ledger|spread_ledger_branch|alpaca_paper_osp"
    r"|\bspread_(?:order|guard|ledger|report|whatif|cost_sample)\b|options-trader|spread-sessions"
    r"|from\s+engine\s+import\s+[^\n]*\bspreadtrade\b|[\"']osp-")


def pot_mentions(text):
    return [(n, line.strip()) for n, line in enumerate(text.splitlines(), 1) if SPREAD_POT_NAMES.search(line)]


PLANTS = ('P = "data/spreadtrade/ledger.jsonl"\n', 'B = "alpaca_paper_osp"\n', "import engine.spreadtrade.pot\n",
          "from engine.spreadtrade import pot\n", "from engine import spreadtrade\n", 'C = "config/options_spread.yaml"\n',
          'BR = "spread-ledger"\n', 'S = "scripts/spread_order.py"\n', 'X = "osp-1"\n', "run: python3 scripts/spread_report.py\n",
          "use the options-trader skill\n", 'R = "results/spreadtrade"\n', "docs/experiments/spread-sessions/x.md\n")


def test_a_planted_mention_in_a_copy_of_an_other_track_file_is_caught():
    for src in ("scripts/daily_paper_run.py", "scripts/daytrade_report.py", "engine/cryptotrade/pot.py",
                "scripts/weekly/stock_track.py", "engine/governor.py"):
        clean = (ROOT / src).read_text(encoding="utf-8")
        assert pot_mentions(clean) == [], src
        for plant in PLANTS:
            assert pot_mentions(clean + "\n" + plant), (src, plant)


def test_the_name_pattern_does_not_flag_bid_ask_spreads_or_the_other_pots():
    for ok in ("half_spread_bps", "spread_bps = 4", "bid-ask spread", "spread_key(order)", "check_spread(o, s, lim)",
               "data/daytrade/ledger.jsonl", "alpaca_paper_cdt", '"cdt-1"', "scripts/crypto_order.py", "spread_max_loss_pct"):
        assert pot_mentions(ok) == [], ok


# ---- 1. what names the pot ---------------------------------------------------------------------------------------------

PREFIX_MENTION = re.compile(r"[\"']osp-")


@pytest.mark.parametrize("path", other_files(), ids=rel)
def test_other_tracks_name_nothing_of_the_spread_pot(path):
    found = pot_mentions(path.read_text(encoding="utf-8", errors="replace"))
    if rel(path) in PREFIX_ONLY:
        found = [(n, line) for n, line in found if SPREAD_POT_NAMES.search(PREFIX_MENTION.sub("", line))]
    if rel(path) in NAMED_READERS_OF_THE_POT:      # a named reader names the pot; test_the_named_readers_... holds it to its limits
        assert found != []
        return
    assert found == []


def imported_modules(source):
    out = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            out |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            out.add(node.module)
            out |= {f"{node.module}.{a.name}" for a in node.names}
    return out


POT_SCRIPT_MODULES = {Path(s).stem for s in POT_SCRIPTS}


def imports_spread_pot(source):
    return sorted(m for m in imported_modules(source)
                  if m.split(".")[:2] == ["engine", "spreadtrade"] or m == "engine.spreadtrade"
                  or m.split(".")[0] in POT_SCRIPT_MODULES
                  or (m.startswith("scripts.") and m.split(".")[1] in POT_SCRIPT_MODULES))


def test_the_import_scanner_catches_each_import_form():
    for src in ("import engine.spreadtrade.pot", "from engine.spreadtrade import pot", "from engine import spreadtrade",
                "from engine.spreadtrade.pot import compute", "import spread_order", "from spread_report import main",
                "from scripts.spread_ledger import f"):
        assert imports_spread_pot(src), src
    assert imports_spread_pot("from engine import governor, daytrade\nimport crypto_order\nfrom engine.cryptotrade import pot") == []


@pytest.mark.parametrize("path", [p for p in other_files() if p.suffix == ".py"], ids=rel)
def test_other_tracks_import_nothing_of_the_spread_pot(path):
    found = imports_spread_pot(path.read_text(encoding="utf-8"))
    if rel(path) in NAMED_READERS_OF_THE_POT and rel(path) not in RECORDS_CHECK:   # the records check only names the folder
        assert found != []
        return
    assert found == []


# What a named reader of the pot may import of it: the pot's config and its state, which are pure reads. Never an order
# script, a guard, a ledger or report script, a quote or decision module, the adapter or the broker.
READER_MAY_IMPORT = {"engine.spreadtrade.config", "engine.spreadtrade.pot",
                    "engine.spreadtrade.departures"}      # 40.?osp-departures: a pure record check, no file opened


def test_the_named_readers_import_only_the_pots_config_and_state_and_name_no_other_pot_path_to_write_or_send():
    assert set(WEEKLY_OPTIONS_READER) == {"scripts/weekly/options_track.py"} and all(NAMED_READERS_OF_THE_POT.values())
    for name in WEEKLY_OPTIONS_READER:
        src = (ROOT / name).read_text(encoding="utf-8")
        mods = imported_modules(src)
        spread = {m for m in mods if m.split(".")[:2] == ["engine", "spreadtrade"]}
        assert spread and {m for m in spread if m.count(".") >= 2 and m not in {"engine.spreadtrade"}} <= READER_MAY_IMPORT \
            | {m for m in spread if m.startswith(tuple(x + "." for x in READER_MAY_IMPORT))}, (name, spread)
        assert not [m for m in mods if m.split(".")[0] in POT_SCRIPT_MODULES
                    or (m.startswith("scripts.") and m.split(".")[1] in POT_SCRIPT_MODULES)
                    or m in ("engine.alpaca_adapter", "engine.broker", "engine.ledger", "engine.ledger_branch", "engine.safety")], name
        assert not re.search(r"scripts[/.]spread_|alpaca_adapter|subprocess|urllib|requests|\.open\(", src), name


def test_the_records_check_reads_github_only_and_imports_nothing_of_any_pot():
    assert set(RECORDS_CHECK) == {"scripts/session_pr_check.py"}
    src = (ROOT / "scripts/session_pr_check.py").read_text(encoding="utf-8")
    assert imported_modules(src) <= {"argparse", "json", "re", "sys", "pathlib", "pathlib.Path", "pr_review_input"}
    assert not re.search(r"scripts[/.]spread_|alpaca|subprocess|urllib|requests|open\(|write_|place_order|submit_|-X|--method|--field", src)


# What a cockpit reader may import of the pot: its config loader, nothing else. A file that is not Python (the Worker's
# routes) imports nothing of the engine at all and only names the pot's ledger branch.
COCKPIT_MAY_IMPORT = {"engine.spreadtrade", "engine.spreadtrade.config"}


def test_the_cockpits_readers_take_only_the_pots_config_and_send_nothing():
    assert set(COCKPIT_OPTIONS_READERS) == {"scripts/cockpit_limits.py", "cockpit/src/routes.js"} and all(COCKPIT_OPTIONS_READERS.values())
    for name in COCKPIT_OPTIONS_READERS:
        src = (ROOT / name).read_text(encoding="utf-8")
        assert not re.search(r"scripts[/.]spread_|alpaca_adapter|submit_spread|place_order|submit_order", src), name
        if name.endswith(".py"):
            mods = imported_modules(src)
            assert {m for m in mods if m.split(".")[:2] == ["engine", "spreadtrade"]} <= COCKPIT_MAY_IMPORT, name


def test_the_other_track_list_is_not_vacuous_and_leaves_out_the_pot():
    files = other_files()
    names = {rel(p) for p in files}
    assert len(files) > 100
    for part in ("engine/daytrade/", "engine/cryptotrade/", "engine/intraday/", "scripts/weekly/", "cockpit/src/",
                 ".github/workflows/", ".claude/skills/"):
        assert any(n.startswith(part) for n in names), part
    assert any(n.endswith(".mjs") for n in names)
    assert not any(n.startswith("engine/spreadtrade/") or n.startswith(POT_SKILL) for n in names)
    assert not (set(POT_SCRIPTS) & names)
    assert not any(".claude/worktrees" in n or n.startswith(".git/") or "/data/" in n for n in names)


def test_the_exceptions_are_exactly_the_listed_ones():
    # Every file of the other side that names the pot, found by scanning all of them unfiltered, is in the exception list.
    naming = {rel(p) for p in other_files() if pot_mentions(p.read_text(encoding="utf-8", errors="replace"))}
    assert naming == set(PREFIX_ONLY) | set(NAMED_READERS_OF_THE_POT)
    # the one prefix file names the prefix and only that (the scan above removes the prefix and finds nothing else)
    text = (ROOT / "engine/dt_filter.py").read_text(encoding="utf-8")
    assert dt_filter.SPREAD_PREFIX == SPREAD_PREFIX and SPREAD_PREFIX in dt_filter.PREFIXES
    assert dt_filter.PREFIX == STOCK_PREFIX and dt_filter.CRYPTO_PREFIX == CRYPTO_PREFIX
    assert not SPREAD_POT_NAMES.search(PREFIX_MENTION.sub("", text))


def _functions(path):
    return {n.name for n in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def test_the_shared_carriers_hold_the_spread_functions_and_know_nothing_of_the_pot():
    assert set(SHARED_CARRIERS) == {"engine/governor.py", "engine/alpaca_adapter.py", "engine/broker.py"}
    for name, fns in SHARED_CARRIERS.items():
        path = ROOT / name
        assert fns <= _functions(path), (name, fns - _functions(path))
        src = path.read_text(encoding="utf-8")
        assert pot_mentions(src) == [] and imports_spread_pot(src) == [], name
    # the adapter's prefix-reading paths take the prefix as an argument; no pot constant is baked into them
    assert "SPREAD_PREFIX" not in (ROOT / "engine/alpaca_adapter.py").read_text(encoding="utf-8")


def test_no_workflow_runs_a_spread_pot_script_or_names_its_branch():
    workflows = resolve((".github/workflows/*.yml",))
    assert len(workflows) >= 5
    for w in workflows:
        text = w.read_text(encoding="utf-8")
        assert not SPREAD_POT_NAMES.search(text), f"{rel(w)} names the spread pot"
        assert not re.search(r"scripts/spread_", text), rel(w)


# ---- 2. the pot's code reads and names only its own ------------------------------------------------------------------------

OTHER_POT_MODULES = {"engine.dt_filter", "engine.paper_rules", "engine.trials", "engine.loop_log", "engine.idea",
                     "engine.ledger_branch", "engine.slice", "engine.reconcile"}
OTHER_SCRIPT_RE = re.compile(r"^(?:scripts\.)?(?:daytrade_|crypto_|weekly|cockpit_|daily_paper_run|forward_sim|loop_|build_dashboard"
                             r"|intraday_|weekly_review)")


def imports_other_pots(source):
    out = []
    for m in imported_modules(source):
        parts = m.split(".")
        if parts[:2] in (["engine", "cryptotrade"], ["engine", "daytrade"], ["engine", "intraday"], ["scripts", "weekly"]) \
                or m in OTHER_POT_MODULES or OTHER_SCRIPT_RE.match(m) or m == "weekly" or parts[0] == "weekly":
            out.append(m)
    return sorted(out)


# A string the pot's code must not hold: another pot's data, results, ledger branch, broker, config, script or prefix, the
# daily attempt registry or plan 36's data. Only engine/spreadtrade/config.py may hold the three ids, in its guard that
# refuses a config equal to another pot's (config.OTHER_POTS).
OTHER_POT_NAMES = re.compile(
    r"data\s*[/\\]\s*(?:daytrade|cryptotrade|intraday)|results\s*[/\\]\s*(?:daytrade|cryptotrade|intraday)"
    r"|config\s*[/\\]\s*(?:daytrade|crypto_daytrade)|\b(?:crypto_)?daytrade\.yaml|\bdaytrade-ledger|crypto-ledger"
    r"|alpaca_paper_c?dt\b|\bdaytrade_(?:order|data|report|flatten|ledger|analytics)\b"
    r"|\bcrypto_(?:order|flatten|ledger|report|data|estimate|shadow|analytics)\b|engine[./\\](?:cryptotrade|daytrade)"
    r"|day-trader|crypto-trader|trials\.jsonl|log\s*[/\\]\s*trials|paper-ledger|paper-config|^c?dt-")
IDS_ALLOWED_IN = {"engine/spreadtrade/config.py": "the guard that refuses a config equal to another pot's ids (OTHER_POTS)"}


def _docstring_ids(tree):
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                ids.add(id(first.value))
    return ids


def string_literals(source):
    tree = ast.parse(source)
    skip = _docstring_ids(tree)
    return [(n.lineno, n.value) for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip]


def other_pot_literals(source):
    return [(n, s) for n, s in string_literals(source) if OTHER_POT_NAMES.search(s)]


def test_the_pot_side_scanners_bite():
    assert imports_other_pots("from engine.cryptotrade import pot")
    assert imports_other_pots("import engine.daytrade.config")
    assert imports_other_pots("from engine import dt_filter")
    assert imports_other_pots("import daytrade_order") and imports_other_pots("import crypto_report")
    assert imports_other_pots("from engine.intraday import sim") and imports_other_pots("from engine import trials")
    assert imports_other_pots("from engine import governor, safety\nfrom engine.ledger import Ledger\nimport spread_order") == []
    for src in ('A = "data/daytrade/ledger.jsonl"', 'B = "alpaca_paper_cdt"', 'C = "dt-"', "D = 'cdt-'", 'E = "crypto-ledger"',
                'F = "config/crypto_daytrade.yaml"', 'G = "scripts/daytrade_order.py"', 'H = "results/cryptotrade"',
                'I = "daytrade-ledger"', 'J = "log/trials.jsonl"'):
        assert other_pot_literals(src), src
    assert other_pot_literals('"""data/daytrade in a docstring"""\nX = "osp-1"\nY = "half_spread_bps"') == []


@pytest.mark.parametrize("path", pot_files(), ids=rel)
def test_the_spread_pot_imports_nothing_of_the_other_pots(path):
    assert imports_other_pots(path.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("path", pot_files(), ids=rel)
def test_the_spread_pot_names_no_other_pot_data_ledger_broker_config_script_or_prefix(path):
    lits = other_pot_literals(path.read_text(encoding="utf-8"))
    if rel(path) in IDS_ALLOWED_IN:
        lits = [(n, s) for n, s in lits if not re.fullmatch(r"c?dt-|alpaca_paper_c?dt|daytrade-ledger|crypto-ledger", s)]
    assert lits == []


@pytest.mark.parametrize("path", pot_text_files(), ids=rel)
def test_the_spread_skill_and_config_run_and_name_nothing_of_the_other_pots(path):
    text = path.read_text(encoding="utf-8")
    assert not re.search(r"python3?\s+scripts/(?:daytrade|crypto|intraday|weekly|daily_paper|forward|loop|build_dash)\w*\.py", text)
    assert not re.search(r"engine[./](?:daytrade|cryptotrade|intraday)|daytrade-ledger|crypto-ledger|alpaca_paper_c?dt\b"
                         r"|data/(?:daytrade|cryptotrade|intraday)|results/(?:daytrade|cryptotrade|intraday)"
                         r"|config/(?:daytrade|crypto_daytrade)|(?<![\w-])c?dt-\d|[\"'`]c?dt-[\"'`]", text), rel(path)


def test_the_pot_file_lists_are_not_vacuous_and_the_pots_own_ids_differ_from_the_others():
    files = pot_files()
    assert len(files) >= 10 and any(rel(p).startswith("engine/spreadtrade/") for p in files)
    assert {rel(p) for p in pot_text_files()} == {".claude/skills/options-trader/SKILL.md", "config/options_spread.yaml"}
    c, s, o = cconfig.load(), dconfig.load(), sconfig.load()
    assert (o.broker, o.prefix, o.ledger_branch) == (SPREAD_BROKER, SPREAD_PREFIX, SPREAD_BRANCH)
    for other in (c, s):
        assert o.broker != other.broker and o.ledger_branch != other.ledger_branch
        assert o.prefix != other.client_order_id_prefix
        assert not o.prefix.startswith(other.client_order_id_prefix) and not other.client_order_id_prefix.startswith(o.prefix)
        assert not o.broker.startswith(other.broker) and not other.broker.startswith(o.broker)
    # the ledger and results folders are the pot's own
    order_src = (ROOT / "scripts/spread_order.py").read_text(encoding="utf-8")
    assert "spreadtrade" in order_src


# ---- 3. the prefix reads keep the three pots apart ----------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _forget_alpaca_py():
    """Other tests assert that alpaca-py is not loaded unless a client needs it: forget what a test here loaded."""
    before = set(sys.modules)
    yield
    for m in set(sys.modules) - before:
        if m == "alpaca" or m.startswith("alpaca."):
            del sys.modules[m]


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


def _broker(tmp_path):
    cl = FakeClient()
    br = aa.AlpacaPaperBroker(ledger_mod.Ledger(tmp_path / "l.jsonl"), relaxed_limits(), 10_000, client=cl, env=ENV,
                              stop_path=tmp_path / "NOSTOP")
    br._filter_builder = lambda **k: NS(**k)      # the real filter is an alpaca-py class; never import it in-process
    return br, cl


def _order(oid, coid, side, qty, px, sym, status="filled"):
    return NS(id=oid, client_order_id=coid, side=NS(value=side), filled_qty=qty, filled_avg_price=px, status=NS(value=status),
              symbol=sym, asset_class=NS(value="crypto" if "/" in sym else "us_equity"), qty=qty, type=NS(value="market"),
              legs=None, group_id=None, group_role=None)


def test_dt_and_cdt_prefix_reads_ignore_osp_orders_and_the_osp_read_ignores_theirs(tmp_path):
    br, cl = _broker(tmp_path)
    cl.orders = [_order("1", "dt-a", "buy", "10", "100", "SPY"), _order("2", "cdt-a", "buy", "0.5", "100", "BTC/USD"),
                 _order("3", "osp-a", "buy", "2", "50", "SPY"), _order("4", "osp-b", "buy", "0", None, "BTC/USD", status="new")]
    stock = br.positions_by_prefix(STOCK_PREFIX)
    assert stock == {"SPY": {"qty": 10.0, "avg_entry_price": 100.0}}                   # nothing of osp-a in it
    assert br.positions_by_prefix(SPREAD_PREFIX) == {"SPY": {"qty": 2.0, "avg_entry_price": 50.0}}
    crypto = br.crypto_positions_by_prefix(CRYPTO_PREFIX)
    assert set(crypto) == {"BTC/USD"} and str(crypto["BTC/USD"]["gross_qty"]) == "0.5"   # osp-b on a coin is not here
    assert {o["order_id"] for o in br.open_orders_by_prefix(SPREAD_PREFIX)} == {"4"}
    assert br.open_orders_by_prefix(STOCK_PREFIX) == [] and br.open_orders_by_prefix(CRYPTO_PREFIX) == []
    cl.orders = [o for o in cl.orders if o.client_order_id.startswith("osp-")]
    assert br.positions_by_prefix(STOCK_PREFIX) == {} and br.crypto_positions_by_prefix(CRYPTO_PREFIX) == {}
    cl.orders = [_order("1", "dt-a", "buy", "10", "100", "SPY"), _order("2", "cdt-a", "buy", "1", "10", "SPY")]
    assert br.positions_by_prefix(SPREAD_PREFIX) == {}                                  # "dt-" and "cdt-" are not "osp-"


# ---- each pot's state ignores the others' records ------------------------------------------------------------------------------

NOW = datetime(2026, 12, 17, 18, 0, tzinfo=UTC)          # 13:00 New York, 2026-12-17
CALL = "SPY|2027-01-15|call|717|722"
PUT = "SPY|2027-01-15|put|700|705"
SCFG = sconfig.load()


def _rec(ts, kind, **p):
    p.setdefault("broker", SPREAD_BROKER)
    if kind not in ("order", "fill", "refusal", "decision"):
        p, kind = {"msg": kind, **p}, "note"
    return {"seq": 1, "ts_utc": ts, "kind": kind, "payload": p}


def spread_records():
    """Made-up: a debit call spread opened and marked, a credit put spread opened, a refusal, a latch set."""
    def order(ts, cid, unit, qty, side, loss, ls, ss):
        und, exp, right = unit.split("|")[:3]
        return _rec(ts, "order", client_order_id=cid, intent="open", unit=unit, underlying=und, expiry=exp, right=right,
                    long_symbol="L", short_symbol="S", long_strike=ls, short_strike=ss, qty=qty, net_side=side,
                    limit_net=1, max_loss_usd=loss, order_class="mleg", target_net=4, stop_net=1, exit_by="2027-01-14")

    def fill(ts, cid, unit, qty, side, px):
        return _rec(ts, "fill", client_order_id=cid, intent="open", unit=unit, qty=qty, net_side=side, net_price=px,
                    long_price=1, short_price=1, fees_usd="1.30", filled_at=ts)
    t1, t2, t3 = "2026-12-17T14:00:00+00:00", "2026-12-17T14:30:00+00:00", "2026-12-17T15:00:00+00:00"
    return [order(t1, "osp-1", CALL, 2, "debit", 400, 717, 722), fill(t1, "osp-1", CALL, 2, "debit", "2.00"),
            order(t2, "osp-2", PUT, 1, "credit", 300, 700, 705), fill(t2, "osp-2", PUT, 1, "credit", "2.00"),
            _rec(t3, "marks", at=t3, units={CALL: {"value": "2.50", "long_mid": 1, "short_mid": 1, "basis": "quote"}}, shadow={}),
            _rec(t3, "refusal", client_order_id="osp-3", reasons=["x"]),
            _rec(t3, "safety_latch_set", latch="halt")]


def on_spread_day(recs):
    """The other pots' records moved onto the spread pot's New York day, so a day-start or day-count read would show."""
    out = []
    for r in recs:
        r = dict(r, ts_utc="2026-12-17" + r["ts_utc"][10:], payload=dict(r["payload"]))
        out.append(r)
    return out


def test_the_spread_pot_ignores_the_other_pots_records():
    alone = spot.compute(renumber(spread_records()), SCFG, NOW)
    assert alone.ok and len(alone.units) == 2 and alone.halt_note_standing
    for foreign in (stock_records(), crypto_records(), on_spread_day(stock_records()), on_spread_day(crypto_records()),
                    stock_records() + crypto_records(), on_spread_day(stock_records() + crypto_records())):
        mixed = spot.compute(renumber(spread_records() + foreign), SCFG, NOW)
        assert mixed == alone
        assert mixed.governor_state() == alone.governor_state()
    # a ledger of the other pots alone is a fresh spread pot
    fresh = spot.compute([], SCFG, NOW)
    for foreign in (stock_records(), crypto_records(), on_spread_day(stock_records() + crypto_records())):
        assert spot.compute(renumber(foreign), SCFG, NOW) == fresh
    # their halt notes (the crypto fixture holds one) and a stock-pot note under their brokers do not latch this pot
    notes = [_rec("2026-12-17T15:00:00+00:00", "safety_latch_set", latch="halt", broker=b) for b in (STOCK_BROKER, CRYPTO_BROKER)]
    assert not spot.compute(renumber(notes), SCFG, NOW).halt_latched and not spot.compute(renumber(notes), SCFG, NOW).halt_note_standing
    assert spot.compute(renumber(spread_records() + notes), SCFG, NOW) == alone


def test_the_spread_pot_filters_on_its_broker_so_other_pot_shaped_records_never_count():
    # the other pots' records, relabelled to this pot's broker only in the id field, stay out; only the broker field admits one
    for foreign in (stock_records(), crypto_records()):
        wrong = [dict(r, payload={**r["payload"], "client_order_id": "osp-9"}) for r in foreign if "client_order_id" in r["payload"]]
        assert spot.compute(renumber(wrong), SCFG, NOW) == spot.compute([], SCFG, NOW)


def test_the_stock_pot_ignores_the_spread_pots_records():
    cfg = dataclasses.replace(dconfig.load(), max_trades_per_day=3)
    now = datetime(2026, 12, 10, 21, 0, tzinfo=UTC)
    alone = dpot.compute(stock_records(), cfg, now)
    assert alone.ok and len(alone.positions) == 1
    for foreign in (spread_records(), on_spread_day(spread_records())):
        shifted = [dict(r, ts_utc="2026-12-10" + r["ts_utc"][10:]) for r in foreign]
        assert dpot.compute(renumber(stock_records() + shifted), cfg, now) == alone
        assert dpot.compute(renumber(shifted), cfg, now) == dpot.compute([], cfg, now)
    later = datetime(2026, 12, 17, 21, 0, tzinfo=UTC)
    assert dpot.compute(renumber(spread_records()), cfg, later) == dpot.compute([], cfg, later)
    assert dpot.compute(renumber(spread_records()), cfg, later).halt_latched is False


def test_the_crypto_pot_ignores_the_spread_pots_records():
    cfg = cconfig.load()
    now = datetime(2026, 12, 10, 21, 0, tzinfo=UTC)
    crypto = crypto_records()[:3]
    alone = cpot.compute(crypto, cfg, now)
    assert alone.ok and len(alone.positions) == 1
    shifted = [dict(r, ts_utc="2026-12-10" + r["ts_utc"][10:]) for r in spread_records()]
    assert cpot.compute(renumber(crypto + shifted), cfg, now) == alone
    assert cpot.compute(renumber(shifted), cfg, now) == cpot.compute([], cfg, now)
    later = datetime(2026, 12, 17, 21, 0, tzinfo=UTC)
    assert cpot.compute(renumber(spread_records()), cfg, later) == cpot.compute([], cfg, later)
    assert not cpot.compute(renumber(spread_records()), cfg, later).halt_latched
