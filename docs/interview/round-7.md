# Round 7: a day-trading track (2026-12-10)

Asked through the question dialog on 2026-12-10. Answers are the owner's, as given. All four decisions are reversible. None needed a first-instinct question (RULES 13).

Before the dialog the owner wrote:

> "To have (as well), a day-trader track we can eventually integrate into our larger system of trading. Eventually, I want to trade (with real money) with the day trader (and have us land/end the day with the stocks that are chosen for our one a day/hold trades. If I understand our systems correctly.). For now though, I just want to HAVE a day-trading system in place to test/simulate and eventually start using paper money in Alpaca for. To start, I want to integrate and use that day-trader AI system I mentioned above."

Earlier the same day the owner asked for the day-trader-skill pack to be installed. Its 11 skills were copied to `~/.claude/skills/` of that cloud session's container (commit `3d0f4ef6986f4984b7c6bd46f7ff4f87744c3abd`), outside the repo and the engine (ADR-0028 item 5). None of its code was run. Its data source (Yahoo) answered HTTP 429 from the container.

## Bundle 1

| # | Question | Answer |
|---|---|---|
| 1 | How should the day-trader-skill pack become part of the day-trading track? | Typed by the owner: "However you think it would be most successful. Maybe run a sim to determine it?" (Claude's favourite was our engine replaying the pack's rules, confidence 70.) |
| 2 | Which Alpaca paper account should day-trading paper orders use? | Typed by the owner: "Existing for now". (Claude's favourite was a second paper account, confidence 80.) |
| 3 | Must the past-data test (plan 29) pass before day-trading paper orders start? | No, paper is a plumbing check (Claude's favourite, confidence 60). |
| 4 | Should day-trading money end each day in the daily system's picks? | Decide later, keep apart now (Claude's favourite, confidence 75). |

## What follows

- The four answers are written as ADR-0048 (Proposed). Only the owner accepts it.
- Answer 1 leaves the choice to Claude, so it is an engineering decision (CLAUDE.md): our engine replays the pack's rules from their plain-words description; plan 29's past-data run is the simulation that scores them. Queued for the owner's review in `plan/pending/day-trading-track.md`.
- Real-money day trading was stated as an eventual wish. Nothing in this round decides it.
