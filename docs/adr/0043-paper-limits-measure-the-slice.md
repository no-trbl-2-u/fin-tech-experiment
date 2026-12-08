# ADR-0043: In paper, the limits measure the $2,000 slice

- Status: Proposed
- Date: 2026-12-08
- Decided by: owner

The owner chose this in a question dialog on 2026-12-08, when the engine audit asked it (audit question 1). It stays Proposed until the owner sets it to Accepted. Until then no chunk changes what the paper governor measures (plan spec 21, chunk 21.8 is held).

## Context

ADR-0024 has the engine trade a virtual $2,000 inside the $100,000 Alpaca paper account. Only the order size follows it: `scripts/daily_paper_run.py:142` sizes on `min(account equity, 2000)`. The governor and the safety layer are handed the whole account: `engine/alpaca_adapter.py:207-217` (`_gov_state`) passes the account's equity, cash and positions, and works total loss as $2,000 deposited less $100,000 of equity, which reads 0.

So in paper the 3% daily stop, the $2,000 permanent stop (ADR-0005, latched by ADR-0038), de-risk at 15% below the peak and the halt at 22% (ADR-0038), and the position caps (ADR-0017, ADR-0029) cannot fire from the slice's own losses. The slice can lose about $2,000, 2% of the account, with no limit firing, and the caps are about 50 times too loose. Paper profit figures are not affected.

`docs/specs/governor.md` ("Numbers" bullet in the safety section) records the whole-account basis as built, and `plan/AUDIT.md` ("Drawdown limits: values live in code until you add the keys, and what clearing a halt does") left it as an owner question. Neither named the daily stop or the caps.

## Decision

In paper, the governor and the safety layer measure the virtual $2,000 slice, not the $100,000 account: its equity, its daily loss, its total loss, its drawdown from its own peak, and the position caps. Limit values in `config/limits.yaml` do not change; only what they are a share of changes. The simulator does not change: it already measures its own account.

## Options considered

- Keep the whole account (today). Not chosen: no paper loss stop or cap can fire, so paper cannot test them.
- Measure the slice (chosen by the owner).
- Reset the paper account to $2,000. Ruled out in ADR-0024: the owner could not find Alpaca's reset.

## Evidence

- `docs/experiments/analysis-engine-audit-2026-12-08.md`, row S5-A (tier 1, confirmed, confidence 95).
- Proof scripts `docs/experiments/analysis-engine-audit-2026-12-08/proofs/s5-opus/s1_scaling.py` and `.../s5-sonnet/t1_scale.py`. Rerun on 2026-12-08: a $1,000 loss in one day on the slice leaves `today_loss_usd` at 1,000 against $100,000 of equity, the next buy is sent, and after $3,000 lost the total loss still reads 0 and the permanent stop does not latch.
- ADR-0024 (paper size), ADR-0038 (runtime drawdown limits), `docs/specs/governor.md`.
- Weak: the paper account has had no fills yet, so the effect is shown on made-up data only.

## Consequences

- The 3% daily stop becomes about $60 of slice loss; de-risk and halt become reachable; the $2,000 permanent stop fires only when the slice is wiped out.
- The safety layer needs a slice peak of its own. Peaks already noted on the account basis (about $100,000) must not count, or the first run would read a 98% drawdown and halt.
- A halt must then outlive the runner: today a latch is a file beside the ledger that the paper-run workflow does not keep (found by the scripts audit, 2026-12-08). Plan spec 21 fixes that first (chunk 21.7).
- `engine/reconcile.py` must compare the slice ledger with the broker on the same basis, or it reports a false gap of about $98,000.
- Not decided here: whether order sizing follows the slice's equity after a gain or a loss (ADR-0024 "caps buying power"). If it stays at $2,000 after the slice has lost money, a full buy is over 100% of slice equity and the governor refuses it. That is an open owner question in plan spec 21.
- It narrows the basis of ADR-0038's numbers in paper; ADR-0038 itself is not edited.

## What would change this

The owner resetting the paper balance to $2,000; live trading, where the account is the money; a second sleeve or a crypto sleeve (plan spec 20, stage 3) that changes what the slice holds.
