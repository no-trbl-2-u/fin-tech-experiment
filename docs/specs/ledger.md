# Spec: ledger

Code: `engine/ledger.py`. Status: draft. Written from the code and its tests on 2026-12-04 (`plan/03-ledger-tail.md`, chunk 03.1); it describes what the code does and decides nothing. The ledger is the append-only log of ADR-0008 (build order step 1). ADR-0016 keeps the paper run's ledger on the `paper-ledger` branch.

Words used here:

- **Ledger**: one JSON Lines file. Each line is one record.
- **Record**: a JSON object with six fields (below).
- **Canonical JSON**: the one way a record is turned into text, so that the same record always gives the same bytes.
- **Hash chain**: each record carries the hash of the record before it.
- **Head record** (or **sidecar**): a small file beside the ledger that holds the last record's `seq` and hash.

The line format and the hash chain are a contract (`plan/03-ledger-tail.md`, Contracts). A change to either is the owner's call.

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
- If the ledger file exists, it runs `verify()`. When that passes, it reads the file once more and remembers the last record's `seq` and hash, so the next `append` carries the chain on. When it fails, the object remembers that, and every `append` is refused.
- If the ledger file does not exist, the next `append` writes `seq` 1 with `prev_hash` `GENESIS`.
- It does not read the head record.
- There is no lock. Two objects on the same path each keep their own count, so one writer at a time is the caller's job (`paper-run.yml` runs one job at a time for this reason).

### `append(kind, payload)`

Returns the record it wrote, as a dict. It raises `LedgerError` and writes nothing when:

- `kind` is not in `KINDS`;
- `payload` is not a dict;
- the ledger file failed `verify()` when this object was made;
- the payload cannot be written as canonical JSON (for example it holds `NaN` or an object JSON does not know).

Otherwise, in this order:

1. It builds the record and its hash.
2. It opens the ledger file for append (never for writing over), writes the line, flushes, and syncs the file to disk (`os.fsync`).
3. It remembers the new `seq` and hash in the object.
4. It writes the head record (below).

An error from the operating system in step 2 or 4 (a missing folder, a full disk, a file held by another program) is raised as it is, not as a `LedgerError`.

Tests: `test_append_and_chain`, `test_all_kinds_ok_unknown_refused`, `test_reopen_continues_chain`, `test_append_only_file_growth`, `test_refused_append_writes_no_head`.

### Iteration

`for rec in ledger` reads the ledger file from the top and gives each line as a dict. A missing file gives nothing. It checks nothing: a line that is not JSON raises the JSON error.

### `verify()`

Returns `(ok, first_bad_seq)`. `first_bad_seq` is `None` when `ok` is true.

- A missing ledger file is `(True, None)`. So is an empty one.
- It reads the file from the top. Line number `n` (from 1) is good when it is a JSON object, its `seq` is `n`, its `kind` is in `KINDS`, its `prev_hash` is the hash of the line before (`GENESIS` for line 1), and its `hash` is the hash of its own canonical JSON. The first line that is not good ends the check with `(False, n)`.
- So it catches a changed record, a removed or added line in the middle, a line that is not JSON, and records out of order.
- It reads only the ledger file. It does not read the head record. Records removed from the end of the file leave a shorter chain that still verifies. `plan/03-ledger-tail.md` chunk 03.2 changes that.

Tests: `test_tamper_detected_at_seq`, `test_deleted_middle_line_detected`, `test_garbage_line_and_no_append_to_corrupt`.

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

| State | How it comes about |
|---|---|
| No head record | A ledger from before this chunk, or a copy of the ledger file alone (the `paper-ledger` branch holds `ledger.jsonl` only). |
| `s == last`, same hash | The usual state after an `append`. |
| `s < last` (by one, after a stop) | A stop or an error between the two writes; or a ledger that was appended to by code from before this chunk after a head record was written. |
| `s > last` | Not reachable by `append`. Records were removed from the end of the ledger file. |
| `s <= last`, other hash at `s` | Not reachable by `append`. The tail was cut and written again. |

What `verify()` makes of each state is chunk 03.2. Today it does not look.

### Git

`*.head` is not ignored. A run that commits a ledger under `results/` commits its head record with it.

Tests: `test_head_after_one_append`, `test_head_follows_every_append`, `test_head_follows_across_reopen`, `test_ledger_with_no_head_gains_one_on_next_append`, `test_head_is_written_to_a_temporary_file_then_replaced`, `test_crash_between_ledger_and_head_leaves_head_one_behind`, `test_leftover_temporary_file_does_not_block_append`.

## Who uses it

- `scripts/daily_paper_run.py`: the paper run's ledger (`--ledger`).
- `scripts/run_backtest.py`: writes `results/<name>.ledger.jsonl`, and refuses to run when that file already exists.
- `engine/grid.py` and `scripts/forward_sim.py`: a ledger in a temporary folder, thrown away after the run.
- `engine/ledger_branch.py`: runs `verify()` on the stored and the new ledger before the workflow pushes `paper-ledger`, and refuses a new file that does not start with the stored one.
- `engine/broker.py`, `engine/alpaca_adapter.py`, `engine/reconcile.py`, `engine/backtest.py`: write and read records through a `Ledger` they are given.

## Limits

- A ledger file with records removed from its end still passes `verify()` (until chunk 03.2).
- The head record costs a second synced write on every `append`. Measured once on the owner's Windows PC on 2026-12-04, in a temporary folder: 500 appends took about 0.4 s without it and about 1.3 s with it.
- The folder itself is not synced after `os.replace` (Windows has no call for it), so after a power cut the head record may be the one from before the last `append`. That is the "one behind" state above.
- No lock: one writer at a time.
