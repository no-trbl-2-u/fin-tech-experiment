# ADR-0054: Crypto joins the day-trading track: tested on past bars first, a 24-hour day, any USD coin, its own $2,000 pot

- Status: Proposed (owner's answers, 2026-12-11)
- Date: 2026-12-11
- Decided by: owner (round 11, `docs/interview/round-11-crypto.md`)
- Number: written as 0053 (pull request 233); moved to 0054 on 2026-12-11 because the owner's Accepted stock-pot ADR also took 0053 (`plan/pending/crypto-floor-top5.md`, D?adr-0054)

## Context

The day-trading track (ADR-0048, ADR-0049) trades US stocks only: `scripts/daytrade_order.py` sends `us_equity` orders, `engine/daytrade/decision.py` accepts 1-5 letter symbols, and the scan reads US stocks. The owner asked to add crypto. Crypto trades 24/7, so the stock track's opening range and 15:50 flat-by do not carry over, and Alpaca charges a 0.25% taker fee per side where stocks pay none.

## Decision

1. A rule-based crypto day trade is tested on past bars dated on or before 2024-12-02, after fees, before any crypto day-trading paper order (the plan 29 pattern; ADR-0044's "simulated first").
2. The crypto day is 24 hours long and ends at 00:00 UTC: every crypto position is flat by then and the daily limits reset.
3. The universe is any coin Alpaca trades against USD, filtered only by data and liquidity floors the plan states.
4. The crypto day trader has its own virtual $2,000 pot, separate from the stock day-trading pot and from the daily sleeve.

## Options considered

- Order: past data first (chosen); straight to paper; both in parallel.
- Hours: stock hours only (Claude's favourite, not chosen); a 24-hour day (chosen); overnight holds (not day trading).
- Coins: BTC and ETH (Claude's favourite, not chosen); top 5 by volume; any Alpaca USD coin (chosen).
- Pot: the stock pot shared (not chosen); a separate pot (chosen), $2,000 (chosen over $1,000 and $5,000).
- Day end: 00:00 UTC (chosen); 16:00 New York.

## Evidence

- `config/costs.yaml`, crypto section: fee 25 bps per side from Alpaca's crypto-fee page (confidence 85); spread and slippage are guesses, not measured.
- `docs/adr/0044-crypto-simulated-first-then-same-sleeve.md`: BTC and ETH held or on a trend failed the gate's drop limb on 2021-2024.
- `docs/experiments/intraday-orb-test-2026-12-08.md` (I-0001): the stock opening-range test failed against SPY after costs, and its sign depended on the assumed costs.
- Weak: no crypto intraday result exists yet; small coins have short histories and wide spreads.

## Consequences

- A second day-trading pot, ledger and set of limits to build once a paper stage is decided.
- A 24-hour day means a paper stage cannot run inside one Claude session; how it would run is left to that later decision.
- Small coins add survivorship risk (coins delisted before today are missing from Alpaca's current asset list); the plan must say how it handles that.
- ADR-0044's single sleeve is about the daily track and is unchanged; this pot belongs to the day-trading track, like the stock pot of ADR-0049.

## What would change this

- The past-data test failing after fees in every version (as I-0001 did for stocks).
- Measured crypto spreads far above the assumed ones.
- The owner choosing a paper stage design that needs different hours or pot rules.
