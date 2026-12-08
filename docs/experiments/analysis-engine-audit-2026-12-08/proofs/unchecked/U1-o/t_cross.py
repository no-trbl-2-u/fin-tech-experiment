import json, subprocess, sys
r = {"strategy": "buyhold", "symbol": "QQQ", "capital": 2000, "fractional": False, "start": "2020-01-02",
     "end": "2021-06-30", "costs_used": {"half_spread_bps": 50, "slippage_bps": 50, "commission_usd": 5},
     "metrics": {"strategy": {"cagr": 0.129, "max_drawdown": 0.337}}}
p = __import__("os").path.join(__import__("tempfile").mkdtemp(), "ours.json"); json.dump(r, open(p, "w"))
out = subprocess.run([sys.executable, "/home/user/fin-tech-experiment/scripts/crosscheck_gap.py", "--ours", p,
                      "--qc-return", "12.9", "--qc-drawdown", "33.7"], capture_output=True, text=True)
print(out.returncode, out.stdout.strip().splitlines()[-1])
