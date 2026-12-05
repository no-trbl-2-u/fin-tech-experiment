---
date: 2026-12-05
---

## Add plan/09-cloud-build-loop.md
~~~ acceptance
- **A?gitignore** `.env.example` is not ignored by git, and a
  local fetch or forward simulation leaves no untracked file
  under `data/forward/` or `results/forward/`, shown by a test.
~~~
~~~ chunks
- [ ] **09.?gitignore** Local simulation output is ignored, `.env.example` is not · S · closes A?gitignore · needs —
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
~~~
