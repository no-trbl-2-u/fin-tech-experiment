# Disagreements and corrections

Status values: RESOLVED (a verifier or direct observation settled it), OPEN (not settled; treat the claim as unverified), CORRECTED (a lane was wrong or imprecise and the fix is stated).

## Robinhood permissions

| # | Topic | Position A | Position B | Status | Resolution |
|---|---|---|---|---|---|
| 1 | What the MCP connector can trade | Lane 03: equities only | Lane 01, V1, and the connector's tool list in this session: equities, options, crypto | RESOLVED | B. Lane 03 was stale. Conf 95 |
| 2 | Trade approvals default | Lane 03: on by default | V1: default is stated only for in-app Robinhood Agents; the external-MCP onboarding page states no default | OPEN | Check in the app or test with tiny funds |
| 3 | "Agent may trade only in an Agentic Account" | Lanes 02/04: Customer Agreement s.29.8 says so | V1: s.29.8 says it for the in-app agent; for external MCP it comes from support pages | CORRECTED | Same effect, different source. Cite precisely |
| 4 | Credential-sharing clause | Lane 02: s.4.12 / unnumbered, flat ban | V1: s.4.13, with an AI-agent carve-out | CORRECTED | V1 |
| 5 | Limits on agentic accounts | Lane 03: none published, deposit is the only cap | V1: s.29.7(g) lets Robinhood disable API/MCP access for any reason and route API orders differently | CORRECTED | Both true. Access can be cut without notice |
| 6 | Order idempotency on Robinhood | Lane 45: not verified, third-party sources conflict | Tool schema read in this session: `place_equity_order` takes a `ref_id` idempotency key | RESOLVED | B, direct observation. Conf 95 |
| 7 | Unattended/scheduled use | Lane 02: contract permits unattended agent orders | Lane 03: product docs say nothing on headless use; "Loops" is "coming soon"; OAuth refresh reported flaky | OPEN | Contract allows it; whether it works in practice is untested |

## Rules and tax

| # | Topic | Position A | Position B | Status | Resolution |
|---|---|---|---|---|---|
| 8 | $25k day-trading rule | Lane 06: replaced 2026-06-04, conf 60, page in future tense | Lane 14 (conf 92) and V2: SEC approved 2026-04-14, effective 2026-06-04, phase-in to 2027-10-20 | RESOLVED | Repealed. Whether Robinhood has fully switched: V2 says pages read as live, day-trading page 404'd |
| 9 | The $2,000 minimum | Lanes 06/14: part of the new intraday-margin standard | V2: pre-existing Reg T / Rule 4210 minimum plus Robinhood policy | CORRECTED | V2 |
| 10 | Cash-account 90-day restriction | Lane 15: good-faith violations can lead to a 90-day restriction | V2: the 90 days is Reg T freeriding (220.8(c)); Robinhood's good-faith-violation policy was not found by anyone | OPEN | Do not assume a GFV count; Robinhood's policy is unknown |
| 11 | Crypto wash-sale bills | Lane 16: several bills pending, status pages blocked | V2: H.R. 10357 passed Ways and Means 38-5 on 2026-09-16 and covers crypto wash sales; not enacted | CORRECTED | Not law as of 2026-12-02. Simulator needs a toggle |
| 12 | Registration for own-account automation | Lane 17: not needed | V2: plausible but inferred from the "dealer" definition | OPEN | Label as inference |

## Costs and brokers

| # | Topic | Position A | Position B | Status | Resolution |
|---|---|---|---|---|---|
| 13 | Robinhood crypto cost, default route | Lanes 05/12: about 0.95% per side | V3: 0.95% is what Robinhood receives from its market maker inside the spread, not the total cost | CORRECTED | Model the cost as the full quoted spread. The briefing's "about 1.5 to 2% per round trip" is an estimate, conf 55 |
| 14 | Robinhood crypto exchange-route fee | Lane 40: 0.50% maker / 0.95% taker | Lanes 05/12, V3: 0.50% "reduced" / 0.95% "standard" at Tier 1, rolling out gradually | CORRECTED | Not maker/taker. May not apply to the account yet |
| 15 | Alpaca paid data feed | Lane 31: full SIP for $99/month | V3: page says "all exchanges", never "SIP" | CORRECTED | Price confirmed, label unconfirmed |
| 16 | FINRA trading activity fee | Lane 05: paused 2026-10-01 to 12-31 | V3: resumes 2027-01-01 unless extended | CORRECTED | Fee model needs a date switch |
| 17 | Coinbase Advanced entry tier | Lane 12: 0.40%/0.60%, threshold $1K or $10K (secondary sources disagree) | none | OPEN | Coinbase pages returned 403 |
| 18 | FINRA ACATS validation deadline | Lane 13: 3 days in one source, 1 day in another | none | OPEN | |
| 19 | IBKR re-authentication day | Lane 08: sources conflict on which day | none | OPEN | IBKR site returned 403 |
| 20 | Alpaca news history depth | Lane 32: back to 2015 | V4: rests on a Feb 2022 blog, not current docs | OPEN | |

## Simulator and AI evidence

| # | Topic | Position A | Position B | Status | Resolution |
|---|---|---|---|---|---|
| 21 | Size of LLM look-ahead bias | Lane 25: large; recall near-perfect before cutoff, coin flip after; prompt fences and masking failed | Lane 38: "looks modest" (Glasserman & Lin; He et al. ChronoGPT) | OPEN | Real disagreement in the literature. Both agree only post-cutoff data and forward paper trading are safe |
| 22 | Do prompt date-fences work | Lane 25: failed | V4: the paper's own GDP test shows 38 of 51 refusals under a date fence | CORRECTED | "Often fail, not always" |
| 23 | Anonymising tickers/headlines | Lane 25: can inflate or destroy signal, conf 55 | V4: arXiv 2511.15364 is real and stronger: anonymisation loses signal, look-ahead does not explain the gap | CORRECTED | |
| 24 | FINSABER scope | Lane 24: LLM agents did not beat buy-and-hold "in most setups" | V4: paper says "across all robust setups"; covers FinMem and FinAgent only, not TradingAgents | CORRECTED | |
| 25 | TradingAgents one-year reproduction numbers | Lane 24: Sharpe 0.43 gross / 0.22 net; $102.3K vs $104.8K | V4: figures not in the abstract; V4 also saw $106.4K quoted | OPEN | Unverified until the full text is read |
| 26 | backtesting.py licence | Lane 22: verdict "use", licence not stated | V4: AGPL-3.0 | CORRECTED | Fine for personal use; matters if the project is ever distributed |
| 27 | Live AI results | Lane 49: most LLM agents lost or trailed | V5 (did not read lane 49): independently found no 6+ month cost-adjusted win | RESOLVED | Agreement from two independent searches. Individual Alpha Arena figures are secondary-source only |

## Strategy evidence

| # | Topic | Position A | Position B | Status | Resolution |
|---|---|---|---|---|---|
| 28 | Post-earnings drift | Lane 37: gone in large stocks since 2006 (Martineau) | Two 2025 papers dispute it | RESOLVED | V5: rebuttals depend on microcaps; no tradable retail edge |
| 29 | Speed of macro news pricing | Lane 37: within 5 ms; fast traders earn $19-50k per event | V5: "milliseconds" confirmed at abstract level; the 5 ms and dollar figures unverified | CORRECTED | Briefing changed to "milliseconds" |
| 30 | Trend rule after 2012 | Lane 39: post-2012 record unverified; lags in about half of years | V5: search snippet of a 2006-2016 follow-up shows it ahead on risk-adjusted terms; nothing for 2013-2025 | OPEN | 1901-2012 result is partly in-sample (rule published 2006-07) |
| 31 | Post-publication decay of anomalies | Lane 39: about 35% (2013 draft, opened) | Lane 39: about 58% (published version, search summary) | OPEN | Same paper, two versions |
| 32 | Barber-Odean turnover quintile numbers | Lane 36: sources conflicted | none | OPEN | Direction (frequent traders underperform) is not in dispute |
| 33 | Taiwan day traders | Lane 36: about 97% likely to lose | V5: 97% confirmed; ">80% lose in a half-year" unverified | CORRECTED | |
| 34 | LLM news-signal numbers (Lopez-Lira & Tang) | Lane 38: Sharpe 2.6-3.0, dies at 10-20 bps, decays 6.54 to 1.22 | V5: all confirmed in arXiv v6 full text | RESOLVED | Single research group, no independent replication |
