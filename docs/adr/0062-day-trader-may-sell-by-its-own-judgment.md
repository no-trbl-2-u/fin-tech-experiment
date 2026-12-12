# ADR-0062: The stock day trader may sell a position by its own judgment, to free cash for a trade it judges better

- Status: Accepted (owner, 2026-12-12, in chat: "approve the ADR (but have the agent log it's logic for any behavior outside the rule within the analytics)"; asked which rule, the owner chose "The skill's whole procedure")
- Date: 2026-12-12
- Decided by: owner

## Context

The day-trading paper session can only buy. Each buy is one bracket (a stop and a target held by Alpaca); the session may not sell or cancel, and whatever is left is sold by the flatten task at 15:50 New York time (`.claude/skills/day-trader/SKILL.md`, "Never cancel an order or sell a position by hand"; `scripts/daytrade_order.py` has no sell command).

On the first paper day (2026-12-11) four buys used $1,866 of the $2,000 pot by 12:00. No stop or target was hit, so no cash came back and the session entered nothing for the rest of the day. One position (DAL) sat at a small loss the whole afternoon.

The owner, 2026-12-12: "if a buy stalls, it'll hold up our cash all day and we'll have a dead day. Would it be at all possible for the agent to determine what some other trades could potentially earn, while the money is tied up, and then if the calculated odds offer something more desirable, we untie our money, sell the stocks (even at a few $ loss) and move on to the next trade? Yes, that would mean amending the ADR to allow for the agent to directly sell shares." Offered four designs, the owner chose "Free judgment" over a rule-gated swap, a time stop and collecting data first.

## Decision

In the stock day-trading paper stage the session may sell any position of the pot, whole, at any time inside the session, when it judges that another trade is the better use of the cash. It is the session's own call; no fixed test gates it.

What stays fixed:

1. **One path.** A sell goes only through a new `sell` command of `scripts/daytrade_order.py`. It writes the decision record first, cancels that position's bracket legs, sends one market sell for the whole position, and follows it to a final state. No other tool sells or cancels (the skill's rule stays for everything else).
2. **A reason on the record.** The decision record of a sell names: the position sold and its result so far in dollars and in R; the trade the cash is for, or "none yet"; and the inputs read (bars, quote), as a buy's does.
3. **What the sold trade did next is recorded.** The day's analytics follow each sold position to the flat-by time on the same bars and record what holding would have given, marked hypothetical, beside what the replacing trade gave. This gates nothing; it is how the owner sees whether selling helped.
4. **Paper only, the pot's limits unchanged.** Risk a trade, the position cap, the entry window, the daily loss stop, the latches, the governor and the flatten all apply as before. A sell is never a short: it sells at most what the pot holds.
5. **The gross-failure lines of DT-0001 stand**, with one changed: an order "sent by a path other than `scripts/daytrade_order.py`" still fails the stage; a `sell` through that script does not.
6. **Every departure from the skill is logged with its reasoning (the owner's condition of acceptance).** Whenever the session does anything other than what a step of `.claude/skills/day-trader/SKILL.md` says (an entry, a sizing, an exit, a timing, a skipped or added step, not only a sell), it records at that moment which step, what it did instead and why, and the record lands in the day's analytics (`results/daytrade/analytics/DATE.json`) and in the weekly review's count. Logging is not permission: the hard limits of the skill and of this ADR (one order path, paper only, the pot's limits, no order tool but the script) may not be departed from, and a breach of one is still a gross failure of DT-0001 whether logged or not.

## Options considered

- Free judgment (chosen by the owner).
- A rule-gated swap (Claude's favourite): sell only a position held 60 minutes or more, between -0.5R and +0.5R, when a new setup has passed every entry check and only cash blocks it; at most two a day. Easier to judge afterwards, less churn. Not chosen.
- A time stop only, sold by the script with no judgment. Not chosen.
- Collect two weeks of the passed-over-candidate record first (plan 40). Not chosen.

## Evidence

- `daytrade-ledger` branch, `ledger.jsonl`, 2026-12-11: four buys, no exit before the flatten, cash $133.65 from 12:00; the session's own account in its transcript ("No new entries were taken after 12:00 because only $133.65 of cash was left").
- `docs/experiments/analysis-day-trader-skill-2026-12-08.md`: the pack this stage follows has no discretionary sell either, and its one printed example averages -0.062 R before costs on 28 decided trades.
- Weak or missing, and it matters: one day. Nothing shows that this AI, or any, can estimate which of two intraday trades is better (ADR-0049 evidence: no public AI agent beat buy-and-hold after costs over six months or more). Every swap pays the spread twice on a thin IEX quote. A sale "at a few dollars' loss" realises a loss that the stop might not have. Free judgment gives no fixed rule to test afterwards; item 3 is the only measure.

## Consequences

- The session can keep trading after the cash is used. More trades, more records, more spread paid.
- The skill's "never sell by hand" becomes "sell only with `daytrade_order.py sell`". The flatten and the wrap-up are unchanged.
- Built as chunks of plan 35 (the `sell` command, the skill text, the analytics of a sold trade, the departure log). Until they are built and on `main`, the session still cannot sell.
- The crypto day trader is not changed by this ADR.
- DT-0001 gets a dated change before the first session that may sell.

## What would change this

Two weeks or more of item 3's record showing that sold positions, held instead, would have given more than their replacements after costs; or the owner choosing the rule-gated swap or a time stop instead.
