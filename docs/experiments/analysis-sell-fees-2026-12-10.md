# The sell-side SEC and TAF fees in the simulator: what changed, why, and how big (2026-12-10)

Plan 33, chunks 33.2 and 33.3 (decisions D160 to D162). Reference material about a cost-model change, not a decision about a rule, a limit or a threshold (ADR-0001). Tuning window only (2016-01-04 to 2024-12-02): the replay below reads `data/verified/*.csv` through `engine.data`, which clamps there; no holdout bar was loaded. **No registered grid was rerun.** The bounds below come from stored fields and from the three rows the replay test already runs.

## What changed, and why

A sell of a stock or ETF in `SimBroker` now pays the fees the broker passes through: the SEC fee (`sec_fee_rate` times the sale value) plus the FINRA trading activity fee (`taf_per_share` times the shares sold, up to `taf_max_per_trade_usd`). The rates are in the optional `sell_fees:` section of `config/costs.yaml`, read from their sources on 2026-12-10 and recorded in `docs/ACCOUNT-FACTS.md` ("Sell-side regulatory fees on US equity sells"). A buy, an option sell and a crypto sell do not pay the term. `COST_MODEL` goes from 1 to 2: every output written from now names `cost_model` 2; a stored result with `cost_model` 1 or none is "not known" as to fees, never "fee included". The doubled-cost run doubles the term (rates and cap) like every other cost.

Why: the cost model left out a fee the broker passes through. It is a few basis points, and the term is ready for a rule that trades more (spec 22's turnover rows, spec 29's intraday replay).

The rates used (per `config/costs.yaml`): SEC 0.0000206 of the sale value ($20.60 per million, 0.206 bps); TAF $0.000195 a share, at most $9.79 a trade. On a $100 share that is about 0.23 bps a sell.

## What the sources say about 2016 to 2024 (D161)

One current rate is applied over the whole history, as every other cost number is. The earlier rates differed, so the note says how far they read; the rates I could read are in the table. The SEC's own pages refused direct fetches of old advisories in this session, so part of the table comes from search summaries of the SEC press releases and advisories and is marked.

| Fiscal year (SEC fee) | Rate per million of sales | Read from |
|---|---|---|
| FY2019 | $13.00 to 2019-04-15, then $20.70 | SEC press release 2019-30 (search summary) |
| FY2020 | $20.70 to 2020-02-17, then $22.10 | SEC press release 2020-7 (search summary) |
| FY2021 | $22.10 to 2021-02-24, then $5.10 | SEC press release 2021-8 (search summary) |
| FY2023 | $8.00 | search summary |
| FY2024 | $8.00 to 2024-05-21, then $27.80 | SEC press release 2024-47 (search summary) |
| FY2025 | $27.80 to 2025-05-13, then $0.00 | SEC fee rate advisory 2025-2 (search summary) |
| FY2026 | $0.00 to 2026-04-03, then $20.60 | SEC fee rate advisory 2026-2 (read) |
| FY2016 to FY2018, FY2022 | not read | |

So the SEC rate over the tuning window ran from $5.10 to at most $27.80 per million (read years), against $20.60 now: between a quarter and 1.35 times the current rate. FY2016 to FY2018 were not read; the bound below uses $27.80 as the highest figure read and says so. The TAF before 2026 was lower ($0.000166 a share, $8.30 cap in 2024, from a search summary; earlier years not read); the bound uses the 2026 rate. **The older rates were not several times the current ones in anything read, so D161 (one current rate, no dated table) stands.** Confidence 60: part of the history is unread.

The rates today: Alpaca's schedule (revised 2026-11-17) shows the SEC fee $0.0000206 x trade value, same as `sec_fee_rate_sell` in `config/options.yaml` (not edited), and the FINRA TAF as `$0 per share`, because FINRA's filing SR-FINRA-2026-021 pauses the TAF for sales from 2026-10-01 to 2026-12-31 and it resumes 2027-01-01 at $0.000195 a share, $9.79 a trade. `config/costs.yaml` holds the rate outside the pause. That choice is a `[needs-user-call]` (the pending file of 33.2).

## The three stored rows the replay checks (spec 26.2, A8)

`tests/test_replay_stored.py` replays three stored rows. Under cost model 2 the buy-and-hold row does not move (it never sells). The other two do, and each moved figure has an entry in `tests/golden/moved.json` naming this file.

| Row | Metric | Stored | Now |
|---|---|---|---|
| 0006 SPY trend 10 months | total return | 1.0503240 | 1.0499763 |
| | end equity | 4100.65 | 4099.95 |
| | max drawdown | 0.256113 | 0.256160 |
| | dd ratio | 0.757869 | 0.758008 |
| 0026 QQQ hold, vol target 0.2 | total return | 2.9022726 | 2.9015967 |
| | end equity | 7804.55 | 7803.19 |
| | max drawdown | 0.232466 | 0.232494 |
| | dd ratio | 0.687893 | 0.687976 |

The full list (nine and ten figures, including CAGR, the after-tax return, realised P&L, the CVaR ratio and the shortfall) is in `tests/golden/moved.json`. The largest move is 0.0007 points of total return. No verdict changes in these rows: the 10-month trend row fails the drawdown limb before and after (0.7579 and 0.7580 against 0.75) and the return limb; the vol-target row's ratios stay where they were to three places. Two other tests that reproduce stored rows (`tests/test_grid.py`, the 0014 QQQ row and the three-key loop comparison) are given a copy of the costs file without `sell_fees`, because the rows they pin were made before cost model 2.

## The upper bound of the drag on each registered tuning-window rule (a bound, not a rerun)

The rules are the candidate paper rules of `config/candidates.yaml` and the rule in force of `config/paper_rules.yaml` (QQQ hold with a 15% vol target, which is also a candidate). Each has one stored tuning-window row at cost multiplier 1 (D164); the figures are the row's stored `trades`, `end_equity` and `total_return`.

How the bound is made. `trades` counts fills, buys and sells (`broker.n_fills`), and the first fill of a long-only run is a buy, so sells are at most `trades - 1`. One sell pays at most `f = sec_fee_rate + taf_per_share / p`, as a fraction of the equity at that moment, where `p` is the lowest open of the symbol in the tuning window (QQQ 88.11, SPY 154.82, from `data/verified/*.csv`; those files are adjusted, so the real price was higher and the true fee fraction lower). That holds because a sale is no larger than the equity, and the TAF cap only lowers it. Wealth then ends at least `(1 + total_return) x (1 - f)^sells`, so the lost return is at most `(1 + total_return) x (1 - (1 - f)^sells)`. The SEC rate used is the config's 0.0000206, and in the next column the highest SEC rate read, 0.0000278 (FY2024).

| Rule | Row | Fills | Sells at most | End equity | Total return | Lost return, at most (config) | (highest SEC read) | (config, doubled) | Return margin over SPY, stored |
|---|---|---|---|---|---|---|---|---|---|
| SPY hold | 0006 | 1 | 0 | 6884.20 | 2.4421 | 0 | 0 | 0 | -0.0146 |
| QQQ hold | 0010 | 1 | 0 | 10033.05 | 4.0165 | 0 | 0 | 0 | +1.5598 |
| QQQ hold, 15% vol target (in force) | 0014 | 116 | 115 | 6424.29 | 2.2121 | 0.0084 | 0.0111 | 0.0168 | -0.2446 |
| SPY hold, 15% vol target | 0014 | 67 | 66 | 5664.35 | 1.8322 | 0.0041 | 0.0054 | 0.0082 | -0.6245 |
| QQQ weekly trend 26 | 0010 | 23 | 22 | 7617.48 | 2.8087 | 0.0019 | 0.0025 | 0.0038 | +0.3520 |
| SPY weekly trend 26 | 0008 | 25 | 24 | 5514.06 | 1.7570 | 0.0015 | 0.0019 | 0.0029 | -0.6997 |
| QQQ weekly trend 26, 15% vol target | 0014 | 111 | 110 | 5788.99 | 1.8945 | 0.0073 | 0.0095 | 0.0145 | -0.5622 |
| QQQ 12-month momentum | 0014 | 5 | 4 | 7499.25 | 2.7496 | 0.0003 | 0.0005 | 0.0007 | +0.2929 |

The bound is loose on purpose: the replay's real figure for the QQQ vol-target row at 0.2 is a 0.0007 fall, about a tenth of what the same bound gives for the 15% row. The largest bound is 0.011 points of total return (0.017 at doubled costs), at most 0.5% of a total return of 2.2.

**Could a verdict move? No.** The gate is return at least the benchmark's and a drawdown ratio at most 0.75 (ADR-0019, ADR-0035). A fee only lowers return, so a row that fails the return limb today cannot pass because of it. The rows that pass the return limb have margins of +0.29 or more, against a bound of 0.0025 at the most: they cannot fail it. The one row that passes the gate, QQQ weekly trend 26, has a drawdown ratio of 0.682 with room of 0.068 below 0.75; the fees cost at most 0.25% of wealth, which moves the largest drop by at most about the same, so the ratio by about 0.007 (the benchmark's largest drop is 0.338). The doubled-cost mark (ADR-0036 limb 6) is unaffected at these sizes for the same reason. No `[needs-user-call]` row is added for a verdict. The bound does not cover a rule that trades more than these (spec 22, spec 29); their own entries state `cost_model` 2.

Confidence 75 for "no verdict moves in these rows": the sums are conservative, the unread years of SEC and TAF history are the main gap, and the rows are one stored combination per rule.

## What was not done

- No registered grid was rerun and no stored result or experiment file was edited (spec 33 decision 3 and 4). Forward numbers written before this change are on cost model 1.
- The FINRA CAT fee (buys and sells, $0.000003 a share) is not modelled; the ACCOUNT-FACTS row records it.
- A dated fee schedule for 2016 to 2024 is not built (D161).
