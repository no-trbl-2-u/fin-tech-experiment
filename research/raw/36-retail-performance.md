# Lane 36 - Retail / day trader performance (checked 2026-12-02)

Method note: several PDFs were unreadable via the fetch tool; figures below come from abstract pages (RePEc/IDEAS/Berkeley) that I opened, or from search summaries (marked lower confidence).

## Findings
| claim | source URL | confidence |
|---|---|---|
| Barber & Odean (JF 2000), ~60,000 US discount-broker households 1991-96: gross returns about market, net of costs well below benchmarks; avg turnover ~80%/yr. Top-20% turnover households (>=9.6%/month) earned 10.0% annualised net vs 15.3% for average household (page summary; other sources quote different numbers, so exact figures need checking) | https://faculty.haas.berkeley.edu/odean/papers/returns/returns.html ; https://ideas.repec.org/a/bla/jfinan/v55y2000i2p773-806.html | 70 |
| Taiwan, complete market records (Barber, Lee, Liu, Odean, RFS 2009): individuals lose ~3.8 pp/yr, equal to 2.2% of GDP; institutions gain 1.5 pp; losses come from aggressive (market-type) orders | https://ideas.repec.org/a/oup/rfinst/v22y2009i2p609-632.html | 85 |
| Taiwan day traders (Barber, Lee, Liu, Odean, "Learning, Fast or Slow", RAPS 2020): day traders as a group negative; ~97% likely to lose money in future sessions (per abstract summary); losers are more likely to quit but experienced losers keep trading; ~3/4 of day-trading volume from traders with prior losses; fits overconfidence, not rational learning | https://econpapers.repec.org/RePEc:oup:rasset:v:10:y:2020:i:1:p:61-93. | 75 |
| Same Taiwan work, earlier version: >80% of day traders lose money in a typical half-year; ~1,000 persistent winners in an average year (search snippet, not verified in full text) | https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf (PDF unreadable by tool) | 50 |
| Brazil equity-futures day traders starting 2013-15 who persisted >=300 days (Chague, De-Losso, Giovannetti): 97% lost money; only 0.4% earned more than a bank teller (~US$54/day); best earned ~US$310/day; no evidence of learning | https://ideas.repec.org/p/spa/wpaper/2019wpecon47.html | 90 |
| Same study, attrition: of 19,646 new traders only 7.9% lasted >300 sessions; 3.0% of those persisters profited net of fees (search summary) | https://econpapers.repec.org/RePEc:spa:wpaper:2019wpecon47 | 55 |
| Robinhood users (Barber, Huang, Odean, Schwarz, JF 2022): more attention-induced trading than other retail; outages cut trading in high-attention stocks most; stocks bought most intensely each day had avg -4.7% abnormal return over next 20 days | https://ideas.repec.org/a/bla/jfinan/v77y2022i6p3141-3190.html | 90 |
| Retail algorithmic evidence is thin. One 2025 draft (Ghosh, Li, Zhang, "When Human Meet Algorithm", administrative data from a developing economy) reportedly finds algorithm-assisted trades beat the same investors' manual trades; algo share <10% of retail value; I did not read full text | https://afajof.org/management/viewp.php?n=152460 | 40 |
| Management Science 2025 Yahoo Finance API shutdown study: retail volume in favoured stocks fell 8.6-10.5%; remaining trades more predictive (easy data access may raise gambling-like trading); not about bot returns (search summary) | https://pubsonline.informs.org/doi/pdf/10.1287/mnsc.2021.01379 | 45 |

## Not found / uncertain
- Exact Barber-Odean 2000 quintile numbers (my search summaries conflicted: 10.0 vs 15.3 here; "from memory, unverified" I recall 11.4 vs 17.9 for a different table). Verify in the PDF.
- Full text of Chague et al. latest version; US-specific day trader profitability (post-2010, commission-free era).
- Any large-sample study of retail API/bot account returns in the US: NOT FOUND. The OSF "bot trading" paper is review plus simulation, not real accounts.
- Survivorship and sample caveats: Brazil/Taiwan are futures/equity day traders, not slow ETF holders.

## Implications for this project
- Base rate to assume: a high-turnover discretionary retail account has a negative expected edge after costs; plan on "most such accounts lose to buy-and-hold", with profit being the rare exception (single-digit percent at best in the day-trading samples).
- The documented loss drivers are overconfidence, high turnover, aggressive (market) orders, and attention-chasing. Automation could remove some behaviours (no panic, patient limit orders), but nothing here shows an automated agent has an edge; that must be shown in the simulator.
- Design implication: low turnover, limit orders, no chasing of trending/heavily discussed stocks (the Robinhood evidence says that crowd buying precedes -4.7%/20d).
- The simulator's null hypothesis should be "the bot does not beat an index fund"; require out-of-sample evidence net of costs and taxes before promoting.
- Cockpit should show turnover, cost drag and win-rate vs index, and enforce kill-switches, because owners (as in the studies) keep trading after losses.
- Persistence of winners is weak: a good backtest is not evidence of future skill; expect most apparent winners to be luck.

## Tooling verdicts
- Papers above: use as base-rate references (free).
- Ghosh/Li/Zhang 2025 draft: maybe, read before citing; unverified.
- Vendor/blog "bot win-rate" claims: avoid.

## Plan pitch
Define a pre-registered success bar before any live money: the bot must beat a total-return S&P 500 fund after spread, slippage and estimated tax on held-out periods, with turnover capped. Default to a low-turnover design and treat any news-reaction layer as an experiment the simulator must justify. Cap live capital at an amount the owner is happy to lose and review the cockpit's cost and turnover stats monthly.

## Claims that most need independent verification
1. Barber-Odean 2000 exact net returns by turnover quintile (conflicting figures).
2. Chague et al. 3.0% / 7.9% persistence figures (secondhand summary).
3. Ghosh-Li-Zhang finding that algorithmic trades outperform (unread full text, non-US setting).
