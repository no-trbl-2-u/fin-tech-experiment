---
date: 2026-12-14
---

## Notes
- Four chunks of spec 41 that still have no number are built in the same pull request as 41.1 to 41.9, on the owner's word "get this all built": the chart marks and the two chart views, the reason sheet and the architecture step card (`plan/pending/plot-reason-sheet.md`), and the port map check (`plan/pending/plot-the-handoff.md`). A chunk with no number cannot be closed, so their close files follow once they are numbered. Tests: `cockpit/test/marks.test.mjs`, `cockpit/test/why.test.mjs`, `cockpit/test/architecture.test.mjs`, `tests/test_cockpit_handoff.py`.
- 41.10 is built but not closed: `cockpit/wrangler.jsonc`, the commit stamp, `pnpm deploy:check` and the runbook in `docs/specs/cockpit.md` are in; A20 and A21 need the site live, which waits on the owner's steps in Cloudflare.

## Decisions
- **D?cockpit-bars-intraday** · 2026-12-14 · The Worker gains a thirteenth route, `/api/bars-intraday` (5-minute bars; same two market-data hosts, `GET`, same query keys as `/api/bars`), for the session chart. It passes no page token, so a window over 1,000 bars is cut and the page says so. *Why:* day and hour bars cannot place a fill on a session chart. Confidence 75. `[needs-user-call]`
- **D?cockpit-reason-from-records** · 2026-12-14 · The reason sheet prints only strings found in the records; where the ledger holds no reason (a rule buy on the daily track, a stop leg, a flatten, a hold) it says "No reason on record", and a refusal shows its sentences as written with no over-limit bar. Spec 42 plots the ledger fields that would fill these. *Why:* nothing on the page is made up. Confidence 85.
- **D?cockpit-chart-day** · 2026-12-14 · The session chart shows today when the track has an event today, else its latest event day, and says which; the stock axis is New York time and an early close is not drawn. Confidence 65. `[needs-user-call]`
