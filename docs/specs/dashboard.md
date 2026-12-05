# Spec: the check-in dashboard builder

Code: `scripts/build_dashboard.py`, `scripts/export_curves.py`. Template: `docs/checkins/template/dashboard.html`. Status: draft. Plan: `plan/07-dashboard-in-repo.md` (chunk 07.1, acceptance A1). ADR-0022 (cockpit stage 2: "a static page in the repo later"), ADR-0025 (return before and after tax).

## What it does

One command fills the template from registered grid results and writes one check-in's dashboard twice:

- the check-in page and its curves file, in `docs/checkins/`. The page loads the curves file with `fetch`, so it needs a server. Published, it is the check-in's artifact.
- the static page, `docs/dashboard/index.html`. The same page with the curves inside its data. It is one file and opens from disk by double-click, with no server.

It reads `results/grid-<EXP>.json` and the status line of `docs/experiments/<EXP>-*.md`. It places no order, calls no broker and uses no network.

## Contract

    python3 scripts/build_dashboard.py --checkin N --date YYYY-MM-DD [flags] RUN [RUN ...]

A `RUN` is `EXP:SPEC`: an experiment number and the path of its registered grid spec, such as `0006:docs/checkins/2026-12-04d-grid.yaml`. With `--curves-from`, `EXP` alone is enough and a spec, if given, is not read.

| Flag | Default | Meaning |
|---|---|---|
| `--checkin N` | required | The check-in's number. In the title and the file names. |
| `--date YYYY-MM-DD` | required | The check-in's date. In the file names. |
| `--headline TEXT` | the rule-based headline | Replaces the headline that `headline()` derives from the rows. |
| `--out-dir DIR` | `docs/checkins` | Where the check-in page and the curves file go. It must exist. |
| `--results-dir DIR` | `results` | Where `grid-<EXP>.json` is read from. |
| `--experiments-dir DIR` | `docs/experiments` | Where each run's status is read from. |
| `--static-out PATH` | `docs/dashboard/index.html` | Where the static page goes. Its folder is created. |
| `--no-static` | off | Do not write the static page. It wins over `--static-out`. |
| `--curves-from FILE` | none | Take the curves from a stored curves file. No grid is re-run. |

The first six flags and the positional runs are as they were before chunk 07.1. A command line written before it works unchanged, and now also writes the static page.

Stdout, exit 0:

    wrote <check-in page>
    wrote <curves file>
    wrote <static page>          (not with --no-static)
    headline: <the headline used>

Refusal: exit 1, one line starting `REFUSED:` on stderr, and no file is written. Causes: a re-run that differs from the stored result (`CurveMismatch`), a missing results file, a template without each slot exactly once, no rows, a run without a spec when `--curves-from` is not given, a curves file that is missing, is not JSON, is not a list of `{exp, combo, curve}`, or holds a curve of a run that was not named.

## Outputs

| File | What |
|---|---|
| `<out-dir>/<date>-checkin<N>-dashboard.html` | The check-in page. Its data names the curves file (`curves`) and the page fetches it. |
| `<out-dir>/<date>-checkin<N>-curves.json` | One `{exp, combo, curve}` per cost-1x combination; `curve` is weekly. |
| `docs/dashboard/index.html` | The static page: the newest check-in built. Each build overwrites it. |

All three are UTF-8 with unix line ends on every OS. The same inputs give the same bytes.

## Where the curves come from

- Without `--curves-from`: `export_curves.export` re-runs every cost-1x combination of each run's grid and checks total return and max drawdown against the stored result. This reads the bar files the spec names. It adds no tuning attempts.
- With `--curves-from FILE`: the curves are the content of `FILE`, a curves file written by an earlier build. No grid is re-run and no bar file is read. The curves are not checked against the stored results again; the builder only checks the file's shape and that every curve belongs to a run named on the command line. The curves file written to `--out-dir` has the same content as `FILE`.

A chunk or a test that must not read bar files builds with `--curves-from`. To rebuild the static page for a check-in whose files are tracked, point `--out-dir` at a temporary folder so the tracked pair is not rewritten:

    python3 scripts/build_dashboard.py --checkin 2 --date 2026-12-04 --out-dir <tmp> \
        --curves-from docs/checkins/2026-12-04-checkin2-curves.json 0006 0008 0010 0012 0013

## The template

`docs/checkins/template/dashboard.html` is the only source of layout. It has five slots, each exactly once (`SLOTS`): `__TITLE__`, `__HEADLINE__`, `__LEAD__`, `__FOOTER__`, `__DATA__`. The four text slots are HTML-escaped. `__DATA__` is the page's data object, on the script's one `const D=...;` line:

| Key | What |
|---|---|
| `rows` | One row per result of every run, every cost multiplier. |
| `tax` | The tax rate the dial starts at. |
| `curves` | The curves file's name, for the check-in page to fetch. |
| `sel` | The setting selected when the page opens. |
| `curvesData` | Static page only: the curves themselves, equal to the curves file's content. |

The data is JSON with `<`, `>` and `&` written as JSON escapes, so no text in a result or a curves file can end the script block. A parser reads the same values back.

The template uses `D.curvesData` when it is there and otherwise fetches `D.curves`.

## How the two pages differ

Only in the data line: the static page has `curvesData`, the check-in page does not. Every other byte is the same, because both are one fill of the template. The static page keeps the `curves` key and the fetch in its script, but the fetch is the branch that does not run.

The font link to `fonts.googleapis.com` is in both pages. It is the only outside reference. Opened without a network, the browser falls back to a system font and the page still works.

A check-in page built before chunk 07.1 lacks the template's `curvesData` line. It still works as it did. It is not rewritten until that check-in is built again.

## Not covered

- Hosting. The static page is opened from the repo; nothing is deployed (plan 07, open question).
- Publishing the artifact: the `checkin-dashboard` skill does that.
- The check that the static page shows what the artifact page shows (plan 07, chunk 07.2).

## Tests

`tests/test_build_dashboard.py`: the template's slots, `headline()`, `label()`, and `build()` and `main()` on made-up results, experiments and curves in a temporary folder. No test re-runs a grid, reads a bar file or uses the network.
