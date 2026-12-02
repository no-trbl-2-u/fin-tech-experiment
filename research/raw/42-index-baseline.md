# Lane 42 - Index baseline (buy and hold S&P 500). Checked 2026-12-02.

## Findings
| claim | source URL | confidence |
|---|---|---|
| SPIVA US Year-End 2025 (published ~Mar 3 2026): 79% of active US large-cap funds underperformed the S&P 500 in 2025 (65% in 2024); 4th-worst year in 25-year history; S&P 500 +18% | https://investmentnews.com/equities/active-managers-stumble-again-in-2025-as-large-caps-dominate/265541 (opened); S&P page https://www.spglobal.com/spdji/en/spiva/article/spiva-us-year-end-2025/ (403 on fetch, seen only in search) | 85 |
| Same scorecard, per a search summary: large-cap underperformance 79% (1y), 67% (3y), 89% (5y) vs S&P 500 | search result only (spglobal SPIVA page; PDF not opened) | 55 |
| 10/15/20-year SPIVA US large-cap figures | NOT FOUND (S&P PDFs return 403) | - |
| SPIVA Institutional Scorecard: 67% of institutional accounts and 75% of wrap accounts underperformed the S&P 500 in 2025 (gross of fees) | search summary of https://www.spglobal.com/spdji/en/documents/spiva/spiva-institutional-scorecard-year-end-2025.pdf (not opened) | 50 |
| SPIVA US Mid-Year 2026 exists; underperformance rate in H1 2026 lower than 79% but most still lagged | search summary of https://www.spglobal.com/spdji/en/documents/spiva/spiva-us-mid-year-2026.pdf (403) | 45 |
| VOO expense ratio 0.03%; inception 2010-09-07; as of 2026-09-30 NAV annualised: 1y 15.70%, 3y 22.85%, 5y 13.75%, 10y 15.29%, since inception 14.94%; S&P 500 index 15.74/22.89/13.79/15.33/14.98 (so fee+tracking drag about 0.04 pts/yr); 3-yr standard deviation 12.43% | https://fund-docs.vanguard.com/F0968.pdf (read via pdftotext) | 95 |
| SPY gross expense ratio 0.0945%, inception 1993-01-22; NAV returns as of 2026-10-31: 1y 11.98%, 3y 23.24%, 5y 11.93%, 10y 15.29% (table flattened; column mapping inferred) | https://www.ssga.com/us/en/intermediary/etfs/spdr-sp-500-etf-trust-spy | 70 |
| Damodaran (updated 2026-01-05): S&P 500 incl. dividends best year 1954 +52.56%, worst 1931 -43.84%; geometric average 1928-2025 about 10.0%/yr and 2015-2025 about 13.4% (these averages computed by the fetch tool from the table, not published on page) | https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/histretSP.html | 65 |
| Vanguard (Feb 2023, 1976-2022, MSCI World/US Agg): lump sum beat 3-month cost averaging about 68% of the time (two-thirds), median edge 1.2-2.2%; DCA lost in worst-25% return years; DCA beat cash 69% of time | https://corporate.vanguard.com/content/dam/corp/research/pdf/cost_averaging_invest_now_or_temporarily_hold_your_cash.pdf (PDF unreadable; figures from search summary) | 60 |
| Bessembinder (J. Financial Economics 2018): best ~4% of US stocks (1,092 of ~26,000) account for all net stock-market wealth creation since 1926; about 58% of stocks had lifetime returns below one-month T-bills | https://econpapers.repec.org/RePEc:eee:jfinec:v:129:y:2018:i:3:p:440-457 ; https://wpcarey.asu.edu/sites/default/files/2021-10/do-stocks-outperform-treasury-bills.pdf (via search summaries; direct SSRN fetch 403) | 65 |

## Not found / uncertain
- SPIVA 10/15/20-year US large-cap underperformance and survivorship detail: NOT FOUND (403s). Widely quoted figures near 85-95% are from memory, unverified.
- Annualised volatility long-run and worst drawdowns (2000-02, 2008-09, 2020, 2022): NOT FOUND in opened sources. From memory, unverified: peak-to-trough about -50% (2000-02), about -55% (2007-09), -34% (Feb-Mar 2020), -25% (2022). Compute these from data instead.
- Tax drag of holding (ETF dividend taxation, qualified dividends, long-term gains): not researched in primary sources; IRS rules belong to a tax lane.
- Damodaran arithmetic means and standard deviations not extracted.

## Implications for this project
- Benchmark is hard to beat: most professionals lose to it, so the null hypothesis for any news-reactive bot is "worse than VOO after costs". The simulator should treat "not beating VOO" as the default verdict.
- Benchmark cost is essentially zero (0.03% fee, about 0.04 pts/yr total tracking drag on VOO), so the bot must beat it by more than its own spread, slippage, tax and LLM costs.
- Compare on risk-adjusted terms too: S&P 500 3y volatility about 12.4%; a bot with similar return but deeper drawdown has lost.
- Bessembinder implies stock-picking returns are skewed: a bot holding few names will usually miss the rare big winners; judge by many-period tests, not one lucky run.
- Same cash flows rule matters: if the bot is funded by a lump sum, lump-sum buy-and-hold is the right comparator (wins about two-thirds of the time vs DCA historically); if funded monthly, benchmark buys on the same dates.

## Tooling verdicts
- VOO (or IVV/SPY) as benchmark: use. 0.03% fee; SPY 0.0945% is costlier for holding.
- Raw S&P 500 total return index series: use for simulation, ideally with the fund's actual NAV as a cross-check.
- SPIVA scorecards: use as reference only (free, PDFs blocked to my fetcher; open in a browser).

## Plan pitch
Make the benchmark a first-class object: for every simulated run, compute a twin portfolio that invests the identical dollar amounts on the identical dates into the S&P 500 total-return series (dividends reinvested, minus 0.03%/yr), and report excess return, volatility, max drawdown and after-tax result. Also show a lump-sum twin. Gate any move to real money on beating the twin on the held-out final-exam period across several windows, after all costs.

## Claims that most need independent verification
1. SPIVA 10/15/20-year US large-cap underperformance rates and survivorship treatment (I could not open them).
2. Damodaran long-run S&P 500 geometric/arithmetic averages (derived by a summarising tool, not read directly).
3. Worst drawdown and long-run volatility numbers (from memory only).
