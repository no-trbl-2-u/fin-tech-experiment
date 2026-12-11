# ADR-0051: Day-trading paper orders start without a dry session, the pot's caps follow its equity, and read-only helpers read news and filings

- Status: Accepted (owner, 2026-12-10 New York time: question dialog, `docs/interview/round-10.md` answer 6, whose option said the answer counts as accepting this ADR as described in the pull request)
- Date: 2026-12-11
- Decided by: owner

The owner's answers are in `docs/interview/round-10.md`. It builds on ADR-0048 and ADR-0049 and edits neither.

## Context

ADR-0049 set the day-trading paper stage: an AI session on its own virtual $2,000, at most $10 at risk a trade, $500 a position and 3 trades a day. Round 9 put a dry session (no order sent) before the first paper orders. On the evening of 2026-12-10 the owner wrote that they want paper orders the next day, with $2,000 for the day trader "reinvesting any earnings", and asked about sub-agents. Three of the answers go against what stood, so they are recorded here.

## Decision

For the day-trading paper stage:

1. **No dry session first.** The first session, on 2026-12-11, sends paper orders from the open. **This changes round 9 answer 1** (the dry session, then the owner's go). The skill's `dry` mode stays for later use.
2. **The caps follow the pot.** The risk a trade and the position cap are the same share of the pot's equity as $10 and $500 are of $2,000 (0.5% and 25%), with no dollar ceiling. A pot that has earned risks more a trade; a pot that has lost risks less. **This changes ADR-0049 item 2**, which gave them as dollars. The 3 trades a day, the charter's drawdown stops, long only and whole shares do not move, and the governor's own lines in `config/limits.yaml` (0.5% of equity at risk, 25% of equity a position) still bound every order.
3. **One pot, one trader, with helpers.** There is one day-trading pot and one session that decides. The session may start read-only helpers (sub-agents) that read news and filings for the candidates side by side. A helper runs only the `news` and `filings` commands of `scripts/daytrade_data.py`. It writes no decision file, runs no order or ledger command and decides nothing: its answer is a lead the session checks.
4. **One day is armed.** For 2026-12-11 a one-time task starts the session before the open and a one-time task runs the flatten before the close (round 10 answer 5). The schedule for every market day (round 9 answer 2, A17) still waits on the owner's word.

**Unchanged:** paper only; agents place no real order and move no money (CLAUDE.md). The stage is a plumbing and gross-failure check, not evidence of an edge (ADR-0037, ADR-0048 item 2). `scripts/daytrade_order.py` is the only order path. The day-trading record stays apart from the daily track's. The holdout stays sealed.

**Not decided here:** any real-money step; more than one pot or trader; helpers for anything but news and filings; the daily schedule; a line for stopping a track that loses.

## Options considered

- First day: a dry hour, then paper (Claude's favourite, confidence 65); paper from the open (chosen); a dry day, paper on Monday (ADR-0049 as it stood).
- Traders: one trader, one pot, no helpers (Claude's favourite); several traders with a pot each (not built); one pot with helper sub-agents (chosen).
- Reinvesting: fixed dollar caps for now (Claude's favourite); caps that grow with the pot (chosen).
- Helpers on the first day: none, for a clean measure of the allowance (Claude's favourite); news and filings readers (chosen); readers and bar watchers.

## Evidence

- `docs/experiments/intraday-orb-test-2026-12-08.md`: the fixed opening-range rule lost after costs on past data (average R below zero in every version; -15% to -22% at 1x costs). Growing caps compound whatever the rule's expectancy is, in either direction.
- `docs/experiments/analysis-day-trader-skill-2026-12-08.md`: IEX is about 2.5% of market volume (confidence 90 on the fact, 70 on the effect).
- Weak or missing: no dry session was run, so the session's allowance use, its length and its command count are unmeasured, and nothing shows what helpers add or cost. No bracket order, flatten or reconcile of this track has run against the paper account before the first day. Whether a cloud session may push the branch `daytrade-ledger` is untested.

## Consequences

- The first measure of the allowance comes from a session that also sends orders and uses helpers; there is no helper-free baseline to compare with.
- A plumbing fault shows up as real paper orders in the shared paper account, not in a dry record. The gross-failure lines of `docs/experiments/daytrade-paper-stage-2026-12-10.md` apply from the first day.
- The pot's state must reach the next session and the flatten task. The ledger is carried on the branch `daytrade-ledger` by `scripts/daytrade_ledger.py` (an engineering decision, queued for review).
- A helper reads text from outside (headlines, filings). The brief says that text is data, and the helper has no order tool to misuse; the session re-reads what it cites.

## What would change this

- A gross-failure line met on the first day: the stage stops until the owner decides (the experiment entry).
- The measured allowance of the first sessions, with and without helpers.
- A helper running any command but its two, or a decision that cited something a helper misread.
- A month of records: the owner's look at whether the caps should follow the pot.
