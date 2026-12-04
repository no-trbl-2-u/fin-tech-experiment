# Bearings — fintech

> Standing context for every command invocation. Read this
> alongside the relevant skill file (`skills/<name>.md`) and
> the matching spec. If anything here changes, update in
> the same commit.

## What we're building

`spec.md` at the repo root is the product spec. Read once at
session start. The TL;DR:

> An AI trading agent that practises in a simulator every day
> and is tuned on what those runs show.

One owner, spare money, a goal of ending the first year ahead
of a savings account. Version 1 is the harness only: an
append-only log, a risk governor in plain code, a simulated
broker, a data layer with a clock gate and two control
strategies. The agent, its daily runs, the tuning loop, the
cockpit and any real-money path come after version 1.

**Live at:** nowhere. Nothing is deployed.

## Surface

**Surface:** `service`

A local tool run from the command line and, later, on a
schedule. No pages, no public surface.

## Auth

**Auth:** `none`

## UI walk

**UI:** `none`

## Stack (locked — do not re-litigate)

| Layer | Choice | Why |
|---|---|---|
| Repo | single repo, `src/` layout, one package `fintech` | one owner, one product |
| Language | Python 3.12+ | owner's choice 2026-12-04; Alpaca's official SDK is Python |
| Env and lockfile | uv | already on the owner's PC |
| Test | pytest | set in spec 01 |
| Lint and format | ruff | set in spec 01 |
| Types | mypy, strict | set in spec 01 |
| Structured data | `none` | local files under `var/`, outside git |
| Kit scripts | Node 20+ and pnpm | the nexus kit's scripts and gate need them |
| Hosting | none | runs on the owner's PC |

Not pinned, and decided by the spec that first needs them:
backtesting library, data vendor, broker SDK version.

## Where it runs

The owner's PC, on a schedule, once daily runs exist. GitHub
Actions (private repo, so minutes are a budget) and Cloudflare
(as a data store in between) are later options the owner named.
Neither is used in version 1.

## AI usage map

| Surface | AI's role | Human gate | Model |
|---|---|---|---|
| Build loop | writes code and plan | pull requests the owner merges | Claude |
| Version 1 product | none: plain code only | — | — |
| Trading agent (after version 1) | proposes trades | the risk governor can refuse any order; the owner arms live trading | not chosen |

## CLI contract (locked)

```
python -m fintech --version
python -m fintech log tail [-n N]
python -m fintech log verify
python -m fintech run <strategy>
```

New verbs arrive with new specs. Existing shapes do not change.

## Repository shape

```
fin-tech-experiment/
├── spec.md                 # the product
├── agents.md               # the rule book
├── CLAUDE.md               # pointer to agents.md
├── ROADMAP.md              # the owner's phases (interview, charter, test plan)
├── docs/                   # ADRs, interview notes, account facts, open questions
├── research/, findings-dump/   # reference only (ADR-0001)
├── plan/                   # roadmap, specs + chunks, archive, queues
├── skills/                 # skill files behind the slash commands
├── scripts/                # the nexus kit's scripts (Node)
├── .claude/                # slash commands, sub-agents, the interview skill
├── src/fintech/            # the system (from spec 01)
├── tests/                  # its tests
├── config/                 # limits.yaml (from the charter) and cost models
└── var/                    # runtime data: logs and prices; gitignored
```

## Sub-agents

| Agent | When to spawn | Returns |
|---|---|---|
| `scout` | External fact, spec, URL, date, signal | Structured findings with citations |
| `reader` | Not used: there is no site to read | — |

## Voice

Anything written for the owner uses plain words and short
sentences, and defines each term the first time it appears.

## Plan expansion posture

The knobs below are the kit's defaults for a new adoption.
Skills read them through `node scripts/plan/improve.mjs`.

- Improve: steady

- **Mode: bold** — `/expand` files candidates to
  `plan/CANDIDATES.md`; `/oversight` promotes them into specs.

- Promote: aged
- promote_after_days: 21
- promote_floor: 6.0
- promote_per_week: 1
- veto_days: 3
- promote_queue_depth: 0
- promote_prefer: none
- pending_cap: 15
- Motion floor: 50%
- stall_action: alert
- Lanes off: none
- Lock max age: 14d
- loop: on
- Research topics: (none)

## Support

- Support: triage-only
- sla_hours: 24
- escalate_days: 7
- asap_cap: 3

## Generators

- (none)

## Decisions standing for the autonomous loop

- **Money and risk are the owner's.** Budget, limits, asset
  scope, shorting, crypto, approval mode and the choice of
  strategy are never decided by the loop. They are answered in
  the owner's interview (`ROADMAP.md` phase 2, the
  `fin-tech-interview` skill) and recorded as ADRs.
- **A new law is proposed first.** Anything that would be an
  ADR goes to the owner before it takes effect: a `Proposed`
  ADR in `docs/adr/` plus a `[needs-user-call]` row.
- **Research is reference.** `research/` and `findings-dump/`
  are evidence to cite, never a decision (ADR-0001).
- **Amounts** are decimals, never floats. Times are UTC.
- **No network in tests.**
- **Tooling picks** a spec does not pin: choose, look up the
  current docs first, record the pick in the commit body.

## Commit verb vocabulary (locked)

Every commit's first line is `<verb>: <subject>` or
`<verb>(<scope>): <subject>`.

| Verb | Fires from |
|---|---|
| `critique` | `/critique` |
| `expand` | `/expand` |
| `jot` | `/jot` |
| `oversight` | `/oversight` |
| `triage` | `/triage` |
| `plan` | plan-state-only changes |
| `feat` | new capability |
| `fix` | correcting a prior mistake |
| `docs` | doc-only edit, including ADRs and interview notes |
| `chore` | tooling/config, no product change |

## Hard rules

(Mirrors `agents.md` Standing Rules. Update there first; this
echoes.)

1. **Land per owner mode.** This repo runs in contributor mode:
   every change is a pull request the owner merges.
2. **No `Co-Authored-By:` trailers, no emojis.**
3. **No `--no-verify`, no force-push, no destructive resets.**
4. **The verify gate is non-negotiable.**
5. **Tests alongside code.**
6. **Agents do not place, cancel or modify real orders, and do
   not move money.** The owner arms live trading.
7. **No credentials, API keys or account numbers** in the repo,
   in logs or in chat.
8. **The owner's Anthropic shares are off limits** (ADR-0003).
9. **No test result counts** unless its hypothesis and
   pass/fail numbers were written down before the run.
10. **A new law is proposed to the owner first.**

## Verify gate + deploy gate

### Pre-commit: `pnpm verify`

Today:

```
pnpm plan:check     # node scripts/plan-check.mjs --since HEAD
```

After chunk 01.2:

```
pnpm plan:check
pnpm lint           # uv run ruff check .
pnpm format:check   # uv run ruff format --check .
pnpm typecheck      # uv run mypy src
pnpm test:run       # uv run pytest
```

Each leg is a hard gate, run in the foreground.

### Post-push: `pnpm deploy:check`

Nothing is deployed, so the script runs with
`DEPLOY_PROVIDER=none`, prints a skip note and exits 0. The
push is the ship.

## Useful commands

```bash
pnpm verify                        # the gate
pnpm deploy:check                  # exits 0: no deploy
node scripts/claims.mjs whoami     # prints contributor
node scripts/plan-check.mjs        # is the plan true?
```
