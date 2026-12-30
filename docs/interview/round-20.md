# Round 20 (2026-12-29 and 2026-12-30): what a mistake is, and a daily retro for each track

Asked in a cloud session's chat, as question dialogs.

Why the round was run: on 2026-12-28 the owner wrote "I would like it if we did a scheduled a 'retro' for each of the traders for the day. I want mistakes to be logged so we can make adjustments if need be. I know we have an improvement loop, but do we have something like this? Also, I want to align on the definition of a mistake".

All nine decisions are reversible: nothing here sends an order, changes a limit or changes a trading rule, and a new ADR replaces any of them. So no first instinct was asked for (rule 13) and no pre-mortem was run (rule 23). The decisions are Proposed in ADR-0072 and none is in force until the owner accepts it.

## Facts given to the owner before the questions

In chat and in one page (Claude artifact "What counts as a mistake", four animated diagrams, private to the owner):

- **Terms.** Process: what the trader did, set beside its rules. Outcome: what the trade made or lost. Departure: a step of the skill the trader did differently, which it must log with its reason (ADR-0062 item 6). Operations error: a system failure, not a trader's choice (a script crash, a missed run, stale data). Passed-over: a candidate the trader looked at and did not take; the records keep what the same entry, stop and target would have made, marked hypothetical (plan 40). Reviewer: the session that writes the retro.
- **What exists today** (checked in the code, 2026-12-28):
  - A day file of analytics for the stock, crypto and options tracks (`results/<track>/analytics/DATE.json`) with the trades, the passed-over candidates and the logged departures. A departure is free text (`time`, `step`, `did`, `why`); it has no code.
  - A call log, a candidates file, a stamp and a trace for each session day (plan 40).
  - A weekly review that writes what went well, what did not and at most 5 suggestions, and changes nothing (ADR-0059, Proposed; built as plan 38).
  - An evidence bar for changing the ETF paper rules (ADR-0036).
- **What does not exist:** a retro for a single day, a written definition of a mistake, a list of mistake codes, a mistake log, or a count of repeats.

## Bundle 1: the definition

The bundle was first shown on 2026-12-28. That dialog closed before it was answered; nothing was recorded, and the same bundle was asked again unchanged on 2026-12-29 (rule: a closed dialog is not an answer).

| # | Question | Options shown | Answer |
|---|---|---|---|
| 1 | What should count as a trader mistake in the daily retro? (Knob: no, a definition and not a number) | Process only (Recommended, confidence 80; changes with steady losses and few rule breaches): a broken rule or skipped step, win or lose; a losing trade that followed the rules is not one. Process plus judgment: also a reviewer's verdict that a rule-following call was poor; catches more, verdicts are opinion and harder to test. Any losing trade too: simple to count, punishes good decisions with bad luck. Not sure yet. | "Process plus judgment". (Not the favourite.) |
| 2 | Should a missed action count as a trader mistake? (Knob: no, a yes or no rule) | Only if a rule required it (Recommended, confidence 85; changes with many passed-over winners refused for one repeated reason): a required exit or flatten not done; a passed-over trade that later won is not one. Also passed-over winners: shows lost profit, uses hindsight, pushes toward more trades. No missed actions: simplest, a skipped required exit would go unlogged. Not sure yet. | "Also passed-over winners". (Not the favourite.) |
| 3 | Is a departure from a skill step a mistake when the trader logged it with its reason? (Knob: no) | Logged no, unlogged yes (Recommended, confidence 75; changes with logged departures that repeat and lose money): keeps ADR-0062 item 6. Every departure: strictest, needs a new ADR that supersedes ADR-0062 item 6. No departure: only hard-limit breaches count, unlogged skipped steps go unseen. Not sure yet. | "Logged no, unlogged yes". |

## Bundle 2: how the retro runs

| # | Question | Options shown | Answer |
|---|---|---|---|
| 4 | Which tracks should get a daily retro? (Knob: no, a fixed list) | All four (Recommended, confidence 65; changes with ETF retros that come back empty for weeks): the stock, crypto and options day traders and the daily ETF loop. Three day traders only: the ETF loop makes one keep-or-change call a day and already logs its reason; less to run, ETF mistakes go unlogged. Not sure yet. | "All four". |
| 5 | Who should write each trader's daily retro, given judgment calls now count as mistakes? (Knob: no) | Separate reviewer session (Recommended, confidence 80; changes if the usage cost is too high): a script lists rule breaches and a second AI session, not the trader, judges the calls; one more scheduled session a day. Trader's own session: no extra session, it grades its own judgment. Script only: cheapest and fully testable, cannot judge a call. Not sure yet. | "Separate reviewer session". |
| 6 | Should system failures (script crash, missed run, stale data) go in the same mistake log? (Knob: no) | Same log, own kind (Recommended, confidence 75; changes with operations rows drowning the trader rows): one place to look, never counted against the trader. Separate log: the trader log stays clean, two places to read each day. Not in the retro: smallest scope, a failure like the red cockpit check of 2026-12-28 would not be logged here. Not sure yet. | "Separate log". (Not the favourite.) |
| 7 | What should happen after the retro logs a mistake? (Knob: yes, the repeat count, start value 3, kept in config) | Log; repeats get suggested (Recommended, confidence 80; changes with a costly mistake that should not wait for repeats): every mistake is logged; a code that repeats 3 times goes to the weekly review as a suggestion; no rule changes by itself. Fix PR per mistake: fastest reaction, reacts to single events, many pull requests. Log only: no automation, repeats can sit unnoticed. Not sure yet. | "Log; repeats get suggested". |

## Bundle 3: one follow-up and the play-back

Found after bundle 1 and said in chat before this bundle: plan 40 holds that the hypothetical results of passed-over candidates "feed no gate, no rule and no count of attempts; they are a prompt for a question, not a result". Answer 2 has to fit under that line, so question 8 asks what a "winner" is and assumption b keeps the rows hypothetical.

| # | Question | Options shown | Answer |
|---|---|---|---|
| 8 | When does a passed-over trade count as a missed winner in the mistake log? (Knob: no with the first option) | Would have hit its target (Recommended, confidence 70; changes with too few rows to show a pattern): the hypothetical record ends with exit kind `target`; no number to tune. Any would-be gain: the hypothetical result is above 0R; most rows, small gains add noise. Not sure yet. | "Would have hit its target". |
| 9 | Play-back of round 20: is it right to record as a Proposed ADR? | Yes, record it (Recommended, confidence 80). Change something. Not sure yet. | "Yes, record it". |

The play-back shown with question 9:

Decided:

1. A mistake is a broken rule or a skipped step (process), or a reviewer's verdict that a rule-following call was poor (judgment). A loss alone is not a mistake.
2. A missed action is a mistake when a rule required it, or when it is a passed-over winner.
3. A departure logged with its reason is allowed; an unlogged one is a mistake (ADR-0062 item 6 kept).
4. A daily retro for all four tracks.
5. A script lists the breaches; a separate reviewer session, not the trader, judges the calls.
6. System failures go in a separate log.
7. Every mistake is logged. A code repeating 3 times becomes a weekly-review suggestion. No rule changes by itself. The 3 is a knob in config.

Assumed by Claude, queued for the owner's review:

- a. Three kinds of row, counted apart: process (a fact), judgment (an opinion), missed (hindsight).
- b. Missed-winner rows stay hypothetical: no dollar total, no result, no gate (plan 40).
- c. The ETF track has no skip log, so it gets no passed-over rows.
- d. Two severities: gross (a hard-limit breach, ADR-0062) and normal.
- e. A dollar figure on a process row only where the data computes it; blank otherwise.
- f. The repeat window: 3 times in 20 sessions.
- g. The run times are set in the plan's spec.

Open: nothing parked.

## Where the figures came from, and how sure they are

- "3 times" (question 7) and "20 sessions" (assumption f) are Claude's starting values, not measured. 20 is the session count ADR-0036 uses for a rule in force. Both are knobs in config; the first month of retro rows replaces the guess (confidence 40 that 3 in 20 is the right size).
- The confidence on each favourite is Claude's own estimate. No second agent checked the options before the dialogs.
- "What exists today" was read from the code and the day files of 2026-12-28 and 2026-12-29.

## Misses against `docs/interview/RULES.md`

- Question 2's option "Also passed-over winners" was shown without naming plan 40's line on hypothetical results. It was found after the answer and put to the owner in bundle 3 (question 8 and assumption b).
- Severity, the dollar figure and the run time were not asked; they are assumptions d, e and g, confirmed in the play-back.
- No stop conditions were asked for (rule 24). The plan's spec gives one for the owner to change: the scheduled task is switched off if the retro's usage crowds the trading sessions under ADR-0009.
- The model the reviewer runs on was not asked. It is an open question of the plan's spec, with a default.

## What follows

- ADR-0072 (Proposed) records the answers. Only the owner accepts it.
- `plan/45-daily-retro.md` plots the build. The scheduled task is created only after ADR-0072 is Accepted and the owner has seen one day run by hand.
- `docs/GLOSSARY.md`: departure, judgment mistake, missed winner, mistake, operations error, passed-over, retro.
