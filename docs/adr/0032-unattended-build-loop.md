# ADR-0032: An unattended Claude build loop on GitHub Actions; it builds and opens pull requests, and never trades

- Status: Accepted (owner, 2026-12-04)
- Date: 2026-12-04
- Decided by: owner
- Supersedes: ADR-0020 point 5 ("No unattended AI and no API key"), for building only. The rest of ADR-0020 stands.

## Context

The owner, 2026-12-04: "once I put my claude oAuth key in the GH secrets, this can continuously build itself."

ADR-0020 point 5 says no unattended AI and no API key. Its "What would change this" names this case: "A wish for daily unattended AI (needs API billing and a new ADR)". The nexus kit (ADR-0031) has a cloud loop: a scheduled GitHub Actions job that runs Claude to build one chunk of `plan/` per tick.

Terms:

- **Unattended**: it runs on a schedule with no session open and nobody watching.
- **Tick**: one scheduled run. It picks one chunk, builds it, and stops.
- **Token**: the secret that lets the job use the owner's Claude subscription. It is stored in GitHub's secret store, which the repo's files and logs cannot read.

## Decision

1. An unattended Claude job may run on GitHub Actions to **build** this repo. Each tick builds at most one chunk from `plan/` and opens a pull request. It never pushes `main`.
2. A pull request from the job merges by itself once the `tests` check and the review check pass. One that carries the `plot` label waits for the owner to merge it by hand (ADR-0033). The owner, 2026-12-04: "I'd like these PRs to get merged once they're green."
3. The job **never trades**. It has no broker keys: no Alpaca secret is passed to it. It does not run the daily paper loop (ADR-0030); that stays inside sessions.
4. The job may not change, and its pull requests are refused if they touch:
   - `config/limits.yaml`, `config/paper_rules.yaml`, `config/candidates.yaml`;
   - `CHARTER.md` and `docs/adr/` (a new law is the owner's; the job may open a `[needs-user-call]` row);
   - the five existing workflows (`tests`, `paper-run`, `daily-sim`, `heartbeat`, `verify-data`) and `.claude/settings.json`;
   - the branches `paper-ledger`, `paper-config`, `daily-sim`.
5. The owner puts the token into GitHub in person. It is never typed in chat, a file or a log.
6. The owner can stop the job at any time by disabling its workflow or deleting the token.
7. The job may use up to 80% of the account's monthly GitHub Actions minutes. The owner, 2026-12-04: "80% of what I have. This is the only project that will be using them right now."

## Options considered

- Keep ADR-0020 as is: building happens only in sessions the owner opens. Safe, and slow.
- Unattended build loop, pull requests only (this ADR). The owner chose it on 2026-12-04, with pull requests merging when green.
- Unattended build loop that pushes `main` (the kit's owner mode). Faster; nothing reviews the change before it lands. Not proposed: ADR-0016 and ADR-0031 both want a pull request.
- Unattended daily paper loop as well. Not proposed here: it changes what trades on paper, and is a separate decision.

## Evidence

- `docs/adr/0020-plan-infrastructure-and-dashboard.md`: the rule this supersedes in part, and its stated trigger.
- `docs/adr/0031-adopt-nexus-methodology.md`: changes land as pull requests the owner merges.
- `docs/adr/0016-github-ledger-branch-and-protection.md`: `main` should need the `tests` check. On 2026-12-04 GitHub still answers "Branch not protected" (`plan/AUDIT.md`).
- The kit's playbook, `nexus/playbooks/cloud-loop-existing-actions.md` (kit v2.0.0). Not yet tried in this repo; its cost and reliability here are unmeasured.
- Weak point: no evidence yet on how many Actions minutes a tick uses in this repo. The repo is private, so every tick spends minutes from the account's monthly allowance, which the paper run and the daily simulation also use.

## Consequences

- Building continues while no session is open. The owner's work becomes merging `plot` pull requests, reading what merged, and running settle.
- More Actions minutes are used. A tick that finds nothing to do should cost almost none.
- A second kind of secret exists in the repo's settings. It gives access to the owner's Claude subscription, not to any money.
- The plan can stall unattended: chunks that need the owner's answer are skipped, and closes wait in `plan/pending/` until the owner settles.
- Build details are in `plan/09-cloud-build-loop.md`.

## What would change this

- A pull request from the job that touches a path in point 4, or any sign it reached a broker key.
- Actions minutes running short for the paper run or the daily simulation.
- The owner wanting the job to push `main`, or to run the daily paper loop (each needs a new ADR).
