# ADR-0016: Tests gate every merge to main; the paper-run log lives on its own branch

- Status: Accepted (owner, 2026-12-04)
- Date: 2026-12-02
- Decided by: owner

## Context

The engine runs on GitHub Actions (ADR-0014). Real-money orders will later run unattended (ADR-0013), so a broken governor must not reach `main`, and the daily log needs a permanent home.

## Decision

- A `tests` workflow runs the test suite on every pull request and on every push to `main`.
- `main` is protected: a merge needs the `tests` check to pass.
- The daily paper-run workflow appends its log to a dedicated `paper-ledger` branch, never to `main`.

## Options considered

- Log store: dedicated branch (chosen; Claude's favourite, confidence 75); commit to `main` (clutters history); run artifacts (deleted after 90 days by default, which breaks a permanent log).
- Protect `main`: yes (chosen; confidence 85); not now.
- Test workflow: add to PR #4 (chosen); separate PR later.

## Evidence

GitHub settings read on 2026-12-02: `main` unprotected, repo private. Actions settings could not be read from the agent session.

## Consequences

- The workflow that writes the log needs `contents: write` on the `paper-ledger` branch only.
- The ledger's hash chain plus git history makes edits visible.

## What would change this

The log growing past about 100 MB; a need for a database.
