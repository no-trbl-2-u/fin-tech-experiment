# Lane 18: Regulator warnings on AI trading bots, signal sellers, auto-trading (checked 2026-12-02)

## Findings
| Claim | Source URL | Conf |
|---|---|---|
| CFTC advisory: fraudsters use AI hype to sell trading bots, signal services, crypto schemes promising unrealistic or guaranteed returns; "[AI] can't predict the future or sudden market changes". Original dated Jan 25, 2024 (per search snippets). Fetched copy of the page oddly says "SI" in place of "AI" and has no date (possible site rewrite) | https://www.cftc.gov/LearnandProtect/AdvisoriesAndArticles/AITradingBots.html | 85 |
| CFTC red flags: guaranteed/very high returns, "no experience required", referral/affiliate bonuses, influencer hype, demo-account balances shown as real, returns dependent on new deposits. Checks: reverse-image-search staff, domain age, second opinion, count fees/spreads/subscriptions | same | 88 |
| CFTC case study: Mirror Trading International, bot promising >=10%/month, >$1.7B BTC from >=23,000 people, fake balances via MetaTrader demo accounts, Ponzi | same | 85 |
| FINRA (Jul 29, 2025): rising unregistered "auto-trading" services via sites/apps/social, monthly/quarterly fees; risks: unsuitable trades, cherry-picked/fake performance, AI washing, credential sharing | https://finra.org/investors/insights/auto-trading-unregistered-entities | 90 |
| FINRA red flags: "beginner-friendly/risk-free", steady monthly returns >10%, claimed broker-dealer partnerships (logos misused), guaranteed returns, vague AI buzzwords, requests for brokerage username/password | same | 90 |
| FINRA suggested questions: registered? audited results incl. losing trades? how does the tech decide? all fees? login credentials needed? | same | 90 |
| SEC first "AI washing" cases, Mar 18 2024: Delphia ($225k) and Global Predictions ($175k) settled for false AI claims; Marketing Rule violations. Delphia lacked the AI/ML it advertised | https://www.sec.gov/newsroom/press-releases/2024-36 | 95 |
| SEC v. Nathan Fuller (filed May 28 2026, S.D. Tex.): ~$12.3M from ~150 investors, "proprietary AI-based trading bots" for crypto arbitrage; promised 40-50% in 30-45 days; bots allegedly didn't work as stated; $6.2M misappropriated; Ponzi-like payments; fake statements | https://www.sec.gov/enforcement-litigation/litigation-releases/lr-26558 | 92 |
| SEC suits vs TSAI and Cryptoaiml (Sep 29, reportedly 2026): bots allegedly never existed; Cryptoaiml sold AI "signals"; fake SEC certificate; >$15M. Secondary sources only | https://cryptobriefing.com/sec-sues-cryptoaiml-tsai-ai-trading-scam/ | 60 |
| FTC Operation AI Comply (Sep 25 2024): Ascend Ecom, Ecommerce Empire Builders, FBA Machine ("AI-powered" income promises, courts halted); "there is no AI exemption from the laws on the books" | https://www.ftc.gov/news-events/news/press-releases/2024/09/ftc-announces-crackdown-deceptive-ai-claims-schemes | 92 |
| FTC later: Click Profit (Aug 2025 settlement/ban), Air AI (suit Aug 2025, pending as of Feb 2026). Not opened primary | https://www.dlapiper.com/en-it/insights/publications/2026/02/ftc-resolves-another-case-involving-ai-washing | 55 |
| NASAA advisory (Sep 2026): fake "proprietary" AI trading systems demand (often crypto) fees and show fabricated profits; deepfake endorsements; unregistered seller = major warning sign; do not rely solely on AI tools | https://www.nasaa.org/82332/informed-investor-advisory-ai-investment-scams/ | 85 |
| NASAA/state regulators list "phantom AI trading bots" among 2026 top investor threats (via state press releases) | https://dfi.wa.gov/news/press/new-year-means-new-resolution-fraud-prevention-12-top-investor-threats-identified-north | 60 |
| SEC/NASAA/FINRA joint AI fraud alert exists (Jan 2024); investor.gov returned 403, so only seen via search snippet/mirrors | https://www.finra.org/investors/insights/artificial-intelligence-and-investment-fraud (429 on fetch) | 55 |

## Not found / uncertain
- investor.gov alert and FINRA AI-fraud page could not be opened directly (403/429); content known only from search summaries.
- SEC primary release for TSAI/Cryptoaiml not found.
- Presto Automation SEC case: not found in search.
- No regulator text found that endorses or certifies any retail "AI trading bot"; none found addressing self-built personal bots specifically (it is not their target).
- No regulator statistic on how many retail bot buyers lose money. NOT FOUND.
- FTC primary pages for Click Profit/Air AI not opened.

## Implications for this project
- Regulators' consistent position: AI cannot predict markets; promised returns (>10%/month, "guaranteed", "can't lose") are fraud markers. Treat any news-reaction edge as an unproven hypothesis; the simulator must test it against buy-and-hold.
- Buying a third-party bot or signals is the exact risk category regulators warn about: unverifiable performance, unregistered operators, ongoing fees. Default to building (cheap, auditable), with signal services only as a data input if they are verifiable.
- Never give any third party Robinhood credentials (FINRA red flag). Use only the official MCP connector; keep trade-approval on at first as a human-in-the-loop control.
- The simulator doubles as our own "audited performance" standard: include losing trades, costs, and held-out periods, which is what FINRA tells investors to demand of vendors.
- Cockpit should show fees/costs and a running comparison to an S&P index fund so hype never replaces numbers.
- Do not publicly claim "AI" performance or advertise; AI-washing enforcement (SEC, FTC) targets exaggerated AI claims. Personal use is outside this, but avoid selling or sharing signals.

## Tooling verdicts
- Third-party "AI trading bot" subscriptions (unregistered): avoid. Fees vary; unverifiable.
- Paid signal services: avoid by default; maybe only if registered and audited. Cost unknown.
- Official Robinhood MCP connector plus own code: use. Cost not researched in this lane.
- BrokerCheck / Investor.gov adviser search / SEC EDGAR: use, free, for vetting any vendor.

## Plan pitch
Build in-house and treat every strategy, including any bought signal, as guilty until the flight simulator clears it: costs included, unseen exam period, and a mandatory beat-the-S&P-fund test. Adopt FINRA's vendor questions as our own acceptance checklist for the agent: how it decides, full fee list, results including losers. Keep per-order human approval on until the live paper record is clean.

## Claims that most need independent verification
1. TSAI/Cryptoaiml SEC complaints (date, amounts); secondary sources only.
2. CFTC advisory date and the "SI" wording discrepancy; confirm current text.
3. FTC Click Profit/Air AI status; Air AI may have resolved since Feb 2026.
