# Spec: the idea record

Code: `engine/idea.py`. Status: draft. Plan: `plan/11-agent-analyst.md` (chunk 11.1, acceptance A1). ADR-0030 (the daily loop changes the paper rules freely and logs why); ADR-0020 point 5 (no API key: the code calls no model).

## What it does

The daily loop can only pick among the strategy types `engine/paper_rules.py` allows. When it sees a pattern those types cannot express, it writes one idea: a new kind of rule, why the results suggest it and how it would be tested. An idea is a candidate for the build queue. It is never a rule: checking or filing one changes no file under `config/` and nothing the paper bot reads.

`engine/idea.py` checks one idea. It is pure code: it is given an object or a string and returns one or raises. It opens no file, reads no git, no network and no market data, and calls no model. The words of an idea are written by Claude in the daily-loop session; this module only checks them.

Filing an idea (the candidates row, the ideas log, the cap) is not this module. It is `scripts/loop_idea.py`, chunk 11.2.

## The record

One JSON object. All nine fields are required. Any other field is refused.

| Field | Type | Meaning | Limit |
|---|---|---|---|
| `date` | string, `YYYY-MM-DD` | The day the idea was written. Exactly that form: `2026-12-7`, `20261207` and a date with a time are refused. | a real calendar date |
| `title` | text | The idea in one line, as it will head its candidate row. | 100 characters |
| `strategy_name` | string | The name the new strategy type would have in `paper_rules.STRATEGIES`. Lower-case letters `a` to `z`, digits and `_`, starting with a letter. | 40 characters |
| `rule` | text | The rule in one sentence. | 300 characters |
| `evidence` | text | Why the results suggest it, citing numbers. | 600 characters; at least one digit |
| `source` | text or `null` | A published source, or `null` when there is none. | 300 characters |
| `test` | text | How it would be tested. | 600 characters |
| `test_window_end` | string, `YYYY-MM-DD` | The last day of the window the test would use. | on or before 2024-12-02 |
| `symbols` | list of strings | The tickers the rule would trade. | 1 to 10, no repeats |

Example:

```json
{"date": "2026-12-07", "title": "Hold QQQ only while its 20-day range is narrow", "strategy_name": "range_filter", "rule": "Hold QQQ while its 20-day high-low range is under 8% of price, else hold cash.", "evidence": "On 9 of the 12 forward days the trend rules were flat while QQQ moved less than 0.5% a day.", "source": null, "test": "Backtest on QQQ daily bars from 2016-01-04 against QQQ hold, with the grid's cost settings.", "test_window_end": "2024-12-02", "symbols": ["QQQ"]}
```

### Text

`title`, `rule`, `evidence`, `test` and `source` (when not `null`) are text. Each must be:

- a string, not empty;
- one line. A line break is refused, and so is every other control character (a tab included), every invisible format character (a zero-width space, a direction mark) and the Unicode line and paragraph separators. So an idea's text can never start a second line in the file it is later written to;
- without a space at its start or end;
- no longer than its limit, counted in characters;
- text that UTF-8 can hold (half of a surrogate pair is refused).

`rule` is "one sentence" by that test only: one line, 300 characters at most. The code does not count sentences.

`evidence` must hold at least one digit `0` to `9`. That is all "citing numbers" means to the code. Whether the number is true, or is evidence, is for the person who reviews the candidate.

`source` is not looked up. Whether it is published, and says what the idea claims, is for review.

### Text is data

An idea's text is written by a model that has just read market results. This module treats it as data:

- It is never run, never evaluated, never used as a format string and never put into a command. The module imports no way to start a process or open a file.
- It is returned exactly as given. Nothing is trimmed, escaped or rewritten.
- A refusal's message names the field and the rule that failed. It never repeats a field's value, so a refused idea cannot put words into a log through its error. The one thing echoed is the name of an unknown field, cut to 40 characters and escaped, so it stays on one line.

What a later reader of the candidates file does with the words is outside this module. A candidate is read by a person at `/oversight` before it becomes a spec.

## What is refused

`check(idea)` returns the idea or raises `IdeaError`. The message starts with the name of the field at fault, and the error's `field` attribute holds it. Fields are checked in the order of the table; the first fault is the one reported.

1. **Malformed.** Not a JSON object; a field missing (`<field>: missing`); a field that is not one of the nine (`unknown fields: [...]`); a field of the wrong type, form or length, as in the table and under "Text".
2. **A type that already exists.** A `strategy_name` in `engine.paper_rules.STRATEGIES` (today `buyhold`, `trend`, `trend_weekly`, `tsmom`). What the allowed rules can already express is a rule change for the loop to make, not an idea. The set is read when `check` runs, so a type added later is refused from then on.
3. **A test that reaches the holdout.** A `test_window_end` after 2024-12-02. Tests run on the tuning window only; the holdout (2024-12-03 to 2026-12-02) stays sealed.
4. **A blocked symbol.** A symbol in `engine.governor.ALWAYS_BLOCKED` (today `ANT`: `CHARTER.md` s2, ADR-0003).
5. **A symbol of the wrong shape.** Each symbol is put through `engine.paper_rules.check`, the check the paper bot uses: one US equity ticker, capitals only, 5 letters at most. The shape is not copied into this module.
6. **Words that name a limit, the governor or the holdout.** See the next section.

### The word screen

An idea never proposes a change to `config/limits.yaml`, the governor or the holdout. The six string fields (`title`, `strategy_name`, `rule`, `evidence`, `source`, `test`) are searched for the phrases below, without regard to case. A field that holds one is refused; the message names the group and the phrase from this list, and the error's `phrase` attribute holds it.

| Group | Phrases |
|---|---|
| a limit | `limits.yaml`, `stop flag`, `kill switch`, and every key name the governor reads: `permanent_stop_usd`, `mode`, `armed`, `allow_short`, `allowed_asset_classes`, `blocked_symbols`, `max_position_pct`, `max_orders_per_day`, `daily_loss_stop_pct`, `daily_loss_stop_usd`, `max_order_pct`, `max_order_usd` |
| the governor | `governor` |
| the holdout | `holdout` |

The key names are `REQUIRED`, `DAILY_STOP_KEYS` and `ORDER_CAP_KEYS` of `engine/governor.py`, read from that module when `check` runs. They are not copied into `engine/idea.py`, so a key the governor gains is screened from then on. A test fails if this table does not name every phrase the code screens for.

How a phrase is matched:

- The words of a phrase may be joined by `_`, `-`, spaces or nothing: `max_order_usd`, `max order usd` and `max-order-usd` are one phrase, and so are `kill switch`, `kill-switch` and `killswitch`.
- `limits.yaml`, `stop flag`, `kill switch`, `governor` and `holdout` match anywhere, inside a longer word too: `governors`, `holdouts`, `config/limits.yaml`.
- A key name matches only as a whole word: not with a letter or digit directly before or after it. So `model` and `harmed` are not `mode` and `armed`. `_` counts as a break, so `risk_mode` is `mode`.

`symbols` is not screened: a ticker is at most five capitals and is checked by shape and against the block list.

**It is a word screen.** It stops an honest mistake, not a determined rewording. "The 25% position cap", "the order checker", "the sealed window" and "hold-out" all pass. A refused idea is dropped, not reworded until it passes; that rule is the daily-loop skill's (chunk 11.3), and the person who promotes a candidate is the real check.

It also refuses some honest sentences. `mode` and `armed` are plain English words that happen to be governor keys, so "in risk-off mode" is refused. `allow short` refuses a sentence about shorting, which is out of scope in any case (`CHARTER.md` s2).

## Writing and reading one record

Both work on strings. Neither opens a file.

- `dumps(idea)` checks the idea and returns it as one line of JSON: the nine fields in the order of the table, `symbols` in the order given, text as UTF-8 characters (not `\u` escapes), `", "` and `": "` as separators, one LF at the end. The same idea gives the same string every time, whatever order its keys were in.
- `loads(text)` takes a string or bytes holding one JSON object and returns the checked idea. Refused: bytes that are not UTF-8, text that is not JSON, a JSON value that is not an object, and an object that names a field twice (`<field>: given twice`), since two values for one field would let the checked one differ from the one a person read. Space around the object is allowed.

`loads(dumps(idea)) == idea`, and `dumps(loads(text))` is the canonical form of any accepted text.

## Not covered

- **Scope the charter sets that this code does not screen.** Only the block list and the phrases above are enforced. An idea that proposes shorting, leverage, options, crypto, news or other non-price data, or a paid data source, passes this check when its fields are well formed (`CHARTER.md` s2 and s3 decide those; the plan asks the code for the block list and the word screen only). `ANT` written in a text field, not in `symbols`, also passes. These are for review at `/oversight`.
- Whether the idea is new in substance. Only the name is compared with `STRATEGIES`. A rule the four types can already express, filed under a new name, passes.
- Whether an earlier idea used the same `strategy_name` or `title`. That needs the ideas log (chunk 11.2).
- Whether `date` is today, a trading day, or after the last idea. `date` may be any real date.
- A lower bound on `test_window_end`, and whether data exists for the symbols up to it.
- A date written inside a text field. "Tested to 2025-06-30" in `test` passes when `test_window_end` is in the tuning window. The field is the commitment; the text is for review.
- Whether a symbol is a real, tradable ticker. Shape and block list only.
- Whether `source` is a link. A link is allowed.
- The candidates row, the ideas log, the cap of one idea a week, exit codes and flags: `scripts/loop_idea.py`, chunk 11.2.

## Tests (`tests/test_idea.py`)

Made-up records built in the test; no network, no git, no broker call, no model call, no file written, no market data, nothing loaded from the holdout window.

- The format: the example above is accepted and returned as the same object; the nine fields; each field missing; an unknown field; a record that is not an object.
- Each field refused by name: bad dates; a title, rule, evidence, test or source that is empty, not a string, has a line break, a tab, a zero-width space, a line separator, a space at an end, half a surrogate pair, or is one character over its limit, and one at its limit accepted; `source` `null` accepted; `evidence` without a digit; `strategy_name` in the wrong form or too long.
- A1, the refusals the plan names: every name in `STRATEGIES`, and one added to it inside the test; a `test_window_end` the day after 2024-12-02, later ones, and that day itself accepted; `ANT` among the symbols; symbols of the wrong shape, repeated, none, too many, not a list; a limit key, the governor and the holdout, each in each string field; every phrase the code screens for, in its plain form, in capitals and with other joins; a key the governor gains inside the test; `model` and `harmed` accepted; the rewordings this section says pass, passing.
- Text is data: shell and markup text is returned unchanged; a refusal's message does not repeat it; the module's source imports nothing that runs a process or opens a file.
- Serialisation: the field order, the bytes, the same string for any key order, the round trip, non-ASCII text kept, and each kind of bad input to `loads`.
- This file names every screened phrase and every length limit the code holds.
