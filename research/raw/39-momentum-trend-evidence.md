# Lane 39 - Momentum / trend evidence (checked 2026-12-02)

## Findings
| Claim | Source URL | Conf |
|---|---|---|
| Faber 10-month-SMA timing on S&P 500, 1901-2012 (Feb 2013 update, PDF read in full): CAGR 10.18% vs 9.32% buy-and-hold; timing in market ~70% of time, <1 round trip/yr per asset; worst drawdown 42.24% vs 83.66% (1930s); 2000s: 16.52% vs 44.73%; 2008-09 avoided 50.95% drawdown. Underperforms index in ~half of all years. | https://mebfaber.com/wp-content/uploads/2016/05/SSRN-id962461.pdf (also SSRN 962461) | 90 |
| Faber's 5-asset portfolio: ~3-4 round trips/yr total, turnover ~70% vs ~20% for buy-and-hold; excludes taxes/commissions/slippage in the backtest; author says run it in a tax-deferred account; cites Gannon & Blum (6.72% after-tax at 20% turnover vs 6.27% at 70%, i.e. <50bp haircut, for top bracket and long-term gains assumed). Many trades are short-term losses, gains mostly long-term. | same PDF | 85 |
| Faber's own 2013 text: "equity-like returns with bond-like volatility and drawdowns"; he warns the max drawdown is "always in the future" and a 20% drawdown is plausible for the moderate portfolio. | same PDF | 85 |
| Post-2008 real-time record per secondary summary (Faber 2018 "10 Years Later", JPM): timing underperformed stocks in 6 of the next 8 years after 2008-09; results similar for 6/8/12-month lookbacks. Paper itself NOT opened. | https://www.etf.com/sections/index-investor-corner/swedroe-why-financial-trends-persist | 50 |
| Daniel & Moskowitz: momentum has strong average returns but infrequent, persistent crashes; crashes are partly forecastable (after market declines, high volatility, coinciding with rebounds); dynamic (vol-scaled) version roughly doubles alpha and Sharpe. Holds in international equity and other asset classes. | https://www.nber.org/papers/w20439 | 90 |
| McLean & Pontiff: 2013 draft (82 predictors) post-publication decay ~35%; later published version (97 predictors) ~58% post-publication, ~26% out of sample (second figure from search summary only). Decay larger in low-idiosyncratic-risk (cheap-to-arbitrage) stocks. | https://ivey.uwo.ca/media/3775549/pontiff.pdf (2013 draft read); 58% via search summary of J. Finance 2016 | 2013 draft: 90; 58%: 60 |
| Novy-Marx & Velikov: costs reduce profitability and significance in every case; most anomalies with <50% one-sided monthly turnover keep significant net spreads when cost-mitigated (buy/hold spread is best tool); few higher-turnover ones do. Data-snooping concerns. Momentum-specific numbers NOT verified. | https://www.nber.org/papers/w20721 | 85 |
| Moskowitz/Ooi/Pedersen time-series momentum: 58 liquid futures, persistence 1-12 months, partial reversal beyond; diversified TSMOM portfolio does best in extreme markets. Critique (Kim/Tse/Wald 2016): results largely driven by volatility scaling. Abstract not opened directly. | https://econpapers.repec.org/RePEc:eee:jfinec:v:104:y:2012:i:2:p:228-250 (via search) | 55 |
| Jegadeesh & Titman (1993): winners/losers strategies earn significant positive returns over 3-12 month holds (sample ~1965-1989); stock long-short, needs shorting and high turnover - not what a long-only ETF bot does. | https://econpapers.repec.org/RePEc:bla:jfinan:v:48:y:1993:i:1:p:65-91 (via search) | 60 |
| AQR "Century of Evidence on Trend-Following": TSMOM profitable from 1880 onward across asset classes. Sharpe figures not retrieved. | https://www.aqr.com/Insights/Research/Journal-Article/A-Century-of-Evidence-on-Trend-Following-Investing | 70 |
| Antonacci dual momentum: says absolute momentum cuts volatility/drawdown more than relative momentum and combo is best. Figures NOT verified from primary source; independent replications give varying results. | search result only (Scribd/core.ac.uk, fetch blocked) | 35 |

## Not found / uncertain
- Antonacci's own return/drawdown table (fetch 403). Faber 2018 paper text. AQR century paper numbers. Moskowitz 2012 abstract direct. Momentum-specific net-of-cost alpha from Novy-Marx/Velikov. Post-2020 live performance of ETF trend rules (2022 stock/bond joint drop, 2020 crash whipsaw): NOT FOUND, must be tested in the simulator.
- All Faber numbers are gross of tax/slippage and in-sample for 1901-2005; the rule was published 2006-07, so everything after is the true out-of-sample test.

## Implications for this project
- Slow ETF trend/rotation (monthly check, few trades/yr) is the evidence-backed low-frequency baseline: its main historical benefit is drawdown reduction, not extra return. Expect to lag the S&P 500 in about half of years and in strong bull runs.
- Long-short stock momentum (Jegadeesh-Titman) is a poor fit: shorting, high turnover, crash risk, decayed post-publication, costs eat it. Do not build it for a small Robinhood account.
- Simulator must model the rule's outputs honestly: signal on month-end close, trade next open, spread/slippage on ETFs, short-term vs long-term tax lots, and benchmark vs total-return S&P 500. Report max drawdown and years-behind-index, not only CAGR.
- Hold out post-publication years (2007+ for Faber; ideally 2020-2025) as the exam set; the 1901-2012 headline is partly in-sample and parameter-robust only at 6-12 month lookbacks.
- Tax: run in a taxable account the 70% turnover costs modest tax per Faber/Gannon-Blum but that assumes long-term gains; Robinhood IRA could be considered but verify availability (other lane). Wash-sale rules apply to loss trades - verify.
- This strategy needs no news reaction, so it is a clean control for the news-edge thesis: any news agent must beat this and buy-and-hold.

## Tooling verdicts
- Faber 10-month SMA on a few broad ETFs: use (as baseline/control), $0 if commission-free ETFs.
- Dual momentum (Antonacci): maybe - evidence less verified, similar mechanics; test as variant.
- Single-stock cross-sectional momentum: avoid for v1.
- Vol-scaled/dynamic momentum (Daniel-Moskowitz): maybe - later, adds complexity.

## Plan pitch
Make a monthly trend/rotation rule on ~5 liquid ETFs the "control strategy" in the flight simulator: run it over 2007-2025 with costs and tax lots, hold 2020+ as final exam, and require any LLM/news agent to beat both it and buy-and-hold net of costs before getting capital. It also doubles as a safe default position when the news agent is switched off or the emergency stop is pressed.

## Claims that most need independent verification
1. Faber's out-of-sample record after 2012 (6 of 8 years underperformance claim; behaviour in 2020 and 2022).
2. McLean-Pontiff 58%/26% figures in the published J. Finance version.
3. Net-of-cost size of momentum/trend in 2010s-2020s ETF data, and Antonacci's dual momentum drawdown figures.
