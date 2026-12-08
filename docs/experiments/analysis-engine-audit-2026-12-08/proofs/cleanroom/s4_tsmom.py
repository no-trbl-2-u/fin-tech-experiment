"""S4: TSMOM has no rule text in any spec (strategies.md:131 names it only). Engine strategies.py:188-193 compares with
the close `months` month-ENDS earlier in the data; frozen sim used `months` CALENDAR months earlier (DualMomentum
rule 2) and cash when that month is missing. One missing month in the data changes the answer."""
from _common import *
from engine.strategies import TSMOM, Context
import calendar
bars, mb = [], []
px = {}
for i, (y, m) in enumerate([(2017, k) for k in range(1, 13)] + [(2018, 1), (2018, 2)]):
    if (y, m) == (2017, 6): continue                   # a month with no bar at all
    d = date(y, m, 20); c = 100 + (30 if (y, m) == (2017, 2) else i)    # Feb 2017 high
    bars.append(ebar(d, c, c)); mb.append(mine.Bar(d, c, c, c, c, 1))
ctx = Context(bars[-1].known_at, True, False)
print("engine", TSMOM("QQQ", 12).target_weights(bars, ctx), "| frozen sim", mine.TSMOM("QQQ", 12).target_weights(mb, mine.Ctx(True, False)))
