# Cloud build loop: operator's notes

> A GitHub Actions job that builds one chunk of `plan/` and opens a
> pull request, with no session open. It builds only. It cannot
> trade. ADR-0032 allows it and sets its limits;
> `plan/09-cloud-build-loop.md` is the spec.

This is a first version (chunk 09.1). The schedule is switched off:
a tick runs only when someone starts one by hand. Chunk 09.2 adds
the rest of the fence, and chunk 09.4 does the dry run and fills in
the minutes below.

## What it is

Three workflows and one setup action, adapted from the nexus kit
(`nexus/playbooks/cloud-loop-existing-actions.md`, pull-request
mode):

| File | Starts when | What it does |
|---|---|---|
| `.github/workflows/march.yml` | by hand only | one tick: pick one chunk, build it, open a pull request |
| `.github/workflows/pr-flow.yml` | a pull request from a `nexus/...` branch closes | releases the chunk's claim; deletes the branch if it merged |
| `.github/workflows/pr-resolve.yml` | by hand only, one pull request number | merges `main` into one conflicted loop pull request |
| `.github/actions/setup/action.yml` | used by `march.yml` | Python 3.12, `requirements-dev.txt`, Node 22, pnpm |

One tick of `march.yml`, job by job:

1. **pick** claims the first ready chunk in `/next`'s order, as the
   session `cloud-<run id>`. If nothing is ready, three loop pull
   requests are already open, or the Claude weekly quota is used
   up, the run ends here. The model never starts, and the run costs
   about a minute.
2. **build** runs `/next top` on that chunk on a new branch,
   `nexus/<run id>`, and runs the gate (`pnpm verify`). This job can
   only read the repo. The step that runs Claude holds the model
   token and nothing else, so it cannot push, comment or merge.
3. **land** checks the branch against the fence
   (`scripts/cloud/tick.mjs fence`), then pushes `nexus/<run id>`
   and opens the pull request. It never pushes `main` and never
   merges.
4. **release** gives the claim back when nothing landed, and opens
   one issue if a job crashed.
5. **quota** opens one "Loop paused" issue when the Claude weekly
   quota is used up.

The kit's owner mode (a tick that pushes `main`) and its chained
ticks (a tick that starts the next one) are not in these files.
`nudge.yml` is left out: there is no support queue.

## What it cannot do

Each line is checked by `tests/test_cloud_loop_workflows.py`, which
runs in the `tests` check on every pull request.

- **No trading.** The loop's files name three secrets and no
  others: `CLAUDE_CODE_OAUTH_TOKEN`, `GITHUB_TOKEN` (the run's own
  token) and the optional `NEXUS_APP_PRIVATE_KEY`. No Alpaca key and
  no alert key is passed to any job. The loop does not run the
  daily paper loop or the daily simulation.
- **No push to `main`, no merge.** Only `nexus/<run id>` and the
  `claims` branch are written.
- **The five existing workflows are unchanged** (`tests`,
  `paper-run`, `daily-sim`, `heartbeat`, `verify-data`), and the
  loop's workflows never name the branches `paper-ledger`,
  `paper-config` or `daily-sim`.
- **One tick at a time** (`concurrency: march`), and every job has
  a time limit. The build job stops after 60 minutes.

The paths a loop pull request may not touch are ADR-0032 point 4.
Today the kit's fence refuses shared plan files and anything under
`.github/workflows/` or `.github/actions/`. Chunk 09.2 adds the
rest of point 4.

## Before the first run

The owner does these, in person. No token value is ever typed in
chat, a file or a log (ADR-0032 point 5).

1. **The model token.** In a terminal on the PC, run
   `claude setup-token`. Then run
   `gh secret set CLAUDE_CODE_OAUTH_TOKEN` and paste the token at
   the prompt.
2. **A way for the loop's pull requests to run `tests`.** A pull
   request opened with a workflow's own token does not start other
   workflows, so `tests` would never run on it and it could never
   merge. Two ways round it; the first is the default:
   - **A GitHub App of your own** (the kit's playbook, Step 6).
     Create an app with *Contents: read and write* and *Pull
     requests: read and write*, install it on this repo only, then
     `gh variable set NEXUS_APP_ID --body <app id>` and
     `Get-Content key.pem -Raw | gh secret set NEXUS_APP_PRIVATE_KEY`.
     Delete `key.pem` afterwards.
   - **No app.** The tick still works. Allow Actions to open pull
     requests (repo Settings, Actions, General, "Allow GitHub
     Actions to create and approve pull requests"). `tests` will not
     start by itself on a loop pull request: close and reopen the
     pull request by hand to start it.
3. **Check `main` is protected** and needs the `tests` check
   (ADR-0016) before any schedule is switched on.

## Run one tick by hand

```powershell
gh workflow run march.yml                 # the first ready chunk
gh workflow run march.yml -f chunk=09.2   # one named chunk
gh run watch
```

To make one conflicted loop pull request mergeable again:

```powershell
gh workflow run pr-resolve.yml -f pr=<number>
```

It stops without doing anything unless that pull request's branch
is `nexus/<run id>`.

## Stop it

Any one of these stops the loop (ADR-0032 point 6):

```powershell
gh workflow disable march.yml                # no more ticks, by hand or on a schedule
gh run cancel <run id>                       # stop a tick that is running now
gh secret delete CLAUDE_CODE_OAUTH_TOKEN     # the model cannot start anywhere
```

To switch everything off, also run `gh workflow disable pr-flow.yml`
and `gh workflow disable pr-resolve.yml`. Open loop pull requests
stay open for you to merge or close. `node scripts/claims.mjs list`
shows any claim a stopped tick left behind, and `/tidy` clears it.

## Switching the schedule on

Not yet. It is the owner's step, after the dry run (chunk 09.4):
uncomment the `schedule:` lines in `march.yml` from a session on
the PC. The spec starts at one tick a day, after the paper run and
the daily simulation.

## Minutes and budget

The repo is private, so each run spends Actions minutes that the
paper run and the daily simulation also need. The loop may use up
to 80% of the account's monthly minutes (ADR-0032 point 7), and the
paper run and the daily simulation come first.

<!-- 09.4: minutes measured -->
Not measured yet. Chunk 09.4 records here: the minutes one real
tick used, the monthly cost at one tick a day as a share of the 80%
budget, and the cadence that follows from it.
<!-- /09.4 -->

What costs minutes before the schedule is on: nothing, unless
someone starts a run by hand. `pr-flow.yml` uses a runner only when
a `nexus/...` pull request closes (about a minute each).

## Knobs

Repo variables, all optional (`gh variable set <NAME> --body <value>`):

| Variable | Default | What it sets |
|---|---|---|
| `NEXUS_APP_ID` | unset | the GitHub App that opens the loop's pull requests |
| `NEXUS_PR_LIMIT` | 3 | no new chunk is claimed while this many loop pull requests are open |
| `NEXUS_DISPATCH_MAX` | 12 | hand-started runs of any workflow in 24 hours before a tick stops at pick |
| `NEXUS_QUOTA_MAX` | 0.90 | share of the Claude weekly quota above which a scheduled tick skips |

## When something goes wrong

| What you see | Likely cause | What to do |
|---|---|---|
| The run ends at pick with "no ready chunk" | nothing in `plan/` is ready, or every ready chunk is claimed | nothing; plot or chunk more work |
| "nothing claimed until the owner merges or closes one" | `NEXUS_PR_LIMIT` loop pull requests are open | merge or close them |
| `fence:` lines and a failed land job | the tick touched a path it may not | read the lines; the claim was released |
| The pull request's `tests` check never starts | it was opened with the workflow's own token | set up the app, or close and reopen the pull request |
| "GitHub Actions is not permitted to create or approve pull requests" | no app, and the repo setting is off | step 2 above |
| A "Cloud build tick crashed" issue | a job failed | open the run from the issue, fix the cause, close the issue |
| A "Loop paused: weekly quota" issue | the Claude weekly quota is used up | nothing; ticks skip until it resets |
| "OAuth token expired" in the build job | the model token was revoked or has aged out | step 1 above, again |
