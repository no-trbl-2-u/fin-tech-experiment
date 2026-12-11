# ADR-0059: A weekly review reads every paper track, shows one dashboard and suggests; it changes nothing

- Status: Proposed (owner's answers, 2026-12-11: `docs/interview/round-12.md` answer 7, then "Build spec 38 now")
- Date: 2026-12-11
- Decided by: owner

It was first written as 0058; that number went to the paper-slice ADR on `main` the same day.

## Context

Each paper track reports by the day and on its own: the daily loop's page, the stock day trader's day record, the crypto trader's report. Nothing adds a week up across them, and nothing reads what the project costs to run. The owner asked for a weekly task that reads all the trading results and suggests how to make the experiments more effective, with a dashboard for each of the three tracks, a combined total, a retro and a list of suggestions.

## Decision

1. **A script adds the week up; an AI session writes the words.** `scripts/weekly_review.py` reads each track's own record, read only, and writes `results/weekly/YYYY-Www.json`. A scheduled Claude session runs it, builds one page from a fixed template, and writes the retro and the suggestions. The page builder refuses a retro that holds a number the weekly file does not.
2. **The week** runs Saturday 00:00 UTC to the next Saturday 00:00 UTC, so five stock sessions and seven crypto days fit whole.
3. **One page, four views:** buy and hold, the stock day trader, the crypto trader, combined. The combined total is the three pots' dollars added on the page and in the weekly file. No gate, loop, registry or ledger reads it, and the tracks' records stay apart. **This is how ADR-0048 item 4 ("kept apart") is read for a display**; it does not change that item.
4. **It suggests only.** At most 5 suggestions a week, each with its kind (profit, organisation, speed, cost), its source, a 0 to 100 confidence and what it would need. The session changes no rule, limit, config, skill or scheduled task, opens no plot and sends no order. A suggestion becomes work only by the owner's word.
5. **Costs shown:** GitHub Actions minutes and test-run time, from GitHub's API. Claude usage is shown as not measured until a source exists.
6. **The schedule** is one Claude task each Saturday at 09:47 New York time, on a model named by its exact id (ADR-0055). It is created only after this ADR is Accepted and the owner has seen one week run by hand. Its usage counts under ADR-0009.

**Unchanged:** paper only; the holdout stays sealed and is not read; the daily loop's own Friday readback; the daily dashboards.

**Not decided here:** any change a suggestion asks for; a paid data or usage source; real money.

## Options considered

- Script for the numbers, session for the words (chosen; Claude's favourite, confidence 80).
- A prompt-only Saturday task: live at once, but two runs can add a week up differently.
- Leave it queued behind the other work.

## Evidence

- `docs/adr/0037-*.md`: a few weeks or months of paper cannot show an edge. The page says so under the combined total.
- `plan/38-weekly-review.md`: what exists today, checked in the code on 2026-12-11.
- Weak or missing: no source for Claude usage. The paper ledger of the daily track has no starting-cash record, so its dollar profit and loss may show as not known. One day of day-trading records exists; the crypto trader's are not on `main`.

## Consequences

- One more scheduled AI session a week, and one pull request a week with the week's file and note.
- A suggestion costs the owner a read each week; unanswered ones are listed again the next week with their state.
- A combined dollar figure exists for the first time. It must not be quoted as a result of the experiment.

## What would change this

- The combined figure being read by code or cited as evidence.
- Suggestions that repeat, or that nobody acts on, for a month.
- The session's usage passing a share of ADR-0009's allowance the owner dislikes.
- A usage source becoming readable.
