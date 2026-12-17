# ADR-0043: Idle cash sits in a T-bill fund, in the simulation and in paper

- Status: Accepted (owner, 2026-12-17, round 18, answer 4: "Accept ADR-0043"; play-back confirmed the same day: "Correct, record it"; `docs/interview/round-18.md`)
- Date: 2026-12-08
- Decided by: owner, on Claude's proposal (round 6, `docs/interview/round-6.md`, item 9)

## Context

Rules that hold less than the whole sleeve leave cash idle. The rule in force (QQQ hold + 15% vol target) holds about half the sleeve on average. The simulator pays nothing on that cash, and so does the paper account. A T-bill fund holds short US government bills and behaves like cash that pays interest.

## Decision

Idle cash is held in a T-bill fund (BIL) in the paper account. The simulation credits idle cash with the T-bill rate.

## Options considered

- T-bill fund in both (chosen): the simulation and the paper account agree. One more symbol and more orders.
- Keep cash at zero: no change, and the two still agree. The rule in force keeps a 0.157 return gap.
- Interest in the simulation only: no new symbol. Backtests would then show more than the paper account can earn.

## Evidence

- Cash at the 1-month T-bill rate lifts the rule in force from 2.212 to 2.370 total return on 2016-2024, about 14.0% to 14.6% a year; SPY weekly 26 from 1.757 to 1.841; QQQ weekly 26 from 2.809 to 2.929 (`docs/experiments/analysis-loop-tightening-2026-12-08.md`; confidence 85).
- On 1926-2015 the same change moved SPY weekly 26 from 9.52% to 10.71% a year, fail to pass (`docs/experiments/0021-long-history-rerun-us-market.md`).
- BIL is active, tradable and fractionable in the Alpaca paper account (asset lookup, 2026-12-08; confidence 95).
- Weak: no paper fill of BIL exists, so its spread and tracking against the rate file are unmeasured. With cash interest the rule in force is still 0.087 short of SPY.

## Consequences

- The paper run must hold two symbols. It holds one today (`engine/paper_rules.py`, `scripts/daily_paper_run.py`). This is a plan spec, not a switch.
- BIL needs a place on the position-cap exemption list in `config/limits.yaml` (ADR-0029), or the 25% cap refuses it.
- Stored results do not move. A rule already scored and run again with cash interest on is a new registered experiment, as 0021 was. Claude's proposal; the owner confirms it by accepting this record.
- A result must say which cash basis it ran on. The benchmark is always fully invested, so cash interest lifts the rule and not the benchmark.

## What would change this

- The paper cash sleeve earning less than zero after spread over 60 sessions.
- The extra orders causing refusals.
- The broker paying interest on idle cash, which would make the fund unnecessary.
