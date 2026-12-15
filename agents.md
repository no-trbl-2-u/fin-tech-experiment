# agents.md

> The entry point for any AI agent landing in this repo cold
> (Claude Code, Cursor, Aider, anything else). Read this top to
> bottom; it's short, and the rules at the top are non-negotiable.

## Standing rules

These apply to every command, every skill, every session. They
are not optional. The skill files repeat them; this is the
canonical source.

### 1. Land per owner mode. Always committed, always pushed.

Shipped work that isn't committed is rolled-back work waiting to
happen. Shipped work that's committed but not pushed is invisible
to none (where one exists) and to future loop ticks.
The autonomous loop assumes `origin/main` is the
source of truth.

How work lands depends on the checkout, never on the skill
(`node scripts/claims.mjs whoami` prints which):

- **Owner mode** — an untracked `.owner` file at the checkout
  root, not switched off in `.nexus/local.json`
  (`scripts/owner.mjs`). Every shipping skill ends with `git
  commit` **immediately followed by** `git push origin
  main`. A rejected push: rebase your own unpushed
  commits onto `origin/main`, rerun the gate, push
  again. The owner settles `plan/pending/`
  (`node scripts/plan/settle.mjs`).
- **Contributor mode** — no `.owner`; what every fresh clone
  gets. Never push `main`. Each chunk lands on its
  own branch `next/<id>`, pushed, as a pull request (a
  `/heads-down` package: one `pkg/<slug>` branch and one pull
  request; a plot: `plot/<slug>`). Stack at
  most two deep (a branch off an open PR's branch, its PR onto
  that branch). Review fixes are new commits: never amend or
  force-push a pushed branch. Plan changes go only through
  `plan/pending/<id>.md`, never the shared plan files.

A skill's "push `main`" step means "land per this
rule". The pre-push hook (`scripts/git/push-policy.mjs`, armed
by `node scripts/install-hooks.mjs`) refuses a push to
`main` on `origin` or `upstream` outside owner
mode (a fork's own remote is left alone): a leg trip, not a lock.
The lock is the host's branch ruleset; see
`nexus/playbooks/owner-mode.md`. Never commit `.owner`. Either
way: no commits unpushed between ticks, no dirty tree at turn
end.

### 2. No `Co-Authored-By:` trailers. No emojis.

Plain commit message bodies. **Never** add a `Co-Authored-By:`
line, a "Generated with…" footer, or any emoji — in commits,
in code, in content, in design notes. If your harness injects
one of these by default (some Claude Code environments add a
`Co-Authored-By:` trailer automatically), strip it before every
commit — this rule overrides that convention in this repo.

### 3. The verify gate is non-negotiable.

`pnpm verify` runs **before** every commit:

```
typecheck → test:run → data:validate → build → e2e
```

The canonical composition, with two variance rules: `data:validate`
runs iff the project has a data layer (GitHub-as-DB, DB
migrations, etc.) — drop the leg otherwise; `lint` is an
optional leg, wired into `verify` or left as a standalone
script, per stack. See `nexus/customization/verify-gate.md` for
stack-specific compositions.

Every check is a hard gate. **Hermetic e2e is part of the gate.**
A red e2e is a blocked push. Never `--no-verify`. Fix the root
cause.

**Never run the gate in the background.** Run every leg as a
foreground, blocking call and wait for it. `run_in_background:
true` on the gate (or any leg) is forbidden — in a
non-interactive run (cloud `/march`) the agent SDK ends the turn
while the gate is still alive, the background-task resume
notification is unreliable, and the process cannot exit because
the gate's children (dev server, headless browser, DB
containers) keep the tree alive. That is the cloud post-result
exit hang. If the gate has outgrown a single foreground budget,
**shrink the gate, do not background it** — split it into
sequential foreground legs and move any O(content) breadth
(per-record crawls) off the per-commit path onto a nightly job.
A page template is not more correct for being rendered 2,700
times instead of 30; prove archetypes per commit, prove the
exhaustive set nightly.

### 4. The deploy gate runs **after** every push.

`pnpm deploy:check` polls none for the deploy
matching the just-pushed commit. Prints state transitions. Exits
non-zero on `error` / `failed` / timeout.

Every shipping skill calls it as Step 12 (or equivalent). A red
deploy is treated identically to a red verify gate: read the log,
patch, push again. Repeated failures escalate per failure modes.

**No deploy host yet** (a library, package, or CLI with nothing
to deploy)? Set `DEPLOY_PROVIDER=none` — the push is the ship.
`pnpm deploy:check` exits 0 with a note instead of polling a
host that doesn't exist, and skills skip deploy-confirmation
steps. Re-wire `none` the day a real deploy target
ships. See `nexus/playbooks/ci-providers.md` "No deploy yet" for
the full writeup.

### 5. No `--no-verify`. No force-push. No destructive resets.

If a hook fails, fix the underlying issue. If `git pull
--ff-only` diverges, rebase only your own unpushed commits
(`git pull --rebase`), rerun the gate, and retry; anything else,
stop and report. Tests alongside code, never "add tests later".

### 6. Paper only. No real orders, no money moved, no credentials.

`CLAUDE.md` "Boundaries already agreed" and `CHARTER.md` s8 are
the source; this echoes them.

- Agents build, backtest and paper-test. They never place,
  cancel or modify real orders and never move money. The owner
  arms live trading.
- No credentials, API keys or account numbers in the repo, in
  logs or in chat.
- No symbol is off limits by name: ANT trades like any other
  stock (ADR-0061, which supersedes ADR-0003).
- The holdout (2024-12-03 to 2026-12-02) stays sealed. No
  chunk loads it; it is used once, at the owner's call.
- Every run and rule change is logged in `docs/experiments/`.

### 7. Limits are the owner's. Paper rules are the daily loop's.

- Never edit `config/limits.yaml`. No limit value in code: the
  governor reads the file and fails closed.
- The daily loop (`.claude/skills/daily-loop`, ADR-0030) owns
  the paper rules. A build chunk does not change
  `config/paper_rules.yaml` or `config/candidates.yaml`, and
  never pushes the `paper-config`, `paper-ledger` or
  `daily-sim` branches.
- A build chunk does not edit `.github/workflows/` or
  `.claude/settings.json` unless its spec says so.

### 8. Blocked is loud.

Before stopping on any failure-mode condition, run
`node scripts/notify.mjs --title "<skill>: stopped"
--body "<reason>" --priority high` (best-effort — a failed
notification never becomes its own stop). Applies to every
skill; see `nexus/playbooks/hands-off.md`.

### 9. Ask before the first write, or not at all.

A skill run by a person may ask (`AskUserQuestion`) only before
its first write: the claim, a file, a commit. All its questions
go in that one batch (`nexus/concepts/asking-well.md`). Once it
has written, it decides and ships. Under a loop (`/loop`, a
cloud tick, `/heads-down`) it never asks: it takes the default
and logs each one it took (the commit body, the PR description,
the close). A question that outlives the run (a product call, a
taste call, a default the owner should confirm) goes to the
`/oversight` queue as a `[needs-user-call]` row in
`plan/AUDIT.md` (a contributor, who never edits shared plan
files, lists it in the pull request description for the owner
to queue), and the work continues. `/oversight` remains
the skill that asks anything, any time.

### 10. The charter and the ADRs are the law.

`CLAUDE.md` holds the order of authority: `CHARTER.md`, accepted
ADRs, `docs/specs/`, then `plan/` and `TEST-PLAN.md`, then
`ROADMAP.md`. This file says how work happens inside that
order and never outranks it. `research/` and `findings-dump/`
are reference only (ADR-0001).

- An engineering question nothing binding covers: decide, log
  it (rule 9), and queue it for `/oversight`.
- Money, limits, scope, any real-money choice, and everything
  under `CHARTER.md` s9 "Not decided": never decided by a
  skill. Ask the owner under `docs/interview/RULES.md`.
- A new law: write a `Proposed` ADR from
  `docs/adr/0000-template.md` and a `[needs-user-call]` row.
  Only the owner sets Accepted. Accepted ADRs are never edited.

---

## Project

**fintech** (repo `fin-tech-experiment`) — a paper-trading
engine and a daily loop that tunes its rules, built to find a
strategy that beats the S&P 500 before any real money moves.
Runs on GitHub Actions and the owner's PC; nothing is deployed.

`spec.md` describes the product. `CHARTER.md` is the owner's
signed goal, scope, money and limits.

## Repo shape

```
engine/              The Python engine: ledger, governor, broker, data,
                     strategies, backtest, grid, metrics, Alpaca paper adapter.
scripts/*.py         Its command-line runners (backtest, grid, daily paper run).
scripts/*.mjs        The nexus kit's scripts (Node). Subfolders are the kit's too.
tests/               pytest tests for the engine and runners.
config/              limits.yaml (owner's), costs.yaml, paper_rules.yaml.
data/                Verified daily price files. results/ holds run outputs.
docs/                ADRs, specs, experiments, check-ins, interview notes.
research/            Reference only (ADR-0001). So is findings-dump/.
plan/                The build queue: roadmap, specs + chunks, archive, audit.
skills/              Skill files behind the slash commands.
.claude/             Slash commands, sub-agents, project skills, settings.
.github/workflows/   tests, paper-run, daily-sim, heartbeat, verify-data.
```

## How work happens

This project is **driven autonomously** by a small set of skills.
You don't normally write code by manually editing files; you
invoke a skill that does the right thing end-to-end.

### Skills (the verbs)

| Skill | Source of truth | What it does |
|---|---|---|
| `next` | `skills/next.md` | One chunk, done fully: pick, claim, delegate the build (S/M a builder subagent, L a Workflow), gate, pending close, land per owner mode, retro. |
| `heads-down` | `skills/heads-down.md` | Ask every question up front, claim a list of chunks, loop `/next` for hours on defaults, ASCII progress each iteration. |
| `plot` | `skills/plot.md` | A task into the plan with its place in line (`asap`, `anytime`, worked out, `peek`); `and do` builds it now. |
| `bug` | `skills/bug.md` | Reproduce; fix now through `/plot asap … and do` (planned, built, archived), or plot it. |
| `messy` | `skills/messy.md` | A raw dump (kept untracked in `plan/messy/`) clustered into themes and refined into specs through a pending file; the GUI's explode. |
| `tidy` | `skills/tidy.md` | Clear claims nobody works on; offer idle worktrees and merged branches in one question. |
| `design` | `skills/design.md` | Opt-in: the Claude Design paste prompt from the plan, and addenda numbered on (`scripts/design/prompt.mjs`). |
| `rebooting` | `skills/rebooting.md` | The reboot train, from the owner's terminal: announce, ack, one resume line per loop. |
| `reboot-ready` | `skills/reboot-ready.md` | Inside a loop: park now (children stopped, work and claims kept, ledger written). |
| `reboot-resume` | `skills/reboot-resume.md` | Pick a parked or fallen loop up from its ledger and carry on. |
| `ship-a-chunk` | `skills/ship-a-chunk.md` | Ship one chunk of the plan and close it (the build steps `/next`'s builder follows). |
| `plan-a-spec` | `skills/plan-a-spec.md` | Write, refine or chunk one spec, no code. |
| `iterate` | `skills/iterate.md` | Audit + ship one improvement. |
| `critique` | `skills/critique.md` | External-observer pass; writes to `CRITIQUE.md`. |
| `triage` | `skills/triage.md` | Issue review; routes to backlogs. |
| `expand` | `skills/expand.md` | Plan-expansion pass; proposes candidates (future specs) from accumulated signals. Posture-controlled (bold/strict/autonomous). |
| `march` | `skills/march.md` | Outer dispatcher: triage → critique → chunk → data → expand → iterate. |
| `oversight` | `skills/oversight.md` | **User-in-the-loop.** The general-purpose skill that asks anything (`bootstrap` carries the one narrow provisioning exception). Promotes candidates into specs. |
| `jot` | `skills/jot.md` | User quickfire → one row in `CRITIQUE.md`, seconds flat. |

### Invocation

```
/next                        # one chunk, done fully (delegated build)
/heads-down                  # questions first, then hours of /next
/ship-a-chunk                # ship the next ready chunk inline
/plan-a-spec                 # chunk or refine the next spec
/iterate                     # audit + ship one improvement
/critique                    # external-observer pass
/triage                      # review unlabeled issues
/expand                      # propose new candidates (future specs)
/march                       # do the right thing
/oversight                   # course-correct
/jot                         # quickfire a note to CRITIQUE.md
/loop 30m /march             # autonomous loop
```

### Sub-agents

| Agent | Use for |
|---|---|
| `scout` | Open-web research with citations. |

The main agent writes wiring, code, decisions. Spawn sub-agents
aggressively for everything else.

---

## Operational secrets

The autonomous loop is hermetic for shipping; the awareness layer
needs tokens. Both live in `.env` (gitignored). Configure once
per machine.

### Deploy gate: no token

`pnpm deploy:check` runs `scripts/deploy-check-cloudflare.mjs`: it reads
Cloudflare's build check on the commit from GitHub's public check-runs
API and needs no token (`GITHUB_TOKEN` or `GH_TOKEN` is used if set). It
exits 0 when nothing under `cockpit/` changed. Spec: `docs/specs/cockpit.md`.

### `ALPACA_API_KEY` / `ALPACA_API_SECRET` — the owner's

Paper-account keys. They live as GitHub Actions secrets (the
workflows map them to `APCA_API_KEY_ID` / `APCA_API_SECRET_KEY`)
and, on the owner's PC, in `.env` under the same `ALPACA_*`
names. The code reads `APCA_API_KEY_ID` + `APCA_API_SECRET_KEY`
first, else `ALPACA_API_KEY` + `ALPACA_API_SECRET`, never one
name from each pair (`engine/envkeys.py`). Only
`scripts/fetch_bars.py` falls back to `.env`, and only for those
four names; `scripts/daily_paper_run.py` does not.
`ALPACA_API_BASE_URL` is never read: the paper endpoint is fixed
in the adapter. A session never asks for a key in chat, never
reads one and never writes one to a file. `.env.example` lists
the names.

### `GH_TOKEN` — issue triage

Used by `/triage` to review and label open GitHub issues. The
`gh` CLI auto-reads `GH_TOKEN`.

```
GH_TOKEN=github_pat_...
GH_REPO=no-trbl-2-u/fin-tech-experiment
```

Get one: https://github.com/settings/tokens

### `NOTIFY_NTFY_TOPIC` / `NOTIFY_WEBHOOK_URL` — pager (optional)

Used by `scripts/notify.mjs` (standing rule 8). Either works;
ntfy is the zero-setup path. Optional at Level 0–2; required
before an unattended window per the hands-off pre-flight.

### Moving a value: two ways, names only

Values reach this repo's sessions as names, never as text. **In:**
a session missing a value files the ask
(`node scripts/secrets.mjs request <chunk> [--to D,D] [--service S]`)
and moves on; it never asks for a value in chat, never reads one,
never guesses one. **Out:** a session sends a value where it runs
with `node scripts/secrets.mjs push NAME --to <destination>` (the
destination declared in `nexus.secrets.json`; the value goes to the
tool's stdin) and confirms it landed with that place's names-only
list (`gh secret list`, `vercel env ls`, `fly secrets list`, ...).
`docs/stack.md`, when Set up a stack wrote one, has the exact lines
per service. The how: nexus/customization/secrets.md.

### No other secrets

If a feature ever requires more, the relevant skill stops at its
failure-mode condition rather than inventing a placeholder.

---

## Where to look

| If you need… | Read |
|---|---|
| What fintech is | `spec.md` |
| Stack, conventions, defaults | `plan/bearings.md` |
| What ships next | `plan/README.md` (lanes + specs; the first ready chunk) |
| What a chunk must do | `plan/<NN>-<slug>.md` (Design, Acceptance, Chunks) |
| What already shipped | `plan/ARCHIVE.md` |
| Which kit version | `plan/nexus.lock` |
| How a skill works | `skills/<skill>.md` |
| What a sub-agent does | `.claude/agents/<name>.md` |
| Latest weaknesses, and questions waiting on the owner | `plan/AUDIT.md` |
| What was already built at adoption | `plan/CURRENT-STATE.md` |
| The order of authority and the boundaries | `CLAUDE.md` |
| Goal, scope, money, limits | `CHARTER.md` |
| The laws | `docs/adr/` (only the owner accepts one) |
| A component's contract | `docs/specs/<name>.md` |
| Open questions for the owner | `docs/QUESTIONS.md` |
| How to ask the owner | `docs/interview/RULES.md` |
| Critique queue | `plan/CRITIQUE.md` |
