"""Guard for footgun cluster-pin-needs-multi-member-pairs: the average link of `trials.clusters`.

A cluster test of three singletons cannot tell a wrong member-count product or a wrong sum/divide, since both
factors are 1. The pins in tests/test_trials.py cluster two pairs and a pair with a third. This file rewrites
`clusters` in memory with each of those faults, shows a three-singleton test passes the product and divide
faults (the trap), and fails if the pins do not catch each. Made-up return series, no network."""
import inspect
import textwrap

import pytest

import test_trials as tt
from engine import trials

PINS = ["test_mu_u_clusters_of_two_near_identical_pairs_are_the_two_pairs",
        "test_mu_u_clusters_of_a_pair_and_a_third_correlated_at_one_half"]
LINK = "/ (len(groups[x]) * len(groups[y]))"
FAULTS = {"member product read as a quotient": (LINK, "/ (len(groups[x]) / len(groups[y]))"),
          "member product read as a sum": (LINK, "/ (len(groups[x]) + len(groups[y]))"),
          "divide read as a multiply": (LINK, "* (len(groups[x]) * len(groups[y]))")}


def _faulty(old, new):
    src = textwrap.dedent(inspect.getsource(trials.clusters))
    assert old in src, f"`clusters` no longer contains {old!r}: update the guard"
    ns = dict(vars(trials))
    exec(compile(src.replace(old, new), "<clusters-with-a-fault>", "exec"), ns)
    return ns["clusters"]


def _three_singletons():
    a, _ = tt._mu_u_ab()
    s = [tt._mu_u_series(a), tt._mu_u_series([2 * v for v in a]), tt._mu_u_series([3 * v for v in a])]
    got = trials.clusters(s)
    assert [sorted(g) for g in got] == [[0, 1, 2]]                 # three singletons, all at correlation 1


def test_the_pins_exist_and_pass_on_the_real_clusters():
    for name in PINS:
        fn = getattr(tt, name, None)
        assert callable(fn), f"{name} is gone from tests/test_trials.py: the cluster pin is unguarded"
        fn()
    _three_singletons()


@pytest.mark.parametrize("label", ["member product read as a quotient", "divide read as a multiply"])
def test_a_three_singleton_test_cannot_see_the_trap(monkeypatch, label):
    monkeypatch.setattr(trials, "clusters", _faulty(*FAULTS[label]))
    _three_singletons()                                            # passes on the broken copy: that is the trap


@pytest.mark.parametrize("label", sorted(FAULTS))
def test_a_pin_fails_on_each_fault(monkeypatch, label):
    monkeypatch.setattr(trials, "clusters", _faulty(*FAULTS[label]))
    caught = 0
    for name in PINS:
        try:
            getattr(tt, name)()
        except AssertionError:
            caught += 1
    assert caught, f"no cluster pin caught the fault `{label}`: test two pairs with a cross link under the cut"
