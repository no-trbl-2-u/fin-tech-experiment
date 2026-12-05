---
date: 2026-12-05
---

## Edit plan/README.md
~~~ old
| 14 | The simulator tells the truth about costs | [14-cost-true-simulator.md](14-cost-true-simulator.md) | planned | 1 left |
~~~
~~~ new
| 14 | The simulator tells the truth about costs | [14-cost-true-simulator.md](14-cost-true-simulator.md) | planned | 1 left |
| 17 | What the first real runs showed | [17-after-the-first-real-runs.md](17-after-the-first-real-runs.md) | planned | 5 left |
~~~

## Edit plan/10-review-and-auto-merge.md
~~~ old
- Pull requests from the daily loop's branches do not exist:
  it pushes branches, not pull requests. Nothing changes there.
~~~
~~~ new
- Two kinds of pull request exist that did not when this was
  written (seen 2026-12-05): the daily loop's `idea/<date>`,
  which changes `plan/CANDIDATES.md` only and is never merged
  by a loop, and the cloud build loop's `nexus/<run id>`,
  opened by `github-actions`. The reviewer treats both like
  any other.
~~~

## Edit plan/10-review-and-auto-merge.md
~~~ old
  - Adding the required check and creating the scheduled task
    are done in a session with the owner present.
~~~
~~~ new
  - Adding the required check and creating the scheduled task
    are done in a session with the owner present.
  - Learned from the cloud tick of 2026-12-05: with no GitHub
    App, `tests` does not start on a `nexus/<run id>` pull
    request until it is closed and reopened, so once
    `claude-review` is required such a pull request waits on
    two checks that do not start by themselves. Say so in the
    operator notes, or set the App up first.
  - Until then the lead merges by hand on `tests` alone, as
    it did for every pull request so far.
~~~

## Edit plan/14-cost-true-simulator.md
~~~ old
  - waits on the owner: the tax rate in `config/tax.yaml`.
    The owner creates the file; no chunk writes the rate.
~~~
~~~ new
  - waits on the owner: the tax rate in `config/tax.yaml`.
    The owner creates the file; no chunk writes the rate.
  - `config/tax.yaml` is not in `.gitignore` (seen
    2026-12-05): whether the rate is committed is the owner's
    choice when creating the file. The chunk does not decide
    it and never prints the rate.
~~~

