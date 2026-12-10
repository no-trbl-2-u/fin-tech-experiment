---
date: 2026-12-10
---

## Add plan/29-intraday-orb-test.md
~~~ acceptance
- **A?hd-close** On a 1:00 pm close day the intake keeps only bars
  that start before that day's close (09:30 to 12:55), read from
  `engine/intraday/clock.py`; a later bar is dropped at fetch and
  counted in the meta notes, and a load fails on one. A test per
  known early-close day in the window (2024-07-03, 2024-11-29,
  2024-12-24).
- **A?hd-refuse** `scripts/intraday_universe.py` refuses a second
  draw and an `--out` outside `results/intraday/` before it reads a
  key or builds a client; a CLI test with a client factory that
  fails if called proves it. The intake's symbol check refuses
  `"SPY\n"` (full match).
- **A?hd-dup** A ticker listed twice with different statuses gives
  the same universe file whatever the order of Alpaca's list; the
  rule that picks the kept row is stated in the file's rule text.
- **A?hd-gap** Stage 2 of the scan drops a name whose gap from the
  09:30 bar's open is zero or below, counts it, and does not refill
  the slot. The relative-volume denominator is written down as a
  decision (the daily mean over 78, or the mean of the prior 5-minute
  bars), and a test pins the one chosen.
- **A?hd-exit** A bar that opens at or above the target fills at
  the target even when its low reaches the stop; a bar that opens
  below the stop fills at its open; only a bar that opens between
  the two applies "stop first". A test per case, and the two
  look-ahead tests change every bar from the cutoff on and assert
  the fixture differs there.
~~~
~~~ chunks
- [ ] **29.?hd-data** The intake drops bars after an early close, the universe CLI refuses before any key, and a duplicate ticker is order-free · M · closes A?hd-close, A?hd-refuse, A?hd-dup · needs 29.1, 29.2, 29.3
  - Review findings on PR 182 (M1, L3) and PR 184 (M1, M2).
  - `engine/intraday/intake.py`, `engine/intraday/universe.py`,
    `scripts/intraday_universe.py`, `tests/test_intraday_intake.py`,
    `tests/test_intraday_universe.py`, `docs/specs/intraday-orb.md`.
  - Fails first: a 2024-11-29 fetch with a 13:05 bar keeps it; a
    refusal test whose client factory raises; the same 12 assets in
    two orders with a reused ticker give two different hashes.
- [ ] **29.?hd-sim** The scan drops a gap-down at 09:30 and the replay fills an open above the target at the target · M · closes A?hd-gap, A?hd-exit · needs 29.4, 29.5
  - Review findings on PR 186 (M1, M2) and PR 187 (M1, M2).
  - `engine/intraday/scan.py`, `engine/intraday/sim.py`,
    `tests/test_intraday_scan.py`, `tests/test_intraday_sim.py`,
    `docs/specs/intraday-orb.md`.
  - Fails first: a name with a positive daily gap and a 09:30 open
    below the prior close is picked; a bar opening above the target
    with a low under the stop returns `stop`.
~~~

## Edit plan/29-intraday-orb-test.md
~~~ old
· closes A16, A17 · needs 29.4, 29.9
~~~
~~~ new
· closes A16, A17 · needs 29.4, 29.9, 29.?hd-data, 29.?hd-sim
~~~

## Edit plan/README.md
~~~ old
- **25.3** · scripts audit P4-A: pin and measure the fixed $2,000 paper sizing (no behaviour change)
~~~
~~~ new
- **25.3** · scripts audit P4-A: pin and measure the fixed $2,000 paper sizing (no behaviour change)
- **29.?hd-data** · intraday review mediums: early-close bars, refusals before keys, duplicate tickers (before 29.10)
- **29.?hd-sim** · intraday review mediums: stage-2 gap-down, exit order on an open above the target (before 29.10)
~~~

## Decisions
- **D?hd-exit-order** · 2026-12-10 · (proposed) A bar's open is checked before its range: an open below the stop fills at the open, an open at or above the target fills at the target, and "stop first" applies only when the open is between the two. *Why:* the open happens first in time, A9 names both open cases, and the 29.5 code applied stop-first to an open above the target, a fill the market could not give. *Would change it:* the owner reading A9's "stop first" as covering every bar.

## Edit plan/AUDIT.md
~~~ old
- default taken: buys on or after expiry and fills at 0 or less refused; marks and settlement unchanged; the bars check is a pure function for the future option runner.
~~~
~~~ new
- default taken: buys on or after expiry and fills at 0 or less refused; marks and settlement unchanged; the bars check is a pure function for the future option runner.

### [ ] [needs-user-call] D?hd-exit-order: a bar opening above the target fills at the target, not at the stop (29)
- category: engineering
- context: plan spec 29 A9 ("stop first when one bar holds both"; "a bar opening above the target fills at the target"); PR 187 review M1; chunk 29.?hd-sim.
- options: (a) open first, then stop-first inside the bar; (b) stop first on every bar that reaches both, as 29.5 does today.
- default taken: (a). Confidence 75: the open is the first price of the bar, and (b) records a loss the market could not have given.
~~~
