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

Checked 2026-12-04 against the code:

- All three limits are as reported. In
  `scripts/loop_scorecard.py`, `luck` computes
  `need = ceil((z * sd / mean) ** 2)` with no power term;
  `critical_value` uses `statistics.NormalDist`; `_current`
  takes the rule in use only from the forward file's
  `current` mark.
- `luck` already has `MIN_DAYS = 20` ("too early to tell").
  The 60-day rule below is a second, higher bar for one
  verdict only.
- `.claude/skills/daily-loop/SKILL.md`, step 7, tells the loop
  to say the panel is about the replaced rule on a change
  day. 16.3 changes that sentence.
- The queued row is in `plan/AUDIT.md`: "The luck test's
  settings were chosen by the builder (08.5)". Nothing in
  this spec is built yet.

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

Named for the builder (2026-12-04). All of it is in
`scripts/loop_scorecard.py`, function `luck` and its helpers,
with `tests/test_luck_panel.py` and the "Luck panel" part of
`docs/specs/loop-log.md`:

- **Power.** `N = ceil(((z + z_power) * s / mean) ** 2)`,
  never below `n`, where `z_power` is
  `statistics.NormalDist().inv_cdf(POWER)` and `POWER = 0.9`
  is one constant. Computed, never typed in. `days_needed`
  and `months_needed` now hold this figure. New keys: `power`
  (0.9), right after `alpha`; `days_needed_floor` and
  `months_needed_floor` (today's formula), right after
  `months_needed`. The two floor keys are `null` wherever
  `months_needed` is.
- **`schema` becomes `3`.** `days_needed` and `months_needed`
  change meaning, and `docs/specs/loop-log.md` says the number
  goes up when a field does.
- **Under 60 days.** `TRUSTED_DAYS = 60`, compared with
  `forward_days`. When `T > z` and `forward_days` is under 60:
  `verdict` is `null`, `critical_value` and `t_statistic` are
  still given, and the sentence says the lead passes the rough
  test on so few days that it is not trusted yet, with the
  number of days still to go. Every other verdict is as
  today. The daily-loop skill already refuses to call a beat
  unless `verdict` is `luck is an unlikely explanation`, so a
  `null` claims nothing.
- **Change day.** The last decision line's `rule_after` is
  the rule in use when that line's `date` is on or after the
  forward file's `last_date` and its `rule_key` differs from
  the forward file's `current` rule. Otherwise the forward
  file's mark stands: a forward file newer than the last line
  already read the rules the loop left. Rules are matched
  with `engine.loop_log.rule_key`, never by comparing dicts.
  One new key, `rule_note`, right after `label`: `null`, or
  one sentence saying the rule changed on that date and the
  panel is about the new rule. If the forward file has no
  curve for the new rule: `rule` and `label` are the new
  rule's, every return and lead figure is `null`, `verdict`
  is `null`, and `sentence` says the forward file has no
  curve for it yet.
- **The backtest figure** follows the rule the panel is
  about. A `--backtest` file for the replaced rule reads "no
  row for the rule" in `backtest_note`, as it does today.

Decisions made upfront (do not ask):

- The level stays 5%, two-sided, divided by the rules tried.
- No new dependency.
- Tests on made-up curves only; the holdout stays sealed.
- The scorecard stays information, not a gate (ADR-0030):
  exit 0 on every valid run.
- 60 days and 90% are the builder's settings until the owner
  says otherwise. Each chunk adds a line to the
  `[needs-user-call]` row already in `plan/AUDIT.md`.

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

- [ ] **16.1** "Months needed" allows for a 9 in 10 chance to pass, and keeps the old figure as a floor · M ·
  closes A1 · needs —
  - Formula, constant, the three new keys and their places,
    and `schema` 3 as in Design. `luck.sentence` for `more
    months needed` says "for a 9 in 10 chance".
  - A test writes the formula out by hand for one made-up
    curve and checks `days_needed`, `months_needed` and both
    floor figures; another checks the floor equals what the
    code gave before this chunk for the same curve.
  - Every key present for every verdict; output still byte
    for byte the same on a second run.
  - Updates `docs/specs/loop-log.md` ("Fields", "The
    formula" point 2, "Weaknesses", "Example", "Schema") and
    the months wording in `.claude/skills/daily-loop/SKILL.md`
    steps 5 and 8, with `tests/test_daily_loop_skill.py`.
  - Made-up curves and decision lines built in the test; no
    network, no market data, no model call; nothing dated in
    the holdout window 2024-12-03 to 2026-12-02.
- [ ] **16.2** Under 60 forward days the panel never says luck is an unlikely explanation · S ·
  closes A2 · needs —
  - `TRUSTED_DAYS` and the `null` verdict as in Design.
  - Tests at 20, 59, 60 and 61 forward days with a lead that
    passes the test at each: no `luck is an unlikely
    explanation` under 60, the verdict given from 60. One
    rule tried and 160 rules tried.
  - `too early to tell`, `no lead` and `more months needed`
    are unchanged under 60 days (existing tests untouched).
  - Updates `docs/specs/loop-log.md` ("Verdict rules", "The
    formula" point 5, "Weaknesses").
  - Made-up curves only; no network; nothing dated in the
    holdout.
- [ ] **16.3** On a day the rule changes, the panel is about the new rule or says it has no curve for it · M ·
  closes A3 · needs —
  - The rule in use, `rule_note` and the no-curve case as in
    Design.
  - Tests: a change dated on the forward file's last day,
    new rule tracked (panel about the new rule, `rule_note`
    set); the same with the new rule untracked (figures
    `null`, sentence says no curve); a change dated before
    the last day (the forward file's mark stands, `rule_note`
    `null`); a kept line; no decision lines; the same rule
    written two ways is not a change.
  - `changes`, `totals` and `forward` are byte for byte what
    they were for the same inputs.
  - Updates `docs/specs/loop-log.md` ("The rule in use",
    "Fields") and `.claude/skills/daily-loop/SKILL.md` step 7
    (drop "that is the replaced rule, so say so"; say the
    second run's `--backtest` file is the new rule's when one
    exists), with `tests/test_daily_loop_skill.py`.
  - The scorecard still reads no git, no network and no
    market data. Made-up curves only; nothing dated in the
    holdout.
