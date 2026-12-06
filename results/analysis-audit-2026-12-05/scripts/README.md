# Audit scripts: a record, not a tool

These are the scripts the skeptic audit of 2026-12-05 ran, kept as evidence for `docs/experiments/analysis-audit-2026-12-05.md`. They are not meant to be run again.

- Every script hardcodes paths of the cloud session that ran it (`/home/user/fin-tech-experiment`, `/tmp/claude-0/...`). Those folders no longer exist.
- The scripts under `gate/`, `fills/` and `trials/` read price files from a scratch folder that had been cut at 2024-12-02 first (`fills/prep.sh` shows the cut; `gate/build.py` asserts it). `gate/regrid.py` names a window ending 2026-12-02 and is safe only on those cut files.
- The scripts under `design/` and `loop/` read `data/verified/` and drop every row after 2024-12-02 in code before using it.
- Run against `data/verified/` as it stands, without the cut, `gate/regrid.py` would load the sealed holdout (2024-12-03 to 2026-12-02). Do not adapt these scripts for new work: use the engine's loaders, which chunk 18.5 clamps.
