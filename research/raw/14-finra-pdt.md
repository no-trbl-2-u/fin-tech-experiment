# Lane 14: FINRA pattern day trader (PDT) rule status, as of 2026-12-02

## Findings
| Claim | Source URL | Confidence |
|---|---|---|
| FINRA filed SR-FINRA-2025-017 on 2025-12-29 to replace the PDT/day-trading margin provisions of Rule 4210 with "intraday margin" standards. | https://www.finra.org/rules-guidance/rule-filings/sr-finra-2025-017 (opened 2026-12-02; page lists filing, comments, Amendment 1, approval order) | 90 |
| SEC approved it on accelerated basis on 2026-04-14 (Release 34-105226; 91 FR 20731, published 2026-04-17), as modified by Amendment No. 1. | https://www.govinfo.gov/content/pkg/FR-2026-04-17/html/2026-07485.htm (opened) | 92 |
| Eliminated: the "pattern day trader" designation, the day-trade definition and 5-day count test, day-trading buying power, and the $25,000 minimum equity (old 4210(f)(8)(B)). So the $25k minimum is REPLACED/REPEALED, not pending. | same govinfo order; FINRA Reg Notice 26-10 https://www.finra.org/sites/default/files/2026-04/Regulatory-Notice-26-10.pdf (text extracted) | 92 |
| Effective date 2026-06-04 (45 days after Notice 26-10). Firms may phase in over 18 months, until 2027-10-20. So as of Dec 2026 a broker may legitimately still run the old regime until 2027-10-20. | Notice 26-10 PDF (read via pdftotext: "Effective Date: June 4, 2026; Phase-in Period: Ends October 20, 2027") | 95 |
| New Rule 4210(d)(2): firms compute an "intraday margin deficit" for margin accounts (excl. good-faith and portfolio-margin accounts) on days with an "IML-reducing transaction" (buy/sell, exercise/assignment, long-option expiry, withdrawal). Deficit = largest negative intraday margin level. Real-time blocking is permitted but not required; one end-of-day calculation is allowed. | govinfo order (above) | 88 |
| Deficit must be met "as promptly as possible"; stays outstanding until met or the close of the 15th business day; net-capital charge to the firm if unmet at day 5. Customers who make a practice of missing it can be barred from new shorts/increasing debit for 90 calendar days (cash-available only). De minimis: deficit under lesser of 5% equity or $1,000 not counted as "practice". | govinfo order; Notice 26-10 search summary | 85 |
| Options: explicitly covered, including 0DTE, short option sales and long-option expiry as IML-reducing; same-day exercise/assignment plus liquidation may be treated as simultaneous. | govinfo order | 85 |
| Equity minimum for margin is still $2,000 (Reg T/4210 standard margin minimum); below it a margin account trades unlevered with available cash. 25% maintenance on long equity applies intraday. Firms may impose stricter rules. | https://syndication.finra.org/node/1126 (FINRA investor article, opened) | 85 |
| Robinhood: intraday margin gives up to 2x standard buying power in 9:30-16:00 ET, needs self-directed individual/joint margin account with >= $2,000 equity; retirement, custodial, managed, trust and **agentic accounts cannot use it**; repeated unresolved deficits can limit account to cash-available for 90 days; GTC orders use standard buying power only. | https://robinhood.com/us/en/support/articles/intraday-margin/ (opened 2026-12-02) | 80 |
| Robinhood says PDT flags/restrictions removed with the new standards (search snippet only; the day-trading page itself returned 404/was not opened). | search result for https://robinhood.com/us/en/support/articles/pattern-day-trading/ | 60 |
| Cash accounts: the new 4210(d)(2) applies to margin accounts only; cash accounts were never subject to PDT. Cash accounts remain governed by Reg T (settlement, good-faith/freeriding rules) - not changed by this filing. | govinfo order (cash accounts not addressed; margin-only scope); Robinhood risk disclosure per search snippet | 70 |
| Crypto: not addressed in order, Notice 26-10, or FINRA investor article. Spot crypto is not a margin security under 4210, so day-trade rules never applied. | NOT FOUND in any opened source (inference) | 55 |
| NASAA opposed the change (comment letter 2026-02-04). | https://www.nasaa.org/wp-content/uploads/2026/02/NASAA-Comment-Letter-re-SEC-File-No-SR-FINRA-2025-017-02-04-2026.pdf (search result, not opened) | 70 |
| Follow-up Notice 26-11 (2026-05-19) gives interpretations and investor education on the new standards. | https://www.finra.org/rules-guidance/notices/26-11 (search result; fetch blocked by HTTP 429) | 70 |

## Not found / uncertain
- Whether Robinhood has fully switched off its legacy PDT logic or is still inside the phase-in window (its pages used future tense in snippets). Test on the live account.
- Cash-account day-trading treatment under the new standards (Reg T free-riding text not re-read), and any crypto treatment: NOT FOUND in primary text.
- Notice 26-11 FAQ content not read (429).
- Whether intraday margin is available to agentic-enabled accounts at Robinhood beyond the single help-page line.
- Pre-rule consequences (90-day restriction after unmet day-trade call, $25k) were not re-verified from 4210 text; "from memory, unverified".

## Implications for this project
- The $25,000 barrier no longer exists in rule text, so a small account may day-trade on margin with $2,000+ equity; there is no regulatory trade-count cap to design around.
- Robinhood's help page says agentic accounts cannot use 2x intraday buying power. A bot account may be limited to standard margin or cash buying power. Verify before sizing strategies around leverage.
- Cash-account trading still carries Reg T settlement limits (T+1) and good-faith violations; a cash account avoids margin-deficit risk but limits recycling funds.
- Simulator: model buying power as broker-specific (standard vs intraday) and model a 90-day restriction state; do not hard-code a PDT counter, but make it a toggle for brokers still in phase-in until 2027-10-20.
- Cockpit: show intraday margin level and deficit alerts; add a hard stop before an unmet deficit.
- Lower friction does not mean positive edge; more trades also means more spread, slippage and short-term tax drag.

## Tooling verdicts
- FINRA Notice 26-10 / SEC order text: use (primary, free).
- Robinhood help-center margin pages: use (check live; free).
- Third-party blog summaries of the rule: avoid (several contain errors).

## Plan pitch
Treat PDT as retired and replace it in the simulator with a configurable margin module: per-broker buying-power model, intraday-deficit check, 90-day restriction state, and a legacy-PDT toggle. Start live testing in a small cash or standard-margin agentic account so no leverage assumption is needed.

## Claims that most need independent verification
1. Robinhood has actually dropped PDT logic for the owner's own account, and whether agentic accounts get intraday buying power.
2. Cash-account behavior (good-faith/free-riding) post-change, and crypto treatment.
3. The end of the phase-in (2027-10-20) and whether other brokers still run the old rule now.
