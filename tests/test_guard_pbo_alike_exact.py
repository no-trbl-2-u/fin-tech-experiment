"""Guard for the footgun `pbo-alike-exact-equality` (plan 99.3, A3).

engine/overfit.py calls rules "alike" only when their out-of-sample Sharpes are exactly equal (`==`). Two rules
that differ in the last float bit are not alike and still get a PBO number. The rule: do not widen the test to a
tolerance without an ADR. This pins both sides with made-up data, and proves the pin fails on a copy of the
module whose alike test has a tolerance (built in memory from the real source, never written back).
"""
import random
import types
from pathlib import Path

from engine import overfit

SRC = Path(overfit.__file__).read_text(encoding="utf-8")
EXACT = "alike = alike and all(v == sout[0] for v in sout)"


def alike_behaviour(mod):
    """(identical rules give no PBO number, near-clone rules still give one) for an overfit module."""
    rnd = random.Random(7)
    a = [rnd.gauss(0.001, 0.01) for _ in range(100)]
    near = list(a)
    near[50] += 1e-13                                # a difference far below any sane tolerance
    same = mod.pbo_of([a, list(a)])
    close = mod.pbo_of([a, near])
    return same is not None and same["pbo"] is None, close is not None and close["pbo"] is not None


def module_from(src):
    m = types.ModuleType("overfit_copy")
    exec(compile(src, "overfit_copy.py", "exec"), m.__dict__)
    return m


def test_identical_rules_are_alike_and_near_clones_are_not():
    assert alike_behaviour(overfit) == (True, True)


def test_the_alike_test_is_still_an_exact_equality():
    assert EXACT in SRC, "engine/overfit.py: the alike test must stay `==` on the out-of-sample Sharpes (ADR to widen)"


def test_the_pin_fails_on_a_copy_with_a_tolerance():
    assert EXACT in SRC
    loose = SRC.replace(EXACT, "alike = alike and all(abs(v - sout[0]) < 1e-9 for v in sout)")
    assert loose != SRC
    assert alike_behaviour(module_from(loose)) != (True, True)
