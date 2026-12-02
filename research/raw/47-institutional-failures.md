# Lane 47 - Institutional automated-trading failures and the controls they produced
Checked 2026-12-02. Primary text read via local PDF extraction where noted.

## Findings
| Claim | Source URL | Conf |
|---|---|---|
| Knight (Aug 1 2012): new RLP code deployed from Jul 27 manually to only 7 of 8 SMARS servers; no second technician review, no written procedure requiring one. | https://www.sec.gov/files/litigation/admin/2013/34-70694.pdf (SEC order, read in full text) | 95 |
| Old, unused "Power Peg" code was left callable on the servers; RLP code reused its activation flag, so the 8th server ran the dead code. Its cumulative-share counter was moved in 2005 without retest. | same | 95 |
| Result: ~45 minutes, 4M executions, 154 stocks, 397M shares, ~$3.5B net long in 80 stocks, >$460M loss. | same | 95 |
| 97 automated "Power Peg disabled" emails sent before the 9:30 open; not designed as alerts, generally unread. | same | 95 |
| Position monitor (PMON) was post-execution, human-watched, not linked to order entry, showed no limits, lagged under load. No automated stop on firm-wide capital or gross limits. | same | 95 |
| Knight's response (uninstalling new code from the 7 good servers) made it worse: they too then ran Power Peg. | same (para ~"uninstalled the new RLP code") | 85 |
| Penalty $12M; first Market Access Rule (15c3-5) enforcement case; independent consultant required to review software-development lifecycle, capital-threshold linkage. | same; https://www.sec.gov/news/press-release/2013-222 (via search summary only) | 85 |
| May 6 2010: a $4.1B / 75,000 E-Mini sell program ran via an algorithm keyed to volume only, "neither price nor time"; done in 20 minutes vs 5+ hours for a prior similar trade. | SEC/CFTC report https://www.sec.gov/news/studies/2010/marketevents-report.pdf (read in text) | 95 |
| E-Mini buy-side depth fell to ~$58M (<1% of morning level); CME paused E-Mini 5 seconds at 2:45:28pm, after which prices stabilized. | same | 95 |
| Many automated liquidity providers self-paused on thresholds; some widened or withdrew; >20,000 trades in >300 securities executed >60% from 2:40pm prices and were broken. | same | 95 |
| Merrill Lynch 2016: 15+ market disruptions; per-order limit 5M shares on a stock trading ~79,000/day; cut to 50,000 after probe; $12.5M penalty. | https://www.sec.gov/news/press-release/2016-192 | 85 |
| Latour 2015: coding/translation error in software sending Intermarket Sweep Orders; ~12.6M non-compliant orders 2010-2014, no adequate post-trade surveillance; $5M penalty + $3.05M disgorgement/interest. | https://www.sec.gov/files/litigation/admin/2015/34-76029.pdf (read in text) | 90 |
| LULD: bands = 5% (Tier 1, >$3) / 10% (Tier 2) around 5-minute rolling reference price; 20% for $0.75-$3; doubled 3:35-4:00pm (Tier 1) and in opening/closing windows per exchange docs. | https://www.finra.org/investors/insights/guardrails-market-volatility ; https://luldplan.com/ | 90 |
| Limit State: national best offer at lower band / bid at upper band; ends if quotes execute or cancel within 15 s; otherwise 5-minute pause, extendable by 5 more. Pause in last 10 min of day: no reopen, closing auction attempted. | https://luldplan.com/ ; FINRA page above | 90 |
| Straddle State: best bid below lower band (or offer above upper) and not in Limit State; quote flagged non-executable; listing exchange may pause. | https://luldplan.com/ | 85 |
| Market-wide circuit breakers on S&P 500 vs prior close: 7% and 13% = 15-minute halt (only before 3:25pm ET); 20% = halt rest of day. | https://www.finra.org/investors/insights/guardrails-market-volatility | 92 |
| After the 2010 event regulators added single-stock circuit breakers (later LULD) and tightened clearly-erroneous rules. | flash report (recommendations section) | 85 |

## Not found / uncertain
- What happens to resting orders during a LULD pause or MWCB halt: NOT FOUND in pages read (exchange-specific; commonly orders are kept/cancellable but verify). Reopen is by auction; the reference price after reopen is the reopening price (Nasdaq LULD FAQ snippet, not opened).
- How Robinhood handles orders, extended-hours or API behavior during halts: out of lane, not checked.
- Other post-2016 algo-malfunction SEC orders: only found a 2022 NYSE Arca/IMC disciplinary case via search, not opened. Nasdaq/Citadel-type incidents not opened.
- Doubled LULD bands in first 15 minutes: seen only in an NYSE fact-sheet snippet, not opened.
- Knight order paragraph-number citations not individually verified beyond text grep.

## Implications for this project
- Every incident was a missing automatic hard stop plus humans watching dashboards: build kill switches that act on order submission, not on after-the-fact reports.
- Deployment/version mismatch (Knight) maps to a one-person risk: run one verified code version, with a startup self-check that refuses to trade on config or version mismatch, and never repurpose old flags.
- A runaway repeating order loop (Knight, Latour) is the realistic failure for a bot: cap orders per minute, per symbol per day, and total notional; duplicate-order detection.
- Flash-crash lessons: use limit orders only, never market orders; price-collar every order versus last quote (Merrill's limits were too loose to bind); a sell-by-volume algorithm with no price floor is dangerous even for large positions.
- Simulator should inject halts, band-pause gaps, stale quotes and 60%-off prints (broken trades) so the bot's behavior in them is tested; a bot should treat a halted/limit-state symbol as untradable and not retry.
- Alerts must be designed as alerts (push to phone), not log emails; Knight's 97 emails went unread.

## Tooling verdicts
- SEC Rule 15c3-5 order text and Knight order as a design checklist source: use (free).
- luldplan.com / FINRA investor pages for halt rules: use (free).
- Broker-side risk checks (Robinhood trade-approval setting): maybe, covered by other lanes.
- Reliance on exchange circuit breakers as protection: avoid; they trigger on index or single-stock bands only, not on your own bug.

## Plan pitch
Implement a "pre-trade gate" module that every order must pass, independent of strategy code: max order size and notional, max orders per minute and per day, price collar versus last quote, no market orders, symbol allow-list, halt/limit-state check, daily loss limit, position and gross-exposure caps, and a single kill file/button that cancels all and disables trading. Run it as a separate process with its own state so a strategy bug cannot bypass it. Replay Knight-style (repeating child-order loop) and flash-crash (liquidity vanishes, 60% off prints) scenarios in the simulator as acceptance tests.

## Claims that most need independent verification
1. Behavior of resting and new orders at Robinhood during LULD pauses and MWCB halts (not found).
2. Exact LULD band doubling windows (opening 9:30-9:45 vs closing) per current plan amendments.
3. That the Knight "uninstall made it worse" sequence is accurately characterised (read only partially).
