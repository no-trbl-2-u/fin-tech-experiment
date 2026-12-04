# 05 — Data layer with a clock gate

> A strategy at simulated 10:00 can read only data that was
> known before 10:00.

## Why

`ROADMAP.md` build step 4. A backtest that can see the future
produces results that mean nothing. Nothing exists today
(checked 2026-12-04).

## Design

- **Package:** `src/fintech/data/`.
- **Every row has a known-at time.** A row without one cannot
  be loaded.
- **One door.** Strategies and the broker read through a
  `Clock`-bound reader. There is no API that returns data
  without a clock.
- **Storage.** Local files under `var/data/`, outside git.
- **Sources.** A loader interface. The first loader reads
  daily bars from local files; a vendor loader is added when a
  vendor is chosen.

## Contracts

- `Reader(clock).bars(symbol, start, end)` and its row shape.
- The on-disk layout under `var/data/`.

## Acceptance

- **A1** A read at simulated time T returns only rows with
  known-at earlier than T.
- **A2** A property test over random symbols and times finds no
  read that returns a row from the future.
- **A3** Daily bars load from local files, and a row with no
  known-at time is rejected at load.

## Open questions

- Which data vendor, and whether its history carries a
  trustworthy known-at time (`ROADMAP.md` phase 5 tooling).

## Chunks
Measure: 3 open · 0 closed · next A4

Not chunked yet.
