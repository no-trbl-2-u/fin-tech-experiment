from engine import trials
def gdoc(exp, end, tr):
    return {"meta": {"experiment": exp}, "results": [{"combo": {"symbol": "QQQ", "strategy": "trend", "months": 10, "cost_multiplier": 1},
            "metrics": {"start": "2016-01-04", "end": end, "total_return": tr}}]}
a = trials.from_grid(gdoc("0011", "2022-12-01", 1.1), recorded="2026-12-08")
b = trials.from_grid(gdoc("0011", "2024-12-02", 2.0), recorded="2026-12-08")
print("same experiment, same combo+start, different end (different evaluation): new lines =", len(trials.new_lines([], a + b)), "expected 2")
c = trials.from_grid({"results": gdoc(None, "2022-12-01", 1.0)["results"]}, recorded="2026-12-08")
d = trials.from_grid({"results": gdoc(None, "2024-12-02", 1.5)["results"]}, recorded="2026-12-08")
print("grid without meta.experiment, two runs: new lines =", len(trials.new_lines([], c + d)), "expected 2")
# real stored results, keys and windows only (no metrics printed)
ls = trials.from_results_dir("results", recorded="2026-12-08")
ids = {}
for x in ls:
    ids.setdefault(trials.identity(x), []).append((x["run"], x["window"]["end"]))
coll = {k: v for k, v in ids.items() if len(v) > 1}
print("stored result lines:", len(ls), "unique identities:", len(ids), "collisions:", len(coll))
for k, v in list(coll.items())[:5]: print("  ", k[:120], v)
print("backtest keys:", [(x["run"], x["key"]) for x in ls if x["source"] == "backtest"])
print(trials.counts(trials.new_lines([], ls)))
