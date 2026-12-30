# ADR-0072: A mistake is a broken rule, a poor call or a missed winner; a daily retro logs each one for every track and changes nothing

- Status: Proposed (owner's answers, 2026-12-29 and 2026-12-30: `docs/interview/round-20.md`)
- Date: 2026-12-30
- Decided by: owner

## Context

The owner asked on 2026-12-28 for a scheduled retro for each trader each day, with mistakes logged "so we can make adjustments if need be", and to agree what a mistake is. Today each track's day file holds its trades, its passed-over candidates and its logged departures (plan 40), and a weekly review writes a retro and suggestions (ADR-0059). Nothing looks at one day, no file says what a mistake is, and a departure is free text with no code, so repeats cannot be counted.

## Decision

1. **Three kinds of mistake, counted apart.**
   - **Process:** a rule was broken, or a step of the skill or a rule-required action was skipped. Win or lose. This is a fact a script or a cited record shows.
   - **Judgment:** the trader followed its rules and a reviewer finds the call was poor on what was known when it was made. This is an opinion and is marked as one.
   - **Missed winner:** a candidate the trader passed over whose hypothetical record ends at its target. This is hindsight and is marked hypothetical.

   A losing trade is not a mistake by itself.
2. **Departures.** A departure from a skill step that the trader logged with its reason is not a mistake. An unlogged departure is a process mistake. ADR-0062 item 6 stands unchanged: logging is not permission, and a breach of a hard limit is a gross failure whether logged or not.
3. **Every track gets a daily retro:** the stock day trader, the crypto trader, the options spread trader and the daily ETF loop.
4. **A script lists the facts; a separate reviewer session writes the opinions.** The script finds the process rows and the missed-winner rows from the track's own records. A scheduled AI session that is not the trader's session adds the judgment rows. The reviewer cannot add, change or remove a row the script wrote.
5. **System failures go in a separate log.** A script crash, a missed run or stale data is an operations row in its own file, never in the mistake log and never counted against a trader.
6. **Every mistake is logged. A repeat becomes a suggestion.** A mistake code seen 3 times inside the track's last 20 sessions goes to the weekly review as a suggestion (ADR-0059). The 3 and the 20 are knobs in config. The plan counts session days, so several rows of one code on one day are one time; that reading is Claude's and is queued for the owner's review.
7. **The retro changes nothing.** It changes no rule, limit, config, skill or scheduled task, opens no plot and sends no order. An adjustment happens only by the owner's word, and a change to the ETF paper rules still has to pass ADR-0036.
8. **Missed-winner rows stay hypothetical.** They carry the hypothetical result in R and no dollars, are added to no result and feed no gate, loop or registry (plan 40). Their count is always shown beside how many passed-over candidates of the same reason ended at their stop.

Assumptions the owner confirmed in the play-back, which the plan may refine: two severities (gross for a hard-limit breach or a gross-failure line, normal otherwise); a dollar figure on a process row only where the data computes it; the ETF track has no skip log and so no missed-winner rows; the run times are set in the plan.

**Unchanged:** paper only; ADR-0062; ADR-0036; ADR-0059's cap of 5 suggestions; the tracks' records stay apart (ADR-0048 item 4); the holdout is not read.

**Not decided here:** any adjustment a repeat suggests; which model the reviewer runs on; a cockpit view of the mistake log; real money.

## Options considered

- What a mistake is: process only (Claude's favourite, confidence 80; not chosen); process plus judgment (chosen); any losing trade too.
- Missed actions: only if a rule required it (Claude's favourite, confidence 85; not chosen); also passed-over winners (chosen); none.
- What makes a passed-over candidate a winner: it would have hit its target (chosen; confidence 70); any gain above 0R.
- Logged departures: allowed, unlogged is a mistake (chosen; confidence 75); every departure a mistake, which would supersede ADR-0062 item 6; no departure a mistake.
- Tracks: all four (chosen; confidence 65); the three day traders only.
- Who writes it: a separate reviewer session (chosen; confidence 80); the trader's own session; a script only.
- System failures: the same log with their own kind (Claude's favourite, confidence 75; not chosen); a separate log (chosen); not in the retro.
- After a mistake: log, and a repeat is suggested (chosen; confidence 80); a fix pull request for each mistake; log only.

## Evidence

- `docs/interview/round-20.md`: the questions, the options shown and the owner's answers.
- `plan/40-trading-analytics.md`: the day records the retro reads, and the line that a passed-over candidate's hypothetical result feeds no gate, rule or count of attempts and is "a prompt for a question, not a result". A suggestion for the owner is read here as that prompt.
- `docs/adr/0062-day-trader-may-sell-by-its-own-judgment.md` item 6, `docs/adr/0059-weekly-review.md` item 4, `docs/adr/0036-evidence-bar-for-rule-changes.md`.
- Weak or missing: no research file was read on how trading desks define or log mistakes. The repeat size (3 days in 20 sessions) is a starting guess, confidence 40. Nothing yet shows whether an AI reviewer's judgment rows are steady from one run to the next; the plan measures it.

## Consequences

- One more scheduled AI session a day and one more pull request a day. Its usage counts under ADR-0009.
- Judgment rows and missed-winner rows can push toward more trades or toward second-guessing sound calls. Keeping the three kinds apart, marking opinion and hindsight, and showing passed-over losers beside winners are the guards.
- A mistake has a code from a fixed list, so a week's or a month's counts can be compared. A mistake that fits no code is logged as `other` with words; a repeating `other` is the sign a code is missing.
- No adjustment is automatic. A single costly mistake waits for the owner to read it.

## What would change this

- Judgment rows that differ widely between two runs of the reviewer on the same day.
- Missed-winner suggestions that, when followed on paper, add trades and lose money.
- Retros for a track that come back empty for weeks.
- The reviewer's usage crowding the trading sessions under ADR-0009.
- A costly mistake that sat unseen because it had not repeated.
