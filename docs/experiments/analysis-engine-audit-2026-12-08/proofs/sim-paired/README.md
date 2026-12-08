Section SIM2 of `../../../analysis-engine-audit-2026-12-08.md`: spec 21's paired test and spec 24's S3-A options, on synthetic returns only. The harness is `../sim-opus/common.py`, imported by path; `variants.py` holds the variants.

Run from the repo root with `PYTHONPATH=.`, as `python docs/experiments/analysis-engine-audit-2026-12-08/proofs/sim-paired/<script>`:

- `check.py` (about 7 s) writes `check.json`; `degenerate.py` (under 1 s) writes `degenerate.json`. Both are in `run_all.sh`.
- `sim2.py null` (97 s), `sim2.py power` (165 s), `sim2.py sweep` (35 s), then `robust2.py` (178 s): about 8 minutes on 4 cores. They write `sim2_*.json`, which are not kept here. Not in `run_all.sh`.
- `summarize.py` reads those and `../sim-opus/results.json` and writes `results.json` and `tables.txt`; `report_tables.py` writes the report's tables from `results.json` to `report_tables.txt` (not kept).

`validate.json` is the rerun of `../sim-opus/validate.py` made before the run (20,442 checks, 0 mismatches).
