---
date: 2026-12-19
---
## Add plan/40-trading-analytics.md
~~~ acceptance
- **A?osp-departures** The options track logs each departure from a skill step to `results/spreadtrade/departures/<NYdate>.jsonl` (git-ignored, landed by name); the options analytics, the weekly options reader and the options-trader skill carry it as the crypto track's do.
- **A?weekly-ny-dates** The weekly reader reads each track's day files by the date the track names them with (New York date for the stock and options pots, UTC for crypto), so no day at the week's edge is missed.
- **A?records-e2e** One end-to-end test per track (stock, crypto, options, buy-and-hold loop) runs the track's real scripts on fake brokers and a temp folder and finds every record the track promises written with its new fields.
~~~
~~~ chunks
- [ ] **40.?osp-departures** The options pot logs its departures from the skill · M · closes A?osp-departures · needs —
  - `engine/spreadtrade/departures.py` (copy of `engine/cryptotrade/departures.py`, no import across pots), `scripts/spread_order.py departures add` (writes `results/spreadtrade/departures/<NYdate>.jsonl`, git-ignored, landed by name).
  - `scripts/spread_analytics.py` carries the day's departures; `scripts/weekly/options_track.py` adds a departures block.
  - `.claude/skills/options-trader/SKILL.md` tells the session to log every departure (logging is not permission), additions only; `tests/test_options_trader_skill.py`.
- [ ] **40.?weekly-ny-dates** The weekly reader names each track's day files by the track's own date · S · closes A?weekly-ny-dates · needs —
  - `scripts/weekly_review.py` and `scripts/weekly/*` readers, `tests/test_weekly_review.py`: a file dated at the week's edge is read for the stock and options pots (New York date) and the crypto pot (UTC date).
- [ ] **40.?records-e2e** One end-to-end records test for each track · M · closes A?records-e2e · needs 40.?osp-departures
  - Stock, crypto, options and the buy-and-hold loop: the track's real scripts on fake brokers and a temp folder; checks the call log, candidates, departures, holds, refusal facts and `order_size`, exit why, ETF inputs, analytics, stamp and trace, each with its new fields.
~~~

## Edit plan/42-ledger-reasons.md
~~~ old
   65 that the owner wants to be asked.
~~~
~~~ new
   65 that the owner wants to be asked.
   Answered 2026-12-19 by the owner: yes (plan/pending/plot-logging-gaps.md).
~~~

## Decisions
- **D?owner-holds-in-skills** · 2026-12-19 · The owner said yes to spec 42 open question 1: the trading skills tell the session to log holds. The owner listed "the instruction to log a hold is not in any skill (42.10 and its options twin)" among the items left and wrote: "When I wake up tomorrow morning I want these "done". Do whatever you need to make that happen". *Why:* the owner listed the hold instruction as left and asked for it done. Confidence 85.
- **D?crypto-prompt-lands-departures** · 2026-12-19 · The crypto trader's scheduled task lists the record files it lands by name; `departures/<DATE>.jsonl` was added to that list by the lead session on 2026-12-19, so the session lands it. *Why:* the skill's landing step and the task's list must name the same files, or the log stays on the box. Confidence 80. `[needs-user-call]`
- **D?logging-gaps-slot** · 2026-12-19 · The chunks sit in table order, no Asap entry, and are built at once in the same pull request on the owner's word. *Why:* the owner asked on 2026-12-19 for these to be done by morning. Confidence 90.

## Notes
- Built in the same pull request as this plot on the owner's word of 2026-12-19; 42.10, 42.11 and the options hold-skill chunk (plan/pending/plot-options-records.md) are built here too. A chunk with no number is closed once it is numbered.
- Built: 42.10, the options hold-skill chunk, 40.?osp-departures, 40.?weekly-ny-dates, 40.?records-e2e, 42.11 (reason sheet) with no code gaps left in the tests. Not built: options records on the cockpit reason sheet (the options view opens no sheet). `[needs-user-call]` decisions in brief: options departures file named by the New York date; weekly keys lines of UTC-named files by New York date and reads the next UTC day; cockpit fixtures extended in test copies only; e2e tests reuse the existing test worlds; dry sessions and holds not specifically addressed in the options skill.
