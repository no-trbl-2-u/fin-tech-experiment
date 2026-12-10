"""Guard for footgun power-falls-with-edge-n168: at N=168 the bar's power peaks and then FALLS as the edge grows,
because a bigger edge widens the spread of Sharpes that sets the luck bar. A low power at N=168 is SIM-B and a Q-bar
matter, not a harness fault.

Made-up seeded curves through the vectorised copy (no file, network or broker). The test pins the shape: at N=168 a
large edge passes less often than a moderate one, while at N=2 (no luck deflation to speak of) the large edge passes
more often. If the first part fails, the bar's luck limb changed: re-read the audit before calling it a harness bug.
The N=2 control is the rule as a check: a power drop with edge that N=2 does not show is the bar, not the harness.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bar_sim as bs  # noqa: E402

PATHS = 120
POINTS = 251
LOOK = 250
INC = 0.7


def power(edge, big_n):
    """Share of paths on which the bar has passed by session LOOK: incumbent Sharpe INC, one candidate at INC + edge."""
    eq = bs.gen_equity(bs.rng_for("guard-power-n168"), PATHS, [INC, INC + edge], 0.5, POINTS)
    return bs.rates_of(eq, big_n, looks=(LOOK,))["change"][LOOK]


def test_power_at_n168_falls_as_the_edge_grows():
    mid, big = power(2.0, 168), power(8.0, 168)
    assert mid > 0.10, "a moderate edge must pass sometimes at N=168 or the shape below says nothing"
    assert big < mid / 4, (mid, big)


def test_the_fall_is_the_luck_bar_not_the_harness():
    """The control: at N=2 the same two edges rise, so the harness finds the bigger edge and the fall is the N=168 bar."""
    mid, big = power(2.0, 2), power(8.0, 2)
    assert big > mid
