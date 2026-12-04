# 08 — The daily loop keeps score of its own rule changes

> Each rule change the daily loop makes is recorded in a fixed
> format and scored on later days, so the owner and the loop
> can see whether the changes help.

## Why

The owner's pitch (`spec.md`): simulations run daily "to
generate data that gets used to recursively tune the agent's
trading ability". Checked 2026-12-04:

- The loop's record does not exist yet. The `paper-config`
  branch, where the loop writes its rules and `log/`, is not on
  GitHub. The forward simulation has 2 days
  (`daily-sim:forward/2026-12-04.json`).
- The log the skill asks for is a free-text page a day
  (`.claude/skills/daily-loop/SKILL.md` step 6). Nothing can
  add those pages up.
- Nothing measures the tuning itself. The dashboard shows the
  attempt count and overfitting numbers for backtests
  (ADR-0030), not whether the loop's past changes did better
  than the rules they replaced.
- A replaced rule can leave `candidates.yaml`. Then the
  forward simulation stops tracking it, and the change can
  never be scored.

Terms: a **decision** is one day's outcome, "kept" or
"changed". The **scorecard** is the table that scores every
"changed" decision on the days after it.

## Design

- **Decision record.** One JSON line per loop day in
  `paper-config:log/decisions.jsonl`. `engine/loop_log.py`
  validates, appends and reads it. Fields: `date`, `action`
  (`kept` or `changed`), `rule_before`, `rule_after` (rule
  objects as `engine/paper_rules.py` accepts them; equal when
  kept), `reason`, `forward_days`, `attempt_count`. A bad line
  is refused with a message naming the field.
- **Scorecard.** `scripts/loop_scorecard.py --decisions <file>
  --forward <newest forward json> --out <json>`. For each
  `changed` decision it reads the curves in the forward file
  and reports, from the day after the change to the last day:
  the return of the new rule, of the old rule, and of SPY; and
  `helped` (new beat old). A rule with no curve reads
  `not tracked`, never zero. Totals: changes made, changes
  scored, changes that helped, forward days. `too_few_days` is
  true under 20 forward trading days.
- **The loop uses it.** The skill writes one decision line a
  day, runs the scorecard before deciding, keeps a replaced
  rule in `candidates.yaml` so it stays tracked, and shows the
  scorecard on the daily dashboard.
- **Information, not a gate** (ADR-0030). The scorecard never
  blocks a change.

Decisions made upfront (do not ask):

- 20 trading days is about one month, the minimum paper period
  in `CHARTER.md` stage 3.
- The build writes code, tests, a spec and the skill text. It
  never writes `paper-config` and never edits
  `config/paper_rules.yaml` or `config/candidates.yaml`: the
  loop does, when it next runs.
- Tests use small made-up decision and forward files. No
  network. Nothing dated inside the holdout.
- No new dependency.

## Contracts

- `docs/specs/loop-log.md`: the decision line and the
  scorecard's output, field by field.
- `forward/YYYY-MM-DD.json` as `scripts/forward_sim.py` writes
  it today (`results[].rule`, `results[].curve`). Read only.
- `.claude/skills/daily-loop/SKILL.md` is edited by chunk 08.3
  only.

## Acceptance

- **A1** `engine/loop_log.py` appends and reads decision
  lines, refuses a malformed line by field name, and
  `docs/specs/loop-log.md` describes the format.
- **A2** `scripts/loop_scorecard.py` gives each `changed`
  decision the new rule's, old rule's and SPY's return since
  the change, and `helped`; a rule without a curve reads
  `not tracked`.
- **A3** The scorecard's totals and `too_few_days` are correct
  on test files with zero, one and several changes.
- **A4** The daily-loop skill writes a decision line each day,
  reads the scorecard before deciding, keeps replaced rules as
  candidates, and puts the scorecard on the dashboard.

## Open questions

- Should a change ever be refused while `too_few_days` is
  true? Default: no; it is shown, and the loop must say so in
  its reason (ADR-0030: information, not a gate).

## Chunks
Measure: 4 open · 0 closed · next A5

- [ ] **08.1** Decision record: format, reader and writer ·
  S · closes A1 · needs —
- [ ] **08.2** Scorecard script over decisions and the forward
  file · M · closes A2, A3 · needs 08.1
- [ ] **08.3** Daily loop writes decisions and reads the
  scorecard · S · closes A4 · needs 08.2
