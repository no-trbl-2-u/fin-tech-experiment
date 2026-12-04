# 07 — The check-in dashboard as a page in the repo

> The check-in dashboard is also built as a static page kept in
> the repo.

## Why

`plan/CURRENT-STATE.md` item C: the dashboard exists as a
Claude artifact per check-in, and "Stage 2 (static page in the
repo)" is listed as later (ADR-0022, cockpit stage 2).
`scripts/build_dashboard.py` and a template already exist
(checked 2026-12-04).

## Design

- Read ADR-0022 and `docs/checkins/README.md` before chunking;
  the page's content is whatever they already require.
- Built by `scripts/build_dashboard.py` from registered grid
  results. No server. No new dependency.
- The artifact dashboards and the `checkin-dashboard` and
  `daily-loop` skills keep working unchanged.

## Contracts

- Where the page is written, and `build_dashboard.py`'s flags.

## Acceptance

- **A1** One command builds the static page from the latest
  registered results into a tracked location in the repo.
- **A2** The page shows what the artifact dashboard shows for
  the same check-in, including the pre-tax and after-tax
  columns.

## Open questions

- Whether the page should be served anywhere, or only opened
  from the repo.

## Chunks
Measure: 2 open · 0 closed · next A3

Not chunked yet.
