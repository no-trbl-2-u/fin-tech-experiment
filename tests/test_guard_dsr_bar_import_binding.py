"""Guard for footgun dsr-bar-import-binding: `bar_sim.DSR_BAR` (and `paired_measure.DSR_BAR`) are copies bound at import,
so a process that patches `loop_decision.DSR_BAR` leaves the copy on the old bar while the real function follows it.

The guard has three parts, all with made-up inputs and no file, network or broker:
1. `binding_problems` names every copy of the bar that is not the real module's value, or that bar_sim reads from a
   literal instead of `ld.DSR_BAR`. It is run on the real modules (must be empty) and on a patched copy (must not be).
2. A lint of scripts/bar_sim.py: no numeric literal equal to the bar, `DSR_BAR = ld.DSR_BAR` is its only binding.
3. The copy's functions follow an explicit `bar=`, which is the way round the trap the footgun names.
"""
import ast
import sys
import types
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bar_sim as bs  # noqa: E402
import loop_decision as ld  # noqa: E402
import paired_measure as pm  # noqa: E402


def binding_problems(real, copies):
    """What is wrong with the copies of `real.DSR_BAR`: each (name, module) whose DSR_BAR is not the real value."""
    return [f"{name}.DSR_BAR is {mod.DSR_BAR!r}, the real bar is {real.DSR_BAR!r}" for name, mod in copies.items()
            if mod.DSR_BAR != real.DSR_BAR]


def bar_literals(path, bar):
    """Line numbers of a numeric literal equal to `bar` in a source file (a copy typed in by hand)."""
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    return [n.lineno for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, float) and n.value == bar]


def test_copies_of_the_bar_equal_the_real_bar():
    assert binding_problems(ld, {"bar_sim": bs, "paired_measure": pm}) == []


def test_the_check_fails_when_the_real_bar_is_patched():
    """The trap itself, on a stand-in module (the real one is never patched): patch the real bar, the copy is stale."""
    real = types.SimpleNamespace(DSR_BAR=ld.DSR_BAR)
    copy = types.SimpleNamespace(DSR_BAR=real.DSR_BAR)          # bound at import, as bar_sim's is
    real.DSR_BAR = 0.99                                         # a process patches the real one
    problems = binding_problems(real, {"copy": copy})
    assert len(problems) == 1 and "copy.DSR_BAR" in problems[0]


def test_bar_sim_takes_the_bar_from_the_real_module_not_a_literal():
    assert bar_literals(ROOT / "scripts" / "bar_sim.py", ld.DSR_BAR) == []
    tree = ast.parse((ROOT / "scripts" / "bar_sim.py").read_text(encoding="utf-8"))
    binds = [n for n in tree.body if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "DSR_BAR" for t in n.targets)]
    assert len(binds) == 1 and ast.unparse(binds[0].value) == "ld.DSR_BAR"


def test_the_lint_catches_a_typed_in_bar(tmp_path):
    broken = tmp_path / "bar_sim_copy.py"
    broken.write_text("import loop_decision as ld\nDSR_BAR = 0.95\n", encoding="utf-8")
    assert bar_literals(broken, 0.95) == [2]


def test_an_explicit_bar_is_followed_whatever_the_copy_holds():
    """Pass `bar=` and the copy no longer depends on the import-time value: a bar of 0 passes more than the real one."""
    eq = bs.gen_equity(bs.rng_for("guard-dsr-bar"), 6, [4.0, 8.0], 0.5, 130)
    strict = bs.vec_pass(eq, [168], bar=0.999999)[168]
    loose = bs.vec_pass(eq, [168], bar=0.5)[168]
    assert loose.sum() > strict.sum()
    assert np.array_equal(bs.vec_pass(eq, [168])[168], bs.vec_pass(eq, [168], bar=ld.DSR_BAR)[168])
