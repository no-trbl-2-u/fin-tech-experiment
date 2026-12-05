# 07 — The check-in dashboard as a page in the repo

> The check-in dashboard is also built as a static page kept in
> the repo.

## Why

`plan/CURRENT-STATE.md` item C: the dashboard exists as a
Claude artifact per check-in, and "Stage 2 (static page in the
repo)" is listed as later (ADR-0022, cockpit stage 2).
`scripts/build_dashboard.py` and a template already exist
(checked 2026-12-04).

Checked 2026-12-04 against the code, before chunking. More is
built than the paragraph above says:

- Built: `scripts/build_dashboard.py` already writes an HTML
  page and a curves file per check-in into `docs/checkins/`
  (`<date>-checkin<N>-dashboard.html`,
  `<date>-checkin<N>-curves.json`), from
  `docs/checkins/template/dashboard.html`. Check-in 2's pair
  is tracked. The artifact is that same HTML file, published.
- Built: the template shows return before tax and after tax,
  with the tax dial (ADR-0025).
- Missing, 1: the page does not open from the repo. It loads
  its curves with `fetch(D.curves)`, which a browser refuses
  for a file opened from disk, so the `checkin-dashboard`
  skill serves the folder to look at it.
- Missing, 2: there is no fixed place to find the newest
  page. Each check-in has its own file name.
- Missing, 3: there is no `docs/specs/` file for the
  dashboard builder, though `plan/bearings.md` says each
  runner's flags are in one.
- A build re-runs every cost-1x combination through
  `scripts/export_curves.py`, which reads the bar files. The
  grid drops the holdout bars before any strategy sees them,
  but a build chunk must not read those files at all, so it
  needs a way to build from a stored curves file.
- `tests/test_build_dashboard.py` covers the template's slots,
  `headline()` and `label()`. Nothing tests `build()` or
  `main()`.

## Design

- Read ADR-0022 and `docs/checkins/README.md` before chunking;
  the page's content is whatever they already require.
  (Read 2026-12-04. ADR-0022 says only "a static page in the
  repo later". The README covers the grid spec and its
  output, not the page.)
- Built by `scripts/build_dashboard.py` from registered grid
  results. No server. No new dependency.
- The artifact dashboards and the `checkin-dashboard` and
  `daily-loop` skills keep working unchanged.

Decisions made upfront (do not ask):

- **Where.** One file, `docs/dashboard/index.html`,
  overwritten by each build. It is the newest check-in built.
- **Self-contained.** The curves are inside the page's data,
  so it opens by double-click with no server. The font link
  stays; without a network the browser falls back.
- **Same build, same content.** `build()` fills the template
  once and writes the page twice: the check-in page as today,
  and the static page with the curves added to its data under
  the key `curvesData`. Nothing else differs.
- **Template.** One change in
  `docs/checkins/template/dashboard.html`: use `D.curvesData`
  when it is there, otherwise `fetch(D.curves)` as now. The
  five slots do not change.
- **Flags added** to `scripts/build_dashboard.py`:
  - `--static-out PATH`, default `docs/dashboard/index.html`.
  - `--no-static`: do not write the static page.
  - `--curves-from FILE`: take the curves from a stored curves
    file and do not re-run any grid. With it, a run may be
    given as `EXP` alone.
  Existing flags, the two existing outputs and their names do
  not change. The command prints one more `wrote` line.
- **The skill files are not edited.** The `checkin-dashboard`
  skill's build command writes the static page by default, and
  its commit step already takes "anything changed". No chunk
  publishes an artifact.
- **Contract file.** `docs/specs/dashboard.md`, new: the
  command line, the outputs, where the static page is, how
  the two pages differ.
- **Files are read and written as UTF-8** in the lines these
  chunks touch.

## Contracts

- Where the page is written, and `build_dashboard.py`'s flags.
- `docs/checkins/template/dashboard.html`'s five slots
  (`SLOTS`).
- The `checkin-dashboard` skill's build command keeps working
  as written.

## Acceptance

- **A1** One command builds the static page from the latest
  registered results into a tracked location in the repo.
- **A2** The page shows what the artifact dashboard shows for
  the same check-in, including the pre-tax and after-tax
  columns.

## Open questions

- Whether the page should be served anywhere, or only opened
  from the repo. Default: only opened from the repo. Nothing
  is deployed today, and hosting is the owner's choice. Both
  chunks build to the default and neither waits on the
  answer.

## Chunks
Measure: 2 open · 0 closed · next A3

- [ ] **07.1** One build also writes a page that opens
  straight from the repo, at `docs/dashboard/index.html` · M ·
  closes A1 · needs —
  - Contract first: create `docs/specs/dashboard.md` (the
    existing flags as they are, the three new ones, the
    outputs, the static page's place).
  - `scripts/build_dashboard.py`: `--static-out`,
    `--no-static`, `--curves-from`; `build()` writes the
    static page as Design says. The template gets its one
    change.
  - Tests in `tests/test_build_dashboard.py` run `main()` in
    `tmp_path` with made-up `grid-<EXP>.json` files, made-up
    experiment files and a made-up curves file, through
    `--results-dir`, `--experiments-dir`, `--out-dir`,
    `--static-out` and `--curves-from`: the static page is
    written; `--no-static` writes none; the check-in page and
    curves file are written as before; the default of
    `--static-out` is `docs/dashboard/index.html`.
  - No test and no step of this chunk calls
    `export_curves.export` or reads a file under `data/`.
    Nothing loads the holdout window (2024-12-03 to
    2026-12-02). No network.
  - Commit the first real page: check-in 2, from the stored
    `docs/checkins/2026-12-04-checkin2-curves.json` with
    `--curves-from`, the runs being the `exp` values in that
    file, and `--out-dir` set to a temporary folder so the
    tracked check-in 2 files are not rewritten.
  - The five existing workflows, `.claude/settings.json`, the
    files under `.claude/skills/` and `config/` are not
    edited.
- [ ] **07.2** The page in the repo is shown to match the
  check-in's artifact page, before and after tax · S · closes
  A2 · needs 07.1
  - A test builds both pages from the same made-up inputs and
    reads the data object out of each: rows, tax rate,
    selected setting, title, headline, lead and footer are
    equal; the static page has `curvesData` equal to the
    curves file's content; the template still has its
    after-tax figure and number.
  - Compare the committed `docs/dashboard/index.html` with
    the tracked check-in 2 page the same way. If only the
    headline differs, the check-in was built with
    `--headline`: rebuild with that text. Report any other
    difference instead of hiding it.
  - Open the committed page once from disk, at 1280 and 390
    wide, if a browser tool is at hand and the PC has the
    free memory: no console error, the history curves draw.
    Say in the commit body whether this was done.
  - `docs/specs/dashboard.md` says how the two pages differ
    and how to check it.
  - Made-up data in tests; no network; nothing under `data/`
    is read; no artifact is published.
