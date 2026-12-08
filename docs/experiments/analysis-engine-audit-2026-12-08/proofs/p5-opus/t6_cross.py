import sys
sys.path.insert(0, "scripts")
import crosscheck_gap as cg
lim = {"max_return_gap_pts": 1.0, "max_drawdown_gap_pts": 3.0}
def ours(cagr, dd, start="2016-01-04", end="2024-11-29"):
    return cg.ours_from_result({"start": start, "end": end, "metrics": {"strategy": {"cagr": cagr, "max_drawdown": dd}}})
bad = 0
for c in range(500, 2000):        # our cagr 5.00%..19.99%, QC exactly 1.00 point lower, typed to 2 dp
    o = ours(c / 10000, 0.30)
    q = cg.qc_from_numbers(f"{(c - 100) / 100:.2f}", "30.00")
    v = cg.check(o, q, lim)
    if v["verdict"] == "BLOCK": bad += 1; ex = (c, v["return_gap_pts"])
print("gap exactly 1.00 pt typed: BLOCK in", bad, "of 1500 cases; e.g.", ex)
bad = 0
for c in range(500, 2000):
    v = cg.check(ours(0.10, c / 10000), cg.qc_from_numbers("10.00", f"{(c + 300) / 100:.2f}"), lim)
    if v["verdict"] == "BLOCK": bad += 1; ex = (c, v["drawdown_gap_pts"])
print("drop gap exactly 3.00 pts: BLOCK in", bad, "of 1500; e.g.", ex)
print("ours window 2016-2020 accepted vs a QC run of any window:", ours(0.12, 0.2, end="2020-12-31"))
print("negative QC drawdown:", cg.qc_from_numbers("12.877%", "-33.7%"))
print("holdout result refused:", end=" ")
try: ours(0.1, 0.2, end="2025-01-02")
except cg.CrosscheckError as e: print(e)
