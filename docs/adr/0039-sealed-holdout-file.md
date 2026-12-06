# ADR-0039: Holdout bars move to a sealed file; record the 0001/0002 exposure

- Status: Accepted (owner, 2026-12-06)
- Date: 2026-12-06
- Decided by: owner

## Context

The holdout (2024-12-03 to 2026-12-02, ADR-0025) sits in the same CSVs as the tuning data and the forward days. Today only procedure keeps it sealed. The result files of experiments 0001 and 0002 run from 2016-01-04 to 2026-12-02, so they include holdout results for SPY buy-and-hold and the SPY 10-month trend rule.

## Decision

- Holdout bars move to a sealed file. Only the owner-armed holdout script reads it.
- Every loader clamps the tuning window at 2024-12-02.
- A CI test fails any new result file whose dates fall inside the holdout.
- Record that SPY buy-and-hold and SPY 10-month trend are exposed. The holdout stays valid for every other finalist, and is still used once, at the owner's call.

## Options considered

- Sealed file plus a note on the exposure (chosen).
- Treat it as still sealed and only note the exposure.
- Treat SPY comparisons as burned, with no file move.

## Evidence

- Trials stream of `results/analysis-audit-2026-12-05/workflow-result.json`. The audit read only the start and end fields of those two files.

## Consequences

- Any SPY hold or SPY trend finalist needs a different out-of-sample test.
- Engineering work in plan spec 15.

## What would change this

Nothing short of new data. The exposure is permanent.
