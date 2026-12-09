# fix-24.25: sealing twice, or after a failure, never duplicates sealed rows

What changed:
- `engine/holdout.py`: new `append_sealed` writes `<source>,<row>` lines and skips any whole line already in the sealed file. `seal_file` uses it, then rewrites the tuning CSV through a temporary file and `os.replace` (the temporary file is removed on failure), so a failure between the two writes leaves the tuning file whole and a re-run finishes the move without a second copy (A47).
- `scripts/seal_holdout.py`: `seal_from_rev` uses `append_sealed`, so `--rev` run twice no longer doubles rows.

Why: finding S4-K (D35). Result: three new tests in `tests/test_holdout.py` (made-up files in `tmp_path`, never the real sealed file) fail on the base and pass; all of `tests/test_holdout.py` passes.
