---
date: 2026-12-17
---

## Notes
- 44.6 is open. Its script is built and tested (`scripts/spread_cost_sample.py`, `tests/test_spread_cost_sample.py`): `--read` in market hours on three market days, then `--summarise`. No reading exists yet and `config/options.yaml` is unchanged. The fixed set is 12 spreads an ETF (four kinds, widths 1, 2 and 5 dollars, the Friday nearest 30 days); the summary prints medians and 75th percentiles, and which to use is for the chunk's close. The stock quote read is not yet run against the real feed.
- 43.17 is open: the first reading in market hours also shows whether 60 seconds is the right quote-age limit.
