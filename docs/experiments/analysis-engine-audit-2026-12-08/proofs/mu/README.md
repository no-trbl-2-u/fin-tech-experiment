# Mutation test of the suite (section MU)

1. Make a work folder outside the checkout and put `mutator.py`, `classify.py` and `baseline.json` in it.
2. Copy `engine/`, `scripts/`, `tests/`, `config/` and the fixtures the tests read (`results/`, `docs/specs`, `docs/adr`, `CHARTER.md`, `.claude/`) into `repo/` beside them; the script only ever edits copies (`repo_w0` to `repo_w2`).
3. Run `python3 mutator.py enumerate`, then `python3 mutator.py run --workers 3` (about an hour; resumable through `results.json`; `--only engine/overfit.py` for one module).
4. `classify.py` holds the hand reading of each survivor (a harmless, b real gap, severity 1 to 5); `REPORT.md` is the run's own report and `survivors.json` the 202 survivors.
5. Not in `run_all.sh`. Seed 20261208; line numbers are those of the original files.
