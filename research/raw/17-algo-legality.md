# Lane 17: Legality and conduct rules for a retail algo on one's own account
Checked 2026-12-02. Not legal advice. "Opened" = I fetched the page; "search-only" = seen only in a search summary.

## Findings
| Claim | Source URL | Conf |
|---|---|---|
| Nothing found that bans an individual from automating trades in their own account. The rules found target conduct (manipulation, fraud) and regulated firms, not automation itself. (Absence of a ban; inferred) | synthesis of rows below | 70 |
| Exchange Act 9(a)(1) bans wash sales and matched orders (no change in beneficial ownership, matching size/time/price) made to create a false or misleading appearance of active trading. Opened. | https://www.law.cornell.edu/uscode/text/15/78i | 85 |
| 9(a)(2) bans a series of transactions that creates actual or apparent active trading, or raises or depresses price, to induce others to trade. Opened. | https://www.law.cornell.edu/uscode/text/15/78i | 85 |
| Wash trades and matched orders hinge on manipulative purpose; intent is the contested element (Thornton v. SEC). Search-only. | https://law.justia.com/cases/federal/appellate-courts/F2/171/702/1487616/ | 60 |
| SEC settled with a full-time retail day trader (Xie, 2021) for spoofing/layering across his own, his wife's and his company's accounts: charged under Securities Act 17(a), Exchange Act 10(b)/Rule 10b-5 and 9(a)(2); about $1.86M disgorgement, $244K interest, $600K penalty, 5-year account-opening undertaking. Opened. | https://www.sec.gov/enforce/33-10989-s | 90 |
| Layering = orders placed without intent to execute, to move price, then cancelled (Hold Brothers 2012). Search-only. | https://www.sec.gov/news/press/2012/2012-197.htm | 65 |
| CFTC spoofing rule (CEA 4c(a)(5)(C)) covers futures/derivatives: "bidding or offering with the intent to cancel before execution". Reckless or negligent conduct is not enough; intent is required. A single instance can qualify. Partial fills are not automatically exempt. Good-faith cancellations (unfilled remainder, stop-loss) are not spoofing. Opened. | https://www.cftc.gov/LawRegulation/FederalRegister/finalrules/2013-12365.html | 85 |
| CFTC lists spoofing patterns: overloading the quote system, delaying others' executions, faking depth, pushing price. Opened. | same | 85 |
| Marking the close: Athena Capital (2014) used an algorithm for rapid trades in the last 2 seconds to move closing prices; Gallagher (jury, Sept 2025) found liable for close-marking by an individual trader. Search-only; Gallagher status/appeal unchecked. | https://www.mofo.com/resources/insights/251027-top-5-sec-enforcement-developments-for-september-2025 | 55 |
| Dealer definition excludes a person buying/selling for own account "but not as a part of a regular business". Opened (statute text). | https://www.law.cornell.edu/uscode/text/15/78c | 85 |
| The SEC's 2024 expanded "dealer rule" (3a5-4) was vacated by N.D. Tex. on 2024-11-21. Appeal status unknown. Search-only. | https://lowenstein.com/news-insights/publications/client-alerts/federal-district-court-vacates-the-security-and-exchange-commissions-expanded-dealer-rule-broker-dealer | 65 |
| Market Access Rule 15c3-5 binds a broker-dealer with market access, or one that gives customers access via its MPID. It does not directly bind retail customers. The practical effect is that the broker imposes pre-trade limits, rejections and kill switches on your algo. Opened rule text (the Cornell page summary; the SEC FAQ also says it covers orders "generated automatically by a computer"). | https://www.law.cornell.edu/cfr/text/17/240.15c3-5 ; https://www.sec.gov/rules-regulations/staff-guidance/trading-markets-frequently-asked-questions/divisionsmarketregfaq-0 | 85 |
| FINRA Notice 16-21 / Series 57 registration applies to associated persons of FINRA member firms who design or significantly modify algos, not to individuals trading their own money. Search-only; "not applicable to individuals" is my inference. | https://www.finra.org/rules-guidance/notices/16-21 | 70 |
| FINRA 15-09 is a supervision reminder for member firms (Rule 3110, 15c3-5, Reg SHO). Search-only. | https://www.finra.org/rules-guidance/notices/15-09 | 60 |
| Trading on information stolen by hacking is actionable. The SEC charged 32 defendants (traders plus newswire hackers) in 2015 for trading on stolen earnings releases, alleging over $100M profit. A later case (2019) covered hacking EDGAR test filings. Both under antifraud provisions, with parallel criminal charges. Opened. | https://www.sec.gov/newsroom/press-releases/2015-163 ; https://www.sec.gov/newsroom/press-releases/2019-1 | 90 |
| Second Circuit, SEC v. Dorozhko (2009): hacking can be "deceptive" under 10(b) even without a fiduciary breach. Search-only. | https://law.justia.com/cases/federal/appellate-courts/ca2/08-0201/08-0201-cv_opn-2011-03-27.html | 70 |

## Not found / uncertain
- Primary text of FINRA 15-09, 16-21, the 15c3-5 adopting release and the 2024 dealer rule: PDFs unreadable or HTTP 429; only search summaries.
- The SEC insider-trading explainer page returned 404. The misappropriation/tipper-tippee theory and "material" and "nonpublic" definitions are NOT FOUND in a primary source here (from memory, unverified: the classical and misappropriation theories).
- Any SEC/FINRA statement that expressly blesses retail algo trading: NOT FOUND.
- A numeric threshold for when own-account trading becomes "dealer" or "trader" activity: NOT FOUND. The tax "trader" status is a separate topic, not examined.
- Wash-sale confusion: the tax wash-sale rule (IRC 1091) is different from the Exchange Act wash trade. Not covered here.
- Broker terms (Robinhood agreement on API/automation, pattern day trader) belong to other lanes.

## Implications for this project
- Automating your own account is not itself unlawful. Liability comes from intent-bearing conduct (manipulation, fraud). Also assume the broker's own terms and its 15c3-5 controls can reject or cap orders.
- A simple, low-frequency, liquid-stock strategy is very unlikely to commit spoofing/layering. Risk comes from bugs: orders placed then cancelled en masse, buy and sell of the same name in one account, repeated churn in thin stocks. Add guardrails: no self-crossing orders, cancel/replace rate limits, no clusters of orders near the close in illiquid names, no coordinating across accounts (family or entity accounts too).
- Intent is the legal test, but logs are your evidence. Record why each order was placed (signal ID, config version) so automated behaviour is explainable.
- The news/leak thesis is the sharpest legal edge: use only public, lawfully obtained feeds. Do not ingest anything leaked, hacked, or obtained by breaching access controls; log source and timestamp of every input and exclude unvetted sources.
- Registration appears unnecessary for personal-account trading (own-account exclusion from "dealer"; FINRA algo registration is a member-firm rule). Do not trade for others, pool money, take fees or run family/friends accounts without legal advice.
- Futures or crypto-derivative strategies bring the CFTC spoofing regime. Stay in equities or options first, or add spoofing checks.

## Tooling verdicts
- Pre-trade self-trade/wash and cancel-rate guard (build in-house): use. $0.
- Order audit log with signal and config provenance: use. $0.
- Broker 15c3-5 limits and the "trade approval" setting as a backstop: use. $0.
- Third-party "legal compliance" surveillance products: avoid (institutional, not retail). Cost unknown.
- A securities lawyer's one-off consult before live trading: maybe, one-off cost not researched.

## Plan pitch
Build a "compliance governor" layer between strategy and broker. It rejects any order that would cross the account's own resting orders, caps cancels-per-minute and orders per name, blocks entries in the last minutes before the close for thin stocks, and refuses signals whose news source is not on a whitelist of lawful public feeds. Log every decision with source, timestamp and config version. The simulator should run the governor too, so tuned strategies are already compliant.

## Claims that most need independent verification
1. That no registration of any kind is required for an individual running an algo only on their own money (inferred from the statutory exclusion and FINRA's member-firm scope; consult counsel).
2. That unintentional bug-driven order patterns are not enforceable as spoofing/layering. The CFTC says intent beyond recklessness; SEC equities standards under 9(a)(2)/10(b) were not checked.
3. Current status of the Gallagher close-marking verdict and the dealer-rule vacatur appeal.
