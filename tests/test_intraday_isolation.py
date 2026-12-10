"""Spec 29, chunk 29.9 (A15, ADR-0047): the daily path reads nothing of the intraday work.

Static reading of the daily-path files and every workflow (no intraday path, no `engine.intraday` import),
and of every module under `engine/intraday/` (no order path; writes only under data/intraday and
results/intraday), plus a run test of the writers. The module list is a glob taken at test time, so a new
module (e.g. score.py) is covered when it lands; each list is asserted non-empty so a rename cannot make
a test vacuous.
"""
import ast
import glob
import os
import re
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

# Contracts, "Isolation": forward simulation, loop scripts, scorecard (loop_scorecard), dashboards,
# paper run, the bar (evidence bar, ADR-0036: engine/paper_rules.py, engine/trials.py, the bar scripts),
# and every workflow.
DAILY_GLOBS = (
    "scripts/loop_*.py",
    "scripts/forward_sim.py",
    "scripts/build_dashboard.py",
    "scripts/daily_paper_run.py",
    "scripts/bar_sim.py",
    "scripts/bar_watch.py",
    "engine/paper_rules.py",
    "engine/trials.py",
    "engine/loop_log.py",
    ".github/workflows/*.yml",
)
# Must appear in the resolved list: a rename or delete fails loudly instead of shrinking the scan.
DAILY_MUST_HAVE = ("scripts/loop_scorecard.py", "scripts/loop_decision.py", "scripts/forward_sim.py",
                   "scripts/build_dashboard.py", "scripts/daily_paper_run.py", "engine/paper_rules.py",
                   ".github/workflows/daily-sim.yml", ".github/workflows/paper-run.yml")

INTRADAY_PATHS = re.compile(r"(?:data|results)\s*[/\\]\s*intraday|intraday_costs\.yaml|engine[./]intraday"
                            r"|from\s+engine\s+import\s+[^\n]*\bintraday\b|[\"']intraday[\"']")

# Order paths (Contracts: alpaca_adapter, ledger_branch) plus the script that places paper orders.
# engine/governor.py is allowed: it sizes and refuses, it places nothing. engine/broker.py is the Broker
# interface and the simulated fills engine/intraday/sim.py uses; it is not an order path.
ORDER_MODULES = ("engine.alpaca_adapter", "engine.ledger_branch", "scripts.daily_paper_run", "daily_paper_run")
ORDER_CALLS = ("submit_order", "cancel_order", "cancel_orders", "replace_order", "close_position",
               "close_all_positions", "MarketOrderRequest", "LimitOrderRequest", "StopOrderRequest",
               "StopLimitOrderRequest", "TrailingStopOrderRequest", "exercise_options")

ALLOWED_FOLDERS = (("data", "intraday"), ("results", "intraday"))
WRITE_CALLS = {"write_text", "write_bytes", "to_csv", "to_json", "mkdir", "touch", "rename", "replace",
               "unlink", "rmtree", "copy", "copyfile", "move", "dump", "_write_pair", "write_bars"}
FORBIDDEN_TARGET_PARTS = {"log", "docs", "plan", "config", "scripts", "engine", "tests", "research",
                          "findings-dump", ".github", "trials.jsonl", "limits.yaml"}


def resolve(globs):
    out = []
    for g in globs:
        out += [Path(p) for p in sorted(glob.glob(str(ROOT / g)))]
    return out


def daily_files():
    files = resolve(DAILY_GLOBS)
    rel = {p.relative_to(ROOT).as_posix() for p in files}
    missing = [m for m in DAILY_MUST_HAVE if m not in rel]
    assert not missing, f"daily-path files not found (renamed?): {missing}"
    assert len(files) >= len(DAILY_MUST_HAVE)
    return files


def intraday_modules():
    mods = [p for p in resolve(("engine/intraday/*.py",))]
    assert {p.name for p in mods} >= {"clock.py", "sim.py", "intake.py", "universe.py", "attempts.py", "scan.py"}
    return mods


def intraday_mentions(text):
    """Every line of `text` that names an intraday path, folder, cost file or import: [(line number, line)]."""
    return [(n, line.strip()) for n, line in enumerate(text.splitlines(), 1) if INTRADAY_PATHS.search(line)]


def imported_modules(text):
    """Dotted names imported by a Python source (`import a.b`, `from a import b` -> a, a.b)."""
    names = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = ("." * node.level) + (node.module or "")
            names.add(base)
            names |= {f"{base}.{a.name}" for a in node.names}
    return names


def daily_violations(text, is_python):
    out = [f"line {n}: {s}" for n, s in intraday_mentions(text)]
    if is_python:
        out += [f"import {m}" for m in sorted(imported_modules(text))
                if m.split(".")[:2] == ["engine", "intraday"] or m.split(".")[0] == "intraday"
                or m in ("engine.intraday", ".intraday")]
    return out


# ---- fails first: the helper catches a plant in a copy of a daily-path file ----

def test_a_planted_mention_in_a_copy_of_a_daily_file_is_caught(tmp_path):
    src = ROOT / "scripts" / "loop_scorecard.py"
    clean = tmp_path / "clean.py"
    shutil.copy(src, clean)
    assert daily_violations(clean.read_text(encoding="utf-8"), True) == []
    for plant in ('P = "results/intraday/attempts.jsonl"\n', 'P = "data/intraday/x.csv"\n',
                  'C = "config/intraday_costs.yaml"\n', "from engine.intraday import sim\n",
                  "import engine.intraday.scan\n", "from engine import intraday\n"):
        bad = tmp_path / "bad.py"
        bad.write_text(clean.read_text(encoding="utf-8") + "\n" + plant, encoding="utf-8")
        assert daily_violations(bad.read_text(encoding="utf-8"), True), plant
    wf = tmp_path / "w.yml"
    wf.write_text("steps:\n  - run: ls results/intraday\n", encoding="utf-8")
    assert daily_violations(wf.read_text(encoding="utf-8"), False)


def test_a_planted_order_import_and_foreign_write_in_an_intraday_module_are_caught():
    assert order_violations("from engine import alpaca_adapter\n")
    assert order_violations("import engine.ledger_branch\n")
    assert order_violations("client.submit_order(x)\n")
    assert write_violations('from pathlib import Path\nPath("log/trials.jsonl").write_text("x")\n')
    assert write_violations('open("docs/x.md", "w")\n')
    assert not write_violations('open(os.path.join("results", "intraday", "a"), "w")\n')


# ---- the real tree ----

@pytest.mark.parametrize("path", daily_files(), ids=lambda p: p.relative_to(ROOT).as_posix())
def test_daily_path_file_reads_nothing_of_the_intraday_work(path):
    text = path.read_text(encoding="utf-8")
    assert daily_violations(text, path.suffix == ".py") == []


def test_the_daily_path_list_is_not_vacuous():
    files = daily_files()
    assert any(p.suffix == ".yml" for p in files) and any(p.suffix == ".py" for p in files)
    assert len(resolve((".github/workflows/*.yml",))) >= 5


def order_violations(text):
    out = [m for m in sorted(imported_modules(text)) if any(m == o or m.startswith(o + ".") for o in ORDER_MODULES)]
    out += [c for c in ORDER_CALLS if re.search(r"\b" + c + r"\b", text)]
    return out


def _str_parts(node):
    """String constants anywhere in a call's arguments, split on path separators."""
    parts = []
    for sub in ast.walk(node):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            parts += [p for p in re.split(r"[/\\]", sub.value) if p]
    return parts


def write_violations(text):
    """A write (open for w/a/x, Path.write_*, to_csv, mkdir ...) whose arguments name a folder that is not
    one of the two intraday folders, or a file such as log/trials.jsonl or config/limits.yaml."""
    out = []
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        name = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
        writes = name in WRITE_CALLS
        if name == "open" and len(node.args) > 1:
            mode = node.args[1]
            writes = isinstance(mode, ast.Constant) and any(c in str(mode.value) for c in "wax+")
        if writes:
            bad = [p for p in _str_parts(node) if p in FORBIDDEN_TARGET_PARTS]
            if bad:
                out.append(f"line {node.lineno}: {name} names {bad}")
    # any string constant naming a protected file at all, in a module that writes
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and len(node.value) < 80:
            if re.search(r"(^|[/\\])(trials\.jsonl|limits\.yaml)$", node.value):
                out.append(f"line {node.lineno}: names {node.value}")
    return out


@pytest.mark.parametrize("path", intraday_modules(), ids=lambda p: p.name)
def test_intraday_module_imports_no_order_path(path):
    text = path.read_text(encoding="utf-8")
    assert order_violations(text) == []


@pytest.mark.parametrize("path", intraday_modules(), ids=lambda p: p.name)
def test_intraday_module_writes_only_its_two_folders(path):
    assert write_violations(path.read_text(encoding="utf-8")) == []


def test_the_governor_is_allowed_and_no_order_module_is_among_intraday_imports():
    seen = set()
    for p in intraday_modules():
        seen |= imported_modules(p.read_text(encoding="utf-8"))
    assert "engine.governor" in seen or "engine.governor" in {f"engine.{m}" for m in seen}   # allowed: sizing, not an order path
    assert not any(m.startswith(o) for m in seen for o in ("engine.alpaca_adapter", "engine.ledger_branch"))


def test_every_intraday_module_imports_cleanly():
    import importlib
    for p in intraday_modules():
        importlib.import_module(f"engine.intraday.{p.stem}")


# ---- run test: the writers put files only under the two folders ----

def _tree(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))


def test_the_writers_create_only_the_two_folders(tmp_path, monkeypatch):
    from datetime import date

    from engine.intraday import intake, universe
    from types import SimpleNamespace as NS

    monkeypatch.chdir(tmp_path)
    assets = [NS(symbol=s, exchange=NS(value="NASDAQ"), status=NS(value="active"), asset_class=NS(value="us_equity"))
              for s in ("AAPL", "MSFT", "IBM")]
    u = universe.build_universe(assets, date(2026, 12, 9))
    universe.write_universe(u, root=tmp_path)
    intake._write_manifest(intake.folder_of(tmp_path), {"probe": {"status": "test"}})
    files = [p for p in tmp_path.rglob("*") if p.is_file()]
    assert files
    for p in files:
        parts = p.relative_to(tmp_path).parts
        assert parts[:2] in ALLOWED_FOLDERS, parts
    assert {p.relative_to(tmp_path).parts[0] for p in tmp_path.iterdir()} <= {"data", "results"}
