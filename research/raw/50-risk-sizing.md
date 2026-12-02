# Lane 50 - Position sizing and risk of ruin (checked 2026-12-02)

## Findings
| Claim | Source URL | Conf |
|---|---|---|
| Kelly maximises expected log wealth (long-run geometric growth); betting more than Kelly raises ruin risk; Kelly is "perfectly valid only for fully known probabilities" and suffers garbage-in/garbage-out | https://en.wikipedia.org/wiki/Kelly_criterion (secondary) | 70 |
| Fractional Kelly cuts volatility/drawdown at a cost of slower growth; half-Kelly suggested for stocks (tail risk) | same | 70 |
| Betting 2x Kelly gives growth of zero (plus risk-free rate) in continuous-time approximations; beyond it growth turns negative. Source: MacLean/Thorp/Ziemba, Quantitative Finance (via search snippet; paper not opened) | https://www.stat.berkeley.edu/~aldous/157/Papers/Good_Bad_Kelly.pdf (surfaced by search, not opened) | 60 |
| S&P 500 full-Kelly leverage in example: 6% excess return / 15% vol gives Kelly fraction 267%; Thorp & Rotando estimate 117% for the S&P. Point: realistic edge estimates are tiny/noisy, so Kelly inputs are unreliable | https://en.wikipedia.org/wiki/Kelly_criterion | 55 |
| Volatility-managed portfolios (scale down when realised vol is high) produced large alphas / higher Sharpe in factor portfolios (Moreira & Muir, NBER w22208, 2016). Later replication debate exists (from memory, unverified) | https://www.nber.org/papers/w22208 | 85 |
| Harvey et al. (JPM 2018): vol targeting across 60+ assets cut extreme-return risk and vol-of-vol, reduced drawdowns for balanced portfolios; Sharpe improved for risky assets (equities, credit) but not for others. US equity Sharpe ~0.40 to ~0.48-0.51 (secondary summaries only) | https://people.duke.edu/~charvey/Research/Published_Papers/P135_The_impact_of.pdf (surfaced, not opened); https://alphaarchitect.com/volatility-targeting-improves-risk-adjusted-returns/ | 55 |
| Barroso & Santa-Clara (JFE 2015): scaling momentum exposure by realised vol (past 6 months of daily data) largely removes crashes and nearly doubles Sharpe | https://econpapers.repec.org/RePEc:eee:jfinec:v:116:y:2015:i:1:p:111-120 (search snippet) | 60 |
| Daniel & Moskowitz (NBER w20439): momentum crashes follow market declines/high vol; dynamic scaling roughly doubles alpha and Sharpe | https://www.nber.org/papers/w20439 | 90 |
| Kaminski & Lo (J. Financial Markets 18, 2014): under a random walk stop-losses add no value; with serial dependence (momentum/regime) they can add return and cut volatility; working paper reported +50-100 bp/month during stop-out periods on 1950-2004 monthly data. Their results are before realistic costs/gap slippage | https://ideas.repec.org/p/hhs/sifrwp/0063.html and search snippets of https://dspace.mit.edu/handle/1721.1/114876 (PDF fetch rate-limited) | 60 |
| FINRA replaced the Pattern Day Trader $25,000 minimum with intraday margin standards; approved by SEC April 2026, effective June 4, 2026, phase-in to Oct 20, 2027; $2,000 margin minimum remains | https://www.finra.org/rules-guidance/notices/26-10 (search snippet; page not opened) | 65 |

## Not found / uncertain
- Thorp's chapter text itself (Harvard PDF redirected, Wayback rate-limited): fractional-Kelly growth/variance table and "probability of halving before doubling" NOT FOUND here. Commonly quoted (from memory, unverified): half Kelly gives about 75% of the growth with about half the variance.
- Grossman & Zhou drawdown-control (1993) and Cvitanic-Karatzas: NOT FOUND this session.
- Out-of-sample robustness of vol-managed strategies after costs (Cederburg et al. critique): from memory, unverified.
- No primary evidence that a beginner discretionary/LLM news strategy has a measurable edge, so Kelly cannot be computed; inputs must come from the simulator.

## Implications for this project
- Edge is unknown and likely small; Kelly with an estimated edge overbets because of estimation error. Use a small fixed-fractional risk rule, never Kelly directly; at most quarter-Kelly of a lower-confidence-bound edge, and only after the simulator's out-of-sample exam.
- Overbetting destroys even a real edge (2x Kelly = zero growth, more = negative), and the true Kelly is unknown, so a hard cap is the protection.
- Stop-losses are not magic: they help only if returns trend/are serially dependent; costs and overnight gaps erode them. Simulator should test stop vs no-stop with realistic gap fills. Position size and portfolio-level caps matter more than per-trade stops.
- Vol-scaling of exposure (reduce size when realised vol is high) has the best published support; implement as a cockpit toggle and test in the simulator against buy-and-hold S&P.
- Account-level circuit breakers (daily/weekly loss, drawdown shutdown) should be enforced outside the AI agent, in plain code, so the agent cannot override them.
- With a small account, PDT no longer forces $25k (from June 2026), but broker-side margin rules should be rechecked by the broker lane.

## Proposed defaults (heuristics from standard practice; not validated by sources above; tune in simulator)
- Risk per trade: 0.5% of equity (range 0.25-1%) measured to stop distance. Max position: 10% of equity (5% for options premium, 2% max premium per single options trade). Max gross exposure: 100% (no leverage at first). Max positions: 8-10; max per sector 30%.
- Daily loss limit 2% (halt new orders for the day); weekly 4%; drawdown from equity peak: 10% = halve sizes, 15% = stop trading, human review to resume. Cooldown after 3 consecutive losses.
- Vol target: size by target_vol / realised_vol (20-60 day), cap at 1x.

## Tooling verdicts
- Plain-code risk gate between agent and Robinhood MCP: use, $0.
- Fractional Kelly calculator as a display only: maybe, $0 (informational).
- Full Kelly sizing automated: avoid.
- Vol-targeting overlay: maybe, test first, $0.
- Hard stop-orders everywhere: maybe, only if simulator shows benefit.

## Plan pitch
Build a deterministic risk-governor module that sits between the agent and the order tools and enforces per-trade risk, position and exposure caps, daily/weekly loss limits and a drawdown kill switch, with every parameter editable in the cockpit but changes locked during live sessions. The simulator scores each parameter set by max drawdown, time-under-water and risk-of-ruin from bootstrapped trade sequences, and compares with S&P buy-and-hold. Sizing starts tiny and increases only after out-of-sample results.

## Claims that most need independent verification
1. Kaminski-Lo stop-loss gains survive realistic costs and gaps (only abstracts/snippets seen).
2. Vol-managed portfolio benefits persist out of sample (Moreira-Muir debate).
3. The FINRA PDT replacement details and Robinhood's implementation of it.
