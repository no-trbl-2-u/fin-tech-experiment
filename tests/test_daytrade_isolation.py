"""Spec 35, chunk 35.8 (A13, decision 6): the day-trading work stays apart from the daily work.

Two directions, both pinned:

  1. The daily loop, the evidence bar (paper rules, the trials registry), the forward simulation, the dashboards, the
     daily paper run and every daily workflow read nothing under results/daytrade/, engine/daytrade/ or the
     daytrade-ledger branch (static reading of their files, the day-trading files left out by name).
  2. The day-trading code writes nothing to the daily track's files: not log/trials.jsonl (the attempt registry), not the
     daily ledger, not results/ outside results/daytrade/. Proved by reading the day-trading sources and by running the
     report and the order script with every file write recorded.

Each file list is a glob taken at test time and asserted non-empty, so a rename cannot make a test vacuous. No network,
no keys, nothing is sent to Alpaca.
"""
import ast
import builtins
import hashlib
import io
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import alpaca_adapter as aa  # noqa: E402
from engine.daytrade import config as dtconfig  # noqa: E402
import daytrade_order as order_cli  # noqa: E402
import daytrade_report as report_cli  # noqa: E402

UTC = timezone.utc
NOW = datetime(2026, 12, 10, 15, 0, tzinfo=UTC)          # Thursday 10:00 New York

# What the daily track is made of (agents.md, plan 35 decision 6): the loop, the evidence bar, the forward simulation,
# the dashboards, the daily paper run, its skills and its workflows. The day-trading files are left out by name.
DAILY_GLOBS = (
    "scripts/*.py", "scripts/*.mjs", "scripts/**/*.py",
    "engine/*.py",
    ".claude/skills/daily-loop/*.md", ".claude/skills/checkin-dashboard/*.md",
    ".claude/skills/pr-review/*.md", ".claude/skills/fin-tech-interview/*.md",
    ".github/workflows/*.yml",
)
DAILY_MUST_HAVE = ("scripts/loop_scorecard.py", "scripts/loop_decision.py", "scripts/forward_sim.py",
                   "scripts/build_dashboard.py", "scripts/export_curves.py", "scripts/daily_paper_run.py",
                   "scripts/bar_sim.py", "engine/paper_rules.py", "engine/trials.py", "engine/loop_log.py",
                   "engine/slice.py", "engine/reconcile.py", ".claude/skills/daily-loop/SKILL.md",
                   ".github/workflows/daily-sim.yml", ".github/workflows/paper-run.yml")
# Shared or day-trading by design: the adapter takes the pot's broker name (35.4), dt_filter is the daily run's own
# way of leaving dt- orders out (35.3), and the flatten workflow is the day-trading track's.
NOT_DAILY = ("engine/alpaca_adapter.py", "engine/dt_filter.py", ".github/workflows/daytrade-flatten.yml")
# The one named exception (owner, 2026-12-11, plan 38, ADR-0059): the weekly review reads the day-trading pot's
# record to add the week up. It belongs to neither track, it only reads, and a test below pins that. Script
# subfolders are scanned, so a second reader cannot hide one folder down.
WEEKLY_READER = ("scripts/weekly/stock_track.py",)
# The second named exception (owner, 2026-12-14, round 17 question 27, plan 41 chunk 41.1, ADR-0066): the cockpit
# limits script reads the day-trading config through its own loader (engine.daytrade.config.load) so the page shows
# the limits without retyping them. It may do that and nothing else: tests/test_cockpit_limits_isolation.py parses it
# and fails on any other import of the track or any write but cockpit/public/limits.json.
COCKPIT_READER = ("scripts/cockpit_limits.py",)
NAMED_READERS = WEEKLY_READER + COCKPIT_READER

DAYTRADE_NAMES = re.compile(
    r"results\s*[/\\]\s*daytrade|data\s*[/\\]\s*daytrade|engine[./\\]daytrade|config[/\\]daytrade|daytrade-ledger"
    r"|daytrade_ledger|alpaca_paper_dt|\bdaytrade_(?:order|data|report|flatten)\b|daytrade\.yaml"
    r"|from\s+engine\s+import\s+[^\n]*\bdaytrade\b")

# Spec 43 (43.15): the options spread pot's names. No daily file and no day-trading file names them; engine/dt_filter.py and
# engine/alpaca_adapter.py (NOT_DAILY) are the daily run's way of leaving the pot's orders out and are not scanned here
# (tests/test_spread_trade_isolation.py pins what those two may name).
SPREAD_NAMES = re.compile(
    r"engine[./\\]spreadtrade|data\s*[/\\]\s*spreadtrade|results\s*[/\\]\s*spreadtrade|config[/\\]options_spread"
    r"|spread-ledger|alpaca_paper_osp|\bspread_(?:order|guard|ledger|report|whatif|cost_sample)\b|options-trader"
    r"|from\s+engine\s+import\s+[^\n]*\bspreadtrade\b|[\"']osp-")

DAYTRADE_FILES = ("engine/daytrade/*.py", "scripts/daytrade_*.py")
# What only the daily track writes: the attempt registry, the daily ledger and its branches, the forward and held-out
# data, the paper rules. The day-trading code may not name them (the report reads the daily ledger's order ids, below).
DAILY_OWN = re.compile(r"trials\.jsonl|log[/\\]trials|decisions\.jsonl|paper-ledger|paper-config|daily-sim"
                       r"|results[/\\]forward|data[/\\]forward|data[/\\]sealed|data[/\\]verified|holdout"
                       r"|paper_rules")
DAILY_MODULES = ("engine.trials", "engine.paper_rules", "engine.loop_log", "engine.idea", "engine.ledger_branch",
                 "engine.slice", "engine.reconcile", "daily_paper_run", "forward_sim", "loop_decision",
                 "loop_scorecard", "build_dashboard", "scripts.daily_paper_run")


def resolve(globs):
    out = set()
    for g in globs:
        out |= {p for p in ROOT.glob(g) if p.is_file()}
    return sorted(out)


def rel(p):
    return p.relative_to(ROOT).as_posix()


def daily_files():
    skip = set(NOT_DAILY) | set(NAMED_READERS)
    return [p for p in resolve(DAILY_GLOBS) if rel(p) not in skip and not p.name.startswith("daytrade_")]


def daytrade_files():
    return [p for p in resolve(DAYTRADE_FILES) if "__pycache__" not in p.parts]


def imports_of(path):
    names = set()
    for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(n, ast.Import):
            names |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            base = n.module or ""
            names |= {base} | {f"{base}.{a.name}" for a in n.names}
    return names


# ---- A13: the daily track reads nothing of the day-trading track --------------------------------------------------------

def test_the_daily_file_list_is_not_empty_and_holds_the_files_the_spec_names():
    got = {rel(p) for p in daily_files()}
    missing = [m for m in DAILY_MUST_HAVE if m not in got]
    assert missing == [] and len(got) > 40


def test_no_daily_file_names_the_day_trading_results_code_config_or_branch():
    offenders = {}
    for p in daily_files():
        hit = sorted({m.group(0) for m in DAYTRADE_NAMES.finditer(p.read_text(encoding="utf-8"))})
        if hit:
            offenders[rel(p)] = hit
    assert offenders == {}


# The weekly review's reader of the options pot (plan 38, the options chunk, ADR-0069): the one daily-list file that names
# the pot, a named exception in tests/test_spread_trade_isolation.py, which holds it to read-only imports of the pot's
# config and state.
OPTIONS_WEEKLY_READER = ("scripts/weekly/options_track.py",)


def test_no_daily_file_names_the_options_spread_pot():
    files = [p for p in daily_files() if rel(p) not in OPTIONS_WEEKLY_READER]
    assert len(files) == len(daily_files()) - 1      # the exception is in the list, so the skip is not vacuous
    offenders = {rel(p): sorted({m.group(0) for m in SPREAD_NAMES.finditer(p.read_text(encoding="utf-8"))})
                 for p in files if not p.name.startswith("spread_") and SPREAD_NAMES.search(p.read_text(encoding="utf-8"))}
    assert offenders == {}                           # the pot's own scripts (scripts/spread_*.py) are not the daily track
    assert SPREAD_NAMES.search('X = "osp-1"') and SPREAD_NAMES.search("data/spreadtrade/x") and not SPREAD_NAMES.search("half_spread_bps")


def test_the_two_named_readers_are_the_only_exceptions():
    # Exactly two files of the daily globs are left out of the scan (the daytrade_*.py scripts and NOT_DAILY aside).
    left_out = {rel(p) for p in resolve(DAILY_GLOBS)} - {rel(p) for p in daily_files()}
    left_out -= set(NOT_DAILY)
    left_out -= {n for n in left_out if Path(n).name.startswith("daytrade_")}
    assert left_out == set(NAMED_READERS) and len(NAMED_READERS) == 2


def test_the_weekly_reader_is_the_only_weekly_exception_and_it_only_reads():
    # Every Python file under a scripts subfolder is in the daily list, except the one named reader.
    nested = {rel(p) for p in ROOT.glob("scripts/**/*.py") if p.parent != ROOT / "scripts"
              and "__pycache__" not in p.parts}
    daily = {rel(p) for p in daily_files()}
    assert nested - daily == set(WEEKLY_READER)
    for name in WEEKLY_READER:
        path = ROOT / name
        assert path.is_file(), name
        tree = ast.parse(path.read_text(encoding="utf-8"))
        writers = {"engine.ledger_branch", "engine.daytrade.order", "engine.alpaca_adapter", "engine.broker",
                   "subprocess", "shutil"}
        assert sorted(m for m in imports_of(path) if m in writers or m.split(".")[-1].startswith("daytrade_")) == []
        for n in ast.walk(tree):
            if isinstance(n, ast.Call):
                f = n.func
                called = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
                assert called not in ("write_text", "write_bytes", "append", "unlink", "rename", "replace_file",
                                      "mkdir", "_write_head"), (name, called, n.lineno)
                if called == "open":
                    mode = n.args[1].value if len(n.args) > 1 and isinstance(n.args[1], ast.Constant) else "r"
                    for k in n.keywords:
                        if k.arg == "mode" and isinstance(k.value, ast.Constant):
                            mode = k.value.value
                    assert set(mode) <= set("rbt"), (name, mode, n.lineno)


def test_no_daily_python_file_imports_the_day_trading_package_or_scripts():
    offenders = {}
    for p in daily_files():
        if p.suffix != ".py":
            continue
        bad = sorted(m for m in imports_of(p) if m == "engine.daytrade" or m.startswith("engine.daytrade.")
                     or m.split(".")[-1].startswith("daytrade_") or m.split(".")[-1] == "daytrade")
        if bad:
            offenders[rel(p)] = bad
    assert offenders == {}


def test_the_daily_files_never_walk_the_results_folder():
    # The daily readers open named files. A recursive walk or a ** pattern over results/ would pick up
    # results/daytrade/ without naming it, so none may exist in the daily files.
    offenders = {}
    for p in daily_files():
        if p.suffix != ".py":
            continue
        tree = ast.parse(p.read_text(encoding="utf-8"))
        hits = []
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("rglob", "walk"):
                hits.append((n.lineno, n.func.attr))
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and "**" in n.value and "results" in n.value \
                    and "\n" not in n.value:
                hits.append((n.lineno, n.value))
        if hits:
            offenders[rel(p)] = hits
    assert offenders == {}


def test_the_daily_workflows_do_not_fetch_or_push_the_day_trading_branch_or_files():
    wf = [p for p in daily_files() if p.suffix == ".yml"]
    assert {p.name for p in wf} >= {"daily-sim.yml", "paper-run.yml"}
    for p in wf:
        text = p.read_text(encoding="utf-8")
        assert "daytrade" not in text.lower(), rel(p)


def test_the_daily_skills_and_the_loop_read_nothing_of_the_day_trading_track():
    skills = [p for p in daily_files() if p.suffix == ".md"]
    assert {p.parent.name for p in skills} >= {"daily-loop", "checkin-dashboard"}
    for p in skills:
        assert not DAYTRADE_NAMES.search(p.read_text(encoding="utf-8")), rel(p)


def test_the_evidence_bar_and_the_trials_registry_never_see_the_day_trading_ledger_broker_name():
    for name in ("engine/paper_rules.py", "engine/trials.py", "engine/loop_log.py", "scripts/loop_decision.py",
                 "scripts/loop_scorecard.py", "scripts/forward_sim.py", "scripts/build_dashboard.py"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "alpaca_paper_dt" not in text and '"dt-"' not in text and "'dt-'" not in text, name


# ---- A13: the day-trading code writes nothing to the daily track ----------------------------------------------------------

def test_the_day_trading_file_list_is_not_empty():
    names = {rel(p) for p in daytrade_files()}
    assert {"engine/daytrade/pot.py", "engine/daytrade/report.py", "scripts/daytrade_order.py",
            "scripts/daytrade_report.py", "scripts/daytrade_data.py"} <= names


def _strings(path):
    """The string constants of a module that are not its docstrings."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    skip = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body \
                and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
            skip.add(id(n.body[0].value))
    return [(c.lineno, c.value) for c in ast.walk(tree)
            if isinstance(c, ast.Constant) and isinstance(c.value, str) and id(c) not in skip]


def test_no_day_trading_file_names_a_file_only_the_daily_track_writes():
    offenders = {}
    for p in daytrade_files():
        hit = [(ln, s[:60]) for ln, s in _strings(p) if DAILY_OWN.search(s)]
        if hit:
            offenders[rel(p)] = hit
    assert offenders == {}


def test_no_day_trading_file_names_the_options_spread_pot():
    offenders = {rel(p): hit for p in daytrade_files()
                 for hit in [[(ln, s[:60]) for ln, s in _strings(p) if SPREAD_NAMES.search(s)]] if hit}
    assert offenders == {}


def test_no_day_trading_file_imports_a_module_that_writes_the_daily_track():
    offenders = {}
    for p in daytrade_files():
        bad = sorted(m for m in imports_of(p) for d in DAILY_MODULES if m == d or m.startswith(d + "."))
        if bad:
            offenders[rel(p)] = bad
    assert offenders == {}


def test_the_only_day_trading_file_that_names_the_daily_ledger_is_the_report_and_only_to_read_it():
    named = {rel(p) for p in daytrade_files()
             if re.search(r"results[/\\]paper|results[\"']\s*/\s*[\"']paper", p.read_text(encoding="utf-8"))}
    assert named == {"scripts/daytrade_report.py"}
    tree = ast.parse((ROOT / "scripts" / "daytrade_report.py").read_text(encoding="utf-8"))
    daily_fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_read_daily")
    attrs = {n.attr for n in ast.walk(daily_fn) if isinstance(n, ast.Attribute)}
    assert not attrs & {"append", "write_text", "write_bytes", "open", "unlink", "replace", "rename"}


def test_the_default_files_of_the_two_tracks_are_different_files_in_different_places():
    daily_ledger = ROOT / "results" / "paper" / "ledger.jsonl"
    day_files = {order_cli.DEFAULT_LEDGER, report_cli.DEFAULT_LEDGER, report_cli.DEFAULT_OUT_DIR}
    assert order_cli.DEFAULT_LEDGER == report_cli.DEFAULT_LEDGER                        # one pot ledger, two readers
    assert report_cli.DEFAULT_OUT_DIR == ROOT / "results" / "daytrade"
    assert order_cli.DEFAULT_LEDGER.is_relative_to(ROOT / "data" / "daytrade")
    assert report_cli.DEFAULT_DAILY_LEDGER == daily_ledger and daily_ledger not in day_files
    assert not any(f == daily_ledger or f.is_relative_to(ROOT / "log") for f in day_files)
    results_own = [f for f in day_files if f.is_relative_to(ROOT / "results")]
    assert results_own == [report_cli.DEFAULT_OUT_DIR]                                  # results/ only inside daytrade/
    assert dtconfig.load().broker != aa.BROKER                                          # the ledgers' broker names differ
    assert dtconfig.load().ledger_branch == "daytrade-ledger" != "paper-ledger"


def test_the_day_trading_data_folder_is_git_ignored_and_the_results_folder_is_not():
    import subprocess
    assert subprocess.run(["git", "check-ignore", "-q", "data/daytrade/ledger.jsonl"], cwd=ROOT).returncode == 0
    assert subprocess.run(["git", "check-ignore", "-q", "results/daytrade/2026-12-10.json"], cwd=ROOT).returncode != 0


# ---- the run test: every write is recorded -----------------------------------------------------------------------------

class WriteRecorder:
    """Records every path a write, create, move or delete touches, through open() and the os and pathlib calls."""

    def __init__(self, monkeypatch):
        self.paths = []
        real_open = builtins.open

        def rec(p):
            if isinstance(p, (str, bytes, os.PathLike)):
                self.paths.append(Path(os.fsdecode(os.path.abspath(p))))

        def open_(file, mode="r", *a, **k):
            if any(c in str(mode) for c in "wax+"):
                rec(file)
            return real_open(file, mode, *a, **k)
        monkeypatch.setattr(builtins, "open", open_)
        for mod, names in ((os, ("replace", "rename", "remove", "unlink", "mkdir", "makedirs", "rmdir", "symlink",
                                 "link", "truncate")), (Path, ("write_text", "write_bytes", "mkdir", "touch",
                                                                "unlink", "rename", "replace", "rmdir", "symlink_to",
                                                                "hardlink_to"))):
            for name in names:
                if not hasattr(mod, name):
                    continue
                monkeypatch.setattr(mod, name, self._wrap(getattr(mod, name), mod is Path, rec))

    @staticmethod
    def _wrap(fn, is_method, rec):
        two_paths = fn.__name__ in ("replace", "rename", "symlink", "link", "symlink_to", "hardlink_to")

        def wrapped(*a, **k):
            if a:
                rec(a[0])
            if two_paths and len(a) > 1:
                rec(a[1])                                    # os.replace(src, dst), Path.rename(target)
            return fn(*a, **k)
        return wrapped


def snapshot(*roots, skip=()):
    out = {}
    for r in roots:
        if not r.exists():
            continue
        for p in sorted(x for x in r.rglob("*") if x.is_file() and "__pycache__" not in x.parts):
            if any(p.is_relative_to(s) for s in skip):
                continue
            out[rel(p)] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def decision_file(tmp_path):
    d = {"symbol": "AAA", "entry": 20.00, "stop": 19.50, "target": 21.00,
         "reason": "Broke the opening range on volume; stop under the range low.",
         "inputs": [{"kind": "bars", "ref": "AAA 5Min", "time": "2026-12-10T14:55:00Z"}],
         "written_at": "2026-12-10T14:59:30Z"}
    p = tmp_path / "decision.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return p


def test_a_dry_buy_a_status_and_a_report_write_only_inside_their_own_folders(tmp_path, monkeypatch):
    daily = tmp_path / "daily" / "ledger.jsonl"
    daily.parent.mkdir()
    (tmp_path / "out").mkdir()
    dec = decision_file(tmp_path)
    ledger = tmp_path / "dt" / "ledger.jsonl"
    day = "2026-12-10"
    quote = {"symbol": "AAA", "bid": 19.99, "ask": 20.00, "quote_age_seconds": 2.0, "stale": False, "crossed": False,
             "quote_time": "2026-12-10T09:59:58-05:00"}
    clock = {"is_open": True, "market_day": True, "date": day, "open": "09:30", "close": "16:00",
             "early_close": False, "now_ny": "2026-12-10T10:00:00-05:00"}

    def boom():
        raise AssertionError("no broker is built for a dry run or a status")
    odeps = order_cli.Deps(now=lambda: NOW, clock=lambda: clock, quote=lambda s: quote,
                           make_broker=lambda *a: boom())
    rdeps = report_cli.Deps(now=lambda: NOW, client=NS(get_orders=lambda filter=None: []),
                            filter_builder=lambda **k: NS(**k), spy=lambda d: {"symbol": "SPY", "return_pct": 0.0})
    ROOT_TREES = (ROOT / "log", ROOT / "results", ROOT / "config", ROOT / "data")
    skip = (ROOT / "results" / "daytrade", ROOT / "data" / "daytrade")
    before = snapshot(*ROOT_TREES, skip=skip)
    from engine.daytrade import calllog                  # the wrapped scripts also log their run (spec 40.2)
    monkeypatch.setattr(calllog, "CALLS_DIR", tmp_path / "calls")
    rec = WriteRecorder(monkeypatch)
    out = io.StringIO()
    assert order_cli.main(["--ledger", str(ledger), "status"], env={}, out=out, deps=odeps) in (0, 1)
    out = io.StringIO()
    code = order_cli.main(["--ledger", str(ledger), "buy", "--decision", str(dec), "--dry"], env={}, out=out,
                          deps=odeps)
    assert code == 0, out.getvalue()
    out = io.StringIO()
    code = report_cli.main(["--ledger", str(ledger), "--daily-ledger", str(daily), "--out-dir",
                            str(tmp_path / "out"), "--date", day], env={}, out=out, deps=rdeps)
    assert code == 0, out.getvalue()
    monkeypatch.undo()
    assert rec.paths, "the recorder saw no write: the test would be vacuous"
    inside = [p for p in rec.paths if p.is_relative_to(tmp_path)]
    outside = [str(p) for p in rec.paths if not p.is_relative_to(tmp_path)]
    assert outside == [] and inside
    assert not [p for p in rec.paths if p == daily or p.name == "trials.jsonl" or p.is_relative_to(ROOT)]
    assert snapshot(*ROOT_TREES, skip=skip) == before                     # the daily files are byte for byte as they were
    assert (tmp_path / "out" / f"{day}.json").is_file() and (tmp_path / "out" / f"{day}.md").is_file()
    assert not daily.exists()                                              # the report did not create the daily ledger


def test_the_report_leaves_the_daily_ledger_and_the_trials_registry_alone_when_they_exist(tmp_path, monkeypatch):
    from engine.ledger import Ledger
    daily = tmp_path / "daily" / "ledger.jsonl"
    daily.parent.mkdir()
    Ledger(daily).append("order", {"broker": "alpaca_paper", "client_order_id": "x", "order": {}})
    trials = tmp_path / "trials.jsonl"
    trials.write_text('{"id": 1}\n', encoding="utf-8")
    before = {p.name: p.read_bytes() for p in (daily, Path(str(daily) + ".head"), trials)}
    deps = report_cli.Deps(now=lambda: NOW, client=NS(get_orders=lambda filter=None: []),
                           filter_builder=lambda **k: NS(**k), spy=lambda d: {"symbol": "SPY", "return_pct": 0.0})
    code = report_cli.main(["--ledger", str(tmp_path / "none.jsonl"), "--daily-ledger", str(daily), "--out-dir",
                            str(tmp_path / "o"), "--date", "2026-12-10"], env={}, out=io.StringIO(), deps=deps)
    assert code == 0
    assert {p.name: p.read_bytes() for p in (daily, Path(str(daily) + ".head"), trials)} == before


# ---- ADR-0062: the sell touches the pot's `dt-` orders and shares and nothing else ------------------------------------------

import uuid  # noqa: E402
from datetime import timedelta  # noqa: E402

from engine import ledger as ledger_mod  # noqa: E402

ISO_ENV = {"APCA_API_KEY_ID": "dummy-id-for-tests", "APCA_API_SECRET_KEY": "dummy-secret-for-tests"}


def _iso_order(coid, oid, symbol, side, qty, status="new", filled=0, avg=None, typ="limit", legs=None, group=None,
               role=None):
    return NS(id=oid, client_order_id=coid, status=NS(value=status), side=NS(value=side), qty=str(qty),
              filled_qty=str(filled), filled_avg_price=None if avg is None else str(avg), symbol=symbol,
              legs=legs, group_id=group, group_role=role, type=typ, stop_price=None, limit_price=None,
              order_class="simple", asset_class="us_equity")


class IsoAccount:
    """One Alpaca paper account shared by two tracks: the pot's `dt-` bracket and the daily track's own orders and
    shares, some of them in the same symbol. Legs hold their shares; a sell above the free shares is refused."""

    def __init__(self):
        self.orders, self.positions, self.cancelled, self.submitted = [], {}, [], []

    def bracket(self, prefix, symbol, qty, n):
        oid = f"{prefix}p{n}-{symbol}"
        legs = [_iso_order(f"{prefix}leg-s{n}", f"{oid}-s", symbol, "sell", qty, "held", typ="stop", group=oid,
                           role="stop_loss"),
                _iso_order(f"{prefix}leg-t{n}", f"{oid}-t", symbol, "sell", qty, "new", group=oid, role="take_profit")]
        o = _iso_order(f"{prefix}2026-12-10-{n}-{uuid.uuid4()}", oid, symbol, "buy", qty, "filled", qty, 20.0,
                       typ="market", legs=legs, group=oid)
        self.orders.append(o)
        self.positions[symbol] = self.positions.get(symbol, 0) + qty
        return o

    def _open(self, o):
        return o.status.value not in aa.FINAL_STATUSES

    def get_account(self):
        return NS(equity="2000", cash="2000", last_equity="2000")

    def get_all_positions(self):
        return [NS(symbol=s, qty=str(q), asset_class="us_equity", current_price="20") for s, q in self.positions.items()
                if q]

    def get_orders(self, filter=None):
        return list(self.orders)

    def _find(self, oid):
        for o in self.orders:
            for x in [o] + list(o.legs or []):
                if x.id == oid:
                    return x
        raise KeyError(oid)

    def cancel_order_by_id(self, oid):
        self.cancelled.append(oid)
        self._find(oid).status = NS(value="canceled")

    def get_order_by_id(self, oid, filter=None):
        return self._find(oid)

    def get_order_by_client_id(self, coid):
        return next(o for o in self.orders if o.client_order_id == coid)

    def submit_order(self, order_data):
        _tag, f = order_data
        self.submitted.append(f)
        held_by_legs = sum(max([float(x.qty) for x in (o.legs or []) if self._open(x)] or [0.0])
                           for o in self.orders if o.symbol == f["symbol"])      # a bracket's two legs hold the shares once
        if f["qty"] > self.positions.get(f["symbol"], 0) - held_by_legs + 1e-9:
            raise RuntimeError("insufficient qty available")
        self.positions[f["symbol"]] -= f["qty"]
        o = _iso_order(f["client_order_id"], f"sell-{len(self.submitted)}", f["symbol"], "sell", f["qty"], "filled",
                       f["qty"], 20.4, typ="market")
        self.orders.append(o)
        return o


def _iso_world(tmp_path, monkeypatch, seed_pot_ledger=True):
    """The pot holds 20 AAA (a `dt-` bracket); the daily track holds 5 AAA with its own bracket and 7 SPY with an open
    order, all in the one account. Returns (acct, ledger path, a runner for the order script)."""
    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW if tz else NOW.replace(tzinfo=None)
    monkeypatch.setattr(ledger_mod, "datetime", Frozen)
    acct = IsoAccount()
    dt = acct.bracket("dt-", "AAA", 20, 1)
    acct.bracket("daily-", "AAA", 5, 1)                      # the daily track, same symbol, its own two legs
    acct.positions["SPY"] = 7
    acct.orders.append(_iso_order("daily-spy-limit", "daily-spy-1", "SPY", "buy", 3))
    path = tmp_path / "dt" / "ledger.jsonl"
    path.parent.mkdir()
    led = ledger_mod.Ledger(path)
    if seed_pot_ledger:
        led.append("order", {"order": {"symbol": "AAA", "side": "buy", "qty": 20, "est_price": 20.0,
                                       "order_type": "market", "asset_class": "us_equity"},
                             "broker": "alpaca_paper_dt", "client_order_id": dt.client_order_id,
                             "sent_as": "bracket", "stop_price": 19.5, "target_price": 21.0})
        led.append("fill", {"symbol": "AAA", "side": "buy", "qty": 20.0, "price": 20.0, "order_id": "o-1",
                            "client_order_id": dt.client_order_id, "status": "filled", "broker": "alpaca_paper_dt"})
    clock = {"is_open": True, "market_day": True, "date": "2026-12-10", "open": "09:30", "close": "16:00",
             "early_close": False, "now_ny": "2026-12-10T10:00:00-05:00"}
    quote = {"symbol": "AAA", "bid": 20.40, "ask": 20.41, "quote_age_seconds": 2.0, "stale": False, "crossed": False,
             "quote_time": "2026-12-10T09:59:58-05:00"}

    def make(lg, limits, cfg, stop_path):
        br = aa.AlpacaPaperBroker(lg, limits, cfg.pot_usd, paper=True, client=acct, env=ISO_ENV,
                                  stop_path=stop_path, broker_name=cfg.broker,
                                  request_builder=lambda o, c: ("SELL", aa.request_fields(o, c)))
        br._filter_builder = lambda **k: NS(**k)
        br._nested_builder = lambda: None
        return br
    deps = order_cli.Deps(now=lambda: NOW, clock=lambda: clock, quote=lambda s: quote, make_broker=make,
                          stop_path=tmp_path / "NOSTOP")
    monkeypatch.setattr(order_cli, "_sleep", lambda s: None)

    def sell(symbol, *extra):
        out = io.StringIO()
        code = order_cli.main(["--ledger", str(path), "sell", "--symbol", symbol, "--reason", "swap", "--input",
                               "bars", "AAA 5Min", "2026-12-10T14:55:00Z", *extra], env={}, out=out, deps=deps)
        return code, json.loads(out.getvalue())
    return acct, path, sell


def test_a_sell_cancels_only_the_pots_dt_legs_and_sells_only_the_pots_shares(tmp_path, monkeypatch):
    acct, path, sell = _iso_world(tmp_path, monkeypatch)
    daily_before = {o.id: o.status.value for o in acct.orders if not o.client_order_id.startswith("dt-")}
    daily_legs_before = {x.id: x.status.value for o in acct.orders if o.client_order_id.startswith("daily-")
                         for x in (o.legs or [])}
    code, out = sell("AAA")
    assert code == 0 and out["outcome"] == "sold"
    assert sorted(acct.cancelled) == ["dt-p1-AAA-s", "dt-p1-AAA-t"]                 # the pot's two legs, no other order
    assert len(acct.submitted) == 1 and acct.submitted[0]["qty"] == 20 and acct.submitted[0]["side"] == "sell"
    assert acct.submitted[0]["client_order_id"].startswith("dt-2026-12-10-s-1-")
    assert acct.positions["AAA"] == 5 and acct.positions["SPY"] == 7              # the daily track's shares are still there
    assert {o.id: o.status.value for o in acct.orders if o.id in daily_before} == daily_before
    assert {x.id: x.status.value for o in acct.orders if o.client_order_id.startswith("daily-")
            for x in (o.legs or [])} == daily_legs_before                         # its bracket legs are still open


def test_a_position_of_another_track_on_the_same_account_is_never_sold(tmp_path, monkeypatch):
    acct, path, sell = _iso_world(tmp_path, monkeypatch)
    code, out = sell("SPY")                                                        # the daily track's 7 SPY
    assert code == 1 and out["outcome"] == "refused" and "no_position" in out["codes"]
    assert acct.cancelled == [] and acct.submitted == [] and acct.positions["SPY"] == 7
    ledger_mod.Ledger(path).append("order", {"order": {"symbol": "SPY", "side": "buy", "qty": 7, "est_price": 20.0,
                                                       "order_type": "market", "asset_class": "us_equity"},
                                             "broker": "alpaca_paper_dt", "client_order_id": "dt-2026-12-10-9-ghost",
                                             "sent_as": "bracket", "stop_price": 19.0, "target_price": 22.0})
    ledger_mod.Ledger(path).append("fill", {"symbol": "SPY", "side": "buy", "qty": 7.0, "price": 20.0,
                                            "order_id": "o-9", "client_order_id": "dt-2026-12-10-9-ghost",
                                            "status": "filled", "broker": "alpaca_paper_dt"})
    code, out = sell("SPY")        # the pot's ledger says it holds SPY; the account's SPY is the daily track's, not a dt- order
    assert code == 1 and "position_mismatch" in out["codes"]
    assert acct.cancelled == [] and acct.submitted == [] and acct.positions["SPY"] == 7


def test_a_ledger_that_claims_shares_only_the_daily_track_holds_is_refused_not_sold(tmp_path, monkeypatch):
    acct, path, sell = _iso_world(tmp_path, monkeypatch)
    acct.orders[0].client_order_id = "daily-renamed"          # the account has no dt- order for AAA any more
    code, out = sell("AAA")
    assert code == 1 and "position_mismatch" in out["codes"]
    assert acct.cancelled == [] and acct.submitted == [] and acct.positions["AAA"] == 25


def test_a_sell_writes_only_inside_the_pots_own_files(tmp_path, monkeypatch):
    acct, path, sell = _iso_world(tmp_path, monkeypatch)
    from engine.daytrade import calllog
    monkeypatch.setattr(calllog, "CALLS_DIR", tmp_path / "calls")
    ROOT_TREES = (ROOT / "log", ROOT / "results", ROOT / "config", ROOT / "data")
    skip = (ROOT / "results" / "daytrade", ROOT / "data" / "daytrade")
    before = snapshot(*ROOT_TREES, skip=skip)
    rec = WriteRecorder(monkeypatch)
    code, out = sell("AAA")
    monkeypatch.undo()
    assert code == 0, out
    assert rec.paths, "the recorder saw no write: the test would be vacuous"
    outside = [str(p) for p in rec.paths if not p.is_relative_to(tmp_path)]
    assert outside == []
    assert not [p for p in rec.paths if p.name == "trials.jsonl" or p.is_relative_to(ROOT)]
    assert snapshot(*ROOT_TREES, skip=skip) == before                              # the daily files are byte for byte as they were


def test_the_sell_command_names_no_file_only_the_daily_track_writes():
    src = (ROOT / "scripts" / "daytrade_order.py").read_text(encoding="utf-8")
    assert not DAILY_OWN.search(src.replace("results/daytrade", ""))
    assert not [m for m in imports_of(ROOT / "scripts" / "daytrade_order.py")
                for d in DAILY_MODULES if m == d or m.startswith(d + ".")]
