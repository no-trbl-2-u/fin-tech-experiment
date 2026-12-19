---
date: 2026-12-19
---

## Decisions
- **D?records-e2e-reuse-fakes** · 2026-12-19 · The end-to-end record tests (`tests/test_records_e2e_stock.py`, `_crypto`, `_options`, `_common`) import the worlds and fake clients of the tracks' own order, flatten and guard tests and run each script's real `main()`; the call log folders come from the conftest fixtures and the record folders are `tmp_path`. No existing file changed. *Why:* one fake per broker, so a change to a record shape breaks one place; nothing can reach the repo's `results/` or `data/`. Confidence 85. `[needs-user-call]`
- **D?records-e2e-skill-command-lines** · 2026-12-19 · The stamp and trace tests run the command lines printed in each skill's own file (model and task placeholders filled, paths moved to a temp folder, a transcript fixture added to the trace), so a skill whose line drifts from the scripts fails. *Why:* it ties the promised record to the skill that promises it. Confidence 80.
- **D?records-e2e-all-written** · 2026-12-19 · Every record the task listed was written by the code as it is; no code changed, no test is `xfail`. *Why:* nothing was found missing. Confidence 85.
