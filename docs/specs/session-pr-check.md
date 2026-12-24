# Spec: the session records check

Code: `scripts/session_pr_check.py`. Tests: `tests/test_session_pr_check.py`. ADR-0071. Called by `.github/workflows/automerge.yml`.

`python3 scripts/session_pr_check.py N [--expect-head SHA]` prints `skip`, `ok` or `incomplete` (exit 0; one line on stderr for each problem), or nothing with exit 1 when GitHub gives no answer. It reads through `gh api` only.

## What must be there

A session is known by the files the pull request adds, not its title. `D` is the date in the file name.

| Pull request | Must hold |
|---|---|
| Trader session (`daytrade`, `cryptotrade`, `spreadtrade`) | the note in `docs/experiments/*-sessions/`, `D.json`, `D.md`, `analytics/D.json`, `calls/D.jsonl`, `candidates/D.jsonl`, `stamps/D.json`, `traces/D.json` |
| Dry session (only a `D-dry.md` note) | the same, without analytics, stamp and trace |
| Stock flatten | `calls/flatten/D.jsonl`, `flatten/D.json`, `flatten/D.md` |
| Crypto flatten | `calls/flatten/D.jsonl` |
| Options guard | `calls/guard/D.jsonl` |

- `departures/` is never required: it exists only when the session departed from its skill.
- A file is read at the head commit, so one already on `main` counts.
- A file must not be empty; `.json` and `.jsonl` must parse to objects; a report's own date must be `D`.
- The five records (analytics, calls, candidates, stamp, trace) may be missing when one sentence of the note says so: "Not written: candidates", "no stamp today". The trader skills already ask for that line. The note and the day report may not. A broken file is never excused.

## Not covered

- Whether the content is right, only that it is there and readable.
- A session that opened no pull request.
