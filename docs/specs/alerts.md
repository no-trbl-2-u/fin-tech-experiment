# Spec: alerts and heartbeat

Code: `scripts/alerts.py`, `scripts/run_alarm.py`, `.github/workflows/paper-run.yml` (job `alert`), `.github/workflows/daily-sim.yml` (job `alert`), `.github/workflows/heartbeat.yml`. Status: draft. ADR-0022 T7 (one GitHub issue per alert), ADR-0023 T12 (heartbeat), both Accepted.

## Alerts

`alerts.py` builds an issue title and body from a run summary and writes them to files; the workflow posts them with `gh issue create` using `GITHUB_TOKEN`. Alert kinds: run failure, refusals (governor, adapter, stop), reconciliation mismatches (`reconcile` records with `ok: false`; written by `daily_paper_run.py` on every run once the ledger has a starting-cash note, chunk 31.2; a record with or without the `fills` field builds the same alert), an order that ends unfilled (`order-ended`), STOP flag file present.

- STOP flag: `--stop-path FILE` is read through `engine.stop.is_stopped`, the same check the adapter and `daily_paper_run.py` use. It fails closed: a flag that cannot be checked (permission error, parent directory missing or not a directory, any other error) is reported as set, as the adapter treats it. An empty `--stop-path ""` cannot be checked either and is reported as set (since chunk 13.2; before, it was treated as if the option were left out). Without `--stop-path` the flag is not checked. In `--summary` mode the flag can only add `stop_flag`; a summary that already says `stop_flag: true` stays that way. The script puts the repo root on `sys.path` to import `engine`, so `python3 scripts/alerts.py` works from a bare checkout (`engine.stop` needs only the standard library).

- `daily_paper_run.py` writes no summary JSON, so the summary is derived from the ledger: records after the last `seq` of the baseline (the ledger as loaded from `paper-ledger`, saved by the workflow as `remote-ledger.jsonl`). `--summary FILE` accepts an equivalent JSON object (`failed`, `failures`, `refusals`, `reconcile`, `stop_flag`) for later use.
- `order-ended` (chunk 25.18): a new `order_final` note with status `rejected`, `expired` or `canceled` is an alert; `filled` is not, and a partial fill alone is not. The body lists each order's id, status and symbol (the symbol comes from the ledger's `order` record for that client order id, `unknown` when none is there). The key adds the sorted statuses, not the symbols, ids or counts, so the same statuses on two runs share a key. The summary key is `order_ended` (list of `client_order_id`, `status`, `symbol`).
- Exit codes: 0 files written, 10 nothing to report, 2 bad input.
- Dedupe: title is `paper-run alert [ak-XXXXXXXX]: kinds`. The key hashes the categories, refusal sources, reconcile items and experiment, not counts or dates. The workflow looks for an open issue whose title contains `[key]` (`gh issue list --search`); if found it adds a comment, else it creates an issue.
- Safety: only whitelisted fields are copied; text is scrubbed of key-like, token-like (a trailing `=` or `==` included), long digit strings and account numbers made of letters and digits (eight or more letters and digits holding both, as `PA3ABCD12345`), and truncated (chunk 25.27); at most 10 items per section. Run logs are linked, not copied.
- The `alert` job is the only job in the file with `issues: write`. It runs when `run` failed or ran; it needs the `paper-ledger` artifact, which now uploads even on failure.

## Other scheduled runs

Chunk 31.3 (spec 31, D145). `scripts/run_alarm.py failed --workflow NAME --jobs a=RESULT,b=RESULT --run-url URL --title-out F --body-out F` builds an issue for a scheduled workflow whose job failed or was cancelled. It imports `scrub` from `alerts.py` and nothing else; it reads no ledger and no key and calls no network.

- Exit codes: 0 files written (a result is `failure` or `cancelled`), 10 nothing written (every result is `success` or `skipped`), 2 bad input (a result word other than those four, a workflow or job name with characters outside letters, digits, `-` and `_`, a missing flag).
- Title `run alarm [ak-XXXXXXXX]: NAME failed` (or `cancelled` when no job failed). The key hashes the workflow and that word only, never a run id or a date, so the same failure on the next day is found by `gh issue list --search` and commented on, as the paper run's `alert` job does.
- Body: the workflow, the run link, each job's result, scrubbed and bounded. A run link of the exact shape `https://HOST/OWNER/REPO/actions/runs/ID` is kept whole (scrub would redact the run id as a digit run); any other text goes through `scrub`. This is a default taken by 31.3.
- `daily-sim.yml` has a job `alert` (needs `sim` and `persist`; `if: always()` and a result of `failure` or `cancelled`; `contents: read`, `issues: write`; the only secret is `GITHUB_TOKEN`). It is written between `sim` and `persist`, so the text of `persist` is unchanged. A run with the Alpaca secrets missing ends green and raises nothing here; chunk 31.4's age check sees it.

Chunk 31.4 (spec 31, D145, D146). `scripts/run_alarm.py stale --what TEXT --last TIME --now TIME --max-days N --title-out F --body-out F` builds an issue for a record that is too old or missing.

- `--last` is an ISO time, a bare date (the end of that day, 23:59:59 UTC) or empty ("no record"). Exit 10 and nothing written when `now - last` is at most N days (exactly N days is fresh); exit 0 and files written when older or empty; exit 2 when `last` is after `now`, a time cannot be read, `--what` has characters outside letters, digits, space, `-`, `_` and `.`, or `--max-days` is not a positive number.
- Title `run alarm [ak-XXXXXXXX]: no WHAT`. The key hashes the text only, so a later stale day comments on the open issue; the title holds no day count. The body gives the last time (or "no record"), the age in days and the limit.

## Heartbeat

Monday to Friday 14:17 UTC (`17 14 * * 1-5`) and manual dispatch. Gated by the repo variable `PAPER_RUN_ACTIVE == 'true'`; unset means a notice and exit 0. When active, reads the last record of `ledger.jsonl` on `paper-ledger`; if it is strictly older than 4 days, compared in seconds (`MAX_AGE_DAYS: "4"`; a record exactly 4 days old is fresh, 4.5 days is stale; chunk 25.23, D60) (or the branch/file is missing) it opens, or edits and comments on, the issue `heartbeat: no paper run in N days`. Permissions: contents read, issues write.

Job `watch` (chunk 31.4, A11) runs in the same workflow on the same schedule. It is not gated by `PAPER_RUN_ACTIVE`: the daily simulation and the PC loop run without the paper run. It checks out the whole history (`fetch-depth: 0`) and reads two records, writing to neither branch: the newest commit time of `origin/daily-sim` and the `date` of the last line of `log/decisions.jsonl` on `origin/paper-config` (read with `git show`, the date taken from the JSON, so a corrupt older line does not hide a stale one). It runs `run_alarm.py stale --max-days 4` for each and opens, or comments on, one issue for each that is stale (`run alarm [ak-...]: no daily-sim run` and `no PC loop decision`). A branch that is not there (`git rev-parse --verify --quiet` exit 1), a branch without the file or an empty file is "no record"; any other git failure fails the job red, it is never read as "no record". The `check` job's text is unchanged.

## Not covered

SMS or email, auto-closing issues when the problem clears, a failure inside `persist-ledger`, alert on the Actions "no keys" skip.

## Tests (`tests/test_alerts.py`; `tests/test_run_alarm.py` for "Other scheduled runs")

Clean run gives no alert; an order that ends rejected, expired or canceled alerts with its status and symbol, a filled or partial one does not, an old one is not new, the key follows the statuses; failure, refusal, reconcile and stop-flag alerts; the STOP flag through the CLI in both modes (present, absent, cannot be checked, missing parent directory, empty path, no `--stop-path`); the script runs standalone from the repo root; only new records count; key stable across counts, different by category; secrets scrubbed; bounded body; CLI modes and exit codes; workflow YAML parses; permissions scoped; heartbeat gate present; heartbeat cron and limit, and the age check run against a stubbed `gh` (fresh at 3.99 days, stale at 4.01, stale with no ledger); the `watch` job's shape and the unchanged `check` text, and its two read steps run against a throwaway repository (newest commit time, last decision date past a corrupt older line, no branch or file is no record, a fake `git` exiting 128 fails the step). `tests/test_run_alarm.py` also covers `stale` with the hand figures (3.7 days fresh, 4.7 stale, exactly 4 fresh, bare dates, a future time exits 2).
