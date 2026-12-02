# Lane 05: Robinhood trading costs and execution quality (checked 2026-12-02)

## Findings
| Claim | Source URL | Conf |
|---|---|---|
| US stocks/ETFs: $0 commission | https://robinhood.com/us/en/support/articles/trading-fees-on-robinhood | 95 |
| Equity options: $0 commission per Robinhood page (page does not state a per-contract Robinhood fee for equity options). Index options contract fee $0.35 Gold / $0.50 non-Gold, plus per-symbol exchange fees (SPX $0.57-0.66, SPXW $0.50-0.59, RUT $0.18, XND $0, NDX $0.25-0.75) | same | 85 |
| Combined Robinhood pass-through for options regulatory+clearing (ORF+OCC): $0.04/contract (effective 2025-01-10) | same | 85 |
| SEC fee $20.60 per $1M principal, sells only, rounded up; waived for equity sales of $500 notional or less (as of 2026-04-04) | same | 90 |
| FINRA TAF: $0.000195/share equity sells, $0.00329/contract options sells, max $9.79/trade; not charged on sales of 50 shares or less; page says PAUSED 2026-10-01 to 2026-12-31 (resumes 2027-01-01 unless FINRA extends) | same | 80 |
| CAT fee: $0.0003/options contract, $0.000003/share listed equity; sub-penny totals round to $0 (page undated; a Singapore page says CAT fee ended 2025-12-01, unverified for US) | same | 55 |
| Crypto, default market-maker routing: no explicit fee; Robinhood receives $0.95 per $100 notional (0.95%) from market maker, inside the spread (as of 2026-06-15). Worked example on page: 0.96% buy spread | https://robinhood.com/us/en/support/articles/crypto-order-routing/ | 90 |
| Crypto exchange routing (select coins): fee 0.00%-0.95% by 30-day volume tier; Tier 1 maker 0.50%, taker 0.95%; market orders always pay taker; no spread rebate | https://robinhood.com/us/en/support/articles/crypto-fee-tiers | 90 |
| Third-party claim: BTC round trip ~2% on default route (not primary; implied by ~0.95% each way plus spread) | https://beincrypto.com/robinhood-bitcoin-spread-agentic-trading/ (search snippet only, not opened) | 35 |
| Margin rates (as of 2026-09-17): up to $50k 5.25%; $50-100k 5.05%; $100k-1M 4.75%; $1-10M 4.50%. Rate applies to full balance. Gold gets first $1,000 free; no separate non-Gold table found on page | https://robinhood.com/us/en/support/articles/margin-rates | 90 |
| Gold: $5/month, first 30 days free; options index fee $0.35 vs $0.50; 3.6% APY cash sweep (page image alt text says 3.25%, conflict); instant withdrawal fee 1.5%; futures $0.50/contract | https://robinhood.com/us/en/gold/ | 75 |
| Fractional shares: min $1; NMS stocks only, >$1 price and >$25M market cap; handled "Not Held" (Robinhood has time/price discretion); cancel blocked 9:20-9:30 ET; not transferable (sold on full transfer) | https://robinhood.com/us/en/support/articles/fractional-shares/ | 90 |
| Extended hours (ET): pre-market 7:00-9:30, after-hours 4:00-8:00; market, stop, stop-limit, trailing-stop NOT executed outside regular hours (queued to open); limit only; fractional only 7:00-9:30 and 4:00-7:30 for eligible symbols | https://robinhood.com/us/en/support/articles/extendedhours-trading | 90 |
| 24 Hour Market: Sun 8pm to Fri 8pm ET; select stocks/ETFs only; whole-share limit orders only; ATS price bands from pre-8pm price (e.g. $10 stock $8-$12); lower liquidity, wider spreads, unlinked markets; GTC up to 90 days | https://robinhood.com/us/en/support/articles/24hour-market | 90 |
| Execution quality Q2 2026 (S3 data): net price improvement $6.11 per 100 shares (orders 1-99 sh); effective/quoted spread 24.47%; 96.36% executed at NBBO or better; fractional orders excluded | https://robinhood.com/us/en/about-us/our-execution-quality | 85 |
| PFOF, RHF Rule 606, Apr 2026, S&P 500 stocks, market orders (cents per 100 sh): Virtu 77.2, Citadel 62.6, G1 84.3, Jane Street 93.5, HRT 68.0; marketable limit ~105-167 | https://cdn.finra.org/606/2026/165998_606_NMS_2026_Q2_V1.pdf (read locally) | 85 |
| PFOF, RHF Rule 606, Apr 2026, options (units labelled "cents per hundred shares", likely per contract): Citadel ~29.8 market, ~33.8 marketable limit, ~44.1 non-marketable; Dash/IMC ~32-49; Jane Street ~30-48. RHF figures are 80% of RHS receipts | same | 70 |
| RHS equities PFOF is a fixed % of spread: 12.35% regular hours, 9% extended hours (Q1 2026, search summary, not opened) | https://cdn.finra.org/606/2026/287900_606_NMS_2026_Q1_V1.pdf | 50 |
| SEC order 2020-12-17: $65M penalty; misleading PFOF disclosures; customers got inferior prices costing $34.1M net of commission savings (2015-2019 era) | https://www.sec.gov/newsroom/press-releases/2020-321 | 95 |
| FINRA 2021-06-30: $57M fine + ~$12.6M restitution; mostly supervision/tech/options approvals, not order handling | https://www.finra.org/media-center/newsreleases/2021/finra-orders-record-financial-penalties-against-robinhood-financial (search snippet) | 70 |

## Not found / uncertain
- Rule 606 Q3 2026 figures (RHF/RHS listed Oct 30 2026 on legal page, PDFs not opened); only Q2 2026 per-venue rates read, and only April's block checked in detail.
- Exact options PFOF unit; per-contract equity-option Robinhood fee (page shows none; verify at order review).
- Whether CAT fee is currently charged in the US; whether TAF pause is extended past 2026.
- Real-world spread on crypto by coin (only the 0.96% example found); no measured slippage data.
- Non-Gold margin rate (page shows one schedule). Gold APY conflict 3.25% vs 3.6%.
- 2025 enforcement beyond 2020/2021 items: not confirmed.

## Implications for this project
- Explicit costs for stocks are tiny; the real cost is spread and slippage. Simulator should fill market orders at the quote (bid/ask) minus a modelled price-improvement fraction, not at mid.
- Regulatory fees are negligible except options: use $0.04/contract plus sell-side TAF/SEC; for crypto the cost is large (~1% each way minimum), so crypto high-frequency strategies are likely uneconomic.
- Market orders do not work in extended/overnight sessions (limit only, whole shares in 24h market), so news-reaction trades after hours must be limit orders with a risk of no fill; simulator needs fill-probability and partial-fill modelling plus wider spreads there.
- Orders under $1 notional, fractional orders and "Not Held" handling mean fractional fills can lag; avoid fractional for time-sensitive trades.
- Margin ~5.25% annual is a real cost; simulate as cash-only unless margin is explicitly tested.

## Simulator cost assumptions (suggested)
- Stocks: commission 0; SEC fee 0.00206% of sell principal (skip if sell <= $500); TAF $0.000195/sh capped $9.79 (set 0 until 2027-01-01, then on); spread cost: half quoted spread minus ~25% price improvement; extended hours: 2-5x regular spread, 9% PFOF irrelevant to you.
- Options: $0.04/contract + sell TAF $0.00329/contract + half spread (options spreads often 1-5% of premium; assumption, unverified).
- Crypto: 0.5-1.0% half-spread per side (use 0.96% buy spread as conservative); round trip about 1.5-2%.
- Margin 5.25% APR on borrowed above $1,000 (Gold). Gold $5/month.

## Tooling verdicts
- Robinhood Gold: maybe, $5/month; only worth it for margin or index options discount or APY.
- Rule 605/606 data (S3, FINRA CDN): use, free, for calibrating price improvement.
- Third-party fee blogs: avoid, conflicting numbers.

## Plan pitch
Build a cost model module with parameters read from a versioned config (fees, spread multipliers by session, price-improvement fraction, crypto spread), calibrated from the 606/605 numbers above, and sweep it (1x, 2x, 3x costs) so the final exam shows whether any strategy edge survives stress costs.

## Claims that most need independent verification
1. TAF pause 2026-10-01 to 12-31 (found on US page; UK page also said it).
2. Options PFOF units and whether Robinhood charges a per-contract fee on equity options.
3. Crypto realistic spread by asset (0.96% was an example, not a guarantee).
