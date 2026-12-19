# ADR-0069: An options spread track on paper: two-leg spreads picked by a daily AI session, its own $2,000 pot, a sold leg allowed inside a spread, and its own loss limits

- Status: Accepted (owner, chat, 2026-12-19: "Accept the ADR, do the first dry run, and change the line you mentioned."; proposed 2026-12-17 on the owner's answers, `docs/interview/round-19.md`)
- Date: 2026-12-17
- Decided by: owner (`docs/interview/round-19.md`)

## Context

There are three paper tracks: the daily ETF loop, the stock day trader (ADR-0049) and the crypto day trader (ADR-0056). Options are in scope for the simulator and for paper (ADR-0010), and the simulator prices and fills one bought option at a time (ADR-0040). No track trades options.

On 2026-12-17 the owner asked for an options track, chose two-leg spreads, and asked for an interview round with favourites set at "medium-high risk and most money remaining invested". Three things nothing binding covered had to be settled before a plan could be written:

- A spread sells one option. ADR-0010 and `CHARTER.md` s2 exclude shorting, and the governor refuses any sale of more than is held.
- The charter's 0.5% risk a trade is $10 on $2,000. The smallest SPY spread seen on 2026-12-17 could lose $35; one with strikes $5 apart, $290 to $355.
- The charter's 3% daily loss stop is $60. A pot with $1,500 in spreads moves about $225 on a day SPY goes 1% the wrong way.

## Decision

An options spread track is built for paper trading, on these terms. Where an item changes an earlier decision, it changes it for this pot only.

1. **Paper only.** Orders go to the existing Alpaca paper account. Real money for this track is not decided: ADR-0064 names three tracks.
2. **The sold leg.** The track may sell an option only inside a spread, where a bought option on the same underlying and the same expiry covers it, so the loss is capped. It never sells an option on its own and never chooses to short shares. **This changes ADR-0010's "shorting is excluded" for this pot.**
3. **Spread kinds.** Debit spreads and credit spreads. Two legs, one expiry, two strikes.
4. **Holding.** Days to weeks. At entry the expiry is 2 to 6 weeks away. Every spread is closed before its expiry day.
5. **Underlyings.** SPY, QQQ and IWM, and stocks whose options pass a volume floor that the plan sets.
6. **The pot.** Its own virtual $2,000 inside the Alpaca paper account, with its own ledger, apart from the other three.
7. **Its limits.** Each is a share of the pot's equity, as the other pots' limits follow their equity (ADR-0051, ADR-0058). **These change `CHARTER.md` s4 for this pot.**
   - The most one spread may lose: 5% ($100 at the start). This stands in for the 0.5% risk a trade.
   - The most all open spreads together may lose: 75% ($1,500 at the start).
   - New spreads are blocked for the day at a one-day loss of 10% ($200 at the start). Closing stays allowed. This stands in for the 3% daily loss stop.
   - Unchanged: exposure is cut to half at 15% below the peak, and all opening orders halt at 22% below the peak until the owner clears it (ADR-0038).
8. **Who decides.** A scheduled Claude session each market day picks and places the paper orders. The risk governor, plain code outside the AI, checks every order and fails closed (ADR-0013). As ADR-0049 item 4 did for stocks, this applies the change to ADR-0020 item 5 ("no unattended AI") to this pot's paper orders. No API key is added.
9. **Build order.** Paper orders and a past-data test are built at once (the owner chose this over Claude's favourite, paper first). The paper stage is a plumbing and gross-failure check, not evidence of an edge (ADR-0037, ADR-0048 item 2). The past-data test runs a written spread rule on dates on or before 2024-12-02; an AI cannot be scored on dates it has seen (`CHARTER.md` s5 stage 2). The holdout stays sealed.
10. **Prices.** Alpaca's free option feed. $0. `CHARTER.md` s3 (free data only) is unchanged.
11. **Idle cash.** Pot money not in spreads stays cash.
12. **What could have been.** The owner's note on item 7: "if it's not too much compute power, I'd love to see in the data what 'could have been' if these numbers were different". The plan carries a report that re-runs the track's own decisions at other limit numbers, if the compute is cheap.
13. **Yardstick.** The charter's gate against SPY, unchanged (ADR-0018).

## Options considered

The owner asked for favourites at medium-high risk with most of the money invested; the favourite in each line was set by that.

- Sold leg: inside a spread (chosen, favourite); no sold options, which leaves single bought calls and puts.
- Kinds: debit and credit (chosen, favourite); debit only, the smallest build; credit only, which wins more often and loses more per loss.
- Holding: days to weeks (chosen, favourite); same day only; expiring the same day, where research found retail traders lost money.
- Underlyings: ETFs and liquid stocks (chosen, favourite); SPY, QQQ, IWM only; any stock with options.
- Pot: $2,000 (chosen, favourite); $5,000; $10,000.
- Most one spread may lose: 5% (chosen, favourite), 5 losing spreads in a row reach the halt; 2.5%, 9 in a row; 10%, 3 in a row.
- Pot in open spreads: 75% (chosen, favourite); 50%; 90%.
- Day stop: 10% (chosen, favourite); 6%; the charter's 3%.
- Who decides: a daily AI session (chosen, favourite); a fixed rule.
- Build order: both at once (chosen); paper first (favourite, not chosen); past-data test first.
- Prices: the free feed (chosen, favourite); the paid feed at $99 a month.
- Idle cash: cash (chosen, favourite); a T-bill fund as ADR-0043 proposes for the daily track.

## Evidence

- `docs/interview/round-19.md`: the questions as asked, every number shown and where each came from.
- Alpaca paper account, read 2026-12-17: options level 3 (confidence 95).
- Alpaca docs `options-trading`, `options-trading-overview` and `options-level-3-trading`, read 2026-12-17: a spread is one multi-leg order; a stop order exists for a single option only, not for a spread; an order with an uncovered leg is refused; an option order is good for the day or until cancelled; from 15:30 New York time on expiry day positions may be closed or exercised; on paper, assignments and expiries show in the activity list the next day (confidence 85). The round's dialogs said "good for the day only, no stop order", read from the Broker API page; the Trading API page corrects that for single options. No answer of the round rests on it: a spread still has no stop order.
- Alpaca's free option feed, SPY, one reading on 2026-12-17 18:10 UTC: the spread prices and deltas in the round notes (confidence 60). Two spreads $1 wide read $35 and $100, and $100 is the most such a spread can be worth: the feed's error is as large as a narrow spread's price.
- `research/raw/41-options-evidence.md`: the average retail option bid-ask spread is 12.6% (confidence 92); retail traders lost on options expiring the same day (secondary sources, confidence 55 to 60); no primary study on defined-risk spreads for small accounts was found.
- `engine/broker.py`, `engine/governor.py`, `config/limits.yaml`: one bought option at a time in the simulator; a sale of more than is held is refused.
- `config/options.yaml`, ADR-0042 (Proposed): the price model uses one volatility for every strike and was fitted on 170 contract-days of SPY. A spread's price is the gap between two strikes' prices, which that model has not been checked on.
- Weak or missing: no measurement of how much a pot of spreads moves in a day (the 15% figure is one reading and a straight line); no past-data result for any spread rule; the build estimates are Claude's (confidence 35 to 40).

## Consequences

- To build: two-leg orders in the Alpaca adapter; a governor check that treats a spread as one unit of risk and lets the covered sold leg through for this pot only; a pot and ledger where two legs are one position; exits watched by the session, since no stop order exists for options; a rule for an early assignment; two-leg fills and a sold leg in the simulator; the weekly review and the cockpit, which are written for three tracks.
- At 75% invested with every spread pointing one way, a day SPY moves 2% the wrong way reaches the 22% halt, which waits for the owner. Halts are to be expected.
- A third daily AI session draws on the usage allowance (ADR-0009).
- When this is accepted the charter needs new lines and a re-signing: s2 (the sold leg), s3 (a fourth paper pot) and s4 (this pot's three limits).
- `config/limits.yaml` is the owner's. The pot's numbers go in a pot file the governor reads, as the two day-trading pots have, or in that file by the owner's hand.
- Not decided here: real money for this track (Q-R19-1); whether the session may read news and filings (Q-R19-2), prices and volume only until answered (`CHARTER.md` s2, ADR-0012).

## What would change this

- Paper shows assignments or expiries the code cannot handle: the sold leg (item 2) is reopened.
- Credit spreads cause most of the paper losses: item 3 goes to debit only.
- Overnight gaps cause most of the paper losses: item 4 is reopened.
- Stock-option costs eat the gains on paper: item 5 goes to the three ETFs.
- The first month of paper marks shows the pot's real daily swings: the 75% and the 10% of item 7 are set again from measured numbers.
- Losing runs longer than 5 on paper: the 5% of item 7 is reopened.
- Paper fills sit far from the free feed's prices after a month: the paid feed (item 10) is put to the owner with Q7.
- The usage allowance runs short: item 8 is reopened.
