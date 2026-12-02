# Lane 41 - Options evidence (checked 2026-12-02)

## Findings
| Claim | Source | Conf |
|---|---|---|
| Retail reached >60% of US options volume; ~90% of options PFOF goes to 3 wholesalers; retail prefers cheap weekly options, avg bid-ask spread 12.6%, and loses money on average (J. Finance 78(6), 2023) | https://lbsresearch.london.edu/id/eprint/2827/1/The Journal of Finance - 2023 - BRYZGALOVA - Retail Trading in Options and the Rise of the Big Three Wholesalers.pdf (abstract read) | 92 |
| de Silva, So, Smith "Losing is Optional" (Review of Finance 2025, DOI 10.1093/rof/rfaf052): retail loses around earnings-announcement options; reported losses ~5-9% avg, 10-14% for high expected-volatility announcements | Title/venue: https://www.gsb.stanford.edu/faculty-research/publications/losing-optional-retail-option-trading-expected-announcement ; loss percentages only from a search summary (MIT Sloan article), abstract not opened | 55 |
| Beckmeyer-Branger-Gayda (SSRN 4404704, Mar 2023): ~75% of retail S&P 500 option trades are 0DTE; poor aggregate retail 0DTE performance, "cautionary tale" against unrestricted retail access | Only secondary summaries (search results); SSRN returned 403 | 55 |
| Retail lost ~$70M aggregate on SPX 0DTE Jan 2021-Feb 2023; avg daily net loss ~$184k rising to ~$358k after daily expiries began May 2022 (descriptive, Cboe data) | https://www.cxoadvisory.com/individual-investing/retail-0dte-option-trader-performance (secondary summary) | 60 |
| Cboe estimates retail is ~50-60% of SPX 0DTE; >95% of 0DTE trades are limited-risk (long options/spreads), ~4% naked short (May 2025) | https://www.cboe.com/insights/posts/0-dt-es-decoded-positioning-trends-and-market-impact | 85 (exchange's own estimate) |
| Cboe PUT (put-write) index, from 3 Jan 2007 to 31 Oct 2026 factsheet: annualised return 7.1% vs S&P 500 TR 11.0%; volatility 10.7% vs 15.4%; max drawdown -32.7% vs -50.9%; beta 0.6; Sharpe 0.52 vs 0.61. Calendar 2025: PUT 9.2% vs 17.9%; 2024: 17.8% vs 25.0%; 2022: -7.7% vs -18.1%. Last 10y 8.5% annualised | https://cdn.cboe.com/resources/indices/factsheet/CboeGlobalIndices_PUT-Index.pdf (pdftotext, read directly) | 95 |
| Longer-sample Cboe figures (Jul 1986-Aug 2023): PUT +9.40% vs S&P +9.91%, std dev 10.26% vs 15.38% | Search-result summary of Cboe material, page not opened | 50 |
| BXM/PUT/BXMD/CMBO over ~35 years: returns below S&P 500, lower vol, smaller drawdowns, beta 0.57-0.82; BXM sells ATM SPX calls monthly, avg gross premium 1.7%/month since May 2006 | https://www.cboe.com/insights/posts/benchmark-indices-series-income-generation-and-smoother-returns-with-cboes-bxm-bxmd-put-and-cmbo-indices (Jul 2021; no figures in text) | 85 |
| Israelov & Nielsen (FAJ 2015): covered calls earn equity + volatility risk premium but embed an uncompensated "equity reversal" exposure; hedged version said to have similar return, lower risk. Authors work at AQR (conflict noted by journal) | https://www.aqr.com/Insights/Research/Journal-Article/Covered-Calls-Uncovered ; https://econpapers.repec.org/RePEc:taf:ufajxx:v:71:y:2015:i:6:p:44-57 | 85 |
| Equity/ETF options are American style: owner can exercise any time; call ITM into ex-dividend with dividend > remaining time value invites early exercise; seller must deliver shares and dividend. XSP/index options are European, cash-settled, no dividends | https://www.cboe.com/insights/posts/dont-get-stuck-paying-the-dividend-on-your-short-trade | 90 |
| Only way to remove early-assignment risk on a short American option is to buy it back | OIC news listing snippet via search (optionseducation.org); not opened | 60 |

## Not found / uncertain
- Primary text of de Silva-So-Smith and Beckmeyer et al. not opened (abstract pages thin / 403); loss magnitudes are from secondary summaries.
- No current BXM-vs-S&P table with numbers (Cboe BXM dashboard is dynamic); PUT used instead.
- Index results are hypothetical, frictionless (no spread, tax); real SPX-option execution costs and Robinhood index-option availability/margin rules NOT checked (other lane).
- Whether early-assignment or defined-risk spreads fare better for small accounts: no primary study found.
- Israelov paper numbers (full PDF not read).
- Bogousslavsky (Boston College) reportedly finds retail option losses small despite wide spreads: mentioned in search results only, unverified; evidence is not unanimous.

## Implications for this project
- Retail option BUYING (especially weekly/0DTE, earnings plays, i.e. "react to news" trades) is the best-documented loser: wide spreads (~12.6% avg) plus lottery preference. An news-reaction bot that buys options inherits this cost structure.
- Put-write/covered-call indexes do not beat the S&P 500 on return (PUT 7.1% vs 11.0% since 2007); they trade return for lower vol/drawdown and still fell ~33%. For a beginner whose benchmark is a plain S&P fund, they are a risk-reduction product, not an edge.
- Short options carry tail risk (naked put loses roughly the full strike minus premium) and early-assignment/dividend risk on single stocks and ETFs; for a small account this means forced share purchases beyond cash. Cash-secured/defined-risk only if ever used.
- Simulator burden: options need historical chains with bid/ask, greeks, assignment and expiry logic, and costs; far harder to do honestly than equities. Cheap data is typically end-of-day or mid-price, which flatters results.
- Recommendation: exclude options from version 1 (stocks/ETFs only). Revisit in v2 only as a cash-secured put-write/defined-risk module, benchmarked against both the S&P 500 and the PUT index.

## Tooling verdicts
- Cboe PUT/BXM index series as simulator benchmarks for any future options module: use (free factsheets; index only, not investable).
- OptionMetrics/OPRA-grade historical chain data: avoid for v1 (cost/complexity; not priced here).
- Retail 0DTE or option-buying strategies: avoid.
- XSP (European, cash-settled mini-index) as the only candidate for a future options pilot: maybe, if Robinhood offers it (unchecked).

## Plan pitch
Ship version 1 as an equities/ETF-only system with the S&P 500 buy-and-hold comparison built in. Add an options "research track" later that uses the Cboe PUT index as a reference: simulate monthly cash-secured put-writing on a liquid index with realistic spreads, and only graduate it if it beats a fair risk-matched mix of S&P 500 and T-bills after costs on the held-out final-exam period.

## Claims that most need independent verification
1. Magnitudes of retail option losses (5-14% around earnings; $70M/$358k per day for 0DTE): secondary sources only; read the papers.
2. Long-sample PUT/S&P figures (1986-2023: 9.40% vs 9.91%): only seen in search summary; the 2007-2026 factsheet numbers are solid.
3. Cboe's 50-60% retail share of SPX 0DTE and 95% limited-risk figure: exchange estimate, method not examined.
