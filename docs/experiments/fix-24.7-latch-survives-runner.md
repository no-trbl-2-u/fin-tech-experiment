# fix 24.7: a halt or permanent stop outlives the runner

What changed: `engine/safety.py` reads a latch as set when its file is there or the ledger holds a `safety_latch_set` note for it with no later `safety_latch_cleared` note; any unreadable state (ledger that fails to read or verify, latch path that cannot be looked at) counts as latched. New `Safety.clear` and owner-only `scripts/clear_latch.py` append the clear note and remove the file. Deleting the file alone no longer clears a latch.

Why: audit dependency of S5-A (D26, A14). `paper-run.yml` pushes only `ledger.jsonl`, so a fresh runner lost the file and bought again after a halt. No rule or limit value changed.

Result: failing tests first (18 failed: the fresh-runner cases, the clear note, the fail-closed cases), then `tests/test_safety.py`, `tests/test_halt_drill.py`, `tests/test_clear_latch.py` pass. Existing tests that cleared by deleting the file now clear with the note.
