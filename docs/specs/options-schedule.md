# The options spread pot's schedule (spec 43, chunk 43.16)

Status: written and tested, NOT created. The lead session creates the two tasks switched off; arming them waits on ADR-0069 (Proposed) being Accepted, the dry session being on record in `docs/experiments/options-spread-paper-stage-2026-12-17.md`, and the owner saying go. Nothing here changes `config/options_spread.yaml` (session_open 10:00, session_close 15:30, guard_from 15:15).

Files: `config/options_schedule.yaml` (names, crons, models), `docs/scheduled-tasks/options-trader-session.md`, `docs/scheduled-tasks/options-guard.md` (the full prompts), `tests/test_options_schedule.py`.

## The two tasks

| Task | Cron (CRON_TZ=America/New_York) | Model | Why this minute |
|---|---|---|---|
| Options trader: Session (Paper) | `12 10 * * 1-5` | claude-fable-5-2 (as Day-trader: Stocks, Crypto: Trader) | Fires 3 minutes before the skill's 10:15 start and waits; never before 10:00, so no order can leave before the window. Off the hour and half hour. |
| Options trader: Guard (Paper) | `17 15 * * 1-5` | claude-opus-5-5 (as Day-trader: Flatten, Crypto: Flatten) | The script acts from 15:15; fires 2 minutes after so a normal start (up to 10 minutes late) is still inside 15:15 to 16:00. |

Mon-Fri also fires on a weekday holiday: both prompts check `get_calendar` first and stop ("market closed today"), as the stock tasks do.

## Timing table

Normal day and early-close day (2026-12-24, close 13:00), New York time and UTC in winter (EST, UTC-5) and summer (EDT, UTC-4). Early closes also fall in summer (3 July in some years), so both UTC columns are given.

| Event (New York time unless UTC) | Normal day NY | Normal UTC winter | Normal UTC summer | Early close (2026-12-24) NY | Early UTC winter | Early UTC summer |
|---|---|---|---|---|---|---|
| Options session fire (cron `12 10`) | 10:12 | 15:12 | 14:12 | 10:12 | 15:12 | 14:12 |
| Start steps (prompt waits; pull, status, refresh) | 10:15:05 | 15:15:05 | 14:15:05 | 10:15:05 | 15:15:05 | 14:15:05 |
| First possible order (script gate 10:00; prompt: not before 10:20) | 10:20 | 15:20 | 14:20 | 10:20 | 15:20 | 14:20 |
| Last entry (script allows to 15:30; prompt stops earlier) | 15:00 | 20:00 | 19:00 | 12:00 | 17:00 | 16:00 |
| Hourly unit checks (refresh, read `units`) | 11:15, 12:15, 13:15, 14:15 | 16:15, 17:15, 18:15, 19:15 | 15:15, 16:15, 17:15, 18:15 | 11:15, 12:15 | 16:15, 17:15 | 15:15, 16:15 |
| Session closes due-by-date units itself by | 15:10 | 20:10 | 19:10 | 12:45 | 17:45 | 16:45 |
| Session's last ledger write and push | 15:10 / 15:12 | 20:10 / 20:12 | 19:10 / 19:12 | 12:50 / 12:52 | 17:50 / 17:52 | 16:50 / 16:52 |
| Guard fire (cron `17 15`) | 15:17 | 20:17 | 19:17 | 15:17 (after the close: does nothing) | 20:17 (after the close: does nothing) | 19:17 (after the close: does nothing) |
| Guard window (script: market open and time >= 15:15) | 15:15 to 16:00 | 20:15 to 21:00 | 19:15 to 20:00 | none (market shut at 13:00; `not_in_window`) | none (market shut at 18:00; `not_in_window`) | none (market shut at 17:00; `not_in_window`) |
| Guard push, call-log PR (about) | 15:20 to 15:45 | 20:20 to 20:45 | 19:20 to 19:45 | 15:20 (nothing to push) | 20:20 (nothing to push) | 19:20 (nothing to push) |
| Session wake-up: pull, guard_run check, report, records (about) | 15:50 to 16:15 | 20:50 to 21:15 | 19:50 to 20:15 | 13:10 to 13:30 | 18:10 to 18:30 | 17:10 to 17:30 |
| Session end and records PR (about) | 16:15 | 21:15 | 20:15 | 13:30 | 18:30 | 17:30 |
| Day-trader: Stocks fire | 09:15 | 14:15 | 13:15 | 09:15 | 14:15 | 13:15 |
| Day-trader: Flatten fire (script acts 15:50-16:00; 12:50 on early close) | 15:45 | 20:45 | 19:45 | 15:45 (after the close; the stock session covers it) | 20:45 (after the close; the stock session covers it) | 19:45 (after the close; the stock session covers it) |
| Crypto: Trader fire (12:52 UTC daily) | 07:52 / 08:52 | 12:52 | 12:52 | same | 12:52 | 12:52 |
| Crypto: Flatten fire (23:52 UTC daily) | 18:52 / 19:52 | 23:52 | 23:52 | same | 23:52 | 23:52 |
| Buy & Hold fire (observed start about +3 min) | 19:30 | 00:30 | 23:30 | 19:30 | 00:30 | 23:30 |
| Cockpit real-money copy fire | 16:37 | 21:37 | 20:37 | 16:37 | 21:37 | 20:37 |
| Weekly review | none | - | - | none | - | - |
| Cockpit visibility of a pushed ledger record | 0 to ~6 min after the push (worker 10 s + poller 60 s + raw CDN ~300 s) | +0 to 6 min | +0 to 6 min | same | same | same |
| Cockpit visibility of the day records (analytics, report, note) | after the PR merges to main, then ~5 min raw CDN; options has no analytics route | - | - | - | - | - |

How the window is decided (read from `scripts/spread_guard.py`, `_guard`): `in_window = market date is today AND market_day AND is_open AND time >= guard_from`. Before `guard_from` on a market day: `too_early`, exit 0, nothing read or written. Market shut (after the close, a holiday, a weekend): `not_in_window`, exit 0, nothing read or written. Clock unreadable: `failed`, exit 1. `--dry` ignores the window. Orders (`scripts/spread_order.py open`) are refused outside `session_open` to `session_close` (`outside_session`) and when the market is shut (`market_closed`); `open` has no check against `guard_from`, so the 15:15 hand-over to the guard is kept by the session prompt (last entry 15:00, last ledger write 15:10).

How the tasks do not collide: the session pushes the ledger by 15:12 and writes no ledger from 15:15; the guard starts at about 15:17, pulls, runs, pushes (the last write of the day), and the session wakes at 15:50, pulls (local only), checks for the `guard_run` note, writes the day's analytics, report and note, and never pushes the ledger again. The two records PRs touch disjoint files (the ADR-0068 split of the stock session and flatten): the session lands the note, the day report and `analytics`, `calls`, `candidates`, `departures`, `stamps`, `traces` of the day; the guard lands only `results/spreadtrade/calls/guard/<day>.jsonl`. No ledger is ever added.

## Finding: early-close days leave a due unit open overnight

On 2026-12-24 the market shuts at 13:00. The guard acts only when the market is open and the time is 15:15 or later, so it never acts on an early-close day: it answers `not_in_window` and a held unit whose `exit_by` is that day stays open until the next market day (2026-12-28, after the Christmas weekend). That day's guard then closes it from 15:15, which for a unit whose expiry is 2026-12-28 is the expiry day itself, a breach of the pot's "never held into its expiry day" rule. The next early-close dates are 2026-12-24 and 2027-11-26 (the library's calendar ends 2027-12-17).

Mitigation in the prompts (no config or code change): the session prompt, on an early-close day, closes every unit due by date, target or stop by CLOSE minus 15 minutes and ends its ledger writes by CLOSE minus 10 minutes; the skill already allows a session to close a due-by-date unit ("a unit due by date is closed by the session first"). Both prompts say "UNIT LEFT OPEN PAST ITS EXIT_BY" when one could not be closed. The test marks the gap itself with `xfail(strict=True)` on every early-close day in the 30-day horizon.

Recommended fix (owner's call; not made here): make the guard's window relative to the close, as the stock flatten already does (`flat_by_for(close)` gives 15:50 on a 16:00 close and 12:50 on a 13:00 close): `guard_from` stays 15:15 on a 16:00 close and becomes close minus 45 minutes (12:15) on an early close, and the guard task gets a second cron at `37 12 * * 1-5` (a no-op `too_early` on a normal day) or the guard prompt is told the close and waits. Also: make `spread_order open` refuse from `guard_from` (today only `hold add` has `guard_hold`).

Other findings: `.github/data-automerge.json` lists no options folder, so the two options PRs stay open until the owner adds `results/spreadtrade/` and `docs/experiments/spread-sessions/` (spec 43 open question 7; confidence 90). The cockpit has a `ledger-options` route (60 s poll) but no options analytics route, so only the ledger is live on the site. The stock flatten task fires at 15:45 on an early close, after the 12:50 flat-by; the stock session's own prompt covers it (not verified in this lane).

## Change on 2026-12-23: the session stays in its turn; the guard also closes at the target or the stop

The session of 2026-12-22 sent its entry at 10:20, armed its next looks with a scheduler that lives only in its own process, ended its turn and was gone by 10:21: no look ran at 11:15 to 14:15 and nothing watched the target or the stop. The prompt and the skill now say: wait in the foreground in the same turn, at most 9 minutes a call, with `send_later` as a backstop. The guard (owner's answer of 2026-12-23) also closes a unit whose mark, on fresh and uncrossed quotes read at that moment, has reached its target or its stop. On an early close the guard still does not act (above).

## Assumptions (confidence 0-100)

- A1 (95) The calendar: `exchange_calendars` XNYS and Alpaca `get_calendar` (read only, 2026-12-21 to 2027-02-05) agree on every date, open and close for the first 30 market days: closes 16:00 except 2026-12-24 at 13:00; 2026-12-25, 2027-01-01 and 2027-01-18 are not market days in either. No difference found.
- A2 (90) Alpaca's clock `is_open` is false after an early close (the guard reads `is_open`; the calendar row says 13:00). Not read from `get_clock` on an early day yet.
- A3 (80) A scheduled session starts 0 to 5 minutes after its cron minute (observed 2026-12-18 and 19: +19 s, +24 s, +27 s, +29 s; Buy & Hold about +3 min). The test uses a 10-minute allowance.
- A4 (95) The cockpit reads the options ledger from `raw.githubusercontent.com/<repo>/spread-ledger/ledger.jsonl` through the Worker: Worker cache 10 s (`TTL_MS`), page poll 60 s (`pollSec` of `ledger-options`).
- A5 (70) raw.githubusercontent.com serves a branch file with about 5 minutes of CDN cache (not in the repo, not measured), so a pushed ledger record shows on the site between about 10 s and 6 minutes after the push, typically 2 to 4 minutes.
- A6 (90) The day records (note, report, analytics) reach `main` only when their PR merges, and the options folders are not yet auto-merged, so their visibility depends on the owner or pr-review; the cockpit has no route for them.
- A7 (95) `CRON_TZ=America/New_York` follows daylight saving: the New York column is fixed, the UTC columns move by one hour in March and November.
- A8 (60) The session ends about 16:15 on a normal day (wake 15:50, wait for a `guard_run` up to 16:05, then the records), about 13:30 on an early close.
- A9 (85) Other trading tasks as listed by `list_triggers` on 2026-12-19 (all pages, recurring): Day-trader: Stocks 09:15 NY Mon-Fri, Day-trader: Flatten 15:45 NY Mon-Fri, Crypto: Trader 12:52 UTC daily, Crypto: Flatten 23:52 UTC daily, Buy & Hold 19:30 NY Mon-Fri, Cockpit real-money copy 16:37 NY Mon-Fri. No weekly-review or other trading task is scheduled (the other recurring tasks are two personal calendar reminders, unrelated).
- A10 (85) The tasks share the one paper account but each pot has its own ledger branch, call-log folder and records PR, so running at the same time costs nothing but API calls; the reconcile reads only `osp-` orders.
