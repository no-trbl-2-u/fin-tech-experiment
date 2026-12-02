# Lane 40: Mean-reversion, pairs trading and crypto evidence (checked 2026-12-02)

Note: findings come from WebFetch/WebSearch summaries of the pages, not full PDF reads. Confidence is capped accordingly.

## Findings
| Claim | Source | Conf |
|---|---|---|
| Gatev et al. (pairs trading, 1962-97 US): returns remain positive and significant after bid-ask bounce and costs (reduced, not eliminated) | https://www.nber.org/papers/w7032.pdf (via search summary) | 65 |
| Do & Faff 2010: top-20 pair excess return fell from 0.86%/mo (1962-88) to 0.37%/mo (1989-2002); worsening arbitrage risk explains up to 70% of the drop; the strategy did well in turbulent periods incl. the GFC | https://strathprints.strath.ac.uk/id/eprint/41067 | 75 |
| Do & Faff 2012 (strategy highly sensitive to costs): cited by others, not opened | https://www.wne.uw.edu.pl/download_file/6166/0 (secondary) | 40 |
| A 2025 Warsaw working paper on Chinese equities: most pairs portfolios earn near-zero excess after costs. A 2025 Gothenburg thesis on S&P 500 says it survives institutional-level costs. Both are low-authority and mixed. | URLs above in the search result (wne.uw.edu.pl; gupea.ub.gu.se) | 35 |
| Avramov, Chordia, Goyal 2006: short-term reversal profits are concentrated in illiquid, high-turnover stocks and are smaller than the likely transaction costs | https://ideas.repec.org/a/bla/jfinan/v61y2006i5p2365-2394.html | 75 |
| Lewellen: daily reversals in individual stocks have weakened over time (snippet only) | https://faculty.tuck.dartmouth.edu/images/uploads/faculty/jonathan-lewellen/Autocorrelations.pdf | 40 |
| Liu & Tsyvinski 2018: crypto has a strong time-series momentum effect; investor-attention proxies forecast returns; little exposure to stock/macro factors | https://www.nber.org/papers/w24877 | 80 |
| Liu, Tsyvinski, Wu (J. Finance 2022): three factors (market, size, momentum) explain most cross-sectional crypto returns. Momentum is significant only for above-median-size coins (4.2%/wk) and insignificant for small coins (0.6%/wk). The sample is 1,707 coins and is early-period. | https://econpapers.repec.org/RePEc:bla:jfinan:v:77:y:2022:i:2:p:1133-1177 ; https://www.nber.org/papers/w25882 | 70 |
| BIS Bulletin 69: across major trading apps, a majority of users lost money on bitcoin holdings in nearly all economies (Aug 2015-Dec 2022). Losses are concentrated around 2022, with retail buying while large investors sold. No exact percentage was stated on the page I read. | https://www.bis.org/publ/bisbull69.pdf | 80 |
| Crypto pairs trading: results are mixed. Some papers claim profit, notably intraday mean reversion (IEEE Access 2020) and a 2024 Financial Innovation copula paper. A 2021 arXiv paper says earlier crypto studies ignored costs. A 2021 thesis found all portfolios lost to buy-and-hold with or without costs. | https://arxiv.org/abs/2109.10662 ; https://link.springer.com/article/10.1186/s40854-024-00702-7 ; https://thesis.eur.nl/pub/47732/Bruijn-de.pdf | 55 |
| Robinhood Crypto fee tiers: fees range 0.00%-0.95%. Tier 1 is 0.50% reduced (maker) and 0.95% standard (taker). Market and stop orders always pay standard. The rollout is gradual, so not all customers have it. | https://robinhood.com/us/en/support/articles/crypto-fee-tiers | 70 |
| Robinhood crypto trades 24/7 except scheduled maintenance. API v2 supports fee-tier orders; only v2 volume counts toward tiers. | https://robinhood.com/us/en/support/articles/crypto-api (search summary) | 60 |

## Not found / uncertain
- Full-text verification of all papers (not read in full). Post-2010 US pairs-trading study with realistic retail costs: NOT FOUND.
- Net-of-cost short-term reversal result for large caps in 2020s data: NOT FOUND.
- Robinhood crypto spread (separate from fee) and full tier table: NOT FOUND (page does not say; see rhc-fee-schedule.pdf, not opened).
- Whether the Robinhood MCP connector's crypto tools use fee tiers or the older pricing: NOT FOUND.
- Peer-reviewed crypto market-efficiency evidence for 2020s (weekend gaps, spread data): NOT FOUND.
- BIS exact loss share: NOT FOUND on the page read.

## Implications for this project
- Equity pairs and reversal edges are documented but small, decaying and cost-dominated. A retail account that pays spread, borrow and shorting constraints should expect roughly zero net. Treat as hypotheses the simulator must kill or confirm, not as expected edge.
- Crypto on Robinhood has high round-trip cost (Tier 1 up to 0.95% per side, plus possible spread). That alone is larger than most daily mean-reversion signals. High-turnover crypto strategies are likely uneconomic unless the tier is low.
- Crypto momentum has the best academic support, but only for large coins and in early samples. It is slow-moving (weekly), so it suits low turnover, and it needs out-of-sample testing on 2023-2026 data.
- Simulator needs a per-venue cost model (fee tier by 30-day volume, spread, weekend/overnight gaps), 24/7 calendars, and a buy-and-hold S&P 500 and buy-and-hold BTC benchmark.
- The BIS result is a base rate: most retail crypto traders lose. The cockpit should show net-of-cost results versus benchmark by default and cap position size and trade frequency.

## Tooling verdicts
- Robinhood crypto API v2 with fee tiers: maybe, until the fee schedule and rollout are verified. Cost is per trade, no monthly fee found.
- Equity pairs/stat-arb strategy: avoid as a primary edge, but test in the simulator.
- Short-term reversal on small/illiquid names: avoid (costs exceed profit).
- Crypto time-series momentum on large caps, low turnover: maybe.
- Intraday crypto mean reversion: avoid for the retail fee schedule, unless the tier fee is under about 0.05%.

## Plan pitch
Build the simulator first with a cost module that takes the Robinhood fee tier as a parameter. Then run three pre-registered hypotheses: weekly large-cap crypto momentum, equity pairs, and daily reversal. Each is tuned on 2018-2022 and tested once on a sealed 2023-2026 holdout, against S&P 500 and BTC buy-and-hold. Expect most to fail. Failing cheaply is the result.

## Claims that most need independent verification
1. Current Robinhood crypto tier table, spreads and which crypto fee schedule applies to MCP/API orders (rhc-fee-schedule.pdf).
2. Whether Liu-Tsyvinski-Wu momentum survives in 2023-2026 data and after the fees above.
3. Whether any post-2010 equity pairs result is net-positive for a retail account (Do & Faff 2012 costs paper).
