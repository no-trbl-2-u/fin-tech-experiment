# 01 — Bootstrap

> fintech installs and tests on the owner's PC with one command
> each, and its verify gate is green.

Agent-facing spec. Every judgment call is made below; a build
that meets a new one decides it and records it in the commit
body. This is the first spec, so there is no shipped sibling to
copy from.

## Why

There is no code yet (checked 2026-12-04: the repo holds docs,
research and the nexus kit only). Every later spec assumes a
Python project that installs, lints, type-checks and tests, so
this one makes that true first.

## Design

- **Stack pins.** Python 3.12 or newer (3.14 is on the owner's
  PC). `uv` for the environment and lockfile. `pytest` for
  tests, `ruff` for lint and format, `mypy` (strict) for types.
  Look up each tool's current docs before writing its config,
  pin the versions that are stable at build time, and record
  them in the commit body.
- **Outputs.** `pyproject.toml`, `uv.lock`, `src/fintech/`
  (package, `__init__.py` with `__version__`, `__main__.py`),
  `tests/` with a smoke test, tool config inside
  `pyproject.toml`, a "Run it" section in `README.md`.
- **Layout.** `src/` layout. One package, `fintech`. Later specs
  add one sub-package each (`fintech.log`, `fintech.governor`,
  `fintech.broker`, `fintech.data`, `fintech.strategies`).
- **Runtime data.** Everything the system writes at run time
  goes under `var/` at the repo root, or under `FINTECH_DATA_DIR`
  when that is set. `var/` is gitignored.
- **Verify gate.** `pnpm verify` runs, in order: `node
  scripts/plan-check.mjs --since HEAD`, `uv run ruff check .`,
  `uv run ruff format --check .`, `uv run mypy src`, `uv run
  pytest`. Each leg is a `package.json` script. The gate exists
  today with the plan-check leg only; 01.2 adds the rest.
- **Deploy gate.** Nothing is deployed. `pnpm deploy:check`
  runs with `DEPLOY_PROVIDER=none` and exits 0 with a note.
- **No network in tests.** No test calls a broker, a data
  vendor or a model.

Decisions made upfront (do not ask):

- No CI workflow in this spec. GitHub Actions minutes on the
  private repo are a budget; the gate runs locally as the
  pre-commit hook.
- No broker SDK is installed here. `alpaca-py` arrives with the
  spec that first needs it.
- The CLI is `python -m fintech`; a console script named
  `fintech` points at the same entry.

## Contracts

- `python -m fintech --version` prints `fintech <version>` and
  exits 0.
- `package.json` scripts: `verify`, `plan:check`, `lint`,
  `format:check`, `typecheck`, `test:run`, `deploy:check`.

## Acceptance

- **A1** `uv sync` builds the environment from the lockfile and
  `uv run pytest` passes a smoke test that imports `fintech`.
- **A2** `pnpm verify` runs plan-check, ruff check, ruff format
  check, mypy and pytest in that order and is green.
- **A3** `python -m fintech --version` meets its contract, and
  `README.md` says how to install, test and run.

## Open questions

(None.)

## Chunks
Measure: 3 open · 0 closed · next A4

- [ ] **01.1** Python project init with a passing smoke test ·
  M · closes A1 · needs —
- [ ] **01.2** The verify gate, all five legs green · S ·
  closes A2 · needs 01.1
- [ ] **01.3** CLI entry point and the README's "Run it"
  section · S · closes A3 · needs 01.2
