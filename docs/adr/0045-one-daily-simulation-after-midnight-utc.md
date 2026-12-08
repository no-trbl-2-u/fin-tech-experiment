# ADR-0045: One daily simulation, run after 00:00 UTC

- Status: Proposed
- Date: 2026-12-08
- Decided by: owner, on Claude's proposal (round 6, `docs/interview/round-6.md`, items 4, 5 and 13)

## Context

The daily simulation runs at 21:23 UTC on weekdays, after the US stock close. A Bitcoin daily bar completes at 00:00 UTC, so at 21:23 the day's bar does not exist and the Bitcoin baseline reads "no bars" on every scheduled run. ADR-0044 puts crypto and stocks in one sleeve in the end, so they need one daily snapshot. The owner asked whether the existing simulation should move.

## Decision

There is one daily simulation. It runs shortly after 00:00 UTC, when both the stock bar and the Bitcoin bar of the day are complete. The daily loop runs after it, at about 7:30 pm Eastern in winter and about 8:30 pm Eastern in summer. The paper order run comes after the loop.

## Options considered

- Move the one simulation past 00:00 UTC (chosen): one run, one snapshot, Alpaca's own daily bars. Stocks are priced at 4 pm Eastern and Bitcoin three hours later in winter, four in summer.
- Keep 21:23 UTC and cut Bitcoin's day at the stock close: both priced at the same instant, no schedule move. The bars would differ from the backtest's, so experiment 0012 would need a re-run.
- Two runs: no move for stocks. Two snapshots a day for one portfolio, and code to merge them.

## Evidence

- A BTC/USD bar dated D is known at 00:00 UTC on D+1 and a stock bar at 16:00 New York (`engine/data.py`). The baseline's "no bars" is in `daily-sim:forward/2026-12-07.json`.
- Stock orders fill at the next open, so a run three hours later costs stocks nothing.
- The owner's PC is on most weekdays at 7:30 pm and at 8:30 pm Eastern (items 5 and 13).
- Missing: the repo does not say whether Alpaca's stock daily bar is final by 00:10 UTC. Plan spec 20 checks this first (its A1).

## Consequences

- The cron moves to Tuesday to Saturday UTC to cover Monday to Friday sessions. The workflow files are the owner's to merge.
- The loop's schedule on the owner's PC moves, and moves again with daylight time. The owner sets it.
- The loop's date is the Eastern date of the session (plan spec 20's default).
- The daily portfolio value mixes two timestamps. The owner chose this knowing it.

## What would change this

- The stock bar not being final at the run time (move the run later).
- The owner's PC being off at the loop's time.
- A need to price both at the same instant.
