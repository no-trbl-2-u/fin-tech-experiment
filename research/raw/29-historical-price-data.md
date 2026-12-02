# Lane 29 - Historical price data (checked 2026-12-02)

## Findings
| Claim | Source | Conf |
|---|---|---|
| Alpha Vantage free tier: 25 requests/day. Premium $49.99/mo (75 req/min), $99.99 (150), $149.99 (300), $199.99 (600), $249.99 (1200); no daily cap on premium | https://www.alphavantage.co/premium/ | 90 |
| Alpha Vantage TIME_SERIES_DAILY_ADJUSTED = "25+ years", premium endpoint; intraday any month since 2000-01, premium. Delisted handling (LISTING_STATUS) not read | https://www.alphavantage.co/documentation/ | 80 |
| Tiingo: free Starter 50 req/hr, 1,000/day, 500 unique symbols/month; Power $30/mo (individual) 10,000/hr, 100,000/day; 30+ years price history; personal-use only, no sharing | https://www.tiingo.com/about/pricing | 90 |
| Tiingo delisted coverage: page silent; only a forum anecdote says delisted names appear. Test with a known delisted ticker | https://www.tiingo.com/about/pricing (silent); search result, EliteTrader thread | 35 |
| EODHD: free = 1 year EOD, 20 calls/day; EOD Historical $19.99/mo; EOD+Intraday $29.99/mo; All-in-one $99.99/mo; paid 100k calls/day, 1,000 req/min; EOD 30+ years; US 1-minute intraday from 2004; ticks from 2008 | https://eodhd.com/pricing | 85 |
| EODHD delisted tickers: pricing page silent; EODHD has a "delisted stock companies" product page (not readable, 404 on my fetch) | https://eodhd.com/pricing | 30 |
| yfinance: unofficial, not affiliated with Yahoo; "intended for research and educational purposes"; says Yahoo API is "personal use only"; tells users to read Yahoo terms | https://github.com/ranaroussi/yfinance | 90 |
| Yahoo terms prohibit automated collection (scrapers, robots) without permission, commercial reuse, and high-volume activity (sections 2(d)(ix), 2(e), 2(m)). Finance-specific sections were truncated in my read | https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html | 75 |
| Stooq: bulk ZIP/CSV downloads at stooq.com/db/h/ (12,000+ securities per third parties); CAPTCHA-gated API key; undisclosed daily hit limit; no official terms or SLA found. Official pages returned empty to my fetcher | https://stooq.com/db/h/ (empty); third-party summary via search (pandas-datareader, quantstart, apis.io) | 40 |
| Nasdaq Data Link Sharadar Equity Prices (personal): ~$39/mo with 10-yr history, $399/yr full history (third-party quote of Nasdaq help docs); data includes delisted tickers per QuantRocket. Official price not confirmed | https://quantrocket.com/pricing/data/sharadar ; https://help.data.nasdaq.com/article/568-how-much-does-nasdaq-data-link-data-cost-how-do-i-find-pricing | 45 |
| Polygon is now "Massive" (massive.com) and has a delisted-ticker knowledge-base article (other lane) | https://massive.com/knowledge-base/article/what-does-polygon-do-with-delisted-tickers (search result only) | 50 |

## Not found / uncertain
- Official Stooq terms, quota, and adjustment method: NOT FOUND (site returned empty to fetch).
- Tiingo and EODHD delisted-stock coverage in primary docs: NOT FOUND.
- Alpha Vantage split/dividend adjustment quality and delisted coverage: not verified.
- Kaggle / Hugging Face datasets: NOT CHECKED (ran out of budget); licences vary per dataset and many are scraped from Yahoo, so treat as risky until each licence is read.
- Adjustment quality of any vendor: not tested. Needs a test against a known split/dividend case.

## Implications for this project
- Broker data feeds are not ideal for the simulator: free sources (yfinance, Stooq) are survivorship-biased or have murky terms. Use them only for prototyping.
- Historical simulator for stocks needs delisted names, otherwise results look better than reality. Paid, documented delisted coverage (Sharadar-type) is the safe route; verify before paying.
- Daily bars are enough for a first simulator; minute data needs a paid tier (EODHD $29.99, Alpha Vantage $49.99).
- Keep a raw-data cache locally (Parquet files); 16 GB RAM is fine for daily US data.
- Always include a total-return S&P 500 benchmark series (SPY adjusted, or index) pulled from the same source for apples-to-apples.

## Tooling verdicts
| Tool | Verdict | Reason / cost |
|---|---|---|
| yfinance | maybe (prototype only) | Free; Yahoo terms restrict scraping; breaks often |
| Stooq | maybe | Free bulk CSV; terms/adjustment unverified |
| Alpha Vantage | maybe | $49.99/mo for 25-yr daily and intraday; free tier too small |
| Tiingo | use (check delisted) | Free 1,000/day; $30/mo; personal-use licence clear |
| EODHD | use/maybe | $19.99-29.99/mo; 30+ yrs, 1-min from 2004; verify delisted |
| Nasdaq Data Link Sharadar | maybe | ~$39/mo (unconfirmed); delisted included per third party |
| Kaggle/HF | avoid until licence read | not checked |

## Plan pitch
Starter stack, about $30-50/month: Tiingo or EODHD for daily adjusted prices, plus Sharadar (if confirmed) for delisted names and the S&P 500 benchmark. Store everything in local Parquet with a recorded download date, and run a ten-minute test with a few known delisted/split tickers before trusting any vendor. Survivorship bias in one line: if a dataset omits companies that went bankrupt or were removed, backtests only see the winners and overstate returns.

## Claims that most need independent verification
1. Tiingo/EODHD actually include delisted tickers with full history.
2. Sharadar price and licence for personal use.
3. Stooq terms and whether its prices are split/dividend adjusted.
