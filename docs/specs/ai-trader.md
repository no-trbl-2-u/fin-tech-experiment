# Spec: the AI trader's decision file

Code: `engine/ai_trader.py`, `scripts/ai_decision.py`. Status: draft. Plan: spec 12 (complete; `plan/bearings.md`) (chunks 12.1, 12.2 and 12.3, acceptance A1 and A2). ADR-0020 point 4 (Claude proposes paper trades, the governor checks them). ADR-0034 (Proposed) is about who may write the file; nothing here depends on it.

## What it does

Once a day, before the next US session opens, Claude decides what the AI paper trader should hold in that session. The decision is one small JSON file. `scripts/ai_decision.py` is the only thing that writes it, and it refuses a file for a session that has already opened. `engine/ai_trader.py` checks a decision, reads a folder of them back, and replays them through the simulator as a strategy.

Paper only. The file is the AI trader's only output. Nothing here places an order, calls a broker, calls a model, holds a key, or reads git, the network or market data. The paper bot never reads these files.

The replay is run by `scripts/forward_sim.py --ai-decisions <folder>` (chunk 12.3), which scores it beside the rules: see "In the forward simulation" below. The flag is passed by hand; the daily simulation does not pass it yet (chunk 12.6). Not built yet: the daily loop's step that writes the file (12.4) and the scorecard's `ai_trader` section and dashboard row (12.5).

## The file

`ai_trader/YYYY-MM-DD.json` on the `paper-config` branch, named for the session it is for. One JSON object, UTF-8. All four fields are required. Any other field is refused, and so is a field or a symbol given twice.

| Field | Type | Meaning |
|---|---|---|
| `session` | string, `YYYY-MM-DD` | The XNYS session the targets are for. Exactly that form. It must be a session (not a weekend, not a holiday), on or after 2026-12-03, and equal to the file name. |
| `written_at` | string, `YYYY-MM-DDTHH:MM:SSZ` | The UTC instant the writer stamped. Exactly that form: whole seconds, a `T`, a final `Z`. It must be before the session's open. |
| `targets` | object | Symbol to share of the account. `{}` is "all cash". |
| `reason` | string | One line, not empty, no line break. |

Example:

```json
{
  "session": "2026-12-07",
  "written_at": "2026-12-07T14:29:00Z",
  "targets": {"QQQ": 0.6, "SPY": 0.3},
  "reason": "made up: trend still up, keep some cash"
}
```

### `targets`

- A symbol is one US equity ticker in the shape `engine.paper_rules.check` accepts: letters only, capitals only, at most 5.
- A symbol in `engine.governor.ALWAYS_BLOCKED` (empty since ADR-0061; the mechanism stays and the tests block a made-up `ZZZT`) is refused by name, whatever the allowed list says.
- A share is a JSON number above 0 and at most 1. `true`, `false`, a string, `NaN` and an infinity are refused. A share of 0 is refused: to hold none of a symbol, leave it out.
- The shares sum to at most 1 (long only, no leverage). A sum up to `1e-9` above 1 is taken as 1, so `0.1 + 0.2 + 0.7` passes.
- With an allowed list (below), a symbol not on it is refused by name.

### Allowed symbols

A symbol must be `SPY`, the symbol of the rule in use, or the symbol of a candidate: those are the symbols the daily simulation fetches bars for. `allowed_symbols(rule, candidates)` builds the set from a rules mapping (`config/paper_rules.yaml`) and the candidates list (`config/candidates.yaml`). The writer always applies it. `check` and `load_dir` apply it when they are given the set.

### The session's open

`session_open(day)` is the XNYS open as a UTC instant, from `exchange_calendars`, the same calendar `engine.data.SessionClock` uses for the close. If the calendar is not installed, or the lookup fails, the decision is refused: there is no fixed-time fallback.

`written_at` is the writer's own clock; there is no flag to set it (no `--now`, removed 2026-12-09, plan/31.1), so a session that has opened cannot be written with an earlier time. Tests set the clock by patching `_utcnow`. It is a statement in the file, not proof: a file edited by hand could carry any time. The proof that a file existed before the open is its commit on `paper-config`, which this code does not read.

## Checking: `engine/ai_trader.py`

- `check(decision, symbols=None, name=None)` returns the decision or raises `AITraderError`. `symbols` is the allowed set, or `None` to skip that one check. `name` is the file's name; when given, `session` must match it.
- `load_dir(path, symbols=None)` reads every file in a folder and returns the checked decisions as a list, oldest session first. An empty folder is an empty list. Every entry must be a file named `YYYY-MM-DD.json`: anything else in the folder is refused, and so is a folder that does not exist.
- `AITraderError` is a `ValueError`. Its message is `<field>: <what is wrong>`, and from `load_dir` it is `<file name>: <field>: <what is wrong>`. It has two attributes: `field` (`session`, `written_at`, `targets`, `reason`, `decision` for the object as a whole, `file` for a file that cannot be read or is misnamed, `dir` for the folder) and `file` (the file's name, or `None`). A refused symbol is named in the message: `targets: ZZZT: ...` (a made-up blocked symbol).
- Checks run in a fixed order: the object and its fields, `session`, `written_at`, `targets`, `reason`. The first failure is the one reported.

## Writing: `scripts/ai_decision.py`

```
python scripts/ai_decision.py --dir <folder> --session YYYY-MM-DD --targets '<json>' \
    --reason "<line>" --rules <file> --candidates <file>
```

| Flag | Meaning |
|---|---|
| `--dir` | The `ai_trader` folder. Made if it does not exist. |
| `--session` | The session the decision is for. |
| `--targets` | The `targets` object as JSON text. |
| `--reason` | One line. |
| `--rules` | The rules file in use (`config/paper_rules.yaml`). |
| `--candidates` | The candidates file (`config/candidates.yaml`). |

The writer stamps `written_at` itself (the PC's clock, cut to the whole second) and writes `<dir>/<session>.json`. There is no flag that sets `written_at` apart from now, none that overwrites, and none that skips a check.

| Exit | Meaning | Output |
|---|---|---|
| 0 | the file is written | stdout: one line, `ai_decision: wrote <path>: ...` |
| 10 | that session's file already exists; it is left exactly as it was | stdout: one line, `ai_decision: already written: ...` |
| 2 | refused; nothing is written | stderr: one line, `ai_decision: refused: <field>: ...` |

Exit 2 covers: the session's open is at or before now; the session is not the first XNYS session whose open is after now (the message names that session; a decision is written for it only); `--session` is not a date in that form, not a session, or before 2026-12-03; a bad `--targets` (not JSON, not an object, a bad symbol, a blocked symbol, a symbol not allowed, a bad share, a sum above 1); a bad `--reason`; a `--rules` or `--candidates` file that cannot be read or fails `engine.paper_rules.check`; a missing or unknown flag (`--now` is one: there is no such flag).

Order: `--session`'s form is checked first (exit 2). Then the existing file (exit 10), so a second run on the same day is exit 10 even after the open. Then everything else (exit 2). The file is written whole or not at all: the text goes to a temporary file in the folder's parent (never in the folder, so `load_dir` cannot read it) and is linked to `<session>.json`, which fails if that name exists, so two runs at once cannot both write it and a crash leaves nothing in the folder. The temporary file is removed on the way out.

The decision file is never written by hand, and never backdated. A day with no file is a day the AI trader holds.

## Replay

`Replay(decisions, sessions)` in `engine/ai_trader.py` is a strategy: it has `target_weights(bars, ctx)`, like every rule in `engine/strategies.py`, and is run by `engine.backtest.run_multi`.

- `decisions` is a list of decision objects, as `load_dir` returns them.
- `sessions` is the run's session dates, oldest first, as `datetime.date` values: the dates of the first feed handed to `run_multi` (the benchmark's). A list that is empty, not dates, or not oldest first with each date once is refused (`AITraderError`, field `sessions`).

### What it answers

At the close of day `d`, the answer is the `targets` of the file whose `session` is the next date after `d` in `sessions`.

| Case | Answer at the close of `d` |
|---|---|
| There is a usable file for the next session | that file's `targets` |
| There is none (a missing day) | the answer of the day before: hold |
| No file has been used yet | `{}`: cash |
| The file's `targets` is `{}` | `{}`: every holding is sold |
| `d` is the last date in `sessions` | the answer of the day before: the next session is not known |

`d` is the latest date among the bars the runner shows. A day that is not in `sessions`, or no bar at all, is refused (`AITraderError`, field `sessions`).

The whole answer is worked out once, when the `Replay` is made, from `decisions` and `sessions` alone. It does not depend on prices, on the account, or on what was asked before. The targets are copied, so changing a decision object afterwards changes nothing.

### Which files are used

A decision is used only when all of these hold. Otherwise it is left out, exactly as if the file were missing, and the replay goes on.

- `check` passes it. So a decision whose `written_at` is at or after its session's open is never used, nor one for a day that is not a session, nor one that names a blocked symbol. `load_dir` already raises on such a file; `Replay` checks again because it may be handed any list.
- Its `session` is one of `sessions` and is not the first of them. The first session has no close before it in the run, so nothing can be decided for it.
- No other decision in the list is for the same session. If two are, neither is used.

`Replay.used` is the sessions whose files are replayed, oldest first. `Replay.unused` is a tuple of `(session, why)` for each decision left out. Neither is an error.

### No look-ahead

- The targets for session D are first answered at the close of the session before D. `run_multi` sizes the orders at that close and sends them at D's open, so they fill at D's open and never earlier.
- The answer at the close of `d` rests only on files for sessions up to the one after `d`. A file for a later session changes nothing before its own session: removing every file after D leaves every order, fill and point of the curve up to D as it was.
- The file for D was written before D's open (`written_at`, checked twice). As said above, `written_at` is a statement in the file, not proof.

`run_multi` writes a `decision` row to the ledger at the close before D (`sim_date` is that day, `strategy` is `Replay`). That row is the log of the answer, not an order.

### Orders, costs and the governor

`Replay` only answers target weights. It holds no price and no account, and makes no order. Everything after the answer is the path a rule takes:

1. `run_multi` compares the answer with the last one. If it is the same, nothing is sent: a held day places no order and does not rebalance.
2. If it differs, `engine.strategies.weights_to_orders` sizes the orders at the close.
3. Each order goes to `SimBroker.submit` at the next session's open. The broker asks `engine.governor.check` first, with the limits it was given, then fills at the open with the costs it was given.

So a target the limits refuse is a `refusal` row in the ledger (`source: governor`), like any other refused order. The replay goes on. The refused order is not sent again while the targets stay the same. A later file with different targets is a new decision, and its orders are sized afresh.

Every symbol a used file names, and every symbol held, must have a feed in the run: `weights_to_orders` raises `ValueError` for a symbol with no price. Which symbols get a feed is the caller's job: `scripts/forward_sim.py` checks each one before the run (below).

Tests: `tests/test_ai_replay.py`, on made-up bars and a made-up limits mapping.

## In the forward simulation

`scripts/forward_sim.py --ai-decisions <folder>` (chunk 12.3, closes A2). The contract for the forward file's entry and note is `docs/specs/loop-log.md`, "AI trader in the forward file". In short:

- The folder is read with `load_dir(folder)`, without the allowed-symbols list: the writer applied it on the day, and the candidates may have changed since. Any refused file drops the whole log for that run.
- `Replay(decisions, sessions)` gets the benchmark's forward dates (2026-12-03 and later) as `sessions`, and `run_multi` gets the benchmark's bars first, then the bars of each other symbol a replayed file names.
- The broker is the one a rule gets: `SimBroker(CAPITAL, limits, costs, ledger)`, $2,000, from 2026-12-03, the same costs file and limits file. The log is replayed a second time at twice the costs, as each rule is.
- A file for the first forward day is never used, so the earliest possible fill is at the open of the second forward day.
- The result is one entry of the forward file's `results` with `"kind": "ai_trader"`, `"rule": null`, `"label": "AI trader"`, `"current": false`, a rule's other keys, and `decisions` (`len(Replay.used)`).
- Before the run, each symbol of a replayed file must have bars on exactly the benchmark's forward days, fetched with the benchmark's adjustment. If not, or if the log is missing, empty or refused, there is no entry, the top-level `ai_trader_note` says why in one line, the rules are scored as before, and the exit is 0.
- A file left out of the replay (`Replay.unused`) does not remove the entry; `ai_trader_note` names it.
- `scripts/loop_scorecard.py` accepts the entry and gives the same scorecard with and without it. It is never the rule in use.

Tests: `tests/test_forward_ai_trader.py`.
