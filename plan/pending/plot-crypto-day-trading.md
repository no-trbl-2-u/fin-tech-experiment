---
date: 2026-12-11
---

## Edit plan/README.md
~~~ old
| 34 | Stops in the daily simulator, five daily screens as candidates, and an agent spend ledger, each held on the owner's word | [34-held-stops-screens-spend.md](34-held-stops-screens-spend.md) | planned | 9 left |
~~~
~~~ new
| 34 | Stops in the daily simulator, five daily screens as candidates, and an agent spend ledger, each held on the owner's word | [34-held-stops-screens-spend.md](34-held-stops-screens-spend.md) | planned | 9 left |
| 36 | A crypto day-trading rule is tested once on past 5-minute crypto bars, after fees, before any crypto day-trading paper order | [36-crypto-day-trading-past-data.md](36-crypto-day-trading-past-data.md) | planned (**Asap**: each chunk) | 10 left |
~~~

## Edit plan/README.md
~~~ old
- **99.10** · automate footgun `mutation-partial-sell-needs-two-sells` (seen 2×), spec 99's ladder chunk.
~~~
~~~ new
- **99.10** · automate footgun `mutation-partial-sell-needs-two-sells` (seen 2×), spec 99's ladder chunk.
- **36.1** · crypto day-trading past-data test: the experiment entry I-0002 (ADR-0054)
- **36.2** · crypto day-trading past-data test: 5-minute USD-coin intake with a probe
- **36.4** · crypto day-trading past-data test: the UTC-day replay
- **36.3** · crypto day-trading past-data test: the universe, its bias and the daily floors
- **36.5** · crypto day-trading past-data test: fees, fractional sizing, the governor
- **36.6** · crypto day-trading past-data test: the scorer against SPY, BTC held beside
- **36.7** · crypto day-trading past-data test: the report
- **36.8** · crypto day-trading past-data test: isolation tests
- **36.9** · crypto day-trading past-data test: one command and a dry run
- **36.10** · crypto day-trading past-data test: the one run, only on the owner's go in chat
~~~

## Decisions
- **D?cdt-rule** · 2026-12-11 · (proposed) The crypto rule is a range breakout at the start of the UTC day: range of the first 60, 120 or 240 minutes, entry at the next bar's open after a close above the range high (latest trigger close 23:30), stop at the range midpoint, target 1R or 2R, flat at the open of the 23:55 bar; six versions, six attempts; no cost floor on the stop. *Why:* crypto has no opening bell, so the nearest copy of plan 29's rule that needs nothing the market lacks is the UTC day's first range; longer ranges than the stock test because a 70 bps round trip swamps a narrow stop. Confidence 40. *Would change it:* a first result that fails only on cost in R (a cost floor or another rule would then be a new entry). Queue as `[needs-user-call]`.
- **D?cdt-universe** · 2026-12-11 · (proposed) The universe is Alpaca's crypto asset list (active and inactive, `<COIN>/USD`, stablecoins dropped), drawn once and frozen; a coin is eligible on a UTC day from earlier data only: 30 prior days, median daily dollar volume of at least $250,000, 95% of 5-minute slots present; a BTC and ETH only line is run beside as the line with no survivorship tilt; the bias (result probably too high) is stated in the entry, the universe file and the result. *Why:* ADR-0054 item 3 asks for data and liquidity floors and a stated survivorship handling; Alpaca's list misses coins delisted before it recorded them. Confidence 40 on the floors (guesses set before any bar is seen), 60 on the bias direction. Queue as `[needs-user-call]`.
- **D?cdt-costs** · 2026-12-11 · (proposed) Fills pay the crypto section of `config/costs.yaml` (fee 25 bps, half spread 5, slippage 5, so 70 bps a round trip); the gate is read at 1x and 2x where 2x doubles spread and slippage and leaves the fee alone; 4x and a measured-spread line from past quotes are reported beside and never gate. *Why:* the fee is documented and the spread and slippage are guesses; `broker.scale_costs` would double the known fee. Confidence 55. Queue as `[needs-user-call]`.
- **D?cdt-sizing** · 2026-12-11 · (proposed) The crypto pot defaults to the stock pot's rules: $2,000, risk 0.5% of pot equity, position cap 25% of pot equity (ADR-0051), no daily trade cap (ADR-0052), the governor's 3% daily loss stop reset at 00:00 UTC and its 15% and 22% latches; fractional quantity floored to 8 decimals; BTC/USD and ETH/USD lose the daily sleeve's cap exemption in the replay (in memory, `config/limits.yaml` unchanged). The owner was not asked about these limits (round 11, "Not asked"). *Why:* the owner chose $2,000 and a separate pot only; the stock pot's rules are the nearest standing ones. Confidence 55. *Would change it:* the owner setting the crypto pot's own limits. Queue as `[needs-user-call]`.
- **D?cdt-yardstick** · 2026-12-11 · (proposed) The binding test is the charter gate against SPY at 1x and 2x costs with a Deflated Sharpe of at least 0.95, N counting every line on the intraday list (12 for this run); BTC held on the same dates is a second reported line and gates nothing; scoring is on the dates of the SPY file, a weekend's result landing in the next date's return. *Why:* `CHARTER.md` s1 names SPY the only yardstick (ADR-0018) and ADR-0047 term 11 made the count correction part of the pass mark; held BTC already fails the drop limb (ADR-0044). Confidence 60. The owner's yardstick question (spec 36, question 1) is open. Queue as `[needs-user-call]`.
- **D?cdt-attempts** · 2026-12-11 · (proposed) The six attempts of I-0002 go on the same intraday list (`results/intraday/attempts.jsonl`, run `I-0002`, `source: "intraday"`), never on `log/trials.jsonl`; the 2x, 4x, BTC-and-ETH and measured-spread runs are not attempts. *Why:* ADR-0047 term 3 keeps day-trading attempts apart from the daily bar; one list keeps the day-trading count honest across asset classes. Confidence 65. Queue as `[needs-user-call]`.
