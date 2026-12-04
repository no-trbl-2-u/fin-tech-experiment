# Bearings: fintech

Stub from the pre-spec foundation batch (2026-12-04). Completed by the spine and surface batches, then by adoption.

- **Project:** fintech (repo `fin-tech-experiment`)
- **Surface:** none public. A local tool for one owner. A cockpit comes after version 1.
- **Stack:** not pinned yet (spine batch).
- **Data variant:** `none`. Local files or SQLite on the owner's PC, outside git.
- **Auth:** none. Single local user.
- **Hosting:** not pinned yet (surface batch).

## Hard rules

- Agents do not place, cancel or modify real orders, and do not move money.
- No credentials, API keys or account numbers in the repo, in logs or in chat.
- The risk governor refuses any order for the owner's Anthropic shares, in simulation and live.
- No test result counts unless its hypothesis and pass/fail numbers were written down before the run.
- Changes land as pull requests (contributor mode).
