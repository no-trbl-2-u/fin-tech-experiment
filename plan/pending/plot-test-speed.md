---
date: 2026-12-11
---

## Edit plan/README.md
~~~ old
| 34 | Stops in the daily simulator, five daily screens as candidates, and an agent spend ledger, each held on the owner's word | [34-held-stops-screens-spend.md](34-held-stops-screens-spend.md) |
~~~
~~~ new
| 39 | GitHub test runs are cut: each push runs the tests tied to its changes, the full suite runs once before merge, and the slowest tests are faster | [39-faster-github-tests.md](39-faster-github-tests.md) | planned (**Asap**: each chunk) | 5 left |
| 34 | Stops in the daily simulator, five daily screens as candidates, and an agent spend ledger, each held on the owner's word | [34-held-stops-screens-spend.md](34-held-stops-screens-spend.md) |
~~~

## Edit plan/README.md
~~~ old
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
~~~
~~~ new
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
- **39.1** · faster GitHub tests: the changed-area selector (ADR-0057)
- **39.3** · faster GitHub tests: bar_sim, grid, no_live_plan_dependency faster
- **39.4** · faster GitHub tests: ledger syncs, trials, crypto run and others faster
- **39.2** · faster GitHub tests: the workflow runs the selection; `full-tests` before merge
- **39.5** · faster GitHub tests: one measured GitHub run each way
~~~

## Decisions
- **D?tests-changed-area** · 2026-12-11 · (owner) Each push to a pull request runs on GitHub only the tests tied to its changed files; the full suite runs locally before every push and once on GitHub, with the label `full-tests`, before merge. Recorded as ADR-0057 (Proposed). *Why:* the owner's answer, "Plot 3 + 4, build asap", to cut Actions minutes. *Would change it:* a break on `main` a skipped test would have caught.
- **D?tests-slow-plotted** · 2026-12-11 · (owner, ADR-0050) The slowest tests are made faster, every assertion and case kept, as spec 39 chunks 39.3 and 39.4. *Why:* decided in ADR-0050 on 2026-12-10 but never plotted.
- **D?tests-spec-39** · 2026-12-11 · (proposed) A new spec 39, not an `## Add`: no open spec owns the tests workflow or the suite's speed (ADR-0050's work landed without a spec). Spec 38 was claimed by another session minutes earlier. Confidence 75. Queue as `[needs-user-call]`.
- **D?tests-label-owner** · 2026-12-11 · (proposed) The agent that opened a pull request adds `full-tests` when it asks the owner to merge; no required check blocks a merge without it. Confidence 60. Queue as `[needs-user-call]`.
