# Three trading tracks and the SPY test

**Proposed build specification · 12 December 2026 · reviewed against main at `95a7d86`**

> Which track has earned another $800? Compare each track with buying SPY using the same money on the same dates. Report how much extra wealth the track created, whether the lead persisted and how much risk it took. If the records cannot support an answer, say why.

This is a design for review. It changes no rules, authorizes no orders or transfers and leaves the sealed holdout alone. All module names, thresholds, schedules and interfaces introduced here are proposals. Historical numbers below describe stored experiments. Worked examples and acceptance fixtures use invented data.

**Reading guide**

- For a funding review, start with [the owner decisions](#1-funding-model-and-decision-boundaries), [the evidence](#2-evidence-behind-the-priorities) and [the worked example](#04-calculate-wealth-returns-and-risk-on-consistent-bases). Then read [how a track qualifies](#6-funding-decisions).
- For implementation, follow [the delivery order](#3-system-design-and-delivery-order), [accounting](#4-capital-and-benchmark-accounting), [execution](#5-execution-integrity), [research](#7-research-and-learning) and [release](#8-monitoring-and-release).
- For verification, use [the five experiments](#9-first-five-research-experiments), [the test matrix](#10-implementation-contract-and-test-plan) and [the final checklist](#11-delivery-plan-and-definition-of-done).

## 1. Funding model and decision boundaries

| Track | Starting capital | What compounds | Counterfactual | Additional capital |
|---|---:|---|---|---|
| Daily investing | $2,000 | Its own net gains and losses | Its own SPY portfolio | $800 per qualifying top-up |
| Stock day trading | $2,000 | Its own net gains and losses | Its own SPY portfolio | $800 per qualifying top-up |
| Crypto day trading | $2,000 | Its own net gains and losses | Its own SPY portfolio | $800 per qualifying top-up |

The owner specified $6,000 across the three tracks, profits retained in the track that earned them, and an $800 top-up for **any** track consistently ahead of SPY. A loss reduces that track's capital. A winner does not subsidize a loser. Zero, one, two or three tracks may qualify. There is no competition for a single award. A profitable sale leaves the proceeds in the same account. Reinvesting them follows that track's strategy and exposure limits. A top-up is new external money.

### Three decisions that must stay separate

1. **Does the research justify a finalist?** The [charter](../../CHARTER.md) requires returns after costs at least equal to SPY's, maximum drawdown no greater than 75% of SPY's and daily CVaR95 no greater than 75% of SPY's. CVaR95 is the mean loss in the worst 5% of daily returns. Apply the full gate over identical dates.
2. **Does execution work?** [ADR-0037](../adr/0037-paper-stage-plumbing-and-gross-failure.md) requires at least one month of paper trading, 30 fills, the drawdown check and a shortfall within the tracking-error interval. Keep each track's additional stage rules. One month of fills does not establish an investment edge.
3. **Has this track consistently beaten its own SPY alternative?** Evaluate the owner's funding rule independently for each track. Show each period's lead and the effect of deposits. A positive comparison is evidence for an owner review. It cannot select a live broker, arm a strategy or move cash.

### What still needs a decision

The signed charter and [ADR-0005](../adr/0005-budget-and-permanent-stop.md) currently describe a $2,000 budget, a $500 first live stake, a $125 stop on that stake and a $2,000 lifetime loss stop. Record how the new funding model supersedes or coexists with those provisions in an owner-approved decision and re-signed charter before implementing any live change. Preserve the existing protections in the meantime. No limit rises automatically with a deposit.

| Open decision | Why it matters | Safe behavior before approval |
|---|---|---|
| How long must a lead persist, and how often may a top-up recur? | A single outlier or a repeated evaluation can look like several wins. | Show alternative readings. Withhold formal eligibility. |
| Does a loss smaller than SPY's qualify? | A track down 4% has beaten SPY down 10% but has lost money. | Show both facts. Do not silently add a positive-return condition. |
| Which evidence counts toward funding after a rule change or transition to live? | Different policies and paper fills can distort one record. | Report separate histories by environment and version. |
| What loss limits apply per track and across all three? | Simultaneous losses can exceed the original experiment budget. | Block live changes pending explicit limits. Never infer three times the existing stop. |
| How should future contributions affect sizing and the initial live stage? | $800 is 40% of the initial capital. Order feasibility and exposure can change sharply. | Use simulations at both sizes. Recompute only approved percentage-based sizing. |

Follow [the repository's authority order](../../CLAUDE.md). This draft lives outside the binding specifications and build queue. Any future plan changes go through the normal contributor process.

## 2. Evidence behind the priorities

| Finding at the reviewed snapshot | Why it changes the build |
|---|---|
| The daily QQQ 15% volatility target earned 13.99% annualized versus 14.93% for SPY in the 2016–2024 tuning window. Its drawdown and tail-loss ratios were 0.529 and 0.739. The 18% variant earned 15.17% but its tail-loss ratio was 0.821. | More exposure alone failed the full test. Investigate idle cash, allocation and downside behavior. See [0026](../experiments/0026-qqq-hold-vol-target-18-22-etf-window.md) and [0028](../experiments/0028-turnover-dial-vol-target.md). |
| The [cash analysis](../experiments/analysis-loop-tightening-2026-12-08.md) moved cumulative return from about 221.2% to 237.0% with theoretical bill interest, against 245.7% for SPY. | Roughly 64% of the historical shortfall closed before modeling an investable implementation. Measure the remaining gap. |
| All six [stock breakout versions](../experiments/intraday-orb-test-2026-12-08.md) failed. Changing trading costs reversed the sign of returns without beating SPY. | Measure actual decision-time spreads and selection effects. The fixed historical strategy and discretionary paper trader are different policies. |
| All six [crypto versions](../../results/intraday/report-I-0002.json) lost after costs. For CORB-120-2R, net −$236.56 plus $679.65 costs reconstructs about +$443.08 gross using unrounded inputs. | The [experiment narrative](../experiments/intraday-crypto-test-2026-12-11.md) describes losses before costs too. Audit the discrepancy using [trade_pnl](../../engine/intraday/crypto_sim.py) and [the score calculator](../../engine/intraday/crypto_score.py). Adding costs back holds trades fixed. A fresh run could change sizes, fills and halts. |
| The [selection audit](../experiments/analysis-checkin2.md) estimated 0.76 probability of backtest overfitting on its specific trial set. The [paired study](../experiments/analysis-paired-test-2026-12-10.md) found small improvements hard to distinguish over a year. | Preserve independent dates, all attempted rules, confidence intervals and a frozen control. A good month alone offers weak evidence. |
| The [crypto session record](../experiments/crypto-sessions/2026-12-11-2058.md) documents concurrent sessions. The paper ledger snapshot `eaca0f8` had two failed reconciliations for missing starting cash. | Verify recovery in later records. Missing records and overlapping writers can distort both exposure and reported profit. |

## 3. System design and delivery order

Build a read-only reporting path first. Reuse the existing ledgers, strategy engines, evidence registry and weekly review. Keep trading processes isolated. Only normalized, timestamped observations cross the boundary into shared reporting.

```text
Three independent journals                 Shared, immutable reference data
  daily       stocks       crypto             SPY total return + calendar
    |            |            |                        |
    +----- validate and reconcile ----+                |
                                     v                v
                     Each track's equity and matching SPY account
                                     |
                      Cash-flow adjusted returns and risk
                                     |
                     Review evidence, reasons and history
                                     |
                      Owner decision recorded separately
                                     |
              Confirmed deposit only -> next valuation cycle
```

| Delivery phase | Steps | Useful output before moving on |
|---|---|---|
| A. Count money correctly | 01–04 | Reproducible per-track and combined comparisons from synthetic data |
| B. Trust the execution record | 05–07 | Reconciled paper history, consistent risk checks and measured friction |
| C. Test the funding rule | 08–09 | A read-only recommendation with explanations and a scaling rehearsal |
| D. Discover improvements | 10–16 | Measured comparisons of strategies, trade choices, AI and shared signals |
| E. Preserve the evidence | 17–18 | Decay checks, owner review, recovery exercises and an independent release decision |

Each step below defines a build increment. Implement the tests with that increment. A failed acceptance case blocks dependent claims. Research using clean synthetic inputs can continue independently.

## 4. Capital and benchmark accounting

### 01. Establish a separate record for every track

**Why.** A shared broker balance cannot establish what one strategy earned. The [daily slice](../../engine/slice.py), [stock pot](../../engine/daytrade/pot.py) and [crypto pot](../../engine/cryptotrade/pot.py) each reconstruct equity from an initial value and subsequent transactions.

**Build.** Add a normalized reader for each existing journal. Keep the stock and crypto imports inside the permitted adapters in [stock_track.py](../../scripts/weekly/stock_track.py) and [coin_track.py](../../scripts/weekly/coin_track.py). The common calculator accepts records only. Use `daily`, `stock` and `crypto` as reporting identifiers. Distinguish simulation, paper and any future owner-authorized live history. Record the reporting currency, inception, calendar, strategy version, cost model and opening capital.

1. Verify the [ledger chain and head](../specs/ledger.md), event order and broker attribution before reading balances.
2. Reconstruct positions from incremental fills. A partial fill followed by a cumulative update contributes only the difference. Keep open orders separate from owned positions.
3. At each valuation save free and reserved cash, signed marked holdings, unpaid liabilities, fee accruals, net equity and source timestamps. Count reserved cash once. Identify missing or estimated marks explicitly.
4. Produce a cross-track control total against broker cash and positions, including a separate unallocated balance. Unrelated account cash must remain outside the three performance curves.

**Acceptance and impact.** Start three fixtures with $2,000 each. Give stocks a $40 gain and crypto a $25 loss. The report shows $2,000, $2,040 and $1,975, totaling $6,015. Interleaving identical symbols and client IDs on separate tracks must not transfer a fill. The owner can attribute every dollar of the $15 gain.

### 02. Record contributions without rewriting history

**Why.** Changing `pot_usd` or `virtual_usd` after a top-up would restate earlier balances. Preserve the original $2,000 basis and the timing of each new dollar.

**Build.** Propose a per-track append-only contribution journal alongside the existing ledger. Preserve its current six-field record format and hash-chain contract. Use an independent verified head and versioned payload. Any change to the existing ledger contract needs separate approval. Never store broker credentials, account numbers or raw statements.

| Field or group | Required behavior |
|---|---|
| `event_id`, `track`, `environment`, `schema_version` | Use a stable idempotency key. Reject conflicting duplicates or incompatible schemas. |
| `kind`, `amount_usd`, `currency` | Distinguish inception, confirmed contribution and correction. Use decimal strings and USD. Investment income belongs to performance. |
| `effective_at`, `recorded_at`, `source_digest` | Preserve economic time, ingestion time and evidence fingerprint in UTC. Prohibit a future event from affecting an earlier report. |
| `review_id`, `cause_id`, `reason` | Link a top-up to one owner decision. A reversal references the original event. Preserve both entries. |

1. Import existing starts once. If an opening note already exists, link it to the inception event. Never credit both. Quarantine an ambiguous cash history.
2. Keep proposed, approved and confirmed funding distinct. Only a verified receipt changes cash. A report rerun or an approval alone contributes zero.
3. Apply events in effective timestamp and deterministic sequence order. Resolve same-time ordering from source records. Block the affected valuation if ordering is unknowable.
4. On correction, retain the original report, replay from the earliest affected snapshot and publish a superseding revision with the difference. Require owner review if a past eligibility result changes.

**Acceptance and impact.** Replaying the same $800 receipt twice adds exactly $800. A conflicting copy fails. A later $800 reversal removes the capital without reporting a trading loss. A missing head or duplicate inception blocks the affected report. Loss stops and historic peaks cannot be cleared by a contribution.

### 03. Maintain three matched SPY portfolios

**Why.** Comparing today's balance with a single chart of SPY rewards the receipt of new money. The benchmark must receive every dollar on identical economic terms.

**Build.** Add a pure benchmark calculator, provisionally `engine/matched_spy.py`, beside the [existing metrics](../../engine/metrics.py). Preserve the historical charter benchmark for registered results. Give this contribution-aware series a distinct version.

1. Build a validated SPY total-return index from one distribution- and split-adjusted source. Alternatively use raw shares plus explicit dividend reinvestment and splits. Never combine both adjustments. [State Street's SPY performance](https://www.ssga.com/us/en/individual/etfs/state-street-spdr-sp-500-etf-trust-spy) provides the return convention.
2. Give each track its own units and pending benchmark cash. At an eligible close buy fractional index units equal to available new cash divided by that close's index value. Preserve precision through the calculation.
3. Proposed timing convention uses the first regular SPY close at or after the confirmed funds become available, provided the cutoff was met and evidenced. Otherwise use the next eligible close. Until then, hold the contribution as cash on both balance reports. The funded track may deploy under its actual rules. Record the timing difference.
4. Value all tracks at the same official SPY close, including early closes, using the exchange calendar and UTC conversion. For crypto preserve an additional daily UTC risk series. Fold weekend performance into the next matched period. Include weekend contributions at actual timestamps. Never create a fictitious weekend SPY return.
5. Block performance claims on an unexpected missing close, invalid adjustment, missing required track mark or unexplained calendar gap. Distinguish a scheduled closure from an outage. Store the source revision and adjustment vintage.

**Acceptance and impact.** At $100 per unit, $2,000 buys 20 units. A Saturday $800 receipt holds cash until Monday. At Monday's $125 close, benchmark wealth is $3,300 and units become 26.4. Tuesday at $130 gives $3,432. Test a Monday holiday, daylight-saving change, split, dividend and revised close. Each track gets a fair, independently reproducible alternative.

### 04. Calculate wealth, returns and risk on consistent bases

**Why.** The owner needs two answers. How many extra dollars exist today? How well did the strategy perform independently of the size and timing of contributions?

**Build.** Use decimal cash arithmetic, retain unrounded quantities and ratios, and round only displayed currency to cents. Keep these measures distinct.

| Measure | Definition |
|---|---|
| Net contributions | Inception plus confirmed external flows, including verified corrections |
| Trading P&L | Marked equity minus net contributions, net of charges, including investment income |
| Wealth above SPY | Track equity minus the matched SPY ending value, including pending cash on both sides |
| Time-weighted return (TWR) | Split at each external flow. Chain the ratios of pre-flow ending equity to post-flow beginning equity for each subperiod, then subtract one. |
| Excess return | Track TWR minus SPY TWR over identical endpoints, expressed in percentage points |
| Drawdown | Largest decline of the normalized, flow-neutral wealth index from its running peak |
| Tail loss | Use [the existing CVaR convention](../../engine/metrics.py) on matched daily returns. Report the worst 5% mean loss and ratio to SPY when defined. |
| Total wealth created | Sum dollar leads across complete tracks at one cutoff. Never add percentages or present a partial total as complete. |

Use [the GIPS calculation discussion](https://www.gipsstandards.org/standards/gips-standards-for-asset-owners/gips-standards-handbook-for-asset-owners/) for external-flow treatment. If a required pre-flow valuation is absent, show the known cash totals and withhold exact TWR. A zero or negative denominator requires review. A zero SPY loss denominator cannot pass a ratio test by default.

**Worked example.** A track gains 10% while SPY gains 5%. Both receive $800 at a matched valuation. Next, the track gains 4% while SPY gains 6%.

| Event | Track | Matched SPY | Wealth above SPY |
|---|---:|---:|---:|
| Opening | $2,000 | $2,000 | $0 |
| Before deposit | $2,200 | $2,100 | $100 |
| After deposit | $3,000 | $2,900 | $100 |
| End | $3,120 | $3,074 | $46 |

The track made $320 on $2,800 contributed. Its TWR is `1.10 × 1.04 − 1 = 14.4%`. SPY earned 11.3% on the same basis. The lead is 3.1 percentage points and $46. The second period reduced the dollar lead by $54. Reporting the balance increase as a 56% gain would misclassify the deposit.

**Acceptance and impact.** Pin all four rows and both return calculations. With zero market moves, any number of contributions must leave returns and dollar lead unchanged. A deposit into a track already down 20% must leave its performance drawdown at 20%. Keep a separate cash-loss ledger for the owner's absolute loss limits.

## 5. Execution integrity

### 05. Make the simulator and paper runner follow the same policy

**Why.** [The backtest loop](../../engine/backtest.py) generally creates orders when weights change. [The paper runner](../../scripts/daily_paper_run.py) recalculates orders on each run. [SimBroker](../../engine/broker.py) accepts optional safety state, and [grid construction](../../engine/grid.py) omits that state. A candidate can therefore trade or recover differently in production.

**Build.**

1. Extract a deterministic decision function whose inputs are the last completed bars, time, policy version, target history, holdings, active orders, cash, costs and persisted risk state. Its output includes intended orders, skipped orders and structured reasons. Match the same information cutoff across implementations.
2. Compare two clearly labeled variants on tuning and synthetic data. One rebalances on target changes. The other also corrects drift at a declared schedule and tolerance. Pin fractional rounding, minimum order sizes, partial fills, rejected-order retry rules and insufficient cash. Seek a decision before changing the active strategy.
3. Give the operational replay the same risk state as the intended runner, including daily stop, peak, de-risk, halt, loss latch and restart behavior. Apply de-risk to targets once. Continue to report historical results under the original version.
4. Keep the benchmark comparison on matching dates. Report costs and P&L attributable to timing, sizing, rounding, rejected orders and safety actions. Show unexplained residuals.

**Acceptance and impact.** Feed the same synthetic 25% target on four consecutive sessions, a price change, an outstanding partial fill, then a zero target. Equal policies must produce identical intended trades and reasons. Inject 15% and 22% drawdowns under the charter settings and restart the runner. Inspect the de-risk and halt outcomes and permitted exits. This separates strategy returns from differences between engines.

### 06. Reconcile cash and isolate risk before scoring

**Why.** Compounding the daily [slice](../../engine/slice.py) is different from calculating safety limits on it. The [adapter](../../engine/alpaca_adapter.py) reads account equity. The [day-trade filter](../../engine/dt_filter.py) removes other tracks' activity but can leave unrelated cash. See proposed [ADR-0046](../adr/0046-paper-limits-measure-the-slice.md) and [ADR-0058](../adr/0058-paper-slice-compounds-from-its-own-equity.md).

**Build.**

1. Validate the opening basis against independent evidence. For a missing opening note, use the existing [reconciliation repair](../../engine/reconcile.py) in dry mode first. Require every historical fill to match. Never fabricate starting cash to force a pass.
2. Compare cash, positions, open orders, fees in cash or coin, cancellations and broker activity per track. Classify pending settlement separately. Link discrepancies to fills. Preserve the existing documented tolerances and log any proposed changes.
3. Compute daily loss, peaks, caps and drawdown using the attributable virtual equity in shadow mode. Compare against the current governor. Change enforcement only after the applicable decision is accepted. Combine track losses separately for any owner-approved global limit.
4. Assign one writer per track and session. Acquire a shared, expiring lease with a monotonically increasing token before recording decisions. Revalidate the token before a side effect. On expiry reconcile prior actions before a successor resumes. Use stable client IDs and query unknown outcomes before retrying.
5. Verify flattening using confirmed fills, remaining orders and independent positions. Handle early closes, network interruptions, stop-limit orders left open and partial exits. Block funding evidence on unresolved differences. Any new restriction on paper entries must preserve authorized risk-reducing exits and follow the existing safety process.

**Acceptance and impact.** A $70 loss on $2,000 is 3.5% even inside a $100,000 account. The proposed comparison must recognize the breach. Simulate a missing opening note, duplicate session, late fee, lost acknowledgement, split fill and interrupted close. Require a single result per action, visible discrepancy reasons, durable halt state and no false claim that a position is flat.

### 07. Measure the cost of each opportunity

**Why.** [Equity and crypto defaults](../../config/costs.yaml) and [intraday assumptions](../../config/intraday_costs.yaml) are useful baselines. Paper fills omit real frictions documented by [Alpaca](https://docs.alpaca.markets/us/docs/paper-trading). A paper fill close to a simulated price cannot establish the live cost.

**Build.**

1. Capture bid, ask, quote time, feed, decision time, order acknowledgement, fills, size, cancellations, fees, and the first eligible executable price. Preserve timestamps for rejected and missed opportunities.
2. For a valid quote calculate half-spread in basis points as `10,000 × (ask − bid) / (ask + bid)`. Reject crossed or stale observations. Separate time to decision, send and fill. Record clock inconsistencies.
3. Compare volume-weighted fills with decision midpoints. Adverse shortfall is positive for buying above mid or selling below mid. Attribute spread and latency within that total. Never charge modeled spread twice on an observed fill. Add explicit fees once, translated into USD at the documented timestamp.
4. Break costs down by symbol, liquidity, time, volatility, order type and size. Show count, median and upper percentile. Use a flagged conservative fallback for sparse groups. Fit on past observations only. Compare historical consolidated stock data with the available paper feed using matched observations.
5. Replay the whole strategy at base and doubled costs, including position changes and halts. Show a separate fixed-trade gross-to-net bridge. Reprice missed opportunities separately to avoid assuming they all filled.

**Acceptance and impact.** A buy at $100.10 and sale at $100.30 for ten units with $0.40 total fees earns $1.60 net. Two partial buys at the same weighted price must agree. With identical entry and exit mids, adverse fills and fees must produce a loss. A missing quote has unknown spread. Report net expectancy per trade, cost to gross profit, trade count and break-even cost. No positive gross profit means an undefined cost-to-profit ratio.

## 6. Funding decisions

### 08. Measure consistency and explain each outcome

**Why.** An early gain can keep a track ahead for months while its recent returns trail SPY. Conversely a track may outperform while losing money. The owner should see both the size and persistence of the lead.

**Build.** Create a pure review function with dated inputs from steps 01–07. Keep two different measures visible. The share of matched closes above SPY answers whether the lead persisted. The number of independent calendar months won answers whether the track continued to add value.

**Proposed comparison for evaluation only.** At each completed month-end, examine six full months. Show all rows below with observed values, rule version, required value, result and reason. The owner has specified persistent SPY outperformance. The particular windows and numbers below remain open.

| Test | Proposed calculation | What it catches |
|---|---|---|
| Lifetime wealth lead | Require ending dollar lead above zero with identical funding | An account that has grown solely through deposits |
| Persistent lead | Show the share of matched closes with positive dollar lead over six months. Compare 70%, 80% and 90% thresholds in research. | A brief late jump |
| Recent relative performance | Require positive excess TWR over the trailing 90 calendar days using the last matched close at or before each boundary | An old winner now falling behind |
| Repeated wins | Require positive excess TWR in at least four of six complete months. Ties earn no win. | A single winning month carrying the record |
| Concentration | Recompute the lead removing the best relative session and report the largest trade contribution | Dependence on one outlier |
| Integrity and risk | Surface unreconciled cash, missing dates, unresolved exits, stop state and charter risk comparisons separately | A profitable-looking record that cannot support a funding decision |

Predeclare the interpretation before evaluating unseen dates. Compare sample rules on simple synthetic paths and training periods. Do not choose the threshold that maximizes historical top-up profit. Use the 80% persistence value only as an illustrative middle case. Resolve whether concentration and risk checks are vetoes or advisory warnings through the owner process. Monthly reviews overlap, so never represent them as independent statistical trials.

**Proposed states, in precedence order**

1. `BLOCKED` for invalid evidence, unresolved safety issues or a contradictory policy. Record all reasons. Keep last good results visible with their date.
2. `OBSERVING` for sound records with insufficient history. Never fill missing dates with winning or flat returns.
3. `POLICY_PENDING` when the history is sufficient but the owner has not approved the consistency rule. Report scenario results only.
4. `BELOW_RULE` when an approved comparison fails. Name the failed comparisons.
5. `REVIEW_READY` when evidence meets the approved rule. Display one $800 suggestion and the exact matched window. Require a separate owner decision.
6. Track the resulting review as open, declined, approved awaiting receipt, expired or confirmed. An existing review for that evidence cannot generate a second award. A new safety issue suspends a pending suggestion.

**Acceptance and impact.** Use synthetic monthly excess returns of +2, +1, −1, +1, −1 and +1 percentage points against flat SPY. Four months win and the last three compound to a positive result. Check the daily persistence criterion independently. A version with a single +12% month followed by five flat months must fail the repeated-wins test even while ahead. Include ties, a negative absolute return beating SPY, six incomplete months and two simultaneous qualifying tracks. Changing a display rounding rule must never change a verdict.

### 09. Rehearse the $800 increase

**Why.** A larger balance can change which trades fit, how much gets rounded away and how much can be lost. Funding a recent winner can also underperform a simple scheduled contribution policy.

**Build.**

1. Freeze qualifying evidence using track, environment, end date, input digest and policy version. Create one immutable review ID per track and review period. Keep subsequent data revisions attached to the same review.
2. Compare the next period under unchanged capital and a hypothetical $800 receipt. Include starting fixtures at $2,000, $2,800 and $3,600 plus actual current equity. Recompute whole-share feasibility, fractional minima, cash buffers, existing positions, open orders and approved sizing constraints.
3. Replay a broad decline immediately after funding, repeated losses, a stale quote and a partial exit. Show dollar loss, exposure concentration, recovery time and percentage drawdown. Keep the existing absolute stop independent of contributed capital.
4. Compare a persistent-winner policy with the same external budget allocated on a fixed schedule and a passive alternative. Include uncommitted cash in the total budget comparison. This tests the allocation decision separately from manager skill.
5. After a receipt, evaluate the incremental $800 against an $800 SPY lot purchased on identical terms. Also track the full portfolio. Label proportional lot attribution as an estimate when trading is pooled.

**Acceptance and impact.** Record two qualifying tracks and a third below the rule. One approval with no receipt changes no balance. One confirmed receipt increases only the designated track and its matching benchmark. Rerunning the review creates no duplicate. Compare the funded and unfunded paths on identical future prices. The output shows how much risk and net performance changed with added capital.

## 7. Research and learning

### 10. Build a record of every opportunity

**Why.** Studying only filled winners and losers hides opportunities the system declined, could not afford or missed. A good selection process may earn most of its advantage by avoiding poor trades.

**Build.** Extend the existing candidates, decision records, call logs and [weekly analytics](../../scripts/weekly/analytics_blocks.py). Store structured observations with a stable opportunity ID derived from track, instrument, decision instant, setup and version. Store the original decision before the outcome. Keep post-trade observations in separate linked rows.

| Record | Fields to retain |
|---|---|
| Opportunity | Symbol, setup, source and known-at times, regime, liquidity, spread, volume, competing choices, availability of cash |
| Decision | Chosen, skipped, blocked or expired, reason code, expected horizon, confidence, planned exit, model or ruleset digest |
| Execution | Order and fill references, requested and actual quantities, timestamps, fees, adverse price movement and latency |
| Outcome | Net P&L, holding time, best and worst excursion, exit reason, initial planned risk and net result divided by that risk when defined |
| Alternative path | Frozen comparison, first available execution, costs, exit, data-quality flag, and whether the same capital was available |

Compute excursions using prices available while the position existed. If a bar touches both a stop and target and their order is unknowable, mark ambiguity and present a conservative case. For rejected trades label outcomes hypothetical. An unobservable result remains unknown. Never combine mutually exclusive trades as if the same cash funded both.

**Acceptance and impact.** A candidate skipped for insufficient cash and a partially filled candidate each have one original decision, multiple possible execution rows and a final status. Future prices cannot appear in the decision input. Report opportunity coverage and missing outcomes before quoting expectancy. This supplies the denominator for steps 11–16.

### 11. Research independent sources of return

**Why.** [The generator](../../engine/generator.py) explores neighbors of existing rules and ranks candidates primarily by Sharpe and return. Nearby parameter settings can share one economic risk. An independent source of return should help precisely when the incumbent struggles.

**Build.** Extend [idea records](../specs/idea-record.md) with a family ID, economic mechanism, competing explanation, data availability, tradable universe, turnover budget, failure condition and frozen evaluation plan. Compare each idea with a simpler control exposed to the same market. Record every scored variation, including failures and research initiated by AI.

| Track | First hypothesis to test | Primary control | Reject or park when |
|---|---|---|---|
| Daily | Idle-cash yield and a small predeclared mix of defensive assets may retain upside while reducing bad days. | Current 15% QQQ rule, static allocation and SPY | Advantage vanishes with investable expenses, comparable risk or a different period. |
| Stocks | Some opening moves continue only with strong participation and sufficient liquidity. Test continuation and reversal separately. | Fixed opening-range rule, cash and matched SPY | Results depend on today's surviving listings, unavailable quotes or one outlier. |
| Crypto | Relative strength or volatility expansion may justify fewer, longer-lived positions. | Existing breakout, matched SPY and diagnostic BTC hold | Trading friction consumes the observed gross advantage or weekend losses dominate. |

Investigate multi-horizon trend, low-volatility equities, breadth, mean reversion, sector rotation and defensive allocation in separate batches. Treat additional feeds, news, short positions or new asset classes as scope decisions wherever current approvals do not cover them. Keep options expansion behind existing pricing validation.

**Acceptance and impact.** Two cosmetic changes with identical trades must be recognized as duplicates while preserving evaluation counts. Report correlation, worst-day overlap, turnover and incremental out-of-sample contribution alongside individual return. Archive failures with a specific reason and the evidence needed to reopen them.

### 12. Learn when a strategy works

**Why.** A breakout rule and a mean-reversion rule may prefer opposite conditions. Retrospectively naming a regime after a market move introduces hindsight.

**Build.** Extend [regime.py](../../engine/regime.py) with versioned, time-stamped labels derived from lagged price trend, volatility, liquidity and optional approved breadth. Estimate thresholds only on training data. Save confidence, input coverage, timestamp and an explicit unknown category.

1. Start with a small set of labels such as rising or falling trend crossed with normal or stressed volatility. Preserve unchanged controls.
2. For each strategy and label show sample count, independent periods, average net return, median trade, tail loss, time in market and recovery duration. Pool or withhold estimates for sparse groups.
3. Test whether a conditional reduction or abstention adds value after turnover. Compare with a constant lower-exposure strategy to distinguish timing value from simply holding more cash.
4. Exercise transitions, delayed inputs and stale classifications. Keep the production decision unchanged while research runs in shadow.

**Acceptance and impact.** Replacing tomorrow's prices cannot change today's label. A label with too few observations gives no activation recommendation. Retire a filter that looks good in one historical shock but repeatedly loses to the exposure-matched control elsewhere.

### 13. Rank opportunities after friction

**Why.** A setup with a high win rate can lose money when the losses or costs are large. The portfolio's scarce resources are available cash, planned risk and time.

**Build.** Estimate gross expected outcome from historical comparable opportunities using only completed outcomes known before the decision. For a simple two-outcome model use `p(win) × average gross win − p(loss) × average gross loss magnitude − expected round-trip costs`. Include flat trades in the probabilities. If outcomes are already net, omit the subtraction. Show uncertainty, data coverage and the cost basis.

1. Apply existing eligibility and risk checks before ranking. Include cash as an alternative. Flag sparse groups instead of inferring high confidence from a few winners.
2. Rank feasible choices by expected incremental net contribution per unit of the relevant scarce resource. Compare against ordering by unadjusted signal strength. Simulate available cash sequentially with open positions reserved.
3. Fix a short list of cutoffs before testing, for example all qualifying trades, then the best 50%, 25% and 10% of a contemporaneous candidate list. For streaming arrivals use thresholds estimated from past scores. Never rank against the rest of the future day.
4. Recompute fills, rejected entries and opportunity costs after filtering. Report gross and net P&L, participation, drawdown, turnover and confidence intervals including the no-trade outcome.

**Acceptance and impact.** A setup winning 60% of the time with $5 gross wins, $5 gross losses and $1.20 round-trip costs has −$0.20 expectancy. Test that a favorable win rate cannot conceal this. A later candidate must not reorder a decision already made. Discard filters that merely concentrate losses or improve average trade while destroying total value.

### 14. Make strategy competition genuinely forward-looking

**Why.** [The loop log specification](../specs/loop-log.md) documents a rule receiving backfilled forward history and a null fragility result passing one test. The [promotion code](../../scripts/loop_decision.py) compares against a never-change shadow. After a switch that shadow can differ from the incumbent.

**Build.**

1. Keep the incumbent, original frozen policy, deterministic baseline, challengers and matched SPY. Assign every material rule or model revision a version, first eligible decision time, first observed outcome and data digest.
2. Separate reconstructed history from subsequent observations. Count completed forward returns strictly after registration. Require common observation dates for challenger and incumbent comparisons. Show the effect of the revised counting policy next to the current policy.
3. Retain [ADR-0036](../adr/0036-evidence-bar-for-rule-changes.md) unchanged until superseded. In shadow mode calculate explicit pass, fail or unknown for every test. Treat a missing cost result as unresolved. Compare directly with the incumbent after estimated switching costs.
4. Run chronological walk-forward evaluation. Within each training block choose parameters using earlier folds, exclude labels overlapping the boundary and lock the selection before the following evaluation block. Concatenate only unseen blocks. Preserve the final sealed period for the one owner-directed assessment.
5. Record evaluation count, unique rules, effective count, families, windows and cost variants separately. Use paired block resampling over common returns, repeated-look controls and synthetic no-edge, known-edge and inferior-challenger paths. Report power, false promotion and uncertainty. [Harvey, Liu and Zhu](https://www.nber.org/papers/w20592) explain the multiple-testing problem.
6. Bring the [Monte Carlo view](../../engine/montecarlo.py) into alignment with the [grid verdict](../../engine/grid.py). Evaluate return, drawdown and CVaR on each paired draw. Keep the old two-condition statistic labeled for historical comparison. A resampling frequency is a sensitivity measure.

**Acceptance and impact.** A challenger registered on day 59 of a 60-date series has at most one subsequent return. A synthetic rule beating the frozen control while trailing the incumbent cannot demonstrate incremental improvement. A path passing return and drawdown but failing CVaR must fail the three-condition calculation. Compare switching frequency, costs and outcomes to never switching. Maintain the existing policy if the added complexity fails the controlled comparison.

### 15. Measure the contribution of AI decisions

**Why.** A favorable market or smaller exposure can make an AI look successful even when its choices add nothing. [AI replay](../../engine/ai_trader.py) and [stock departures](../../engine/daytrade/departures.py) provide starting points.

**Build.** Capture the model version, decision time, available inputs, action, concise reason, predicted outcome, confidence and maturity horizon. Keep model-private reasoning, credentials and unneeded personal data out of the record. Restrict scored AI decisions to inputs and periods permitted by the charter, including the model training cutoff.

1. Freeze the deterministic rule, hold-prior-position policy, no-entry policy and actual AI policy before observing outcomes. Use the same capital, opportunity set, clock and cost estimates. Include late, skipped, malformed and missing decisions in coverage.
2. Compare complete paths. To isolate one discretionary early exit, hold all prior decisions fixed and simulate continuing under the original exit rule. Respect capital occupied by that position when evaluating subsequent opportunities.
3. Estimate effects of selection, timing, sizing, refusal and exit by replacing one component at a time. Show interaction residuals. Only a reconciled sequential decomposition can be added to a total.
4. Group confidence forecasts by comparable horizon. Compare predicted probabilities with observed frequencies and a simple base-rate forecast. Report sample sizes and unresolved outcomes.

**Acceptance and impact.** An AI that exactly copies its baseline has zero incremental value before any incremental operating cost. A skipped loser and a skipped winner must both appear. Replaying the same timestamped decisions must reproduce the same differential. Keep unproven discretion in observation. Retain functions that demonstrably improve results or research quality.

### 16. Share observations and measure combined risk

**Why.** Three independently funded portfolios can still lose together. Trend exposure, technology stocks and crypto may all weaken at once.

**Build.** Publish a read-only snapshot of normalized returns, exposure, cash, concentration, liquidity, label, source time, expiry and coverage. Use only approved inputs. Keep strategy decisions, balances and order permissions isolated.

1. Align matched closes and separately report intraday and weekend stress. Calculate rolling correlation, simultaneous losses, worst-day overlap, largest common drawdown, recovery and concentration by underlying exposure.
2. Evaluate new signals by comparing otherwise identical paths with and without the shared feature. Lag until the feature was available. Treat stale observations as unknown.
3. Compare simple fixed-weight and risk-managed combinations **within** a track, with the same capital and fees. Keep any cross-track reallocation hypothetical. No automatic balancing, lending or funding of one account from another.
4. Stress common declines, stale prices, simultaneous exits, a gap through a planned exit, overlapping exposures and a failed data provider. Report losses in dollars per track and together. Any proposed dynamic sizing can only reduce exposure within approved bounds.

**Acceptance and impact.** Three $2,000 tracks each falling 10% show $600 combined loss. A missing crypto mark makes the total incomplete. Removing a shared input must not disable another track's independent safety checks. Keep a shared signal only if it adds value beyond simply cutting overall exposure.

## 8. Monitoring and release

### 17. Detect deterioration and explain it to the owner

**Why.** A track can lose its advantage after a top-up. A fall in the relative lead can come from market exposure, costs, a change in behavior or bad data. Each calls for a different response.

**Build.** Extend [weekly_review.py](../../scripts/weekly_review.py) and [the dashboard builder](../../scripts/build_weekly_dashboard.py). Preserve the existing reports. Use a distinct common cutoff for the new comparison and a separate attribution table for each track. The current [crypto week reader](../../scripts/weekly/coin_track.py) can value an open coin at its resting stop. Require a contemporaneous independent mark for a funding review.

| Cadence | Owner sees | Follow-up |
|---|---|---|
| Each session | Missing runs, stale data, fills, fees, unreconciled cash, open exits and snapshot freshness | Route operational problems through existing alerts. Deduplicate by incident. |
| Weekly | Net gains, matched SPY, dollar lead, TWR, rolling return gap, drawdown, tail loss, turnover, realized costs and confidence | Attribute changes against the prior report. Show denominators and insufficient evidence. |
| Monthly | Persistence, months won, outlier sensitivity, before/after funding, policy version and open review | Present one decision per track with the supporting calculations. |
| After a rule or funding change | New and previous versions on common dates, incremental exposure, implementation shortfall and recovery | Retain the frozen comparator. Keep original performance history intact. |

Monitor rolling expectancy, win and loss magnitudes, rejected trades, cost drift and forecast error against predeclared reference ranges. Calibrate alert duration and frequency using synthetic and earlier data. Flag one weak week as an observation. Separate persistent deterioration from a single execution incident. Preserve hard safety stops regardless of statistical significance.

**Acceptance and impact.** Insert a fee increase with unchanged gross results, then a gross performance decline with unchanged costs. The two cases must produce different explanations. An incident that remains open generates one active alert and a dated resolution. A missing week displays a gap. An unresolved safety incident suspends funding review without rewriting the performance curve.

### 18. Validate, release gradually and retain a way back

**Why.** A new calculation can change which track appears to deserve money. Prove the calculation before using it for decisions.

**Build.**

1. Version the readers and run deterministic offline fixtures. Preserve existing tests and reports. Test the adapters within the repository's stock and crypto isolation boundaries.
2. Reconstruct only verified history from a pinned journal head. Produce a difference report with the old and new calculation, source, reason and residual. Mark pre-migration gaps as unknown. Do not overwrite ledger history, recorded experiments or the signed plan.
3. Run the new reporting path beside the old one. Review at least one full proposed review cycle as an engineering rehearsal. This does not shorten any minimum evidence requirement. Withhold unsupported comparisons.
4. Release read-only reports first. Add review records separately after the owner accepts the policy. Any later order-path or real-money work requires its own approvals, tests and rollout. Keep the reporting service unable to send orders or move cash.
5. On a faulty release disable the new report, retain the last verified snapshot with its timestamp, preserve source journals and rebuild from the last common verified head. Invalidate affected suggestions and publish corrected reports with links to the previous versions.

**Acceptance and impact.** Two reruns on identical inputs produce identical financial outputs and review IDs. A corrupt head fails closed. Restoring an earlier report cannot create cash, reset a stop or repeat a recommendation. An independent reviewer can trace a reported dollar back to a source event and price.

## 9. First five research experiments

Log each run under [experiments](../experiments/README.md). Before starting, freeze the hypotheses, assets, permitted data, dates, costs, policy digest, number of variants, benchmark and rejection criteria. Preserve failures. All exploratory work uses permitted tuning periods and prospective observations. Keep 3 December 2024 through 2 December 2026 sealed under [ADR-0039](../adr/0039-sealed-holdout-file.md). Exclude the already exposed 0001 and 0002 results as evidence.

### Experiment A. Recover idle cash income

- **Hypothesis.** An investable cash alternative can narrow the daily strategy's return gap without sacrificing availability for the next rebalance.
- **Procedure.** Hold the 15% volatility rule fixed. Compare zero interest, the theoretical bill-rate series, and an investable short Treasury fund where coverage permits. Include expenses exactly once, distributions, spreads, settlement, early liquidation, rounding and missed purchases. Use the same benchmark dates. Test doubled costs. The [idle-cash proposal](../adr/0043-idle-cash-in-a-t-bill-fund.md) remains a decision dependency for implementation.
- **Decision.** Report net improvement, cash unavailable when needed, drawdown and CVaR by period. Advance only if gains persist across windows after friction without violating either downside test. Reject if yield depends on cash the strategy could not actually deploy. Keep theoretical yield labeled separately.

### Experiment B. Diversify the daily return source

- **Hypothesis.** A small set of approved assets with different downside behavior can contribute when QQQ struggles.
- **Procedure.** Fix a small liquid universe and comparable investable histories. Compare monthly relative strength, a fixed equal-weight mix, the incumbent and SPY with identical capital. Measure performance in rising, declining and sideways training and evaluation intervals. Include the cost of rotating and the return of unallocated cash.
- **Decision.** Report worst-period contribution, overlap of losing days, turnover and the complete charter gate. Reject a result that depends on one retrospectively selected asset or disappears against the static mix. Treat long-history index proxies and investable total returns as separate evidence.

### Experiment C. Test smoother position sizing

- **Hypothesis.** Rounding exposure down in 25-point increments can cost more return than it saves in risk and turnover.
- **Procedure.** Keep the [current volatility estimate](../../engine/strategies.py) and compare the incumbent with one smoother schedule and one drift tolerance. For example a raw 74% target currently rounds down to 50% with the default step. Include minimum trades, cash buffers, runtime de-risk, halts, after-cost results and recovery time. Repeat at $2,000 and $2,800.
- **Decision.** Require independent improvement with the full risk checks. Reject a change that wins only by taking more risk, relying on unrealistic fills or increasing taxable turnover enough to remove the benefit. Keep tax assumptions labeled and outside the official pre-tax gate.

### Experiment D. Test AI discretion on identical opportunities

- **Hypothesis.** A specific AI function, such as declining poor setups, adds incremental net value.
- **Procedure.** Freeze deterministic and AI controls prospectively. Compare entry selection and exit overrides separately. Score all mature opportunities, record missing decisions, keep actual time and available capital, and resample matched daily differences in blocks. Report sample size, coverage, net contribution and uncertainty.
- **Decision.** Require positive incremental performance after costs and a predeclared uncertainty test before expanding discretion. If the lower bound does not support improvement, report inconclusive or adverse evidence as appropriate. An underpowered test cannot establish that the policies are equivalent.

### Experiment E. Test whether selectivity can pay for execution

- **Hypothesis.** A smaller set of liquid opportunities can retain more net profit than trading every eligible signal.
- **Procedure.** Run stock and crypto experiments separately. Use point-in-time eligibility, past-only cost estimates and the fixed ranking alternatives in step 13. Compare to the unfiltered rule, an exposure-matched control and SPY. Include no-trade days, missed fills, crypto weekend risk, confirmed fees and doubled cost scenarios.
- **Decision.** Report expectancy, return on total capital, dollars lost to friction, sample breadth and complete risk results. Reject filters that improve winning percentage while reducing total net value. Park a direction that repeatedly fails after credible costs. Reopen only with new evidence or a materially different mechanism.

## 10. Implementation contract and test plan

### Proposed interfaces

Keep new calculations pure and let existing runners handle file access. Suggested names identify responsibilities and may change during implementation.

| Function | Input | Output and failure contract |
|---|---|---|
| `read_track` | Track adapter, verified head, cutoff, environment | Ordered events and completeness flags. Refuse mixed environments and broken histories. |
| `replay_capital` | Inception, confirmed flows, fills, income, fees and dated marks | Cash, positions, P&L, peaks and valuations immediately around each flow. Unmatched receipts remain pending. |
| `match_spy` | Same dated flows, calendar, SPY total-return index | Units, cash awaiting investment, values, source vintage and missing-date reasons |
| `compare_track` | Matched valuations and risk series | Dollar lead, subperiod returns, TWR, drawdown, tail ratios and available sample sizes |
| `evaluate_consistency` | Comparison, safety flags, policy, review history | One explanation per rule, state and deterministic review ID. No broker client. |
| `compare_policies` | Frozen candidates, aligned opportunity set and cost model | Matched differences, error bounds, denominator, excluded observations and trial identity |
| `render_review` | Validated summaries and provenance | Human-readable per-track and combined report. Partial data stays labeled. |

Example normalized output for the worked example in step 04, using a synthetic two-period series.

```json
{
  "schema_version": 1,
  "track": "daily",
  "environment": "simulation",
  "currency": "USD",
  "net_contributions": "2800.00",
  "equity": "3120.00",
  "matched_spy_equity": "3074.00",
  "wealth_above_spy": "46.00",
  "track_twr": "0.144",
  "spy_twr": "0.113",
  "excess_percentage_points": "3.10",
  "review_state": "OBSERVING",
  "reasons": ["insufficient_history"],
  "suggested_contribution": null
}
```

For real reports attach the exact cutoff, first and last observation, expected and actual session counts, journal heads, price-source digest, calendar, cost model, policy, code revision and prior report identifier. Represent unknown values with null and a reason. Separate optional tax scenarios for both the strategy and benchmark from the charter's cost-adjusted pre-tax test. Present realized-only and common-liquidation assumptions side by side when possible. Never treat a reporting dial as a tax filing calculation.

### Minimum regression matrix

| Case | Fixture | Required result |
|---|---|---|
| T01 | Three starts and no trades | $6,000 total, zero P&L and no funding suggestion |
| T02 | Matched +$800, duplicate receipt, reversed receipt | One economic event per valid ID. No fake return or drawdown recovery. |
| T03 | Lead of $100 before contribution | Lead still $100 immediately after matched funding |
| T04 | Different inception dates, weekend and early close | Separate benchmark units, correct pending cash and matched cutoffs |
| T05 | Split and cash distribution | Identical total return under both equivalent adjustment methods |
| T06 | Stale quote, missing SPY close, missing pre-flow mark | Specific reason, no false zero, no unsupported suggestion |
| T07 | Partial fill, duplicated callback, fee paid in coin | Exact net holdings and single fee charge |
| T08 | $70 daily loss on $2,000 inside larger account | Proposed isolated risk comparison sees 3.5% loss |
| T09 | Halt, deposit, restart and stale writer | Halt persists and stale writer cannot duplicate action |
| T10 | Strategy wins return and drawdown but fails CVaR | Full verdict fails in grid and resampled path |
| T11 | New rule with old backfill and unknown fragility | Backfill excluded from prospective age, stress result unresolved |
| T12 | One dominant day, flat months and negative absolute outperformance | Distinguish lead, repeatability and actual profitability |
| T13 | Two tracks qualify and only one receives money | Exactly one corresponding SPY lot created |
| T14 | Replayed AI equals control, simultaneous candidates over budget | Zero incremental effect and no reuse of committed cash |
| T15 | Failed data refresh followed by recovery | Dated stale report, explicit correction and no duplicate review |
| T16 | Priced stock trade with an ambiguous same-bar exit | Uncertainty disclosed and conservative outcome tested |
| T17 | Historical evidence corrected after owner review | Prior report preserved, new revision linked and decision flagged |
| T18 | Crypto market moves while SPY is closed | Weekend loss remains visible in risk series and next matched period |

Extend existing tests for [reconciliation](../../tests/test_reconcile.py), [paper versus simulation](../../tests/test_sim_gap.py), [the evidence bar](../../tests/test_evidence_bar.py), [stock sizing](../../tests/test_daytrade_pot.py), [crypto sizing](../../tests/test_crypto_trade_pot.py) and [weekly reports](../../tests/test_weekly_review.py). Add dedicated synthetic tests for capital flows, matched benchmarks and policy decisions. Keep tests independent of credentials, networks, actual trading accounts and sealed data. Run the repository's full verification gate before each implementation commit.

## 11. Delivery plan and definition of done

| Suggested time | Deliverables | Exit criterion |
|---|---|---|
| Days 1–30 | Steps 01–07. Reconcile account history, prove the worked example, match the clocks, agree on execution differences and repair reporting discrepancies. | One synthetic week and one available verified historical interval can be independently reproduced. All unmatched data has a reason. |
| Days 31–60 | Steps 08–13. Compare consistency definitions, rehearse top-ups, log rejected opportunities and run experiments A–C on permitted data. | One review per track explains the evidence or lack of it. Each hypothesis has a control and a recorded failure condition. |
| Days 61–90 | Steps 14–18. Run AI and selectivity comparisons, stress simultaneous losses, rehearse recovery and review independent reproduction. | Owner receives a dated evidence package with advance, retain, revise or park for each direction. An incomplete observation period remains incomplete. |

### Owner review checklist

- [ ] Can every track show deposits, gains, fees, equity and matching SPY wealth at the same cutoff?
- [ ] Does a contribution leave performance and historical risk intact? Do receipts reconcile to the correct track?
- [ ] Can the owner see the proportion of days ahead, independent monthly wins, recent performance, outlier sensitivity and absolute losses?
- [ ] Is the consistency policy approved, versioned and protected against duplicate recommendations?
- [ ] Do simulation and paper agree on intended orders, constraints and behavior after a restart?
- [ ] Are differences between modeled and observed costs measured, and are uncertain inputs plainly visible?
- [ ] Does the selected rule survive independent periods, all three gate conditions and attribution against simpler alternatives?
- [ ] Has a finalist reproduced independently under the [QuantConnect protocol](../adr/0041-quantconnect-crosscheck-method.md)? The [SPY control](../experiments/0023-qc-crosscheck-spy-buyhold.md) alone cannot establish a finalist's result.
- [ ] Are the required charter decisions, real-money controls and owner actions resolved independently of this report?

**The first useful release is a trustworthy answer for each track, including an honest “insufficient evidence.”** If no strategy consistently creates additional wealth under the owner's constraints, the system should recommend no additional funding and show precisely where the shortfall arose.
