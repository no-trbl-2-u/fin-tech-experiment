# 16 — The luck panel's "months needed" is an estimate, not a floor

> The luck panel allows for an unlucky run when it says how
> long to wait, and on a day the rule changes it is about the
> new rule.

## Why

Chunk 08.5 built the luck panel (`docs/specs/loop-log.md`,
"Luck panel"). Its builder reported three limits, queued in
`plan/AUDIT.md` on 2026-12-04:

- "Months needed" assumes the lead seen so far is the true
  lead and that the coming days are average. A real lead of
  that size passes the test only about half the time by then.
  Allowing for a 90% chance to pass makes the wait about 1.8
  to 2.7 times longer.
- The bar comes from the normal distribution. Near 20 forward
  days it is 7 to 16% too low, so "luck is an unlikely
  explanation" can come early.
- On a day the loop changes the rule, the forward file still
  marks the replaced rule as the one in use, so the panel is
  about the old rule.

Terms: **power** is the chance a real lead passes the test.
The **t distribution** is the correct bar for a small number
of days; the normal distribution is its limit for many days.

## Design

- **Power.** "Months needed" is computed for a 90% chance to
  pass, with the formula NIST 7.2.2.2 gives
  (`docs/specs/loop-log.md` cites it). The sentence says "for
  a 9 in 10 chance". The no-allowance figure stays in the
  scorecard as `months_needed_floor`.
- **Small samples.** Under 60 forward days the verdict "luck
  is an unlikely explanation" is not given; the sentence says
  the test is not trusted yet. No t quantile is added: the
  standard library has none, and a typed-in table is refused
  by the spec.
- **Change day.** The scorecard takes the rule in use from the
  last decision line when it differs from the forward file's
  `current`, and scores that rule's curve if the forward file
  has it. If it has no curve for it, the panel says so.

Decisions made upfront (do not ask):

- The level stays 5%, two-sided, divided by the rules tried.
- No new dependency.
- Tests on made-up curves only; the holdout stays sealed.

## Contracts

- `docs/specs/loop-log.md`, "Luck panel": the `luck` section's
  fields. New fields are added; none is renamed.

## Acceptance

- **A1** "Months needed" allows for a 90% chance to pass, the
  sentence says so, and a test checks the figure against a
  hand computation.
- **A2** Under 60 forward days the panel never says luck is
  an unlikely explanation.
- **A3** On a day the rule changes, the panel is about the new
  rule, or says it has no curve for it.

## Open questions

- Is 90% the right chance? Default: 90%, the usual choice
  beside 80%. A higher chance means a longer wait.

## Chunks
Measure: 3 open · 0 closed · next A4

Not chunked yet.
