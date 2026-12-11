# ADR-0055: The day-trading paper session and its flatten run every market day from scheduled tasks

- Status: Accepted (owner, 2026-12-11, in chat: "I accept ADR-0055"; asked as "Make both daily", then "Yes, write the ADR and open the PR"; `docs/interview/round-12.md`)
- Date: 2026-12-11
- Decided by: owner

It builds on ADR-0049 and ADR-0051 and edits neither. The number 0054 is left for the crypto ADR of pull request 238.

## Context

ADR-0051 item 4 armed one day, 2026-12-11, and left the schedule for every market day (round 9 answer 2, spec 35 A17) waiting on the owner's word. On 2026-12-11, with the first session still running, the owner asked for both tasks to run daily and on the newest Opus model.

## Decision

For the day-trading paper stage:

1. **Every market day.** One scheduled Claude task starts the session at 09:15 New York time, Monday to Friday. A second starts the flatten at about 15:45 New York time, Monday to Friday. Each reads the date when it runs and does nothing on a day the market is closed. **This changes ADR-0051 item 4** (one day armed).
2. **The model is named by its exact id.** Both tasks run on the current Opus model. A scheduled task does not take a family name, so a new model is a change to the task, made at the owner's ask.
3. **Not waited for:** the measured allowance of the first session (spec 35 open question 1, A15) was not in when the owner asked. The first week's sessions give that measure while the schedule runs.
4. **How to stop it:** switch off the tasks "Day-trader: Stocks (Paper)" and "Day-trader: Flatten (Paper)" in the Claude app's scheduled tasks, session first. An open position keeps its bracket; the flatten task closes it the same day.

**Unchanged:** paper only; `scripts/daytrade_order.py` is the only order path; the caps, the governor and the gross-failure lines of `docs/experiments/daytrade-paper-stage-2026-12-10.md`; the workflow `daytrade-flatten.yml` stays off (`plan/pending/35.7.md`); the holdout stays sealed.

**Not decided here:** any real-money step; a crypto trader's tasks; a weekly review task; a line for stopping a track that loses.

## Options considered

- Both daily, with date-free prompts (chosen; Claude's favourite).
- Today only, then ask again.
- Decide after the first day's results.

## Evidence

- `docs/experiments/daytrade-paper-stage-2026-12-10.md`: the first session started from its scheduled task on 2026-12-11 with the repository, keys and helpers working.
- Weak or missing: when this was written the first session had not finished, so no flatten, reconcile, ledger push or allowance figure of this track existed. A gross-failure line met on any day still stops the stage.

## Consequences

- A session of about 6.5 hours on Opus runs each market day; its cost is not yet measured.
- A fault repeats daily until someone reads the session's report. Each task sends a push notification when it ends.
- The flatten depends on a second cloud session starting within its ten-minute window each day.

## What would change this

- A gross-failure line met, or a position left open overnight.
- The measured allowance passing ADR-0009's half-allowance line.
- A flatten task that starts late or not at all.
