# 06 — QuantConnect re-run for a finalist

> A finalist's rules can be re-run on QuantConnect and compared
> with our own backtest.

## Why

ADR-0026: finalists only are re-run on QuantConnect as an
independent backtest, with no account link and no order
permission. No code or spec exists (checked 2026-12-04;
`plan/CURRENT-STATE.md` item D). It is needed before the
holdout is used on a finalist.

## Design

- A written procedure and a port of the rule to QuantConnect's
  Python, kept in the repo. No account link. No orders.
- The comparison reports the gap in return and in largest
  drop. A large gap blocks the finalist until explained
  (ADR-0026).
- The holdout dates are never sent to QuantConnect.
- Method and gap limits follow ADR-0041 (accepted 2026-12-06).

### Decisions made upfront (do not ask)

- The first port is SPY buy-and-hold, then SPY weekly 26-week
  trend: the two control rules with the plainest code, so a gap
  points at data or costs, not logic. Window 2016-01-04 to
  2024-11-29 (inside tuning, before the holdout).
- Ports live in `quantconnect/<rule>.py`, one self-contained
  file each, so the owner pastes one file. Each sets QC's fee
  and slippage models to match `config/costs.yaml` (QC's
  default slippage is zero, `research/raw/19-lean-quantconnect.md`)
  and starts with the same cash.
- The gap limits are knobs in a NEW `config/crosscheck.yaml`
  (`max_return_gap_pts: 1.0`, `max_drawdown_gap_pts: 3.0`);
  no existing config file is edited.
- `scripts/crosscheck_gap.py` takes our result file and the
  owner's QC numbers (yearly return and largest drop, typed in
  or pasted as the QC statistics JSON) and prints pass or
  block with both gaps. It never calls QuantConnect.
- The owner's run is the only step that touches QuantConnect;
  the chunk that needs it parks until the owner hands back the
  numbers.

## Contracts

- `docs/specs/quantconnect-crosscheck.md`.

## Acceptance

- **A1** `docs/specs/quantconnect-crosscheck.md` gives the
  procedure and what counts as a large gap.
- **A2** One existing control rule is ported and its
  QuantConnect result is recorded beside ours in
  `docs/experiments/`.
- **A3** `scripts/crosscheck_gap.py` reports pass or block for
  a finalist from our result and QuantConnect's, using the gap
  limits in the config.

## Open questions

- Answered by the owner in round 5 (2026-12-06,
  `docs/interview/round-5.md`, ADR-0041, accepted):
  - Cost: QuantConnect's free cloud, $0. Claude writes the
    port; the owner pastes and runs it (about 10 minutes per
    finalist) and hands back the result.
  - Gap: more than 1 point a year of return, or more than 3
    points of largest drop, blocks a finalist until explained.
    Both limits are dashboard knobs.
- None left open.

## Chunks
Measure: 3 open · 0 closed · next A4

- [ ] **06.1** The cross-check spec and the gap script · M ·
  closes A1, A3 · needs —
  - `docs/specs/quantconnect-crosscheck.md`: the owner's
    paste-and-run steps, what to hand back, the cost match,
    the holdout rule, the gap limits (as Design above).
  - `config/crosscheck.yaml` (new) and
    `scripts/crosscheck_gap.py` with tests: pass, block on
    return, block on drop, a bad input fails closed.
- [ ] **06.2** Port SPY buy-and-hold to QuantConnect · S ·
  partial A2 · needs 06.1
  - `quantconnect/spy_buyhold.py`: costs matched, window
    2016-01-04 to 2024-11-29, no holdout date anywhere in the
    file (a test reads it and checks).
  - Our own result for the same window and costs saved under
    `results/` for the comparison.
- [ ] **06.3** Record the QuantConnect result beside ours · S ·
  closes A2 · needs 06.2
  - waits on the owner: pasting `quantconnect/spy_buyhold.py`
    into QuantConnect's free cloud, running it, and handing
    back the yearly return and largest drop.
  - `docs/experiments/` page with both results, both gaps and
    the script's verdict; if the gap is near the limits, a
    `[needs-user-call]` row on whether to retune the knobs
    (ADR-0041 says the first port shows the normal gap).
