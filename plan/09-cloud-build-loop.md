# 09 — The build loop runs unattended on GitHub Actions

> A scheduled job builds one chunk per tick and opens a pull
> request, with no session open, and cannot reach trading.

ADR-0032 (accepted 2026-12-04) allows this, for building
only, and sets its limits.

## Why

The owner, 2026-12-04: "once I put my claude oAuth key in the
GH secrets, this can continuously build itself." Checked the
same day:

- The kit's cloud scripts are in `scripts/cloud/`. No workflow
  runs them: `.github/workflows/` holds `tests`, `paper-run`,
  `daily-sim`, `heartbeat` and `verify-data` only.
- The repo is private, so every tick spends Actions minutes
  that the paper run and the daily simulation also need.
- `main` was protected on 2026-12-04: a merge needs the
  `tests` check (ADR-0016), and the repo allows auto-merge.
- This repo lands changes as pull requests (ADR-0031). The
  kit calls that pull-request mode: `NEXUS_LOOP_MODE` unset.

## Design

- **Follow the kit's playbook for a repo with its own
  workflows:** `nexus/playbooks/cloud-loop-existing-actions.md`
  (kit v2.0.0), pull-request mode. Add `march.yml`,
  `pr-flow.yml`, `pr-resolve.yml`,
  `.github/actions/setup/action.yml` (Python 3.12, Node, pnpm,
  `requirements-dev.txt`), `.github/CLOUD_LOOP.md`,
  `scripts/workflow-lint.mjs`, `scripts/pr/resolve.mjs`. Leave
  `nudge.yml` out: there is no support queue.
- **This spec may add those workflow files** (`agents.md` rule
  7 asks a spec to say so). It does not edit the five existing
  workflows.
- **No trading secrets.** The new workflows name no `ALPACA_*`
  secret and no alert secret. A test parses them and fails if
  one appears.
- **Fence.** A pull request from the loop is refused if it
  touches a path in ADR-0032 point 4. Use the kit's fence in
  `scripts/cloud/tick.mjs land` if it takes a path list;
  otherwise a test in the gate over the branch's diff.
- **One chunk per tick, `/next top`.** Not `/march`: no
  critique, expand or iterate passes until the owner asks.
- **Cadence.** Start at one tick a day, after the paper run
  and the daily simulation. A tick with nothing ready stops
  before the model starts (`scripts/cloud/idle.mjs`).
- **Protection.** `main` requires the `tests` check, as
  ADR-0016 says, before the schedule is switched on.
- **Merging.** The loop's pull requests merge when green, as
  spec 10 sets out (ADR-0032 point 2). The loop itself never
  merges.
- **Budget.** At most 80% of the account's monthly Actions
  minutes (ADR-0032 point 7). The cadence is set from the dry
  run's measurement to stay under it.

Decisions made upfront (do not ask):

- The schedule ships switched off (`workflow_dispatch` only).
  The owner switches the cron on after the dry run.
- `scripts/workflow-lint.mjs` joins `pnpm verify`.
- The owner settles (`node scripts/plan/settle.mjs`). The loop
  stops picking at 15 unsettled closes (`pending_cap`).

- **From 09.1** (binds 09.2 and 09.4):
  - The kit's fence in `scripts/cloud/tick.mjs land` covers
    the shared plan files, `.github/workflows/`,
    `.github/actions/`, `.owner` and `.nexus/`. It does not
    cover `config/*.yaml`, `CHARTER.md`, `docs/adr/` or
    `.claude/settings.json`. 09.2 adds those.
  - Loop branches are `nexus/<run id>`; `tick.mjs land`
    refuses any other name.
  - `tests/test_cloud_loop_workflows.py` allows three secret
    names only and pins the five existing workflows by blob
    id.
  - `tests.yml` installs no Node. The lint test skips if
    `node` is missing; 09.4 checks the dry run's `tests` log
    for a skip line.
  - Without the GitHub App, a loop pull request's `tests`
    does not start until it is closed and reopened.

- **From 09.2** (binds 09.4):
  - The fence is `scripts/loop_fence.py <base> <head>`
    (`docs/specs/loop-fence.md`): exit 0 clean, 1 refused, 2
    cannot tell. It runs in `march.yml` `land` and in
    `pr-resolve.yml`, before any push token.
  - A change to `march.yml` or `pr-resolve.yml` cannot land
    through the loop: the kit's fence refuses it. Such a chunk
    lands from a session.
  - The dry run should show both fence steps passing in the
    `land` job's log.

## Contracts

- Secret name: `CLAUDE_CODE_OAUTH_TOKEN`. The owner sets it in
  GitHub. No chunk, log or chat ever holds its value.
- ADR-0032 point 4 is the fence's path list.
- The five existing workflows and their schedules.

## Acceptance

- **A3** One manual run builds one chunk and opens a pull
  request whose `tests` check runs and passes.
- **A4** `.github/CLOUD_LOOP.md` records the minutes that run
  used, the monthly cost at one tick a day as a share of the
  80% budget, and how to stop the loop.
- **A6** `.env.example` is not ignored by git, and a
  local fetch or forward simulation leaves no untracked file
  under `data/forward/` or `results/forward/`, shown by a test.

## Open questions

- Pull requests opened with the workflow's own token do not
  start other workflows, so `tests` would not run on them. The
  playbook's answer is a GitHub App or a personal access
  token, stored as a GitHub secret. The keys in the PC's
  `.env` cannot do this: GitHub's runners cannot read that
  file. Which one is the owner's to create. Default: the
  GitHub App the playbook names.

## Chunks
Measure: 3 open · 3 closed · next A7

- [ ] **09.4** Dry run, minutes measured, operator notes · S ·
  closes A3, A4 · needs —
- [ ] **09.5** Local simulation output is ignored, `.env.example` is not · S · closes A6 · needs —
  - The dry run's chunk (09.4 measures the tick that builds
    it). Edits `.gitignore` and adds one test only.
  - `.gitignore`: after `.env.*`, a line `!.env.example`; and
    the lines `data/forward/` and `results/forward/`. `.env`
    and every other `.env.*` name stay ignored.
  - The test asks git itself (`git check-ignore`) for
    `.env`, `.env.local`, `.env.example`,
    `data/forward/SPY.csv` and `results/forward/x.json`, and
    skips if `git` is missing.
  - Changes no workflow, no config and no branch. The
    `daily-sim` branch's own `forward/` folder is not under
    these paths and is unaffected.
