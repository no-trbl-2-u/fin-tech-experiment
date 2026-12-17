# ADR-0067: The crypto paper stage resumes on its own once a met gross-failure line's cause has cleared

- Status: Accepted (owner, chat, 2026-12-16: "keep going", and "Standing rule" chosen over "this time only")
- Date: 2026-12-16
- Decided by: owner

## Context

CDT-0001 (`docs/experiments/crypto-paper-stage-2026-12-11.md`, "Gross-failure lines") says any met line "stops the stage until the owner decides". Two lines were met on 2026-12-13 and 2026-12-14: a position open past 00:00 UTC and a buy without its resting stop, both because Alpaca refused every crypto send (`docs/experiments/crypto-broker-403-2026-12-14.md`). No decision of the owner was on main, and the session of 2026-12-15 entered on an inference (`docs/experiments/crypto-sessions/2026-12-15.md`, failure 5, confidence 75).

## Decision

The stage goes on. After any gross-failure line is met, the next session may enter again once its cause is gone, without waiting for the owner: the pot is flat (or every held coin has its resting stop), the broker has taken an order since the line was met, `status` shows no latch, no entry block and no `broker_refusing`. The session tells the owner once that a line was met and writes it first in its note. This covers the lines of 2026-12-13 and 2026-12-14 too.

## Options considered

- This time only: the 2026-12-13/14 lines are waived and a future line stops the stage again. Not chosen by the owner.
- Standing rule (chosen): a stage that checks plumbing keeps collecting days; the limits, latches and `broker_refusing` still block entries while a cause is live.

## Evidence

`docs/experiments/crypto-broker-403-2026-12-14.md` (the cause of both lines: sells above the account's quantity, fixed in 37.20 to 37.22, PR #264); `docs/experiments/fix-report-reconciles-2026-12-16.md`.

## Consequences

The stage loses no days to waiting. A cause that comes back each day is still reported each day and still counts toward the stage gate (charter stage 3, ADR-0025): a met line is not erased, only no longer a stop. The lines in CDT-0001 are unchanged as findings. Paper only; no limit, config or real-money rule changes.

## What would change this

A line met twice for the same cause after the session resumed, a line that loses more than the daily loss stop, or any line about an order outside paper or outside the order scripts: those reopen the decision.
