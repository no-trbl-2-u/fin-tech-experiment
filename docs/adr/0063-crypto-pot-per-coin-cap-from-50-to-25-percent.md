# ADR-0063: The crypto pot's per-coin position cap goes from 50% to 25% of the pot's equity, so the money is not wrapped up in one coin

- Status: Accepted (owner, 2026-12-17, round 18, answer 7: "25% ($500)", the owner's number; play-back confirmed the same day: "Correct, record it"; `docs/interview/round-18.md`). Until then: Proposed (owner's chat answer, 2026-12-12; the 25% was the example figure the owner was shown)
- Date: 2026-12-12
- Decided by: owner

## Context

ADR-0056 item 5 gave the crypto pot "one coin at most 50% of the pot's equity", from the owner's answer "0.5% risk, 50% cap" (`docs/interview/round-11-crypto.md`, question 13). The value is `max_position_pct: 50` in `config/crypto_daytrade.yaml`. ADR-0056 itself is still Proposed.

The owner, 2026-12-12, in chat: "does crypto only do the top 5 coins? I want crypto trader for allow for all coins which will provide more freedom to trade in instead of wrapping all the money up all day in the same coin".

Facts checked the same day:

- The top 5 applies only to the past-data test (plan 36, `docs/interview/round-11-crypto.md` question 7). The live paper trader may trade any Alpaca USD coin except stablecoins (ADR-0056 item 4; `engine/cryptotrade/coins.py`).
- Its scan lists the top 10 by dollar volume of the last 60 minutes (`.claude/skills/crypto-trader/SKILL.md`, "Finding coins"). That is a reading list, not a trading limit.
- One coin may take half the pot. With a stop 1% under the entry, the first trade is sized at the cap: the dry buy of 2026-12-11 was 0.021440009 BTC, $1,000, "decided_by position_cap" (`docs/experiments/crypto-sessions/2026-12-11.md`). Two such trades use the whole pot.

Asked what should change, the owner chose "Both": a wider scan, and a smaller per-coin cap. The option shown for the cap was 25% (up to 4 positions at once). The owner did not state a number.

## Decision

1. The crypto pot's maximum position in one coin goes from 50% to 25% of the pot's equity. This changes only the per-coin cap in ADR-0056 item 5.
2. 25% is the example figure the owner was shown. It is not a figure the owner stated. The owner sets the number when accepting this ADR; if the owner names another number, that number replaces 25% here and in the chunk that applies it.
3. Nothing else changes: risk a trade 0.5% of the pot's equity, no daily trade cap, the 3% daily loss stop and the drawdown latches, the $2,000 pot, the hours, the exits.
4. The wider scan (more coins listed, any listed coin may be traded as today) is not a limit and does not wait for this ADR. It is plotted as its own chunk in plan 37.

## Relation to ADR-0056

ADR-0056 is Proposed, not Accepted, and it is not edited. This ADR amends item 5's per-coin cap only. If the owner accepts both, this ADR's cap governs and the rest of ADR-0056 stands as written. If the owner accepts this one and not ADR-0056, the pot still runs on `config/crypto_daytrade.yaml`, and only the cap value changes. Items 1 to 4 and 6 of ADR-0056, and the other parts of item 5, are untouched.

## Options considered

- Keep 50% (ADR-0056 item 5). Two good trades fill the pot, and a coin that stalls holds half of it for the day (the stock pot's lesson of 2026-12-11, ADR-0062 Context). Not chosen by the owner.
- 25%, up to 4 positions at once (the example shown; chosen by the owner as the direction).
- 20% or 10%: more positions, smaller wins. Not shown to the owner.
- A cap on the pot's total in coins, or on positions held at once: not asked; not proposed.

## Evidence

- `config/crypto_daytrade.yaml`: `pot_usd: 2000`, `risk_per_trade_pct: 0.5`, `max_position_pct: 50`, `min_order_notional_usd: 10` (confidence 50 that $10 is Alpaca's figure; "to be read in chunk 37.4").
- `engine/cryptotrade/decision.py`, `size_order`: quantity is the least of risk dollars over the stop distance, the position cap over the entry price, the cash over the entry price and a fixed ceiling; then floored to the coin's increment; refused below the asset's minimum size or the minimum notional.
- `docs/experiments/crypto-sessions/2026-12-11.md` and `results/cryptotrade/2026-12-11.md`: the first session. The dry buy was sized by the 50% cap; the live session found no setup, took no trade, so the pot ended at $2,000.00 with 0 fills. There is no live evidence yet on concentration. This is one day.
- `docs/adr/0062-day-trader-may-sell-by-its-own-judgment.md` (Context): on the stock pot four buys used $1,866 of $2,000 by 12:00 and cash sat idle all day. That is the same problem in another pot, not proof for coins.
- `docs/adr/0051-first-day-trading-paper-day-growing-caps-and-helpers.md` and `docs/adr/0053-day-trading-half-pot-position-cap-earnings-gappers-second-batch.md`: the stock pot moved from 25% to half the pot on 2026-12-11. The owner has gone the other way for coins.
- `docs/interview/round-11-crypto.md` question 13: the owner chose 50% over the past-data test's 25%. Plan 36's run uses 25% (ADR-0056, Options considered).

## Sizing: what a 25% cap does (worked from the code)

The pot is $2,000, so risk a trade is $10 and the cap is $500 (it is $1,000 now). Position size from risk alone is $10 divided by the stop distance as a fraction of the entry.

- The cap decides the size whenever the stop is closer than 2% to the entry (today: closer than 1%). A stop 1% away is sized $500, not $1,000, so the money at risk is $5, not $10 (0.25% of the pot).
- A stop 2% or wider is sized by risk, as today: $10 at risk, up to $500 position. A stop 0.5% away would be $2,000 by risk, cut to $500 at 25% ($2.50 at risk) and to $1,000 now ($5 at risk).
- So risk per trade stays 0.5% as the ceiling, and falls below it more often. The pot makes smaller bets on tight stops. This is the cost of the change.
- The minimum order notional does not interact badly. A $500 cap is far above the $10 floor, and a sizing under $10 would need a stop wider than the entry price itself. So a 25% cap does not make sizing refuse a trade for `below_min_notional` any more often, and not for `zero_qty` either, because the position and the increment are far larger than one step.
- One thing is not checked: `below_min_order_size` (the asset's own minimum size from Alpaca's asset record). No coin's record was read for this ADR, so whether a coin has a minimum size worth more than $500 is not known; chunk 37.4 reads Alpaca's figures.
- The cash limit now bites later: four positions at $500 use the pot, so the fifth entry is cut by cash (`decided_by cash`), as the second is today at 50%.
- The fee is 0.25% a side of the position, so a trade at the cap pays up to $1.25 in, $1.25 out at $500. Fees fall with the position and the share of risk they take stays the same.

## Consequences

- Up to four coins can be held at once, so one stalled coin ties up at most a quarter of the pot, and the session can take a second and third setup while it waits.
- Smaller positions earn and lose less each. A trade that would have made 3% on $1,000 ($30) makes $15 at $500.
- Wins are no longer concentrated, and a pot that holds four coins in one market that moves together may still lose together; four crypto positions are not four independent bets.
- Applying it is one number in `config/crypto_daytrade.yaml` and its tests (plan 37, chunk 37.?cpt-cap-25), held on this ADR being Accepted. The skill reads the cap from `status`, so its text does not change.
- Paper results stay evidence of plumbing and gross failure (charter stage 3), not of an edge.

## What would change this

- The owner naming another number, or keeping 50%.
- A month of paper fills (charter stage 3 asks for 30) showing that the smaller cap leaves the pot idle (cash left over most of the day, entries refused with `cap`), or that the tight-stop trades are too small to cover fees.
- Reading Alpaca's real minimum order notional and minimums by coin (plan 37, chunk 37.4), if one turns out above $500 for a coin worth trading.
- A rule on the pot's total in coins, or positions at once, asked for by the owner.
