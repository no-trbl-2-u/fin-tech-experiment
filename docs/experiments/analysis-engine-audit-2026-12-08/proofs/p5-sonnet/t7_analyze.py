import sys, math, random
sys.path.insert(0, "scripts"); sys.path.insert(0, ".")
from common import *
import analyze_checkin as ac
from engine import grid, metrics
dates = list(weekdays(date(2016,1,4), date(2024,12,2)))
rnd = random.Random(2)
spy = [1.0]; strat=[1.0]
for i,d in enumerate(dates[1:]):
    # SPY: a crash in 2022 (deep drawdown), otherwise calm
    r = rnd.gauss(0.0004,0.006) if d.year<2022 else rnd.gauss(-0.002,0.006)
    spy.append(spy[-1]*(1+r))
    # strat: whipsaw +-2.5%, positive drift, small drawdown
    s = 0.0035 + (0.025 if i%2==0 else -0.025)
    strat.append(strat[-1]*(1+s))
r = ac.part1(dates, strat, ["QQQ"]*len(dates), spy, [x*1.0 for x in spy])
loo = r["leave_one_year_out"][-1]
print("LOO", loo["year_replaced_by_spy"], "gate_pass", loo["gate_pass"], "ret_ok", loo["return_ok"], "dd_ratio", round(loo["dd_ratio"],3))
sr = ac.rets(strat); br = ac.rets(spy)
cv_s = metrics.cvar(sr) if hasattr(metrics,"cvar") else None
cv_b = metrics.cvar(br)
print("strategy CVaR95", cv_s, "SPY CVaR95", cv_b, "ratio", cv_s/cv_b, "-> 3-limb verdict:", grid.verdict({"total_return":loo["total_return"],"max_drawdown":loo["max_drawdown"],"cvar95":cv_s},{"total_return":r["totals"]["spy"],"max_drawdown":r["totals"]["spy_max_dd"],"cvar95":cv_b})["gate_pass"])
