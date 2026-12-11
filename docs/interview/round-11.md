# Round 11: which limits of the day-trading paper stage may go (2026-12-11)

Asked through the question dialog on the morning of 2026-12-11, after the owner wrote: "I am worried about these limitations we went over earlier. Plot work to remove these limitations within reason", and then: "make sure the day trader that's going to run today has these amendments". Answers are the owner's, as given. All are reversible.

| # | Question | Answer |
|---|---|---|
| 1 | The pot is still capped at 3 trades a day. Change it? | "No cap". (Already on `main` from pull request 230; ADR-0052. Claude's favourite was 10 a day, confidence 60.) |
| 2 | IEX-only prices: how far may the plot go on data? | "Stay free, measure the gap" (Claude's favourite, confidence 70). No charter change. |
| 3 | No edge: what may be added to look for one? | "A second counted batch": one more past-data run of up to 6 other intraday setups, each counted on the same separate list, holdout sealed (Claude's favourite, confidence 65). |
| 4 | Tight limits: what may change for the day-trading pot only? | "Position cap to 50% of the pot". Risk a trade stays 0.5%. (Claude's favourite was no limit change.) |
| 5 | The wide skip list: what may be loosened? | "Allow earnings gappers only": earnings already reported before the open become tradable, each trade tagged by catalyst (Claude's favourite, confidence 60). |
| 6 | Context and Claude usage: which levers may the plot include? | "Workers read, the trader decides" only. Not chosen: code that watches and wakes the AI, a relay of short sessions, measure and budget first. |

## What follows

- ADR-0053 records answers 2 to 6. Answers 4 and 5 reach the session of 2026-12-11; answers 2, 3 and 6 are plotted.
