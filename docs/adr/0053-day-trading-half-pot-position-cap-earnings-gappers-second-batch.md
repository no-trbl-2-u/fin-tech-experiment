# ADR-0053: The day-trading pot may hold half its equity in one position and may trade a stock whose earnings are already out; one more counted past-data batch is allowed

- Status: Accepted (owner, 2026-12-11, in chat: "I accept ADR-0052 and ADR-0053"); the answers are in `docs/interview/round-11.md`
- Date: 2026-12-11
- Decided by: owner

It builds on ADR-0047, ADR-0049 and ADR-0051 and edits none of them.

## Context

On 2026-12-10 Claude listed what limits the day-trading paper stage: no edge in the tested rule, costs above the gross edge, IEX-only prices, decision latency, session length and usage, tight limits, a wide skip list. The owner asked for work to remove them "within reason" and answered five questions (round 11). Two answers change accepted records and reach the session of 2026-12-11; three are plotted work.

## Decision

For the day-trading paper stage only:

1. **Position cap: half the pot.** One position may be up to 50% of the pot's equity ($1,000 at the starting size), not 25%. **This changes ADR-0049 item 2 and, for this pot only, ADR-0017's 25% of equity a position.** `config/limits.yaml` is not edited and the daily track keeps 25%. Risk a trade stays 0.5% of the pot's equity (`CHARTER.md` s4), and so do the daily loss stop, the drawdown stops, long only and whole shares.
2. **Earnings already out may trade.** A stock whose earnings report is out before the open is no longer skipped for that reason. Earnings still to come today or in the next session, a halt, an offering, a deal and a legal or regulatory item are still skipped. Every decision is tagged by catalyst so the record splits by it. **This narrows the skip list the stage started with (ADR-0049 item 6, the pack's steps).**
3. **One more counted past-data batch.** One more run on past 5-minute bars of up to 6 other intraday setups, each an attempt on the same separate intraday list, read with the count corrected for all lines on that list, before 2024-12-02, holdout sealed. **This changes ADR-0047's "tested once".** Everything else of ADR-0047 stands.
4. **Data stays free.** No paid feed (`CHARTER.md` s3 unchanged). The gap between IEX and the full tape is measured after the fact from free delayed data.
5. **Workers read, the trader decides.** Sub-agents on a smaller model may do the session's reading (scan, bars, news, filings) and hand back short answers; the session that decides keeps only those and is the only one that writes a decision or runs an order or ledger command. This widens ADR-0051 item 3 (news and filings only) once it is built; until then ADR-0051 item 3 is the rule.

**Unchanged:** paper only; agents place no real order and move no money. One order path. The stage is a plumbing and gross-failure check, not evidence of an edge. The daily track, its limits, its trial registry and its evidence bar do not move.

**Not decided here:** a paid feed; risk above 0.5% a trade; fractional shares; code that watches the market and wakes the AI; a relay of short sessions; a usage budget; a crypto day-trading track; any real-money step.

## Options considered

- Data: stay free and measure the gap (chosen; Claude's favourite, confidence 70); a paid real-time full tape; leave data alone.
- Edge: a second counted batch (chosen; Claude's favourite, confidence 65); forward paper only; open-ended testing.
- Limits: keep them and widen the universe (Claude's favourite, confidence 70); position cap to 50% (chosen); risk to 1% a trade.
- Skip list: earnings already out only (chosen; Claude's favourite, confidence 60); keep the list; skip only halts and offerings.
- Usage: code watches and the AI wakes on a trigger (Claude's favourite, confidence 75; not chosen); workers read, the trader decides (chosen); a relay of short sessions; measure and budget first.

## Evidence

- `docs/experiments/intraday-orb-test-2026-12-08.md`: every tested version lost after costs; a second batch raises the count the reading must correct for.
- `docs/experiments/analysis-day-trader-skill-2026-12-08.md`: IEX is about 2.5% of market volume (confidence 90 on the fact, 70 on the effect).
- Weak or missing: no result shows that a larger position, or trading after earnings, helps. A stock that gapped on earnings moves more: the stop can be passed at the open of a bar, and the loss can be above the planned risk. Half the pot in one share also means two positions use all the cash. Nothing measures what the reading sub-agents save.

## Consequences

- With half the pot a position, the risk line ($10 at the starting size) binds more often than the cap, and a share priced between a quarter and half the pot now fits.
- The gross-failure line "any trade that passed a limit of the pot" is read against the 50% cap.
- The intraday attempt list grows to at most 12 lines, and the pass mark's count correction with it.
- The day's record gains a catalyst tag per decision.

## What would change this

- Losses above the planned risk on earnings-day trades, or the daily loss stop tripping on two positions.
- The second batch's result, and the owner's reading of it.
- The measured IEX gap: a large one reopens the paid feed.
- The first sessions' measured usage: a large one reopens the levers not chosen.
