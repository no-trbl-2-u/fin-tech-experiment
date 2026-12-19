---
date: 2026-12-19
---
## Add plan/41-cockpit.md
~~~ acceptance
- **A?options-records-only** The options view and its reason sheet show only text and numbers that a record of the pot holds (ledger line, broker order or day file); where a record holds none they say "No record yet" or "No reason on record"; a test fails when the page shows text that is in none of the options fixtures.
- **A?options-analytics-route** `/api/analytics/options` answers the last ten day files of `main:results/spreadtrade/analytics/` as the stock and crypto routes do, the page reads it as the panel `analytics-options`, and the route table, the fixtures and `docs/specs/cockpit.md` agree.
- **A?options-why** Every order, close and refusal card, and every hold and assignment line, of the options feed opens the reason sheet; for an open it shows the decision's reason and inputs, for a refusal its codes, reasons, `facts` and `order_size`, for a close the `close_request`'s `why` (kind, rule, mark, source) and the reason text, and for an agent hold its reason and inputs.
- **A?options-marks-history** The options view draws each held unit's value a share over time from the ledger's `marks` notes, each point a record value, shadow units drawn apart and marked hypothetical.
- **A?options-guard-holds** The options view lists each `guard_run` note (what was due, closed, skipped, the assignments seen, the codes and its outcome), each `agent_hold` and each `assignment_seen`, and a standing latch shows the note that set it.
- **A?options-day-report** The options view shows the day report's shadow units (what a refusal for a limit would have made, hypothetical), the departures from the skill, the units still open and what the day file says is missing, for the latest day with a file and a pick of the last ten UTC days.
- **A?options-money-at-work** The options view shows, for each UTC day, the dollars a pot had at risk in open spreads as a share of the pot, from the broker's spread orders alone.
~~~
~~~ chunks
- [ ] **41.?options-analytics-route** `/api/analytics/options` and its panel · M · closes A?options-analytics-route · needs —
  - `cockpit/src/routes.js` (the options entry reads `results/spreadtrade`), `cockpit/public/poller.js`, the shape check in `page.js`, `cockpit/test/fixture-upstream.mjs`, an options day file in `cockpit/test/fixtures/`, `docs/specs/cockpit.md`, `cockpit/test/routes.test.mjs`.
- [ ] **41.?options-records** One reader of the options ledger's records · M · closes A?options-records-only · needs —
  - `core.spreadRecords(ledger)` in `core.js`: events (open, close, refusal, hold, assignment, guard run), marks history, shadow units; ids `options-seq-<seq>`. `make_options_fixtures.py` gains a decision, a close_request with why, a refusal with facts and order_size, a shadow_open, an agent_hold, a guard_run and an assignment_seen.
- [ ] **41.?options-why** The options feed opens the reason sheet · M · closes A?options-why · needs 41.?options-records
  - `views/options.js` cards become buttons with `data-event-id`; `views/why.js` draws an options event; `page.js` sets `T.events`.
- [ ] **41.?options-marks-history** Unit value over time · S · closes A?options-marks-history · needs 41.?options-records
  - A card in `views/options.js` drawn with `chart.js`.
- [ ] **41.?options-guard-holds** Guard runs, holds and the assignment halt · M · closes A?options-guard-holds · needs 41.?options-records, 41.?options-why
  - A card of guard runs; holds and assignments in the feed; the latch line shows its note.
- [ ] **41.?options-day-report** The options day report: shadow units, departures, units open · M · closes A?options-day-report · needs 41.?options-analytics-route
  - `core.optionsDay(file)` and a card in `views/options.js`; the day pick is kept in `uiState` as the skip day is.
- [ ] **41.?options-money-at-work** Money at work for spreads · S · closes A?options-money-at-work · needs —
  - `core.spreadRisk(days)` from `core.spreadDays` rows; a card with one bar a day; `core.exposure` stays share-only.
~~~

## Decisions
- **D?options-view-why-own-branch** · 2026-12-19 · The options reason sheet is its own branch in `views/why.js` (find looks in `T.events` of the options track, whose events come from `core.spreadRecords`, not `core.events`). *Why:* a spread has two legs and no decision file; `core.events` joins share orders and would need a second meaning. Confidence 75. `[needs-user-call]`
- **D?options-view-passed-over-is-shadow** · 2026-12-19 · "Passed over" for the options pot is the day file's shadow units plus its `missing` sentence for `passed_over`, not a table of skipped underlyings. *Why:* the options analytics leaves `passed_over` empty by design (D?osp-analytics-ledger-only); a skipped underlying names no spread. Confidence 80. `[needs-user-call]`
- **D?options-view-no-marks-chart** · 2026-12-19 · The options view gets no session chart of marks (`marks.js`). *Why:* its events are not shares on one price axis; the unit-value history card is the nearest true picture. Confidence 70. `[needs-user-call]`
- **D?options-view-no-assert-change** · 2026-12-19 · The assertion in `options-view.test.mjs` that the options view holds no `data-event-id` is replaced by one that every `data-event-id` on the page names an event of the track, because the reason sheet now opens from the options feed on the owner's ask. *Why:* the old line pinned the design this plot ends; the new one is stricter about what an id may be. Confidence 85. `[needs-user-call]`
- **D?options-view-same-pr** · 2026-12-19 · Built in the same pull request, no Asap entry. *Why:* the owner's ask of 2026-12-19. Confidence 90.

## Notes
- Built on the owner's ask of 2026-12-19 in the same pull request; the chunks have no number yet, so no close file follows (placeholder chunks).
- Gap audit, 2026-12-19: what the stock and crypto track views (`views/track.js`, the panels `page.js` assembles) show, against what `views/options.js` shows on main at the merge of #307.

| Part | Stock and crypto view | Options view before this plot | Plotted as |
|---|---|---|---|
| Reason sheet (`views/why.js`, `data-event-id` on rows) | decision, refusal and tape cards are buttons; chart marks too; sheet shows reason, inputs, codes, facts, order_size | cards are plain divs, tape rows plain; `why.find` looks in etf, stock, crypto only; no sheet | 41.?options-records, 41.?options-why |
| Passed over (skips, `analytics-<track>`) | table of skipped symbols with hypothetical R, day pick | none; no analytics route for the pot; its day file keeps `passed_over` empty and holds `shadow` rows | 41.?options-analytics-route, 41.?options-day-report |
| Money at work (`core.exposure`) | avg and peak invested, time in market, idle, one bar a day | none; `core.exposure` throws for options; "Cash and room" shows today's open risk only | 41.?options-money-at-work |
| Shadow units (`shadow_open`, `marks.shadow`) | track has none | none; ledger notes and day file `shadow` rows are unread | 41.?options-records, 41.?options-day-report |
| Marks history (unit value over time) | day chart plus session chart of marks | day chart of pot equity only; ledger `marks` notes feed equity but are not drawn per unit | 41.?options-marks-history |
| Guard runs (`guard_run`) | n/a (no guard on those tracks) | none | 41.?options-guard-holds |
| Latches | "Latched: kind since time" under limits | same line from `core.limitsView` (halt, and halt on `assignment_seen`); the note that set it is not shown | 41.?options-guard-holds |
| Holds (`agent_hold`) | crypto and stock notes shown on the chart and sheet | none | 41.?options-records, 41.?options-why, 41.?options-guard-holds |
| Departures (analytics `departures`) | shown by neither track view | none | 41.?options-day-report |
| Analytics route | `/api/analytics/stock`, `/api/analytics/crypto` | none; route would read `results/spreadtrade/analytics/` | 41.?options-analytics-route |
| Hero, day chart, four parts, positions, limits, feed, tape | yes | yes (spread units, cash and room, orders and refusals, tape) | already built |
