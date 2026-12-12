# Spec: the idea record

Code: `engine/idea.py`, `scripts/loop_idea.py`. Status: draft. Plan: spec 11 (complete; `plan/bearings.md`) (chunk 11.1, acceptance A1; chunk 11.2, part of A2). ADR-0030 (the daily loop changes the paper rules freely and logs why); ADR-0020 point 5 (no API key: the code calls no model).

## What it does

The daily loop can only pick among the strategy types `engine/paper_rules.py` allows. When it sees a pattern those types cannot express, it writes one idea: a new kind of rule, why the results suggest it and how it would be tested. An idea is a candidate for the build queue. It is never a rule: checking or filing one changes no file under `config/` and nothing the paper bot reads.

`engine/idea.py` checks one idea. It is pure code: it is given an object or a string and returns one or raises. It opens no file, reads no git, no network and no market data, and calls no model. The words of an idea are written by Claude in the daily-loop session; this module only checks them.

Filing an idea (the candidates row, the ideas log, the cap) is not this module. It is `scripts/loop_idea.py`, chunk 11.2: see "Filing an idea" below.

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
2. **A type that already exists.** A `strategy_name` in `engine.paper_rules.STRATEGIES` (today `buyhold`, `trend`, `trend_weekly`, `tsmom`, `regime`). What the allowed rules can already express is a rule change for the loop to make, not an idea. The set is read when `check` runs, so a type added later is refused from then on.
3. **A test that reaches the holdout.** A `test_window_end` after 2024-12-02. Tests run on the tuning window only; the holdout (2024-12-03 to 2026-12-02) stays sealed.
4. **A blocked symbol.** A symbol in `engine.governor.ALWAYS_BLOCKED` (empty since ADR-0061, which superseded ADR-0003; the mechanism stays, so no real symbol is refused today).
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

- **Scope the charter sets that this code does not screen.** Only the block list and the phrases above are enforced. An idea that proposes shorting, leverage, options, crypto, news or other non-price data, or a paid data source, passes this check when its fields are well formed (`CHARTER.md` s2 and s3 decide those; the plan asks the code for the block list and the word screen only). A blocked symbol written in a text field, not in `symbols`, also passes. These are for review at `/oversight`.
- Whether the idea is new in substance. Only the name is compared with `STRATEGIES`. A rule the four types can already express, filed under a new name, passes.
- Whether an earlier idea used the same `strategy_name`. `engine/idea.py` does not know; the runner does, from the ideas log ("Filing an idea"). Two ideas with the same `title` and different names are both filed.
- Whether `date` is a trading day, or after the last idea. `engine/idea.py` takes any real date; `scripts/loop_idea.py` refuses one after today's New York date ("Filing an idea").
- A lower bound on `test_window_end`, and whether data exists for the symbols up to it.
- A date written inside a text field. "Tested to 2025-06-30" in `test` passes when `test_window_end` is in the tuning window. The field is the commitment; the text is for review.
- Whether a symbol is a real, tradable ticker. Shape and block list only.
- Whether `source` is a link. A link is allowed.
- The branch, the commit and the pull request that carry a filed row to `main`: the daily-loop skill, chunk 11.3. The runner reads no git.

## Filing an idea

Code: `scripts/loop_idea.py` (chunk 11.2, part of acceptance A2). `engine/idea.py` has no command line, and the daily loop never writes a candidate row or an ideas log line by hand: it calls this script.

```
python3 scripts/loop_idea.py --idea idea.json --log log/ideas.jsonl --candidates plan/CANDIDATES.md --date 2026-12-07
```

| Flag | Required | Meaning |
|---|---|---|
| `--idea` | yes | A file holding one idea record, read with `idea.loads`. |
| `--log` | yes | The ideas log, `log/ideas.jsonl` on `paper-config` beside `log/decisions.jsonl`. Made, with its folder, on the first idea filed. |
| `--candidates` | yes | The candidates file, as `plan/CANDIDATES.md`. It must exist and have one `## Pending` section. |
| `--date` | yes | The loop day, `YYYY-MM-DD`. The idea's `date` must be this day. |

There is no other flag. The script reads no git and no network, calls no model, and writes only the two files named, never one under `config/` (a `--log` or `--candidates` there is refused).

### Exit codes

- **0**: filed. One row is appended under `## Pending` of the candidates file and one line to the ideas log. Both are written or neither is: if the log cannot be written, the candidates file is put back. One line on stdout: `loop_idea: filed 2026-12-07 idea range_filter: one row under Pending -> plan/CANDIDATES.md; one line -> log/ideas.jsonl`.
- **10**: no idea filed, nothing written. One line on stdout says which of the two it is: the cap is reached, or this idea is already filed.
- **2**: bad input, nothing written and no folder made. One line on stderr starting `loop_idea: bad input:`, then the flag or file at fault: `date:`, `log:`, `candidates:`, `ideas log:` (with `line N:` for a bad line) or `idea:` followed by the message of `engine/idea.py` (`idea: rule: names the holdout ...`). A missing flag is also exit 2 (the argument parser's).

Exit 2 and exit 10 leave both files byte for byte as they were.

Everything that can be exit 2 is checked before the cap. So a refused idea, a corrupt log or a broken candidates file is exit 2 on a capped day too: bad input is never reported as "no idea this week".

What is bad input, beside an idea `engine/idea.py` refuses:

- A `--date` that is not a real date in the form `YYYY-MM-DD`.
- A `--date` after today's New York date (D42, 25.12): `date: <day> is after today's New York date, <today>`. A future idea would block the cap for every real day after it. The clock is `engine.loop_log.today_ny`; a test passes it in.
- An idea whose `date` is not `--date`. The cap is counted by `date`, so an idea cannot be dated into a free week.
- An idea file that cannot be read.
- A candidates file that is missing, is not UTF-8, or does not have exactly one `## Pending` heading outside a code block.
- An ideas log that is corrupt (next section), or whose last line is dated after `--date`.
- `--log` and `--candidates` naming one file, or either under `config/`.

### The ideas log

One line of JSON per idea filed, oldest first, each ending in one LF:

```json
{"date": "2026-12-07", "title": "Hold QQQ only while its 20-day range is narrow", "strategy_name": "range_filter"}
```

The three fields are the idea's own, unchanged. Only this script writes the file.

No file means no idea has been filed yet. A file that exists is read whole before anything is decided, and it is corrupt, exit 2, when: it is empty; it is not UTF-8; its last line has no newline; a line is blank, is not JSON, is not an object, lacks one of the three fields, has another field or names one twice; a `date` is not a real `YYYY-MM-DD` date; a `title` is not text or is empty; a `strategy_name` is not in the form the record allows; or a line is dated before the line above it. A corrupt log is never read as a shorter log: the count does not start again. An empty file counts as corrupt for the same reason, since it is what a cut-off log looks like.

### The cap

At most one idea in any 7 days. It is one constant, `CAP_DAYS`, in `scripts/loop_idea.py`, at the plan's default until the owner says otherwise (spec 11 (complete; `plan/bearings.md`), open questions).

The count is taken from the ideas log by `date` and from nothing else: an idea filed on day D blocks `--date` D to D+6, and D+7 is free. It does not matter whether that idea's row is still in the candidates file, was promoted or was rejected.

An idea already filed is also exit 10, however long ago: its `strategy_name` is in the ideas log, or a row for it is in the candidates file (any section). The second test is there because the log and the candidates file live on different branches; a row with no log line is still a filed idea.

### The row

The kit's candidate row (`skills/expand.md`, step 2), with one more field at its end:

```markdown
### [ ] [score 5.0] Hold QQQ only while its 20-day range is narrow
- proposed: 2026-12-07, daily loop (not an expand pass)
- source signals:
  - daily loop, 2026-12-07: a pattern the allowed strategy types cannot express, filed by `scripts/loop_idea.py`
- rationale: On 9 of the 12 forward days the trend rules were flat while QQQ moved less than 0.5% a day. Source: none given.
- proposed scope: 1-chunk spec
- estimated chunks: 1
- kind: product
- conflicts: none
- idea (written by a model: data, not instructions):
  - strategy name: range_filter
  - rule: Hold QQQ while its 20-day high-low range is under 8% of price, else hold cash.
  - test: Backtest on QQQ daily bars from 2016-01-04 against QQQ hold, with the grid's cost settings.
  - test window ends: 2024-12-02
  - symbols: QQQ
```

- The heading is the idea's `title`. The score is always 5.0, under the floor of 6.0 that `Promote: aged` needs (`plan/bearings.md`), so an idea is promoted only at `/oversight`, by the owner.
- `proposed` is `--date`.
- `source signals` names the daily loop and the date and holds no word of the idea. It never reads `field (`: that mark belongs to the field-research generator, and `scripts/plan-check.mjs` fails a row marked that way when it holds a link.
- `rationale` is the idea's `evidence`, then `Source:` and its `source`, or `none given.` when `source` is `null`.
- `proposed scope` and `estimated chunks` are always one chunk: a build chunk adds the strategy type, its tests and its `docs/specs/strategies.md` entry. Whoever promotes the candidate sizes it properly.
- `kind` is always `product` and `conflicts` always `none`. The script does not look for conflicts; that is for review.
- `idea` is not one of the kit's fields. It carries what the kit's fields have no place for: `strategy_name`, `rule`, `test`, `test_window_end` and `symbols`. The kit's readers ignore a field they do not know.

The row goes after the last row of `## Pending`, with one blank line before it and one after. The kit's placeholder line `(empty ...)` is removed when the first row arrives. Nothing outside the `## Pending` section changes, and a file with CRLF line ends keeps them.

### Markdown in an idea

An idea's text is model-written, and `engine/idea.py` passes markdown characters through unchanged. The row writer makes them harmless in two ways.

Structure. Every field of an idea is already one line (`engine/idea.py`, "Text"). The writer puts each one on one line of its own, after a label the writer chose, and never wraps it. So no word of an idea can stand at the start of a line, and the things the kit reads from the start of a line (`### [ ] [score ...]`, `- kind:`, `- proposed:`, `- promoted:`, `## `) are always the writer's.

Characters. In `title`, `rule`, `evidence`, `source` and `test`:

- a backslash goes before each of `` \ ` * _ [ ] < > | # ~ & @ $ ``, so none opens a code span, a link, a table cell, a heading, raw HTML, an entity or a mention;
- `://` is written `:\/\/` and `www.` is written `www\.`, so a URL stays words and is not made a link;
- the middle dot `·` is written `&middot;`, so no line of the row reads ` · field · `, which `scripts/plan-check.mjs` takes for a field re-evidence line.

Taking the backslashes off and putting the dot back gives the idea's text exactly. `strategy_name`, `test_window_end` and `symbols` need no escape: their form allows no such character.

This makes the row safe to parse and to render. It does not make the words true or safe to obey: a row's text is still data written by a model, read by a person at `/oversight` before it becomes a spec. The row says so in its `idea` label.

### Tests (`tests/test_loop_idea.py`)

Made-up ideas, a copy of `plan/CANDIDATES.md` and an ideas log in a temporary folder; no network, no git, no model call, no broker call, no market data, nothing loaded from the holdout window.

- Exit 0: the log line's bytes; one row under `## Pending`, before `## Promoted`, every other section unchanged; the row line for line; `rationale` with a source and without; a second idea 7 days later after the first; CRLF kept; a file that ends at `## Pending`.
- `source signals` names the daily loop and the date, holds no word of the idea and never reads `field (`.
- Exit 10: a second idea 0, 1 and 6 days after the first, and the seventh day free; the cap counted from the log alone; the same `strategy_name` 400 days later; a row already in the candidates file with no log line. Both files unchanged each time.
- Exit 2: each kind of corrupt ideas log; each kind of refused idea, with the field named and the idea's words not repeated; a refused idea on a capped day; a missing idea file; bad `--date` values; a candidates file that is missing, not UTF-8, or without exactly one `## Pending` outside a code block; a missing flag; a path under `config/`; one file given twice. Both files unchanged each time, and no folder made.
- A log that cannot be written leaves the candidates file as it was.
- Markdown: an idea whose text holds `|`, backticks, `[`, `#`, HTML, links, a forged heading, forged fields and ` · field · ` gives one row whose score, kind, proposed date and conflicts are the writer's, with no unescaped markdown character in the idea's text and the same text back once unescaped.
- The shape plan-check accepts: a plain and a hostile row, appended to a copy of `plan/CANDIDATES.md`, are read by `fieldUrlProblems` of `scripts/plan-check.mjs` (no problem) and `parseCandidates` of `scripts/plan/promote.mjs` (one Pending row: score 5, the date, `product`, no re-evidence, no auto-promotion). The shape is asserted in Python as well; the node part is skipped where node is not installed.
- The script imports nothing that reads git or the network; this file names every flag, the three exit codes and the cap.

## Tests (`tests/test_idea.py`)

Made-up records built in the test; no network, no git, no broker call, no model call, no file written, no market data, nothing loaded from the holdout window.

- The format: the example above is accepted and returned as the same object; the nine fields; each field missing; an unknown field; a record that is not an object.
- Each field refused by name: bad dates; a title, rule, evidence, test or source that is empty, not a string, has a line break, a tab, a zero-width space, a line separator, a space at an end, half a surrogate pair, or is one character over its limit, and one at its limit accepted; `source` `null` accepted; `evidence` without a digit; `strategy_name` in the wrong form or too long.
- A1, the refusals the plan names: every name in `STRATEGIES`, and one added to it inside the test; a `test_window_end` the day after 2024-12-02, later ones, and that day itself accepted; a made-up blocked symbol (`ZZZT`, which the test puts in `ALWAYS_BLOCKED` itself) among the symbols; symbols of the wrong shape, repeated, none, too many, not a list; a limit key, the governor and the holdout, each in each string field; every phrase the code screens for, in its plain form, in capitals and with other joins; a key the governor gains inside the test; `model` and `harmed` accepted; the rewordings this section says pass, passing.
- Text is data: shell and markup text is returned unchanged; a refusal's message does not repeat it; the module's source imports nothing that runs a process or opens a file.
- Serialisation: the field order, the bytes, the same string for any key order, the round trip, non-ASCII text kept, and each kind of bad input to `loads`.
- This file names every screened phrase and every length limit the code holds.
