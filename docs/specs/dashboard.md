# Spec: the check-in dashboard builder

Code: `scripts/build_dashboard.py`, `scripts/export_curves.py`. Template: `docs/checkins/template/dashboard.html`. Status: draft. Plan: spec 07 (complete; `plan/bearings.md`) (chunks 07.1 and 07.2, acceptance A1 and A2). ADR-0022 (cockpit stage 2: "a static page in the repo later"), ADR-0025 (return before and after tax).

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

Refusal: exit 1, one line starting `REFUSED:` on stderr, and no file is written. Causes: a row that ends after 2024-12-02 (`engine.holdout.TUNING_END`; the message names the experiment and the date), a re-run that differs from the stored result (`CurveMismatch`), a missing results file, a template without each slot exactly once, no rows, a run without a spec when `--curves-from` is not given, a curves file that is missing, is not JSON, is not a list of `{exp, combo, curve}`, or holds a curve of a run that was not named.

## Outputs

| File | What |
|---|---|
| `<out-dir>/<date>-checkin<N>-dashboard.html` | The check-in page. Its data names the curves file (`curves`) and the page fetches it. |
| `<out-dir>/<date>-checkin<N>-curves.json` | One `{exp, combo, curve}` per cost-1x combination; `curve` is weekly. |
| `docs/dashboard/index.html` | The static page: the newest check-in built. Each build overwrites it. |

All three are UTF-8 with unix line ends on every OS. The same inputs give the same bytes.

## Where the curves come from

- Without `--curves-from`: `export_curves.export` re-runs every cost-1x combination of each run's grid and checks total return and max drawdown against the stored result. This reads the bar files the spec names. It adds no tuning attempts. It stops, naming the combination, when a re-run combination has no stored match (for example a stored grid with no cost dial) or a stored cost-1x result gets no curve; nothing is written then, and an empty list is never written as "all match" (26.14, A35). The success line gives the matched count: `wrote <file>: N curves, N matched stored results`. Test: `tests/test_export_curves.py`.
- With `--curves-from FILE`: the curves are the content of `FILE`, a curves file written by an earlier build. No grid is re-run and no bar file is read. The curves are not checked against the stored results again; the builder only checks the file's shape and that every curve belongs to a run named on the command line. The curves file written to `--out-dir` has the same content as `FILE`.

A chunk or a test that must not read bar files builds with `--curves-from`. To rebuild the static page for a check-in whose files are tracked, point `--out-dir` at a temporary folder so the tracked pair is not rewritten:

    python3 scripts/build_dashboard.py --checkin 2 --date 2026-12-04 --out-dir <tmp> \
        --curves-from docs/checkins/2026-12-04-checkin2-curves.json 0006 0008 0010 0012 0013

## The template

`docs/checkins/template/dashboard.html` is the only source of layout. It has five slots, each exactly once (`SLOTS`): `__TITLE__`, `__HEADLINE__`, `__LEAD__`, `__FOOTER__`, `__DATA__`. The four text slots are HTML-escaped. `__DATA__` is the page's data object, on the script's one `const D=...;` line:

| Key | What |
|---|---|
| `rows` | One row per setting (`k`) and cost multiplier across the runs; where two runs hold the same setting and cost, the last run named wins. |
| `tax` | The tax rate the dial starts at. |
| `curves` | The curves file's name, for the check-in page to fetch. |
| `sel` | The setting selected when the page opens. |
| `curvesData` | Static page only: the curves themselves, equal to the curves file's content. |

### What a row is (chunk 26.1, D75, D76)

A row is one result: its whole setting and one cost multiplier. Its fields beyond the figures:

- `k`: the key, the canonical text of the combination without `cost_multiplier` (keys sorted, no spaces, a whole-number float written as an integer). Two results that differ in `vol_target`, a `tsmom` or `regime` rule or a limit dial have two keys. The page finds a row's curve by the same key, computed from the curve's `combo`, the run (`exp`) and cost 1x. A curves file is not rewritten.
- `s`: the rule code the knobs use. A plain rule keeps its old code (`bh`, `m6`, `w26`); `t12` is a tsmom rule, `r<tags>` a regime rule, and any other dial follows after `~` (`bh~vt0.15`). `sl` is its short button text, `ln` its leaf name in the leaderboard and `ll` its long text in a label.
- `rp`: the profit that is taxed: the result's `realised_pnl` plus its `cash_interest` (none when the grid had no cash rate). The page's after-tax return, `(ee - tax * max(0, rp)) / se - 1`, and `build_dashboard.after_tax` (`engine.metrics.after_tax_return` on the same figures) equal the grid's own `after_tax_total_return` at the same rate (chunk 26.8, D77). Reported only (ADR-0025).
- `ddr`: the drop ratio, or `null` when the grid had none (SPY never fell). The row is built and does not pass (`passes()` and the page's pass mark are false unless the stored `gate_pass` says otherwise, and the grid fails such a row); the page's "Worst drop" card says "no figure for the drop ratio" and the row's drop is left out of the "what mattered most" medians.
- The status of a run is the word after `status:` in a `- status:` line of its experiment note, in any letter case and with `*` or `_` marks or backticks around the label or the word (`- **Status:** counts`); no such line reads `unknown`. The word is lower-cased.
- `gp`: the result's stored `gate_pass`, or `null` when it has none. The page's pass mark and `passes()` are `gp` when it is not `null`; only a row without one is read under the formula. A ratio the page rounds cannot flip a pass mark.

`label(row)` is `<symbol> with <ll>` and `, <out> when out` for a bond: a vol-target hold is not "buy and hold", a tsmom rule is not "the monthly N rule", a regime rule lists its tags, a dial is named with its value.

The data is JSON with `<`, `>` and `&` written as JSON escapes, so no text in a result or a curves file can end the script block. A parser reads the same values back.

The template uses `D.curvesData` when it is there and otherwise fetches `D.curves`.

## How the two pages differ

Only in the data line: the static page has `curvesData`, the check-in page does not. Every other byte is the same, because both are one fill of the template. The static page keeps the `curves` key and the fetch in its script, but the fetch is the branch that does not run.

The font link to `fonts.googleapis.com` is in both pages. It is the only outside reference. Opened without a network, the browser falls back to a system font and the page still works.

A check-in page built before chunk 07.1 lacks the template's `curvesData` line. It still works as it did. It is not rewritten until that check-in is built again.

## How to check that the two pages match

The static page must show what the check-in's artifact page shows, before and after tax (plan 07, acceptance A2). The artifact is the tracked check-in page, published.

By test, on the tracked files only:

    uv run --no-project --python 3.14 --with-requirements requirements-dev.txt python -m pytest -q tests/test_build_dashboard.py

The test finds the check-in from the static page's own `curves` key, then reads three files: `docs/dashboard/index.html`, that check-in's page and that check-in's curves file. It passes only if:

- the two data objects are equal apart from `curvesData`: every row, the tax rate, the selected setting, the curves file's name;
- `curvesData` equals the curves file's content;
- the title, headline, lead and footer are the same text;
- every other line is the same, markup, style and script, apart from the one known template line (a page built before chunk 07.1 lacks the `if(D.curvesData)CURVES=D.curvesData;else ` prefix);
- both pages carry the same tax dial and the same `se`, `ee`, `rp`, `ret` and `bret` on every row.

Rows from a grid run since chunk 18.3 also carry the loss basket (`docs/specs/grid.md`, "Loss basket"); the template shows it as a "Bad-day loss" card and leaves the card out for older rows.

The page works out every number it shows in its script, from its data. Return before tax is `ret`. Return after tax is `(ee - tax * max(0, rp)) / se - 1`, with `tax` starting at the data's rate. The same script on the same data gives the same numbers, so the test compares the script and the data and does not need a browser. It runs no grid, reads no bar file and uses no network.

A second test changes copies of the three files in a temporary folder, one value at a time, and checks that each change is reported. This is what happens when one page is built again and the other is not.

If the test fails, it lists each difference. Build both pages again from the same inputs (see "Where the curves come from"). Do not edit a page by hand.

By eye, which only a person can do:

1. Open `docs/dashboard/index.html` from disk by double-click. Open the check-in's artifact beside it.
2. Compare the headline, the lead and the footer.
3. With the same setting selected in both, compare the three numbers: Return, Worst drop, After tax.
4. Move the tax dial to the same rate in both and compare After tax again.
5. Check that the history curves draw in both, at a wide window and at a phone's width.

What the test cannot see: whether a browser draws the page correctly (the curves, the figures, the layout at a width, the font), whether the console is clean, and whether the published artifact is the tracked check-in page. The test compares the tracked file, not what was published; if the artifact was published from another build, only step 1 finds it.

## Not covered

- Hosting. The static page is opened from the repo; nothing is deployed (plan 07, open question).
- Publishing the artifact: the `checkin-dashboard` skill does that.
- Whether a browser draws the page correctly. No test opens a browser; see the steps by eye above.

## Tests

`tests/test_build_dashboard.py`: the template's slots, `headline()`, `label()`, row keys, labels and pass marks (A1 to A3 of spec 26), the key the page's JavaScript computes for a curve (run with `node`, skipped if it is missing), and `build()` and `main()` on made-up results, experiments and curves in a temporary folder; and the tracked static page against the tracked check-in page and curves file (above). No test re-runs a grid, reads a bar file or uses the network.
