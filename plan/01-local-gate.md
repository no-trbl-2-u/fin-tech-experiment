# 01 — The gate is green on the owner's PC

> The stop flag fails closed on Windows, and `pnpm verify` runs
> green on the owner's PC.

First spec of the adoption: small and low-risk on purpose. It
proves the loop works in this codebase before larger chunks.

## Why

Checked 2026-12-04 on the owner's PC (Windows, Python 3.14):
`python -m pytest -q tests` gives 325 passed, 1 failed, run in
a temporary environment because pytest is not installed there.
The failure is `test_unreadable_stop_flag_counts_as_stopped`.
`engine/stop.py` treats `FileNotFoundError` as "not stopped".
On Windows, a flag path whose parent is a file raises
`FileNotFoundError`; on Linux it raises `NotADirectoryError`.
So on Windows the flag reads "not stopped" where it cannot
tell, which is fail-open. `CHARTER.md` s2 allows heavy runs on
the owner's machine, so this matters there.

## Design

- **`engine/stop.py`.** `is_stopped(path)` returns False only
  when the flag is absent and its parent directory exists and
  is a directory. Anything else is True. Behaviour on Linux
  does not change.
- **Local setup.** `engine/README.md` gains a short "Run the
  gate on Windows" section: the command that installs
  `requirements-dev.txt` and the two commands of the gate.
- **No new dependency, no workflow change.**

Decisions made upfront (do not ask):

- The existing test is the acceptance test. Add one case: a
  flag path under a directory that does not exist reads as
  stopped.
- Use a virtual environment at `.venv/` (already gitignored).

## Contracts

- `is_stopped(path) -> bool`, unchanged signature.
- `docs/specs/` has no stop-flag spec yet; spec 02 writes it
  from this behaviour.

## Acceptance

- **A1** `python -m pytest -q tests` passes in full on Windows
  and on CI, including the stop-flag test and the new case.
- **A2** `pnpm verify` is green on the owner's PC following
  the README section, and `plan/bearings.md` hard rule 10 is
  removed.

## Open questions

(None.)

## Chunks
Measure: 2 open · 0 closed · next A3

- [ ] **01.1** Stop flag fails closed when its parent path is
  not a directory · S · closes A1 · needs —
- [ ] **01.2** Local gate documented and green on Windows · S ·
  closes A2 · needs 01.1
