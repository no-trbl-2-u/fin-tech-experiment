# Implementer B: bar design search (BD), designs B0 B1 B2 B4 B5 B7a B8 B9
Synthetic returns only; one process; numpy + stdlib only. Harness imported by path (gen_equity, fast_pass, first_day only).
Run from this folder: `python3 <script>`. Wall times on the shared machine (one process):
- `bdlib.py` library (statistics, Lan-DeMets boundary, designs). Boundaries cached as bound_m*_H*.json (about 1 s each).
- `size_check.py` boundary size on iid normal increments, 400k to 3M paths: 70 s -> size_check.json
- `checks.py` slow plain-Python versions vs vectorised (260 random cases per statistic, 528 design-path first-pass days): 10 s -> checks.json
- `run_null.py repro` (T=500, B0+B1, SIM seeds) 195 s -> stage_repro.json; comparison in repro_check.json
- `run_null.py main` (T=1000, all designs, 26 cells x 2000 paths) about 11 min -> stage_null.json
- `run_sweep.py` (K=1, T=1260, 78 cells x 2000 paths) about 8 min -> stage_sweep.json; `analyze_sweep.py` -> sweep_leads.json
- `run_gaming.py` 20 s -> stage_gaming.json;  `floor.py` -> stage_floor.json
- `run_power.py` (T=2520, 24 cells x 2000 paths) 9 min -> stage_power.json
- `run_robust.py` 105 s -> stage_robust.json;  `size_check2.py` (statistic-level size, limb 5 off, 40k paths) 70 s -> size_check2.json
- `tab_null.py`, `tab_power.py` write table1.md, table2.md; `merge.py` writes results.json (records: stage, measure, design, params, cell, horizon, metric, value).
Seeds: null 1001-1024 (SIM order), 8001, 8002; power 2000+k (SIM) / 2101-2104 (2.0 v 0.7, SIM2) / 2201-2204 (1.2 v 0.7, new); sweep 3000+k, 6000+k; gaming 9001; robust 7001-7010; size_check 424242, 31337; checks 777.
