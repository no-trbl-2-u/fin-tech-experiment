# ADR-0041: QuantConnect re-runs use the free cloud by hand; a gap over 1 point a year or 3 points of drop blocks

- Status: Accepted (owner, 2026-12-06)
- Date: 2026-12-06
- Decided by: owner, on Claude's proposals (round 5, `docs/interview/round-5.md`)

## Context

ADR-0026 says a finalist is re-run on QuantConnect before it faces the holdout, and that a large gap blocks it until explained. It left open how the re-run is done within free tools only (`CHARTER.md` s3) and what counts as large. Plan spec 06 needs both.

## Decision

- Method: Claude writes the finalist's rule in QuantConnect's Python (LEAN) and keeps it in the repo. The owner pastes it into QuantConnect's free cloud editor and runs it, about 10 minutes per finalist, then gives Claude the result. QuantConnect's own price data is used. No account link, no orders, no holdout dates.
- Gap limit: a finalist is blocked until explained if QuantConnect's yearly return differs from ours by more than 1 percentage point, or its largest drop by more than 3 percentage points. Both limits are dashboard knobs.

## Options considered

- Free cloud, pasted by the owner (chosen): $0; checks our code and our data; costs the owner's time.
- LEAN on this PC in Docker: $0 and automatic, but runs on our own CSVs, so it checks code only.
- Both: most checking, most owner time.
- Paid Researcher plan ($84 a month) for automation: outside `CHARTER.md` s3.
- Gap 0.5 / 2 (stricter, more false alarms) or 2 / 5 (looser, small bugs pass).

## Evidence

- QuantConnect plans and limits: Free $0, one backtest node, 10K orders per backtest; local CLI needs a paid organisation; Researcher $84 a month (`research/raw/19-lean-quantconnect.md`; confidence 85).
- QuantConnect's default slippage is zero; custom fee and slippage models are plain classes (same file; confidence 85). Ports must set costs to match ours, or the gap measures cost models, not code.
- Weak: the 1 and 3 point limits are a judgement. No control rule has been ported yet to show what gap is normal.

## Consequences

- Spec 06 can be chunked: the procedure in `docs/specs/quantconnect-crosscheck.md`, a port of one control rule, its result recorded beside ours.
- The first control-rule port shows the normal gap; the knobs can be retuned from it.
- Each finalist costs the owner about 10 minutes.

## What would change this

- The control-rule port showing a normal gap near or above the limits (loosen, or fix the cost match first).
- QuantConnect's free tier losing cloud backtests or US equity data.
- The owner deciding to pay for automation.
