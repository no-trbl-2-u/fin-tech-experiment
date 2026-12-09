# fix 24.11: bar checks in the fetch and the loader

What changed: `engine/fetch.py` refuses a bar whose high is below its low, drops rows outside the dates asked for and a bar whose session has not ended (saying so), and lists missing sessions and a late first bar as gaps in the meta file and on screen. `engine/data.py` (`validate_bars`, `load_bars_csv`) refuses high below low, naming the date and CSV line. `scripts/fetch_option_bars.py` still refuses a stock bar after 2024-12-02 (the fetch now trims it, so the script reads `FetchResult.outside`).

Why: audit findings S6-K, S1-G, S6-I (A20, A21, A22). No rule, limit or run changed.

Result: failing tests first (10 failed), then `tests/test_fetch.py`, `tests/test_data.py` pass. No stored bar file in `data/` has a high below its low, so no history is made unreadable (D19).
