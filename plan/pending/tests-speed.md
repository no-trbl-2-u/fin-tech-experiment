---
date: 2026-12-10
---

## Decisions
- **D?tests-parallel-pr-only** · 2026-12-10 · Decided by the owner (dialog, 2026-12-10), to save Actions minutes: the `tests` workflow runs on pull requests only (no run on pushes to `main`), the suite runs in parallel (`pytest-xdist`, `-n auto`), and the slowest tests are made faster without weakening any check. Recorded as ADR-0050 (Proposed; only the owner accepts it). It supersedes ADR-0016's "and on every push to `main`". Done: `.github/workflows/tests.yml`, its pinned id in `tests/test_cloud_loop_workflows.py`, `requirements-dev.txt`. Locally, 5,820 tests pass both serial (6 min 49 s) and parallel on 4 cores (2 min 0 s). Settle: `plan/CURRENT-STATE.md` line 14 still says "and push to `main`"; update it to "on every pull request, in parallel (ADR-0050)". Queue as `[needs-user-call]` for the owner to accept ADR-0050.
