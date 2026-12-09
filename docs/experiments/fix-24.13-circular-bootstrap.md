# Fix 24.13: circular block bootstraps, bad Monte Carlo setting refused at load

What changed (plan/24, D28, findings S3-B and S3-G):

- `engine/montecarlo.py` `replay` and `engine/metrics.py` `basket_intervals` now draw circular blocks: a block starts on any day and wraps to the first. Before, a start was drawn from `0..L-block`, so the first and last returns were drawn far less often than the middle ones (about 1 in 232 of block starts for the very first return of a 252-day curve against 21 in 232 for a middle one).
- `engine/grid.py` `load_spec` refuses a `montecarlo` block with `n` outside 1..20000 or `block` < 1 (the replay refuses these anyway, after the grid has run).

Why: an edge day (a crash or a spike) was under-counted in the redraws, which biased the beat rate, the gate-pass rate and the loss-basket intervals.

Effect on past numbers: every stored `montecarlo` block and every `intervals` figure was drawn with the old rule, so a re-run with the same seed gives different numbers. Stored result files are not rewritten (spec 18's rule) and no registered experiment was re-run. A re-run is a new experiment.

Result: tests `test_a25_*` (tests/test_montecarlo.py), `test_a26_*` (tests/test_loss_basket.py) and `test_a27_*` (tests/test_grid.py) fail on the old code and pass now.
