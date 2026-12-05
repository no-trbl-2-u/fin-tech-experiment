# Spec: ledger

Code: `engine/ledger.py`. Status: draft. Written from the code and its tests on 2026-12-04 (spec 03 (complete; `plan/bearings.md`), chunks 03.1 and 03.2); it describes what the code does and decides nothing. The ledger is the append-only log of ADR-0008 (build order step 1). ADR-0016 keeps the paper run's ledger on the `paper-ledger` branch.

Words used here:

- **Ledger**: one JSON Lines file. Each line is one record.
- **Record**: a JSON object with six fields (below).
- **Canonical JSON**: the one way a record is turned into text, so that the same record always gives the same bytes.
- **Hash chain**: each record carries the hash of the record before it.
- **Head record** (or **sidecar**): a small file beside the ledger that holds the last record's `seq` and hash.

The line format and the hash chain are a contract (spec 03 (complete; `plan/bearings.md`), Contracts). A change to either is the owner's call.

## The ledger file

### A record

| Field | Value |
|---|---|
| `seq` | Whole number. The first record is 1; each next record is one more. |
| `ts_utc` | When `append` ran: `datetime.now(timezone.utc).isoformat()`, for example `2020-01-02T03:04:05.678901+00:00`. |
| `kind` | One of `KINDS`: `decision`, `order`, `fill`, `refusal`, `note`, `reconcile`. |
| `payload` | A JSON object. The caller chooses what is in it; the ledger does not look inside. |
| `prev_hash` | The `hash` of the record before. For the first record it is `GENESIS`: 64 zeros. |
| `hash` | 64 lower-case hex characters (next section). |

### Canonical JSON and the hash

- Canonical JSON is `json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)` (`_canonical`): keys in sorted order at every level, no spaces, every character outside ASCII written as a `\uXXXX` escape, and no `NaN` or `Infinity`.
- `hash` is the SHA-256, in hex, of the UTF-8 bytes of the canonical JSON of the record without its `hash` field (`_hash`).
- A line in the file is the canonical JSON of the whole record, `hash` included, and a line end. Sorted keys put the fields in this order on the line: `hash`, `kind`, `payload`, `prev_hash`, `seq`, `ts_utc`.
- The file is opened as UTF-8 text, so the line end is the platform's: one line feed on Linux, carriage return and line feed on Windows. The line end is not part of the hash. A file written on one system reads and verifies on the other.

Tests: `tests/test_ledger.py::test_record_keys_and_hash_are_unchanged`, `::test_ledger_file_is_byte_for_byte_what_the_old_code_wrote` (three lines kept from the code as it was before the head record), `::test_file_written_before_the_head_existed_loads_and_verifies`.

## What the code does

### `Ledger(path)`

- Keeps the path as text. It does not create the file or its folder.
- If the ledger file or its head record exists, it runs the check behind `verify()` (chain, then head record; below). When that passes, it remembers the last record's `seq` and hash, so the next `append` carries the chain on. When it fails, the object remembers that, and every `append` is refused.
- If neither file exists, the next `append` writes `seq` 1 with `prev_hash` `GENESIS`.
- A head record with no ledger file beside it is a ledger cut to nothing: the check fails and `append` is refused. The ledger does not start again at `seq` 1.
- The object decides once, when it is made, whether it may append. `verify()` and `tail_state()` read the files again each time they are called.
- There is no lock. Two objects on the same path each keep their own count, so one writer at a time is the caller's job (`paper-run.yml` runs one job at a time for this reason).

### `append(kind, payload)`

Returns the record it wrote, as a dict. It raises `LedgerError` and writes nothing when:

- `kind` is not in `KINDS`;
- `payload` is not a dict;
- `verify()` failed when this object was made, for the chain or for the head record (the same error and the same words for both: `existing ledger fails verification; refusing to append`);
- the payload cannot be written as canonical JSON (for example it holds `NaN` or an object JSON does not know).

Otherwise, in this order:

1. It builds the record and its hash.
2. It opens the ledger file for append (never for writing over), writes the line, flushes, and syncs the file to disk (`os.fsync`).
3. It remembers the new `seq` and hash in the object.
4. It writes the head record (below).

An error from the operating system in step 2 or 4 (a missing folder, a full disk, a file held by another program) is raised as it is, not as a `LedgerError`.

Tests: `test_append_and_chain`, `test_all_kinds_ok_unknown_refused`, `test_reopen_continues_chain`, `test_append_only_file_growth`, `test_refused_append_writes_no_head`, `test_refusal_message_is_the_one_a_broken_chain_gives`.

### Iteration

`for rec in ledger` reads the ledger file from the top and gives each line as a dict. A missing file gives nothing. It checks nothing: a line that is not JSON raises the JSON error.

### `verify()`

Returns `(ok, first_bad_seq)`. `first_bad_seq` is `None` when `ok` is true. The two-value return is a contract (spec 03 (complete; `plan/bearings.md`), Contracts). It reads the files as they are now and writes nothing.

**First the chain**, as it always was:

- It reads the ledger file from the top. Line number `n` (from 1) is good when it is a JSON object, its `seq` is `n`, its `kind` is in `KINDS`, its `prev_hash` is the hash of the line before (`GENESIS` for line 1), and its `hash` is the hash of its own canonical JSON. The first line that is not good ends the check with `(False, n)`. The head record does not change this answer.
- So it catches a changed record, a removed or added line in the middle, a line that is not JSON, and records out of order.

**Then the head record**, when the chain is whole. `last` is the `seq` of the ledger's last record (0 for an empty or missing ledger file); `s` and `h` are the head record's `seq` and hash.

| Case | Result |
|---|---|
| No head record | `(True, None)`: the answer the chain gave. The tail is not checked. A missing or empty ledger file with no head record is `(True, None)` too. |
| `last < s` | `(False, last + 1)`: the first missing record. Records were removed from the end. |
| The record at `seq` `s` has another hash | `(False, s)`: the tail was cut and written again. |
| The record at `s` has hash `h` (`last >= s`) | `(True, None)`. The file may be ahead of the head record by any number of records; the next `append` writes the head record again. |
| The head record cannot be read, or is not that one JSON object | `(False, last + 1)`. |
| The ledger file is missing or empty and there is a head record | `(False, 1)`. This is the `last < s` row with `last` 0, or the row above it when the head record is also bad. |

How the head record is read (`_read_head`):

- It is parsed with `json.loads`, never compared as bytes. A line end turned into carriage return and line feed by a Windows checkout, a missing line end, other spacing or key order all read the same.
- It must be one JSON object with exactly the keys `hash` and `seq`; `seq` a whole number of 1 or more (not `true`, not `3.0`, not text); `hash` 64 lower-case hex characters. Anything else at the head record's path is a failure, not "no head record": an empty file, half a line, extra keys, a second line, bytes that are not UTF-8, a file over 1024 bytes, a folder, a file that cannot be opened. This is the fail-closed rule: a damaged head record must not quietly turn the tail check off.
- "No head record" means only that nothing exists at that path.
- The temporary file (`ledger.jsonl.head.tmp`) is never read. A leftover one changes nothing.

Tests (all in `tests/test_ledger.py`): chain: `test_tamper_detected_at_seq`, `test_deleted_middle_line_detected`, `test_garbage_line_and_no_append_to_corrupt`, `test_broken_chain_is_reported_as_before_with_or_without_a_head`, `test_chain_failure_is_returned_before_any_head_failure`. Head record, one per row: `test_no_head_verifies_as_before_and_tail_is_unchecked`, `test_tail_removed_fails_verify_at_first_missing_record`, `test_tail_cut_and_written_again_fails_verify_at_the_head_seq`, `test_file_ahead_of_head_by_one_is_ok` (and `_by_many_`), `test_unreadable_head_fails_verify`, `test_ledger_file_missing_beside_a_head_fails_verify_at_1`. Also `test_same_seq_other_hash_fails_verify_at_that_seq`, `test_head_ahead_of_file_fails_at_first_missing_record`, `test_empty_ledger_file_beside_a_head_fails_verify_at_1`, `test_head_with_crlf_line_end_is_read`, `test_head_is_parsed_not_compared_as_bytes`, `test_malformed_head_fails_verify_and_is_not_taken_for_no_head`, `test_a_directory_at_the_head_path_fails_verify`, `test_leftover_temporary_file_is_ignored_by_verify`.

### `tail_state()`

Says whether the end of the ledger was checked against its head record. It returns one of three words:

| Value | Meaning |
|---|---|
| `"checked"` | There is a head record and `verify()` passes. |
| `"unchecked"` | There is no head record and `verify()` passes. Records removed from the end of the file would not have been seen. |
| `"failed"` | `verify()` fails, for the chain or for the head record. |

- Like `verify()`, it reads the files as they are now and writes nothing.
- It is how a caller learns "tail not checked"; `verify()` cannot say it in two values. No runner prints it today (spec 03 (complete; `plan/bearings.md`), Design).

Tests: `test_tail_state_follows_the_files`, `test_verify_and_tail_state_write_nothing`, `test_no_files_at_all_is_ok_and_unchecked`.

## The head record

After every `append`, the last record's `seq` and hash are also kept in a second file, so that a ledger cut short can later be told from a whole one.

### Name

The ledger's path plus `.head` (`HEAD_SUFFIX`). `ledger.jsonl` has `ledger.jsonl.head`; `results/0001-buyhold.ledger.jsonl` would have `results/0001-buyhold.ledger.jsonl.head`.

### Format

One line of the ledger's own canonical JSON and one line feed, and nothing else:

```
{"hash":"<64 hex>","seq":<n>}
```

- `hash` is the `hash` field of the ledger's last record; `seq` is its `seq`.
- The file is written as bytes. It ends in one line feed on every system, Windows included, so the same ledger gives the same head record everywhere. (The ledger file itself keeps the platform's line end, as above.)

### How it is written

- **Order: the ledger first, the head record second.** The record's line is written and synced to disk before the head record is touched. A stop between the two leaves the head record one record behind the file. It can never be ahead of the file because of a stop. This is the safe side: a head record that is behind says nothing false about records that exist, while one that is ahead would name a record that was never written, and that is exactly what a cut-off tail looks like.
- **Whole or not at all.** The line goes to a temporary file in the same folder, named the head record's path plus `.tmp` (`ledger.jsonl.head.tmp`). That file is flushed and synced, and then takes the head record's name with `os.replace`. A reader sees the old head record or the new one, never half of either. `os.replace` works over an existing file on Windows as on Linux; nothing here depends on file permissions.
- **If the head record cannot be written**, `append` raises the operating system's error. The record is already in the ledger and stays there, the object has moved on to the next `seq`, the old head record is untouched, and the temporary file is removed. The next `append` that goes through writes the head record again and it catches up.
- A temporary file left by a process that was killed is written over by the next `append`.

### When it is written

- Only by `append`. Making a `Ledger`, iterating and `verify()` write nothing.
- A ledger written before the head record existed has none. It loads and verifies as before, and gets a head record on its next `append`. The ledger file itself is only appended to.
- A refused `append` writes no head record.

### States the two files can be in

`last` is the `seq` of the ledger's last record (0 for an empty or missing file); `s` is the head record's `seq`.

| State | How it comes about | `verify()` | `tail_state()` | `append` |
|---|---|---|---|---|
| No head record | A ledger from before the head record, or a copy of the ledger file alone (the `paper-ledger` branch holds `ledger.jsonl` only). | `(True, None)` | `"unchecked"` | goes on, and writes a head record |
| `s == last`, same hash | The usual state after an `append`. | `(True, None)` | `"checked"` | goes on |
| `s < last`, same hash at `s` | A stop or an error between the two writes (by one); or a ledger that was appended to by code from before the head record after a head record was written (by many). | `(True, None)` | `"checked"` | goes on; the head record catches up |
| `s > last` | Not reachable by `append`. Records were removed from the end of the ledger file, or the file was removed or emptied. | `(False, last + 1)` | `"failed"` | refused |
| `s <= last`, other hash at `s` | Not reachable by `append`. The tail was cut and written again. | `(False, s)` | `"failed"` | refused |
| Head record unreadable or malformed | A damaged or half-copied head record, or something else at its path. | `(False, last + 1)` | `"failed"` | refused |

A broken chain comes before all of these: `verify()` gives the chain's `(False, n)` and `tail_state()` is `"failed"`, with or without a head record.

There is no repair command. A ledger that fails for its head record stays refused until a person has looked at the two files and decided what is true; this spec does not say what to do then.

### Git

`*.head` is not ignored. A run that commits a ledger under `results/` commits its head record with it.

Tests: `test_head_after_one_append`, `test_head_follows_every_append`, `test_head_follows_across_reopen`, `test_ledger_with_no_head_gains_one_on_next_append`, `test_head_is_written_to_a_temporary_file_then_replaced`, `test_crash_between_ledger_and_head_leaves_head_one_behind`, `test_leftover_temporary_file_does_not_block_append`.

## Who uses it

What each caller does when the tail check fails is written here because none of them was changed for it (spec 03 (complete; `plan/bearings.md`): no runner prints anything new, and `LedgerError` is not caught).

- `scripts/daily_paper_run.py`: the paper run's ledger (`--ledger`). In `paper-run.yml` the file comes from the `paper-ledger` branch with no head record, so the tail is `"unchecked"` at the start of every run in the workflow and the run goes on as before; its first `append` writes a head record, which travels to the persist job in the same artifact. On a machine that keeps `results/paper/` between runs, a ledger cut short or deleted beside its head record stops the run with `LedgerError` at its first ledger write, before any order is sent. Tests: `tests/test_daily_paper_run.py::test_ledger_loaded_without_a_head_record_runs_and_is_unchecked`, `::test_ledger_cut_short_beside_its_head_stops_the_run_before_any_order`, `::test_ledger_deleted_beside_its_head_stops_the_run_before_any_order`.
- `scripts/run_backtest.py`: writes `results/<name>.ledger.jsonl` and its head record, and refuses to run when the result file or the ledger file already exists. It does not look for a head record: one left beside a deleted ledger stops the run with `LedgerError` at its first ledger write, and no result file is written. Test: `tests/test_run_backtest.py::test_head_record_left_beside_a_deleted_ledger_stops_the_run`.
- `engine/grid.py` and `scripts/forward_sim.py`: a ledger in a new temporary folder, thrown away with its head record after the run. Nothing changes for them.
- `engine/ledger_branch.py`: runs `verify()` on the stored and the new ledger before the workflow pushes `paper-ledger`, and refuses a new file that does not start with the stored one. The stored file has no head record (unchecked, as before). A new file cut short beside its head record is now refused; the reason still reads `new ledger hash chain fails at seq N`, because the module was not edited. Tests: `tests/test_ledger_branch.py::test_old_with_no_head_and_new_with_one_ok`, `::test_new_cut_short_beside_its_head_refused`.
- `engine/broker.py`, `engine/alpaca_adapter.py`, `engine/reconcile.py`, `engine/backtest.py`: write and read records through a `Ledger` they are given. They call neither `verify()` nor `tail_state()`.

## Limits

- **What the head record catches:** a ledger file cut short, emptied, deleted or half copied while its head record stays; and a tail cut and written again.
- **What it does not catch:**
  - Someone who removes both files, or rewrites both. The head record is one line of plain JSON with no secret in it; anyone who can write the ledger can write a matching head record.
  - A ledger with no head record that was cut short. That still passes `verify()`, and `tail_state()` says `"unchecked"`. Removing the head record together with the tail is the same case.
  - Records removed from the end and the head record put back to an older, true one (a copy of both files from an earlier day). The pair agrees.
  - The `paper-ledger` branch, which holds the ledger file only. There the branch's git history and `engine/ledger_branch.py` are the second witness.
- The head record costs a second synced write on every `append`. Measured once on the owner's Windows PC on 2026-12-04, in a temporary folder: 500 appends took about 0.4 s without it and about 1.3 s with it.
- The folder itself is not synced after `os.replace` (Windows has no call for it), so after a power cut the head record may be the one from before the last `append`. That is the "file ahead of the head record" state above, which passes.
- No lock: one writer at a time.
