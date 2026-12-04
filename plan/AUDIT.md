# Audit

> Last pass: never
> Pass count: 0

Findings from `/iterate audit`: the Top 5 is rewritten each
pass, durable rows kept. The header above holds only these
lines (and a `> Bias:` line); what a pass did goes in its
commit body.

## Needs the owner

Logged at adoption, 2026-12-04. Answer through `/oversight`.

### [ ] [needs-user-call] Does "everything" in the tuning answer cover the risk governor's limits?
- category: product
- context: asked how daily simulator results may change the agent, the owner said "Everything, literally everything, the nexus harness, the rules engine, everything", with new laws run past the owner first.
- default taken: existing ADRs and the `agents.md` boundaries count as laws, so the loop does not change them on its own. Limits in `config/limits.yaml` are the owner's.

### [ ] [needs-user-call] Free tuning against the written-first test rule
- category: product
- context: `agents.md` says no test result counts unless its hypothesis and pass/fail numbers were written before the run. The pitch asks for continuous tuning.
- default taken: the loop may tune freely, but a result counts toward a stage gate only if written down first and scored on data the agent was not tuned on.

### [ ] [needs-user-call] Contributor mode with one owner: who settles the plan?
- category: tooling
- context: in contributor mode a branch closes a chunk with a `plan/pending/<id>.md` file, and only an owner-mode checkout runs `node scripts/plan/settle.mjs` on main. No checkout is in owner mode.
- default taken: pending files accumulate and every reader counts them as closed. To settle, the owner creates an untracked `.owner` file, runs settle on main, and removes it again, or switches this checkout to owner mode.

### [ ] [needs-user-call] The kit's pre-approved command list was left out
- category: tooling
- context: the kit's `.claude/settings.json` has three parts: an allow list (about 60 commands Claude Code may run without asking, for unattended loops), a deny list, and the guard and steer hooks. The claim system (`scripts/claims.mjs`) will not run under Claude Code without the guard hook.
- default taken: the deny list and the hooks are installed; the allow list is not, so Claude Code still asks before each command. Copy the `allow` block from `../nexus/templates/claude/settings.json` when unattended runs are wanted.

### [ ] [needs-user-call] `.env.example` was copied but not adapted or committed
- category: tooling
- context: this session is not allowed to read or edit `.env*` files, and `.gitignore` ignores `.env.*`. The file is on disk with its placeholders unswept.
- default taken: left alone. The only secret the kit names is `GH_TOKEN` (`nexus.secrets.json`).

### [ ] [needs-user-call] Tooling picks made without an ADR
- category: tooling
- context: `ROADMAP.md` phase 5 planned ADRs for language and tooling. Python is the owner's choice; uv, pytest, ruff and mypy were picked at adoption (`plan/01-bootstrap.md`).
- default taken: recorded in `plan/bearings.md` as stack pins. Say so if any should change before chunk 01.1.

### [ ] [needs-user-call] ADR-0002 to ADR-0005 are still Proposed
- category: product
- context: only the owner sets an ADR to Accepted. The spec and plan cite 0002 (goal), 0003 (Anthropic shares), 0004 (Alpaca practice account) and 0005 (nexus adopted) as proposed.
- default taken: built on as written. A rejected ADR means a spec edit.

### [ ] [needs-user-call] Branch rules on GitHub are not set
- category: tooling
- context: the pre-push hook refuses a push to main from this checkout, but it is a leg trip, not a lock. A ruleset that requires pull requests needs a paid plan on a private repo.
- default taken: hook only. No GitHub settings were changed.

(no audit findings yet — run `/iterate audit` to populate)
