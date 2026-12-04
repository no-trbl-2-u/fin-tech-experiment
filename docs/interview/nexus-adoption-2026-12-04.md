# Nexus adoption questions (2026-12-04)

Asked through the question dialog. Answers are the owner's, as given. Not one of the roadmap's interview rounds. The summary has not been played back to the owner yet: it is in the adoption pull request for correction.

## First attempt (abandoned)

Claude ran the first attempt on a local `main` that was 76 commits behind GitHub and told the owner the repo had "no spec.md and no charter yet". That was false. The result (pull request #14) was closed unmerged. Answers from that attempt that depended on the false premise are not relied on: the pitch path, version 1 scope, data store, language, tuning rule and run location. The engine, ADR-0014, ADR-0015 and ADR-0030 already settle them.

Answers from the first attempt that did not depend on it, and are kept:

| # | Question | Answer |
|---|---|---|
| 1 | Should nexus changes land as pull requests or as direct pushes to main? | Pull requests. (Claude's favourite. Also offered: direct to main; not sure yet.) |
| 2 | Should the nexus plan live inside this repo, or in a separate sibling repo? | Inside this repo. (Claude's favourite. Also offered: separate plan repo; not sure yet.) |
| 3 | What short name should nexus use for the project? | fintech. (Claude's favourite. Also offered: finlab; not sure yet.) |

The owner's description of the product, given in that attempt and consistent with ADR-0030: "I would like agent-driven trading run inside a simulator on at least a daily basis to generate data that gets used to recursively tune the agent's trading ability ultimately resulting in a project that autonomously trades on my behalf".

## Redo, on current main

The owner was told what the first attempt got wrong and answered "Yes, redo it".

| # | Question | Answer |
|---|---|---|
| 4 | Should nexus's guard hook, which blocks commits not titled 'verb: subject', be installed? | Leave it out. (Claude's favourite. Also offered: install it and switch commit style; not sure yet.) |
| 5 | Once nexus's plan/ folder is the build queue, what should happen to PLAN.md? | Retire it into plan/. (Offered: keep as status record [Claude's favourite]; retire it into plan/; not sure yet.) |
| 6 | When no charter section or accepted ADR covers an engineering question, what should a nexus agent do? | Decide, log, queue for review. (Claude's favourite. Also offered: stop and ask every time; not sure yet.) |

## Assumed by Claude, not yet confirmed

- The charter, accepted ADRs and `docs/specs/` keep their rank above the nexus plan and rule book.
- The daily loop owns the paper rules; nexus build chunks never touch them, the limits file, the workflows or the holdout.
- `.claude/settings.json` is left exactly as the owner set it.
- Only the pre-push git hook is armed on this PC, not pre-commit.
- The order of the seven specs in `plan/README.md`.

## Outcome

- Proposed: ADR-0031.
- Written: `spec.md`, `agents.md`, `plan/`. `PLAN.md` moved to `plan/CURRENT-STATE.md`.
- Open: the `[needs-user-call]` rows in `plan/AUDIT.md`.
