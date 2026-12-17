"""Plan 41, chunk 41.1: the cockpit limits script is a named read-only reader of two day-trading configs.

The owner (2026-12-14, round 17 question 27, plan 41, ADR-0066) let scripts/cockpit_limits.py be named as an exception,
beside the weekly readers of plan 38, in tests/test_daytrade_isolation.py (COCKPIT_READER) and
tests/test_crypto_trade_isolation.py (COCKPIT_READER), on one condition: a test fails if the script imports anything but
the config loaders or writes anywhere but cockpit/public/limits.json. This is that test. It parses the source (ast); it
does not trust the comments. A planted bad source is shown to fail it.
"""
import ast
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "cockpit_limits.py"
COMMITTED = ROOT / "cockpit" / "public" / "limits.json"

# Every module the script imports, exactly. A new import fails the guard until this list is changed on purpose.
# The three pot packages (stock, crypto, options spread) appear only as their config module; engine.governor and
# engine.slice are the account limits and the daily ETF slice's two constants.
ALLOWED_IMPORTS = {"argparse", "dataclasses", "json", "sys", "datetime", "decimal", "pathlib",
                   "engine.governor", "engine.slice", "engine.cryptotrade.config", "engine.daytrade.config",
                   "engine.spreadtrade.config"}
BANNED_ROOTS = {"requests", "urllib", "urllib3", "http", "socket", "ssl", "alpaca", "httpx", "aiohttp", "subprocess",
                "shutil", "os"}
BANNED_ENGINE = {"engine.alpaca_adapter", "engine.broker", "engine.ledger", "engine.ledger_branch", "engine.safety",
                 "engine.dt_filter", "engine.paper_rules", "engine.trials"}
RESULT_PATH = re.compile(r"results|ledger|\.jsonl|\.csv|data[/\\]|log[/\\]|paper-", re.IGNORECASE)
WRITE_CALLS = {"write_text", "write_bytes", "mkdir", "touch", "unlink", "rename", "replace", "rmdir", "symlink_to",
               "write", "writelines", "dump", "copy", "copyfile", "move", "remove", "makedirs", "system", "Popen",
               "run", "urlopen", "append"}


def imported(tree):
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            if n.module == "engine":
                out |= {f"engine.{a.name}" for a in n.names}
            elif n.module:
                out |= {f"{n.module}.{a.name}" for a in n.names} if n.module in ("engine.daytrade", "engine.cryptotrade",
                                                                                 "engine.spreadtrade") else {n.module}
    return out


def _segments(node):
    """The string pieces of a `ROOT / "a" / "b"` expression, in order (non-string pieces are dropped)."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        return _segments(node.left) + _segments(node.right)
    return [node.value] if isinstance(node, ast.Constant) and isinstance(node.value, str) else []


def violations(source):
    """Everything in `source` the exception does not allow; an empty list means the script stays inside it."""
    tree = ast.parse(source)
    bad = []
    mods = imported(tree)
    for m in sorted(mods - ALLOWED_IMPORTS):
        bad.append(f"import not allowed: {m}")
    for m in sorted(mods):
        if m.split(".")[0] in BANNED_ROOTS or m in BANNED_ENGINE:
            bad.append(f"broker, network or writer module: {m}")
        if re.match(r"(scripts\.)?(daytrade|crypto|spread)_\w+", m) or (
                m.startswith(("engine.daytrade.", "engine.cryptotrade.", "engine.spreadtrade."))
                and m not in ("engine.daytrade.config", "engine.cryptotrade.config", "engine.spreadtrade.config")):
            bad.append(f"pot module beyond its config: {m}")
    # the output path: one constant, cockpit/public/limits.json, and the only write goes to it
    outs = [n for n in tree.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "OUT"
                                                                      for t in n.targets)]
    if len(outs) != 1 or _segments(outs[0].value) != ["cockpit", "public", "limits.json"]:
        bad.append("OUT is not assigned once to ROOT / cockpit / public / limits.json")
    main = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main"), None)
    out_vars, default_ok = set(), False
    if main is not None:
        for n in ast.walk(main):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "add_argument" \
                    and n.args and isinstance(n.args[0], ast.Constant) and n.args[0].value == "--out":
                d = [k.value for k in n.keywords if k.arg == "default"]
                default_ok = bool(d) and ast.dump(d[0]) == ast.dump(ast.parse("str(OUT)").body[0].value)
            if isinstance(n, ast.Assign):
                # out = Path(args.out): the one variable a write may go through
                for t in ast.walk(n.targets[0]):
                    if isinstance(t, ast.Name) and "Path(args.out)" in ast.unparse(n.value):
                        out_vars.add(t.id)
    if not default_ok:
        bad.append("--out does not default to str(OUT)")
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        called = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
        if called == "open":
            mode = n.args[1].value if len(n.args) > 1 and isinstance(n.args[1], ast.Constant) else "r"
            for k in n.keywords:
                if k.arg == "mode" and isinstance(k.value, ast.Constant):
                    mode = k.value.value
            bad.append(f"open() at line {n.lineno}") if set(str(mode)) - set("rbt") else None
        elif called == "read_text" or called == "exists":
            continue
        elif called in WRITE_CALLS:
            target = ast.unparse(f.value) if isinstance(f, ast.Attribute) else ""
            ok = (called == "write_text" and target in out_vars) or (called == "mkdir" and target in
                                                                      {f"{v}.parent" for v in out_vars})
            if not ok:
                bad.append(f"write call {called} on {target or '?'} at line {n.lineno}")
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and RESULT_PATH.search(n.value):
            bad.append(f"string names a results or ledger path: {n.value!r}")
    return bad


def test_the_script_stays_inside_its_exception():
    source = SCRIPT.read_text(encoding="utf-8")
    assert violations(source) == []
    assert imported(ast.parse(source)) == ALLOWED_IMPORTS


def test_it_reads_the_three_pots_only_through_their_config_modules():
    mods = imported(ast.parse(SCRIPT.read_text(encoding="utf-8")))
    assert {m for m in mods if m.startswith(("engine.daytrade", "engine.cryptotrade", "engine.spreadtrade"))} == {
        "engine.daytrade.config", "engine.cryptotrade.config", "engine.spreadtrade.config"}


def test_the_guard_goes_red_on_planted_bad_sources():
    source = SCRIPT.read_text(encoding="utf-8")
    plants = {
        "pot import": "import engine.daytrade.pot\n",
        "pot import, from form": "from engine.cryptotrade import pot\n",
        "from engine import daytrade": "from engine import daytrade\n",
        "options pot import": "import engine.spreadtrade.pot\n",
        "options pot, from form": "from engine.spreadtrade import pot, decision\n",
        "options order script": "import scripts.spread_order\n",
        "order script": "import scripts.daytrade_order\n",
        "crypto script": "from scripts import crypto_ledger\nimport crypto_order\n",
        "broker": "from engine import alpaca_adapter\n",
        "network": "import requests\nimport urllib.request\nimport socket\n",
        "an unlisted engine module": "from engine import ledger\n",
        "second write target": '\nPath("results/x.json").write_text("x")\n',
        "write mode open": '\nopen("other.txt", "w").close()\n',
        "ledger path": '\nP = "data/daytrade/ledger.jsonl"\n',
        "second write through out": '\nPath("a.json").write_bytes(b"")\n',
    }
    for name, plant in plants.items():
        assert violations(source + "\n" + plant), name
    # an output constant pointed elsewhere
    assert violations(source.replace('"limits.json"', '"other.json"'))
    # a retargeted --out default
    assert violations(source.replace("default=str(OUT)", 'default="x.json"'))
    # the clean source is the control
    assert violations(source) == []


def test_a_run_writes_only_the_named_file_and_matches_the_committed_one(tmp_path):
    before = COMMITTED.read_bytes()
    out = tmp_path / "limits.json"
    r = subprocess.run([sys.executable, str(SCRIPT), "--out", str(out)], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr
    assert out.read_bytes() == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["limits.json"]
    assert COMMITTED.read_bytes() == before
