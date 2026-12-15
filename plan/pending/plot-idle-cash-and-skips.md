---
date: 2026-12-15
---

## Add plan/40-trading-analytics.md
~~~ acceptance
- **A?skip-fields** Each `passed_over` record of a day's analytics file, stock and crypto, also carries what its candidate line said: `outcome` (`skipped` or `refused`), `reason` (a skip reason of the closed list, else null), `refusal_code` (text, else null) and `seen_utc`. The four fields are optional in the shape (`engine/analytics_shapes.py`), so a day file written before them still validates and the weekly reader reads both. No figure changes: `result_r`, `result_pct`, `exit_kind`, `day`, `trades` and the pot figures of a fixture day are equal with and without the fields.
~~~
~~~ chunks
- [ ] **40.?skip-fields** A passed-over record says why it was passed and when it was seen · S · closes A?skip-fields · needs —
  - `engine/analytics_shapes.py`, `scripts/daytrade_analytics.py`, `scripts/crypto_analytics.py`, their tests and `tests/test_analytics_shapes.py`. Nothing is back-filled. No order path, limit or strategy rule changes.
~~~

## Add plan/41-cockpit.md
~~~ acceptance
- **A?analytics-route** The Worker answers `GET /api/analytics/stock` and `GET /api/analytics/crypto`. Each reads the day files `results/daytrade/analytics/<day>.json` or `results/cryptotrade/analytics/<day>.json` of `main` from GitHub's raw file address for the last 10 UTC days, the days counted from the Worker's own clock: no value from the browser reaches an upstream path (A10 stands as written) and no host is added. A day with no file (404) is left out; any other upstream failure is passed on as A11 says. The answer lists the days it found, newest first, each with its day and the file's content. The route table's tests, the fixtures, the page's poller and the route table in `docs/specs/cockpit.md` hold the two routes.
- **A?skips-view** The stock and crypto track views show a "Passed over" panel from that route: the latest day that has a file, and the earlier days on a control. A line a candidate: symbol, seen time, why it was passed (the record's `reason` or `refusal_code`; "No reason on record" when the record holds none) and what it would have made, in R and in percent, marked hypothetical; a record with no result shows the file's own `missing` sentence for it. A header says how many were passed over, how many would have gained, the sum of R, and how many were passed for `cap` or refused `cash_short`. Every reason and sentence shown is a string of the file. A day with no file says "No skip log for this day"; the panel follows the page's live, stale and dead marks.
- **A?idle-measure** A pure function `exposure` in `cockpit/public/core.js` gives, for a track and each day of a range, from the broker's order list alone: the average dollars invested (time-weighted cost basis of open positions over the track's window), the peak dollars invested, the share of the window with any position open, and the average dollars idle. The window is 09:30 to 16:00 New York for the stock track, the UTC day for the ETF and crypto tracks, with the crypto session (13:00 to 21:00 UTC) given beside it; today's window ends at the read's time. Each track view shows a "Money at work" panel: the latest day's four figures and one bar a day for the days on the page. A fixture pins the figures of a day with two overlapping positions and of a day with none.
~~~
~~~ chunks
- [ ] **41.?idle-measure** Each track view says how much of the pot was invested, at most and on average, and for how long · M · closes A?idle-measure · needs —
  - `cockpit/public/core.js` (`exposure`, built on `replay`), `cockpit/public/views/track.js`, `cockpit/public/cockpit.css`, `cockpit/test/`. No new data and no new route.
- [ ] **41.?analytics-route** The Worker reads the last 10 days of a track's analytics files from main · M · closes A?analytics-route · needs —
  - `cockpit/src/routes.js`, `cockpit/src/worker.js`, `cockpit/public/poller.js`, `cockpit/public/page.js` (the panel list), `cockpit/test/` and its fixtures, `docs/specs/cockpit.md`. Contract first: the answer's shape.
- [ ] **41.?skips-view** The stock and crypto track views list what the session passed over, why, and what it would have made · M · closes A?skips-view · needs 41.?analytics-route
  - `cockpit/public/views/track.js` or a view file of its own, `cockpit/public/page.js`, `cockpit/public/cockpit.css`, `cockpit/test/`. Reads 40.?skip-fields' fields when a file has them.
~~~

## Decisions
- **D?owner-idle-cash-and-skips-on-the-site** · 2026-12-15 · (owner) The cockpit is to show, for each track: an idle-cash measure (average dollars invested, peak dollars invested, time in market), each session's skip log, and what each passed-over or refused trade would have made. *Why:* the owner's dialog answer of 2026-12-15, choosing "Idle-cash measure", "Skip log every session" and "Would-have-made result" and "Plot and build now". Not chosen, so not planned: a skip code of its own for "wanted it, the pot was full". Evidence: `docs/experiments/analysis-idle-cash-2026-12-15.md`.
- **D?skip-log-exists-site-cannot-read-it** · 2026-12-15 · The skip log and the hypothetical result are not built again: spec 40 built both (`candidates add`, `passed_over`), and the sessions of 2026-12-14 and 2026-12-15 wrote both for both day-trading tracks. What is planned is the site reading them. The lines of plan 42 and of round 17 that call these files local and git-ignored are out of date: each session lands them on `main` by its pull request. Confidence 90.
- **D?analytics-route-own-clock** · 2026-12-15 · The analytics route names its day files from the Worker's own clock (the last 10 UTC days), not from a value of the browser. *Why:* A10 and ADR-0066 item 2 stand as written, and a per-day file cannot collide between two open session pull requests as one growing file would. Costs 10 small reads a call, cached as the others. Confidence 75. `[needs-user-call]`
- **D?skips-lag-until-merge** · 2026-12-15 · The site shows a day's skip log once that session's pull request is on `main`, and shows the day it is of. Nothing travels on a ledger branch. *Why:* the hypothetical results exist only after the session's end, and the ledger branches hold `ledger.jsonl` alone (footgun `head-not-on-branch`). *Would change it:* the owner wanting skips live inside a session. Confidence 70. `[needs-user-call]`
- **D?idle-measure-cost-basis** · 2026-12-15 · "Invested" is the cost basis of open positions, time-weighted over the track's window; no price bar is read for it. The stock window is the regular session and not the entry window. *Why:* it needs no new data and no new route, and it is the figure the owner asked ("is all 2k invested"). A marked value would move with prices and need bars. Confidence 75. `[needs-user-call]`
- **D?idle-and-skips-table-order** · 2026-12-15 · The four chunks take table order, no Asap entry. *Why:* nothing breaks while they wait; they are built in the same run on the owner's word. Confidence 85.
