"""Guard for footgun real-evidence-cache: `bar_sim.real_evidence` keeps a one-entry cache in a mutable default
argument, keyed on the array object, so it is not thread-safe and reusing an array after editing it in place reads
stale curves. The rule: build a new array per path.

The guard, with made-up curves only (no file, network or broker):
1. a lint over scripts/ and tests/: a function that calls `real_evidence(x, ...)` on a plain name must not write into
   `x` in place (item or slice assignment, augmented assignment, `.fill`, `.sort`, `np.copyto`);
2. a lint over scripts/bar_sim.py: no threads (processes are fine: each has its own cache);
3. behaviour pins: a fresh array always matches the real function; the stale read on an edited array is shown, so a
   later fix of the cache has to retire this footgun and this test with it.
"""
import ast
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bar_sim as bs  # noqa: E402
import loop_decision as ld  # noqa: E402

IN_PLACE_METHODS = {"fill", "sort", "put", "itemset", "resize", "partition"}


def _root_name(node):
    while isinstance(node, (ast.Subscript, ast.Attribute)):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


def in_place_after_real_evidence(source):
    """(function, name, line) for each plain name handed to real_evidence that the same function writes into."""
    out = []
    for fn in ast.walk(ast.parse(source)):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        used = {a.id for c in ast.walk(fn) if isinstance(c, ast.Call)
                and (getattr(c.func, "id", None) == "real_evidence" or getattr(c.func, "attr", None) == "real_evidence")
                for a in c.args[:1] if isinstance(a, ast.Name)}
        for n in ast.walk(fn):
            writes = []
            if isinstance(n, ast.Assign):
                writes = [t for t in n.targets if isinstance(t, ast.Subscript)]
            elif isinstance(n, (ast.AugAssign, ast.AnnAssign)) and isinstance(n.target, (ast.Subscript, ast.Name)):
                writes = [n.target]
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in IN_PLACE_METHODS:
                writes = [n.func.value]
            elif isinstance(n, ast.Call) and getattr(n.func, "attr", None) == "copyto" and n.args:
                writes = [n.args[0]]
            for w in writes:
                if _root_name(w) in used:
                    out.append((fn.name, _root_name(w), n.lineno))
    return out


def test_no_caller_edits_an_array_it_gave_real_evidence():
    hits = {}
    for folder in ("scripts", "tests"):
        for p in sorted((ROOT / folder).rglob("*.py")):
            if p.name == Path(__file__).name:
                continue
            found = in_place_after_real_evidence(p.read_text(encoding="utf-8"))
            if found:
                hits[str(p.relative_to(ROOT))] = found
    assert hits == {}, f"build a new array per path, never edit one real_evidence has seen: {hits}"


def test_the_lint_catches_an_in_place_edit():
    src = ("def f(eq):\n    a = eq[0]\n    x = real_evidence(a, 5, 1, 2)\n    a[3] = 0.0\n    y = bs.real_evidence(a, 5, 1, 2)\n"
           "def g(eq):\n    a = eq[0].copy()\n    real_evidence(a, 5, 1, 2)\n    b = a.copy()\n    b[3] = 1\n")
    assert in_place_after_real_evidence(src) == [("f", "a", 4)]
    assert in_place_after_real_evidence("def h(a):\n    a.fill(0)\n    real_evidence(a, 1, 1, 2)\n") == [("h", "a", 2)]


def test_bar_sim_starts_no_threads():
    tree = ast.parse((ROOT / "scripts" / "bar_sim.py").read_text(encoding="utf-8"))
    mods = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    mods |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert not ({"threading", "_thread"} & mods)
    assert "ThreadPool" not in (ROOT / "scripts" / "bar_sim.py").read_text(encoding="utf-8")


def _direct(path_eq, t, j, n):
    """The real function on a fresh read of the array, with no cache between."""
    _, curves = bs._curves(path_eq)
    return ld.evidence([], bs.INCUMBENT, bs.cand_rule(j - 1), bs.forward_doc(curves, t), {"n": n, "effective": n})


def _eq():
    return bs.gen_equity(bs.rng_for("guard-real-evidence-cache"), 2, [4.0, 8.0], 0.5, 130)


def test_a_new_array_per_path_matches_the_real_function():
    eq = _eq()
    for p in range(2):
        fresh = np.array(eq[p])                                   # a new object per path, as the rule says
        got = bs.real_evidence(fresh, 100, 1, 168)
        assert got["passed"] == _direct(fresh, 100, 1, 168)["passed"]
        assert got["limbs"]["deflated_sharpe"]["value"] == _direct(fresh, 100, 1, 168)["limbs"]["deflated_sharpe"]["value"]


def test_an_array_edited_in_place_reads_stale_curves():
    """The trap, on a throwaway array. If this fails the cache was fixed: mark the footgun retired and drop the test."""
    a = np.array(_eq()[0])
    before = bs.real_evidence(a, 100, 1, 168)["limbs"]["deflated_sharpe"]["value"]
    a[1, 40:] *= 0.5                                              # edit in place: same object, same id
    stale = bs.real_evidence(a, 100, 1, 168)["limbs"]["deflated_sharpe"]["value"]
    right = _direct(a, 100, 1, 168)["limbs"]["deflated_sharpe"]["value"]
    assert stale == before and stale != right
