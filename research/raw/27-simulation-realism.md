# Lane 27 - Simulation realism (checked 2026-12-02)

Note: several PDFs (SSRN, Fed, SEC) returned 403 or were unreadable binary, so some claims rest on search-engine summaries of the page, not on the full text. Confidence is lowered accordingly.

## Findings
| Claim | Source URL | Conf |
|---|---|---|
| Schwarz/Barber/Huang/Jorion/Odean, "Actual Retail Price of Equity Trades", J. Finance 80(5) 2025: 85,000 simultaneous market orders across 5 brokers/6 accounts; execution prices differ systematically by broker because wholesalers price the same trade differently; PFOF does not explain the dispersion | https://papers.ssrn.com/abstract=4189239 and https://econpapers.repec.org/RePEc:bla:jfinan:v:80:y:2025:i:5:p:2507-2541 (search summary only; page itself 403) | 65 |
| Press summary: average price improvement varied 3 to 8 cents/share across brokers (not verified in paper) | https://olin.washu.edu/about/news-and-media/news/2022/10/study-finds-astonishing-differences-in-brokers-pricing-of-stock-trades.php (from search summary, not opened) | 45 |
| Alpaca paper trading fills at NBBO when marketable, ~10% random partial fills; does NOT simulate market impact, latency slippage, queue position, price improvement, regulatory fees, dividends; order size is not checked against NBBO size; paper-only data is IEX only | https://docs.alpaca.markets/docs/paper-trading (opened) | 90 |
| Preprint on AI crypto strategies: paper trading closer to live than backtests (alpha gap 58.85 -> 28.51 pp; Sharpe gap 1.91 -> 0.94) but still a gap; provenance of arXiv ID looks odd | https://arxiv.org/pdf/2609.34510 (search summary only) | 25 |
| Practitioner blogs: simulators fill at signal price, ignore depth; one 6-week hobby test suggested slippage ~0.3% of returns, 10-20% haircut | https://dev.to/qcautomation/the-hidden-costs-of-paper-trading-what-6-weeks-of-data-showed-afk (search summary only) | 20 |
| Regular-hours spreads are U-shaped on NYSE stocks (widest at open, wider again into close); NASDAQ stocks flatter but narrower near close; CBOE options spreads fall sharply after open then level | https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/intraday-behavior-of-bidask-spreads-for-nyse-stocks-and-cboe-options/9C08BEF7D60FACEDEE578C7A21B96735 (search summary) | 60 |
| Large-cap avg spread ~6 bp; small caps ~36 to >50 bp (2021-era Nasdaq pieces, dated, not a clean index split) | https://www.nasdaq.com/articles/have-spreads-changed-over-time-2021-10-14 (search summary) | 40 |
| Retail options: 50% of retail trades in weeklys, avg quoted spread ~12.6% of price; one SEC comment letter says execution varied across 6 brokers by almost the entire quoted spread (89%) | https://www.jbs.cam.ac.uk/wp-content/uploads/2022/06/2022-ccaf-conference-version-paper-bryzgalova-pavlova-sikorskaya-final.pdf ; https://www.sec.gov/comments/4-887/4887-759307-2333354.pdf (search summaries) | 50 |
| Robinhood crypto default routing: cost is inside the spread; Robinhood keeps $0.95 per $100 notional (as of 2026-06-15); exchange routing tier 0-10K shown by third party as 0.95% taker / 0.50% maker | https://robinhood.com/support/articles/crypto-order-routing/ (search summary); third party tier figure not primary | 55 |
| SEC tick-size rule: second tick $0.005 for qualifying NMS stocks, access fee cap cut to $0.001/share (>= $1 stocks); compliance first business day of Nov 2025; odd-lot info May 2026. Whether it went live unchanged: not confirmed | https://www.federalregister.gov/documents/2024/10/08/2024-21867/regulation-nms-minimum-pricing-increments-access-fees-and-transparency-of-better-priced-orders | 70 |
| Rule 605 amendments (effective 2024-06-14, compliance pushed to 2026-08-01) add effective/quoted spread and odd-lot/fractional size categories; so public per-broker execution stats should now exist for brokers with 100k+ accounts. Did not check later extension | https://public-inspection.federalregister.gov/2025-19316.pdf ; https://www.sec.gov/news/press-release/2024-32 (search summaries) | 60 |

## Not found / uncertain
- Primary-source effective-spread numbers for Robinhood specifically (equities, options): NOT FOUND. Robinhood's own Rule 605 reports (now due) are the thing to pull.
- Extended-hours (pre/after-market) spread studies: NOT FOUND. From memory, unverified: spreads are several times wider and quotes thin.
- Current 2024-2026 US spread by market-cap bucket: NOT FOUND in clean form.
- Quantified academic paper-vs-live divergence for retail equities: NOT FOUND.
- Tax cost parameters: out of lane.

## Implications for this project
- Fill price model must be pessimistic by default: assume no price improvement; Alpaca-style "fill at NBBO" is itself optimistic for sizes above top-of-book, and ignores latency.
- Execution cost is broker/wholesaler specific; calibrate later from the owner's real Robinhood fills (log quote at submit vs fill) and from Robinhood Rule 605 reports.
- Options and crypto are costly for a news-reactive strategy: a 10% quoted spread on weeklys, ~1% crypto spread, make high turnover nearly impossible to profit from. Restrict simulated universe to liquid large caps/ETFs first.
- Avoid trading first and last minutes and extended hours in the first version; simulator should refuse or heavily penalize such fills.
- News-driven trades happen exactly when spreads widen, so a constant spread understates cost on the strategy's signature trades; make spread a multiple during events.
- Paper trading (broker-provided) is not a validation step on its own; it only tests plumbing.

## Tooling verdicts
- Alpaca paper trading: maybe - useful for plumbing tests; documented as optimistic; free.
- Robinhood crypto/options in sim: avoid initially - cost drag.
- Own cost-model module (below): use - free.

## Plan pitch
Build a pluggable cost model in the simulator with conservative defaults, then recalibrate it from real fills after a small live pilot. Fill rule: market order buys at ask + slippage, sells at bid - slippage, zero price improvement. Report every result both with defaults and with a 2x cost stress test; any strategy that does not beat buy-and-hold at 2x costs is rejected.

Default parameters (these are my proposals, not sourced facts; marked "assumption"):
- Liquid large cap / big ETF (SPY-class), mid-session: half-spread 1 bp plus 1 bp slippage; use real quotes where data has them. Assumption.
- Large caps generally: half-spread 3 bp (supported loosely by ~6 bp full spread figure) plus 2 bp slippage. Assumption anchored to dated Nasdaq figure.
- Small caps: half-spread 25 bp plus 10 bp slippage; cap order to 1% of daily volume. Assumption anchored to 36-50+ bp full spreads.
- First 15 and last 10 minutes: multiply spread by 2-3. Extended hours: multiply by 5, limit orders only, partial fills 50%. Assumption.
- News-event window (first 5 minutes after headline): multiply spread by 3 and add delay of 1-5 seconds. Assumption.
- Options: pay 50% of quoted spread from mid minimum (no mid fills), with quoted spread taken from historical chain data; if no data, 5% of premium per side. Assumption.
- Crypto: 0.5-1% per side (supported by Robinhood's 0.95%-in-spread disclosure, plus network effects). 
- Fees: Robinhood commission-free stock; regulatory fees (SEC/TAF) apply on sells, small; model them.

## Claims that most need independent verification
1. Size of retail price improvement and effective spread at Robinhood's wholesalers (get Robinhood Rule 605 reports directly).
2. Whether the half-penny tick rule actually took effect and how much it changed spreads for the stocks traded.
3. Crypto routing cost: official current US fee schedule (tier numbers came from a third party).
