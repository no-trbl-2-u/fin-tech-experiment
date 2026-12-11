---
date: 2026-12-11
---

## Edit plan/README.md
~~~ old
| 34 | Stops in the daily simulator, five daily screens as candidates, and an agent spend ledger, each held on the owner's word | [34-held-stops-screens-spend.md](34-held-stops-screens-spend.md) |
~~~
~~~ new
| 37 | A crypto day trader trades a separate $2,000 paper pot in a daily AI session, with a resting stop on every coin and the pot flat by 00:00 UTC | [37-crypto-day-trading-paper-stage.md](37-crypto-day-trading-paper-stage.md) | planned (**Asap**: each chunk) | 11 left |
| 34 | Stops in the daily simulator, five daily screens as candidates, and an agent spend ledger, each held on the owner's word | [34-held-stops-screens-spend.md](34-held-stops-screens-spend.md) |
~~~

## Edit plan/README.md
~~~ old
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
~~~
~~~ new
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
- **37.1** · crypto paper stage: the experiment entry (ADR-0055)
- **37.2** · crypto paper stage: the pot's config, the stock pot's pinned
- **37.3** · crypto paper stage: fractional pot accounting on the UTC day
- **37.4** · crypto paper stage: decision file, sizing, coin list
- **37.5** · crypto paper stage: adapter crypto buys, resting stop-limits, cancels
- **37.6** · crypto paper stage: the order script with the resting stop and the target sell
- **37.7** · crypto paper stage: the 23:55 UTC flatten and the crypto ledger branch
- **37.9** · crypto paper stage: the day's report, SPY and BTC beside
- **37.8** · crypto paper stage: the crypto trader skill with a dry mode
- **37.10** · crypto paper stage: isolation tests
- **37.11** · crypto paper stage: dry session, first paper session on the owner's go, the daily tasks
~~~

## Edit plan/36-crypto-day-trading-past-data.md
~~~ old
1. **Yardstick.** Which test decides pass or fail? Default: the charter
~~~
~~~ new
1. **Yardstick.** Answered 2026-12-11 (`docs/interview/round-11-crypto.md`
   question 8, ADR-0055 item 6): "SPY gate, BTC beside", the default
   below. Which test decides pass or fail? Default: the charter
~~~

## Decisions
- **D?cpt-yardstick** · 2026-12-11 · (owner) The crypto results, past and paper, are judged by the charter gate against SPY; BTC held is shown beside and gates nothing. *Why:* the owner's answer, question 8. *Would change it:* the owner choosing BTC held or both.
- **D?cpt-now** · 2026-12-11 · (owner) A crypto day-trading paper stage is plotted now (spec 37, Asap), beside plan 36's one run, not after its result; ADR-0055 (Proposed) replaces ADR-0054 item 1 for paper orders. *Why:* the owner's answer, question 9 ("36.10 + plot paper trader"). *Would change it:* the owner holding paper until the past-data result.
- **D?cpt-spec** · 2026-12-11 · (proposed) The crypto paper stage is a new spec 37, not an `## Add` to spec 35. *Why:* spec 35's surface is stock-only by design (NYSE clock, IEX quotes, whole-share brackets, `dt-` pot); the crypto stage shares its ledger and pot code through parameters but adds a UTC clock, a second pot, fractional orders and exits without brackets, about 11 chunks that would double spec 35. Confidence 70. Queue as `[needs-user-call]`.
- **D?cpt-clock** · 2026-12-11 · (owner, Q10; times proposed) One AI session a day, 13:00 to 21:00 UTC, every day; entries stop 20:30 UTC; daily limits reset 00:00 UTC; flatten from 23:55 UTC. *Why:* the busiest 8 hours on Alpaca's venue (46.4% of dollar volume, 8 coins, 2024-06-01 to 2024-12-02); the 20:30 and 23:55 times are ours (confidence 55). *Would change it:* hourly sessions if usage allows.
- **D?cpt-exits** · 2026-12-11 · (owner, Q11; details proposed) A GTC stop-limit sell of the held quantity (filled less the 0.25% fee Alpaca takes in the coin) rests at the stop with a 1% band; the session sells at the target after cancelling the stop; the flatten sells all. *Why:* Alpaca crypto takes market, limit and stop_limit only, no bracket or OCO (Alpaca docs, read 2026-12-11), and two resting sells of one quantity cannot both be held. Confidence 65 on the band. Queue as `[needs-user-call]`.
- **D?cpt-coins** · 2026-12-11 · (owner, Q12) Any tradable `<COIN>/USD`, stablecoins dropped, because Alpaca's crypto fee is a percentage. *Would change it:* a flat fee (then the top 5 by volume).
- **D?cpt-limits** · 2026-12-11 · (owner, Q13) The crypto pot is $2,000, separate; risk 0.5% and position cap 50% of the pot's equity; no trade cap; the 3% daily loss stop and the drawdown latches on this pot.
