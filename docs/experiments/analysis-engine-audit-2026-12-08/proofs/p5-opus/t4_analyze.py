"""analyze_checkin.part1: leave-one-year-out 'gate_pass' vs the ADR-0035 three-limb gate."""
import sys
from datetime import date, timedelta
sys.path.insert(0, "scripts")
import analyze_checkin as ac
from engine import grid, metrics
d, dates = date(2019, 1, 2), []
while len(dates) < 520:
    if d.weekday() < 5: dates.append(d)
    d += timedelta(days=1)
spy, eq = [100.0], [100.0]
for i in range(1, len(dates)):
    r = -0.035 if 200 <= i < 210 else 0.0012          # one crash, otherwise calm
    spy.append(spy[-1] * (1 + r))
    eq.append(eq[-1] * (1 + (-0.02 if i % 2 else 0.0215)))  # many -2% days, tiny drawdown
hold = ["QQQ"] * len(dates)
p1 = ac.part1(dates, eq, hold, spy, spy)
sr, br = ac.rets(eq), ac.rets(spy)
cv, bcv = metrics.cvar(sr), metrics.cvar(br)
full = grid.verdict({"total_return": eq[-1]/eq[0]-1, "max_drawdown": ac.max_dd(eq), "cvar95": cv},
                    {"total_return": spy[-1]/spy[0]-1, "max_drawdown": ac.max_dd(spy), "cvar95": bcv})
print("full window: ret %.3f vs SPY %.3f, dd_ratio %.3f, cvar_ratio %.3f -> grid.verdict gate_pass %s" % (
      eq[-1]/eq[0]-1, spy[-1]/spy[0]-1, full["dd_ratio"], full["cvar_ratio"], full["gate_pass"]))
for x in p1["leave_one_year_out"]:
    print("LOO year", x["year_replaced_by_spy"], "analyze_checkin gate_pass", x["gate_pass"], "dd_ratio %.3f" % x["dd_ratio"])
