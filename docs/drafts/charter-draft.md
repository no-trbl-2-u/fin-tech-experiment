DRAFT — not signed, not binding (CLAUDE.md). Becomes CHARTER.md only when the owner signs.

Prepared 2026-12-03 for ROADMAP phase 4. Fields are filled only from ADRs. Every ADR below except ADR-0001 has status Proposed, so none of these lines is settled until the owner accepts the ADR. Where no ADR decides a field it says OPEN.

## 1. Goal and benchmark

| Field | Value | Source |
|---|---|---|
| Goal | Small, steady gains: end the first year ahead of a savings account. | ADR-0002 (Proposed) |
| Savings-account bar (number) | OPEN — Q8. No ADR fixes a rate. The research notes about 4.2% to 4.3% a year (`research/practitioner-pass.md` line 52, to re-check on FRED). That is evidence, not a decision. | Q8 |
| Benchmark | An S&P 500 fund (SPY or VOO). | ADR-0007 (Proposed) |
| Which yardstick rules | OPEN — Q8. ADR-0002 (savings account) and ADR-0007 (index gate) differ. ADR-0007 is the stricter one. The owner has not chosen whether ADR-0002's yardstick is superseded. | Q8, round 3 |
| Meaning of "beat" | After costs and over the same dates: return about equal to the benchmark, largest drop clearly smaller. | ADR-0007 |

## 2. Scope

| Field | Value | Source |
|---|---|---|
| Asset classes (simulator and paper) | ETFs, single stocks, crypto, options. | ADR-0010 (Proposed) |
| Shorting | Excluded for now. Whether it ever comes in is OPEN — Q4. | ADR-0010, Q4 |
| Real-money assets | Only an asset and strategy that has passed the index gate, each chosen by a later ADR. None chosen yet. | ADR-0010, ADR-0007 |
| News trading | Dropped. Prices only. | ADR-0012 (Proposed) |
| Broker for build and test | Alpaca practice account. | ADR-0004 (Proposed) |
| Broker for real money | OPEN — separate later decision (ADR-0004). Depends on Q6 (Alpaca agreement, shorting in practice account). | ADR-0004, Q6 |
| Off limits | The owner's Anthropic shares. The governor refuses any order on that symbol and its options. | ADR-0003 (Proposed); symbol recorded in `docs/QUESTIONS.md` (Q1, closed) |
| Where it runs | GitHub Actions in this private repo; heavy runs may use the owner's machine. | ADR-0014 (Proposed) |
| Strategy / plan | OPEN — round 3. No plan is chosen. | `docs/interview/round-3` (not yet held) |

## 3. Money

| Field | Value | Source |
|---|---|---|
| Budget | $2,000. | ADR-0005 (Proposed) |
| Refills after losses | At the owner's discretion. | ADR-0005 |
| First live stake | $500. | ADR-0006 (Proposed) |
| Paper period before real money | At least 1 month. | ADR-0006 |
| Real money allowed only after | The index gate is passed. | ADR-0006, ADR-0007 |
| AI usage ceiling | About half of the owner's weekly Claude usage allowance. | ADR-0009 (Proposed) |
| Data and hosting ceiling | OPEN — Q7. No paid data or hosting without a new decision (ADR-0009). | Q7 |
| Paper account size to use for limits | OPEN — round 3 (not asked yet; see round-3 plan, "Not asked"). | none |

## 4. Hard limits

| Field | Value | Source |
|---|---|---|
| Permanent stop | Total real-money losses of $2,000 across all deposits and refills end the experiment. | ADR-0005 |
| Largest single position | OPEN — round 3. `config/limits.yaml` holds a stand-in (10% of equity). It is not agreed. | none |
| Risk per trade | OPEN — round 3. No stand-in in `config/limits.yaml`. | none |
| Daily loss stop | OPEN — round 3. `config/limits.yaml` holds a stand-in ($50). It is not agreed. | none |
| Maximum orders per day | OPEN — not on the round 3 list. Stand-in in `config/limits.yaml` (20). | none |
| Drawdown halt (stop trading at a fall from peak) | OPEN — not on the round 3 list. | none |
| No shorting | In force. | ADR-0010 |
| Anthropic shares blocked | In force. | ADR-0003 |
| Order check | The risk governor, plain code outside the AI, is the only check on each real order. | ADR-0013 (Proposed) |
| Live trading | Armed by the owner, once. Not armed until then. | ADR-0013 |

## 5. Stage gates

Stages are from `ROADMAP.md` phase 6. ROADMAP is not an ADR, so the stage list itself needs the owner's OK.

| Stage | Pass number | Source |
|---|---|---|
| 1. Historical backtest, rules only, costs included | Return about equal to S&P 500 fund, drawdown clearly smaller, same dates, after costs. "About equal": OPEN — Q9. "Clearly smaller": OPEN — Q9. Test window: OPEN — Q9. | ADR-0007; Q9 |
| 1. Holdout | Newest data held back, used once on a finalist. Length: OPEN — Q9. | ADR-0011 (Proposed) |
| 1. Attempt count | Every asset-and-strategy pair is recorded. Cap on attempts: OPEN — round 3 / phase 6. (ROADMAP cites about 45 on 5 years as a noise warning, not a cap.) | ADR-0011 |
| 2. AI component, post-cutoff data only | Same gate as stage 1. Number: OPEN — Q9. | ADR-0007 |
| 3. Paper trading | At least 1 month, same gate against the same benchmark. Numbers: OPEN — Q9. | ADR-0006, ADR-0007 |
| 4. Small live stake | $500. Broker statement matches the log. Pass number: OPEN — Q9. | ADR-0006 |
| A failed gate | Goes back a stage or triggers kill criteria. Which: OPEN — round 3. | ROADMAP phase 6 (not an ADR) |

All pass and fail numbers must be written in `docs/experiments/` before a run counts (CLAUDE.md).

## 6. Kill criteria and review dates

| Field | Value | Source |
|---|---|---|
| Permanent stop | $2,000 total real losses, ever. | ADR-0005 |
| If no strategy ever passes the gate | Keep testing, no real money. No end date is set. | ADR-0007 |
| Live-stake stop (loss that returns work to paper) | OPEN — round 3. | none |
| Date by which a pass is expected, or the work stops or is re-scoped | OPEN — round 3. | none |
| Review dates | OPEN — round 3. | none |
| Early-warning signs from the pre-mortem | OPEN — round 3. | none |

## 7. Roles

| Role | Duty | Source |
|---|---|---|
| Claude | Builds, backtests, paper-tests. Does not place, cancel or modify real orders. Does not move money. | CLAUDE.md "Boundaries already agreed" |
| Owner | Chooses strategy and limits. Arms live trading. Accepts ADRs. Opens the Alpaca account and stores its keys as GitHub secrets. | CLAUDE.md; ADR-0013; ADR-0004; ADR-0014 |
| Risk governor | Refuses any order that breaks a limit in `config/limits.yaml`. | ADR-0013 |
| Owner time | No ADR. Round 0 answer, for the owner to confirm: daily check-ins early, about 1 hour a week once running (`docs/interview/round-0.md`, Q6). | OPEN — confirm |

## 8. Signature

Owner signature and date: OPEN. Not signed.
