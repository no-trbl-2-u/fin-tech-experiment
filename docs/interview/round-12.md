# Round 12: the day-trading tasks run every market day (2026-12-11)

Asked through the question dialog on 2026-12-11, about 11:30 New York time, after the session task was found switched back on as a weekday task with a prompt that still named 2026-12-11. Answers are the owner's, as given. All are reversible.

| # | Question | Answer |
|---|---|---|
| 1 | What should run on weekdays from Monday? | "Let's talk about this, because I want to update these scheduled tasks". |
| 2 | Which updates on the session and flatten tasks? | "Make both daily" (Claude's favourite) and: "I'd like them both run on the latest opus model. Or do I have to set a specific model version when a new one comes out?" |
| 3 | Write the ADR for daily sessions and open a pull request? | "Yes, write the ADR and open the PR". |

The owner also named the tasks: "Day-trader: Stocks (Paper)", "Day-trader: Flatten (Paper)", "Crypto-trader: Start (Paper)", "Crypto-trader: Flatten (Paper)", "Buy & Hold: Stocks (Paper)" (the daily paper loop), and asked for a weekly review task "eventually".

## What follows

- ADR-0055 (Proposed) records answers 2 and 3.
- A scheduled task takes an exact model id only; the family name was refused. Both tasks are set to the current Opus id.
- The crypto tasks wait on the crypto paper trader (pull request 238). The weekly task is not built.
