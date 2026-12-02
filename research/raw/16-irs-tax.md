# Lane 16: US federal tax for a frequently trading individual
NOT TAX ADVICE. Research notes only; consult a CPA. Checked 2026-12-02.

## Findings
| Claim | Source URL | Conf |
|---|---|---|
| Held 1 year or less = short-term; more than 1 year = long-term. Net short-term gain is taxed as ordinary income. | https://www.irs.gov/taxtopics/tc409 | 95 |
| Net long-term gain is taxed at no more than 15% for most people (tax year 2025 text); some gain at 0%, higher-income at 20%; collectibles 28%. 2026 bracket thresholds not read. | https://www.irs.gov/taxtopics/tc409 | 85 |
| Net capital loss deductible against other income up to $3,000 ($1,500 if married filing separately); excess carries forward. | https://www.irs.gov/taxtopics/tc409 | 95 |
| Wash sale: a loss sale of stock/securities followed by buying substantially identical stock, acquiring it in a taxable trade, or acquiring a contract/option to buy it, within 30 days before or after the sale. Also triggered if a spouse or controlled corporation buys, or if it is bought for an IRA/Roth IRA. | https://www.irs.gov/publications/p550 (Wash Sales section, read via offset 500000) | 92 |
| Disallowed loss is added to the basis of the replacement shares; holding period of the sold shares carries over to the new ones. For IRA purchases the loss is lost with no basis add-back. | https://www.irs.gov/publications/p550 | 92 |
| "Substantially identical" is a facts-and-circumstances test; stock of one corporation is ordinarily not substantially identical to another's. | https://www.irs.gov/publications/p550 | 90 |
| Reporting: Form 8949, code "W" in column (f), disallowed loss as a positive number in column (g). For digital assets the 1099-DA shows wash sale loss in box 1i and basis in box 1g. | https://www.irs.gov/instructions/i8949 | 90 |
| Section 1256 contracts are marked to market on the last business day of the year; 60% long-term / 40% short-term whatever the holding time. | https://www.irs.gov/publications/p550 | 88 |
| Trader status needs all of: seeking profit from short-term price swings, activity substantial, and continuous. The IRS weighs holding periods, trade frequency, dollar amounts, time spent. Self-labelling as "day trader" does not decide it. | https://www.irs.gov/taxtopics/tc429 | 92 |
| Section 475(f) mark-to-market election is only for traders, not investors. Gains/losses become ordinary (Form 4797 Part II). Wash sale rules and the capital loss limit do not apply to a mark-to-market trader. | https://www.irs.gov/taxtopics/tc429 | 92 |
| 475(f) deadline: due date (without extensions) of the prior year's return; statement attached to that return or extension request. Late elections are generally not allowed. | https://www.irs.gov/taxtopics/tc429 | 90 |
| Digital assets are property, not currency; sales go on Form 8949, same 1-year split. Brokers report gross proceeds from 2025 and basis for certain transactions from Jan 1, 2026 (Form 1099-DA). | https://www.irs.gov/filing/digital-assets | 93 |
| The IRS digital-assets page does not mention wash sales. A CRS product (could not open; 403) is quoted by search as saying wash sale rules do not apply to digital assets because they are property. | https://www.congress.gov/crs-product/IF13359 (snippet only) | 65 |
| Statute as of Dec 2026: no enacted law found extending wash sales to crypto. Bills introduced but only seen as introduced/referred: H.R. 9172 (introduced 2026-06-08, referred to Ways and Means; would cover non-stablecoin digital assets, effective for dispositions after introduction date, broker basis relief until 2028), H.R. 8899 PARITY Act (2026-05-19), H.R. 10357 Digital Asset Tax Certainty Act, S. 5616 ADAPT Act. | https://www.congress.gov/119/bills/hr9172/BILLS-119hr9172ih.htm ; https://www.congress.gov/bill/119th-congress/house-bill/8899/text | 70 |

## Not found / uncertain
- Current floor status of H.R. 10357 and S. 5616 (congress.gov bill pages returned 403; only search snippets). A search snippet said H.R. 10357 may have been reported from committee on 2026-09-16; unverified and dates conflicted. Enactment not seen.
- 2026 long-term rate bracket thresholds (not read). Net investment income tax (3.8%) not verified in this lane (from memory, unverified).
- Which index options qualify as Section 1256 (from memory: broad-based index options like SPX; unverified here). Equity options on single stocks are not 1256.
- Robinhood-specific 1099 treatment: out of lane.

## Implications for this project
- A high-frequency bot trading the same ticker will trigger wash sales constantly: any loss-sell followed by a rebuy within 30 days before or after. Deferred losses roll into basis, so annual tax can be overstated if losses are not deferred correctly. The simulator must track lots across the 61-day window.
- Options or "contract to buy" count as replacement purchases, so a bot holding calls while selling shares at a loss also triggers it. Wash sales also span accounts (including IRA); bot cannot see a human's or IRA purchases.
- Most gains from a bot will be short-term, taxed as ordinary income; model this as the default drag versus buy-and-hold S&P 500 (mostly long-term, deferred).
- Capital loss limit of $3,000/year against ordinary income means losses beyond gains are carried forward; the benchmark comparison should show after-tax results with carryforward.
- Trader status plus 475(f) is a later option, not a design assumption: it needs the election by the prior-year deadline, substantial continuous activity, and removes wash sales/loss cap but makes gains ordinary. Needs CPA input.
- Crypto: treat wash sales as not applying today but run the simulator with a toggle, as bills pending could change this.

## Tooling verdicts
- IRS Form 8949 / Schedule D instructions as spec for the tax module: use ($0).
- Broker 1099-B/1099-DA export as ground truth to reconcile simulator tax lots: use ($0).
- Tax software/CPA for 475(f) decision: maybe (cost not researched).

## Plan pitch
Build the simulator's tax module as a lot-level ledger: each fill is a lot with date, basis, and holding period; implement the 30-day-before/after wash sale matcher (basis add-on, holding-period tacking, partial matches), short/long split, $3,000 loss cap with carryforward, and a flag for crypto wash sale on/off. Report both pre-tax and after-tax return against after-tax S&P 500 buy-and-hold, with a wash-sale counter as a bot health metric.

## Claims that most need independent verification
1. That no crypto wash sale law was enacted in 2026 (H.R. 10357 / S. 5616 status unverified).
2. 2026 long-term capital gain thresholds and any state/NIIT overlay.
3. Whether the owner could qualify as a trader for 475(f); fact-specific, needs a CPA.
