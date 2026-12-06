# ADR-0030: Daily self-improving paper loop; Claude changes paper rules freely; no attempt cap; no pre-registration

- Status: Accepted (owner, 2026-12-06); "changes freely" superseded by ADR-0036
- Date: 2026-12-04
- Decided by: owner
- Supersedes: the attempt cap in ADR-0024; the pre-registration rule in CLAUDE.md and `CHARTER.md` s5; "owner chooses strategy" for paper trading in CLAUDE.md and `CHARTER.md` s8.

## Decision

Owner, 2026-12-04: "I expect us to run these simulations at least daily. Each set of simulations provides us data on how our automated trading performs. That data should immediately be used in order to adjust (and ideally enhance) our automated trading performance. This is canon. This is law."

Interview answers the same day:

- **Who changes rules:** Claude changes the paper-trading strategy rules freely, every day if the data supports it. "AI trading on my behest, constantly getting better and better."
- **Pre-registration:** removed. Results count without pass/fail numbers written before the run.
- **Attempt cap:** removed (was 50 per check-in, ADR-0024).
- **Holdout:** stays sealed (2024-12-03 to 2026-12-02). Used once, at the owner's call. The daily loop never loads it.
- **Paper switch:** automatic. The paper bot uses newly chosen rules the next session, inside `config/limits.yaml`.

## Unchanged

- Live trading is armed by the owner only. Agents never place, cancel or modify real orders and never move money.
- The owner sets limits (`config/limits.yaml`) and chooses any real-money strategy by ADR.
- The gate (`CHARTER.md` s1) and the stages (s5) stay.
- Every run and every rule change is still logged in `docs/experiments/`: what changed, why, the result. This is a record, not a pre-registration.

## Options considered

- How rules change: fixed auto-tuner pre-registered once; Claude proposes and owner approves; Claude changes freely (chosen).
- Cap: count procedures; keep 50; remove (chosen).
- Holdout: keep sealed (chosen); let the loop use it.
- Paper switch: automatic (chosen); owner approves each.

## Evidence

- `results/analysis-checkin2.json`: probability of backtest overfitting 0.76 over 29 trials. More tries raise the chance a fluke looks like a winner.
- Bailey, Borwein, Lopez de Prado and Zhu (2017), "The Probability of Backtest Overfitting", J. of Computational Finance.

## Consequences

- The dashboard reports the running attempt count, Deflated Sharpe and PBO, so the owner can see how much of a result may be luck. Information, not a gate.
- New paper days and the sealed holdout are the only data no rule change has seen. Forward paper results are shown separately from backtests.
- `engine/grid.py` no longer refuses grids over 50 combinations. Experiment entries default to `counts`.

## What would change this

The owner deciding otherwise; forward paper results falling well short of backtests (a sign of overfitting).
