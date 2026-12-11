# Round 10: the first day of day-trading paper orders, growing caps and helpers (2026-12-10, New York time)

Asked through the question dialog late on 2026-12-10 New York time (2026-12-11 UTC), after the owner wrote: "I want to trade paper money tomorrow. I will allot each day trader 2k to work with to start, reinvesting any earnings." Answers are the owner's, as given. All are reversible.

| # | Question | Answer |
|---|---|---|
| 1 | ADR-0049 puts a dry session before the first paper orders. How should Friday 2026-12-11 run? | "Paper from the open": no dry session. (Claude's favourite was a dry hour, then paper, confidence 65.) |
| 2 | "Each day trader" gets $2,000. How many day traders? | "One pot, shared by subagents": one trader session with helper sub-agents, all on the single $2,000 pot. (Claude's favourite was one trader with no helpers.) |
| 3 | What should "reinvesting any earnings" mean for the $10 risk and $500 position caps? | "Caps grow with the pot": the risk a trade and the position cap follow the pot's equity, with no dollar ceiling. (Claude's favourite was fixed caps for now.) |
| 4 | Sub-agents in the first session? | "News and filings readers only". (Claude's favourite was none on the first day.) |
| 5 | What is armed for Friday 2026-12-11? | "Arm both, one-shot": a one-time task starts the paper session before the open, a one-time task runs the flatten before the close. Friday only. (Claude's favourite.) |
| 6 | How does the pull request with these changes land? | "Switch on auto-merge". The option said: "Your answer here counts as accepting the ADR as I describe it in the pull request." (Claude's favourite was the owner merging it by hand.) |

## What follows

- ADR-0051 records answers 1 to 4. It changes ADR-0049 item 2 (the dollar caps) and the order of the stages in round 9 answer 1 (the dry session first).
- Round 9 answer 2 stands: the schedule that starts a session every market day (A17) is not armed. Answer 5 covers one day.
- Not asked, taken as engineering decisions and queued for the owner's review (`plan/pending/day-trading-first-paper-day.md`): how the pot's ledger travels between the trading session and the flatten task, what a helper may run, and that the caps also shrink when the pot loses.
