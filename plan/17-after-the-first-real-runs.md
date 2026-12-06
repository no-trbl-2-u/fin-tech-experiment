# 17 — What the first real runs showed

> The first cloud tick, the first cloud simulation with
> baselines and the first local simulation each showed a gap
> no test had caught. This spec closes them.

## Why

On 2026-12-05 three things ran for real for the first time:

- **A cloud build tick** (`march.yml`, run by hand). The first
  one built nothing: the model token secret was blank, Claude
  answered "Not logged in", and the run still ended green with
  no issue opened. Only reading the log showed it.
- **The daily simulation with baselines** (after the owner
  merged the one edit to `daily-sim.yml`). The Bitcoin trend
  baseline reported `ran` with no fills.
  `docs/specs/loop-log.md` says it would read "no completed
  bar" at that hour. One of the two is wrong.
- **A plan pull request** failed its tests because
  `tests/test_loop_idea.py` copied the live
  `plan/CANDIDATES.md` and assumed it was empty.

Also seen, not yet checked: whether the scheduled daily loop
may run every script its skill names without a person to
approve it.

## Design

- **Each gap gets a test that would have caught it**, then the
  smallest fix.
- **A tick the model refuses is a failure, not a quiet day.**
  The build job fails when the result says the model was not
  logged in or the token was refused, so the existing "tick
  crashed" issue opens. A tick with no ready chunk stays green.
- **Tests own their inputs.** A test that needs a plan file
  builds one, or strips the live one to its layout. No test
  result depends on what the owner or a loop has filed.
- **The Bitcoin baseline's last point is proven at the hour the
  workflow runs.** A test replays the simulation at 21:23 UTC
  with the day's unfinished bar in the file. The spec text then
  says what the code does.
- **Nothing here changes a limit, a rule or a schedule.**
  `.claude/settings.json` is the owner's: a chunk reports what
  it lacks and never edits it.

## Contracts

- The five older workflows are not edited.
- `.claude/settings.json`, `config/limits.yaml`,
  `config/paper_rules.yaml` and `config/candidates.yaml` are
  not edited.

## Acceptance

- **A1** A test fails when the daily-loop skill names a script
  the unattended allow-list does not cover, and names the
  script.
- **A2** A tick whose model call is refused ends red and opens
  one issue; a tick with nothing to build ends green and opens
  none. Shown by tests on the workflow's text and its helper.
- **A3** No test reads the content of a live plan file: each
  passes with rows added to `plan/CANDIDATES.md`,
  `plan/AUDIT.md` and `plan/ARCHIVE.md`.
- **A4** A test replays the forward simulation at 21:23 UTC
  with an unfinished BTC/USD bar and shows that bar is not
  used; `docs/specs/loop-log.md` describes what the baseline
  reports then.
- **A5** No file names `plan/09-cloud-build-loop.md` or
  `plan/12-agent-paper-trader.md` as a live spec (accepted
  ADRs aside), and `scripts/run_backtest.py` no longer prints
  "TBD-owner".
- **A6** The daily-loop skill says what to do in each
  case its first real run (2026-12-05) had to guess, shown by
  tests on the skill's text.
- **A7** The day's log page and the dashboard say whether
  the paper run is sending orders or is a dry run, and which
  rule the ledger's lines belong to, shown by tests.

## Open questions

- A medium chunk's cloud tick is not measured: the 10 billed
  minutes in `.github/CLOUD_LOOP.md` come from a three-line
  chunk. Default: measure the first size-M chunk a tick
  builds, and keep one tick a day as the ceiling until then.
- The cloud loop's schedule is off, and no chunk switches it
  on. It needs the owner's GitHub App (or tests on its pull
  requests start only after a close and reopen), A2 above, and
  the owner's word. Default: it stays off.
- If A1's test finds a script the allow-list lacks, the owner
  edits `.claude/settings.json`. Default: the test is marked
  as an expected failure naming the script, with a
  `[needs-user-call]` row, until the owner does.
- Paper orders are off: `PAPER_RUN_ACTIVE` is not set. The
  owner switches it on with
  `gh variable set PAPER_RUN_ACTIVE --body true`. Default: it
  stays off and the daily loop says so each day.

## Chunks
Measure: 7 open · 0 closed · next A8

- [ ] **17.1** The daily-loop skill's scripts are checked against the unattended allow-list · S · closes A1 · needs —
  - A test reads `.claude/skills/daily-loop/SKILL.md` for every
    `scripts/*.py` it runs and `.claude/settings.json` for what
    is allowed, and fails naming any script not covered.
  - Edits no settings file. A gap goes to the owner as the
    third open question says.
- [ ] **17.2** A cloud tick the model refuses ends red and opens an issue · S · closes A2 · needs —
  - `.github/workflows/march.yml` and its helper under
    `scripts/cloud/`: after the model step, a result of "Not
    logged in", an authentication error or a refused token
    fails the build job. The weekly-quota pause is unchanged.
  - `tests/test_cloud_loop_workflows.py` covers it. The secret
    list, the fences and the five older workflows are
    unchanged. Built in a session: the loop cannot edit its own
    workflows.
  - `.github/CLOUD_LOOP.md`, "When something goes wrong": one
    row for it.
- [ ] **17.3** No test depends on what is filed in a live plan file · S · closes A3 · needs —
  - Audit every test that reads `plan/` (`tests/test_loop_idea.py`
    is fixed; check `tests/test_build_dashboard.py` and any
    other). Each builds its input or strips the live file to
    its layout.
  - One test proves it: the suite's plan-reading tests pass
    against copies with made-up rows added.
- [ ] **17.4** The Bitcoin baseline's last point is proven at the workflow's hour · S · closes A4 · needs —
  - Test first: bars with an unfinished BTC/USD bar dated
    today, `--now` at 21:23 UTC; the bar is not used, and the
    status and the curve's last date are what the spec says.
  - Then make `docs/specs/loop-log.md` and
    `docs/specs/strategies.md` say what happens. If the code
    is wrong, fix `engine/baselines.py` or
    `scripts/forward_sim.py`, not the test.
  - Never loads the sealed holdout; made-up bars only.
- [ ] **17.5** Stale names and placeholders are gone · S · closes A5 · needs —
  - Comments in `march.yml`, `pr-flow.yml` and `pr-resolve.yml`
    that name `plan/09-cloud-build-loop.md` point at
    `plan/bearings.md` and `.github/CLOUD_LOOP.md`. Comments
    only; built in a session.
  - `scripts/run_backtest.py`: the "TBD-owner" text beside the
    tax rate says the rate is read from `config/tax.yaml` when
    the owner creates it (chunk 14.6).
  - A test greps the repo for the two dead spec paths, with
    `docs/adr/` and `plan/ARCHIVE.md` left out.
- [ ] **17.6** The daily-loop skill covers what its first run had to guess · S · closes A6 · needs —
  - Edits `.claude/skills/daily-loop/SKILL.md` and
    `tests/test_daily_loop_skill.py` only. Hard limits stay
    word for word.
  - Step 4: the exact commands to start an empty
    `paper-config`, and the two yaml files copied from
    `origin/main`, not the local checkout.
  - Steps 5 to 7: forward `days` of N means N-1 days of
    returns; `fragile: null` reads "not known";
    `beat_benchmark` is on the scorecard's change rows only.
  - Step 8: on the first day the scorecard says the AI trader
    is "not tracked" while a decision file is written; that is
    expected. With nothing to separate the choices, the step
    says so in the reason and never invents one.
  - Step 9: name the publishing tool that exists; say what the
    paper curve shows with no data; give the confidence score
    a scale; push the dashboard link's commit.
  - Commits use the PC's git identity; say so.
- [ ] **17.7** The daily loop says whether paper orders are being sent · S · closes A7 · needs —
  - Seen 2026-12-05: `paper-run.yml` sends orders only when
    the repo variable `PAPER_RUN_ACTIVE` is `true`. It is not
    set, so every scheduled paper run is a dry run, and the
    ledger's one line is a dry run for another rule.
  - The skill's step 3 reads each ledger line's mode and rule;
    the log page and dashboard say "dry run: no paper orders
    are being sent" or name the fills, and never show a dry
    run as a result.
  - Edits the skill, its test and `docs/specs/loop-log.md`.
    Does not set the variable and does not edit
    `paper-run.yml`: switching paper orders on is the owner's.
