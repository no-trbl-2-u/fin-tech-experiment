# fix-24.27: a wrong-case header and a bad start equity are refused with a clear message

What changed:
- `engine/data.py` (`load_bars_csv`): the header is compared as written (after trimming), not lower-cased. A header with the right names in another letter case is refused with "header names must be lower case"; other wrong headers keep "header must be exactly ..." (A50).
- `engine/metrics.py`: a curve whose first equity, a benchmark `capital`, or `after_tax_return`'s `start_equity` that is NaN, infinite, zero or negative is refused with a message naming the start equity (A51). Later bad points keep "bad equity point".

Why: findings S1-J, S1-K. Result: new tests in `tests/test_data.py` and `tests/test_metrics.py` fail on the base and pass; both files pass.
