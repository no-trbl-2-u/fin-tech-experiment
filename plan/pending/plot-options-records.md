---
date: 2026-12-19
---
## Edit plan/43-options-spread-paper-stage.md
~~~ old
- The session trace and call log of plan 40 for this pot.
~~~
~~~ new
~~~

## Add plan/40-trading-analytics.md
~~~ acceptance
- **A?osp-ignore** `data/spreadtrade/` and the five record folders `results/spreadtrade/{calls,candidates,analytics,stamps,traces}/` are git-ignored, `results/spreadtrade/<day>.json` and `.md` are not, and a test pins both with `git check-ignore`.
- **A?osp-calls** Every `main` of the pot's scripts except the three plan 44 scripts is wrapped by the pot's own call log: one names-only line a call in `results/spreadtrade/calls/<UTC date>.jsonl`, the guard's in `calls/guard/<NYdate>.jsonl`; output and exit codes are unchanged; a test fails on a pot script whose `main` is not wrapped.
- **A?osp-candidates** `spread_order.py candidates add` writes one line a looked-at underlying to `results/spreadtrade/candidates/<NYdate>.jsonl` with no broker built, no key read and the ledger and config never opened; only the six allowed skip codes are accepted.
- **A?osp-skill-records** The options-trader skill has the sections "Candidates (spec 40)" and "End-of-session records (spec 40)", added without changing a line; a failure of a record never stops the session or delays a close; the dry session writes no analytics, stamp or trace.
- **A?osp-analytics** `spread_analytics.py --date` writes `results/spreadtrade/analytics/<date>.json` from the pot's ledger alone, with one TRADE record for each unit closed that NY day and one for each unit still open, a DAY record, shadow units marked hypothetical and left out of every result, the same bytes on a second run, and exit 2 for a date inside the sealed window.
- **A?osp-weekly** The weekly review fills `tracks.options_trader.analytics` from the pot's analytics, calls, guard calls, candidates, stamps and traces, each block null with a why when nothing was recorded, and the reader stays read-only.
- **A?model-from-trace** When a stamp's model is "unknown" or missing, the weekly what-changed block names the model with the most output tokens in the same day's trace and says "model from the trace".
- **A?crypto-departures** The crypto track logs each departure from a skill step to `results/cryptotrade/departures/<date>.jsonl`; the crypto analytics, the weekly coin reader and the crypto-trader skill carry it as the stock track's do.
~~~
~~~ chunks
- [ ] **40.?osp-ignore** The options pot's data and record folders are git-ignored, as its comments say · S · closes A?osp-ignore · needs —
  - `.gitignore`, a new test pinning it with `git check-ignore`, the code comments that claim it already was.
- [ ] **40.?osp-calls** The options pot's scripts write a call log, the guard its own · M · closes A?osp-calls · needs —
  - `engine/spreadtrade/calllog.py` (copy of the crypto one), `tests/conftest.py`, `tests/test_calllog_test_isolation.py`, `tests/test_spread_calllog.py`.
  - `scripts/spread_order.py`, `spread_ledger.py`, `spread_report.py`, `spread_whatif.py`, `spread_guard.py` (calls_dir `calls/guard`); not `spread_cost_sample`, `spread_model_check`, `spread_test_run`.
- [ ] **40.?osp-candidates** The options session logs each underlying it looked at · M · closes A?osp-candidates · needs 40.?osp-calls
  - `engine/spreadtrade/candidates.py` (copy), `spread_order.py candidates add`, `tests/test_spread_candidates.py`.
- [ ] **40.?osp-analytics** The options pot writes a day's analytics from its ledger · M · closes A?osp-analytics · needs 40.?osp-calls
  - `scripts/spread_analytics.py`, `tests/test_spread_analytics.py` from a fixture ledger with a multi-day hold, `tests/test_spread_trade_isolation.py` lists.
- [ ] **40.?osp-skill-records** The options-trader skill ends a session with the records · S · closes A?osp-skill-records · needs 40.?osp-candidates, 40.?osp-analytics
  - `.claude/skills/options-trader/SKILL.md`, `tests/test_options_trader_skill.py`, `docs/experiments/options-spread-paper-stage-2026-12-17.md` (one dated line).
- [ ] **40.?osp-weekly** The weekly review shows the options track's analytics · M · closes A?osp-weekly · needs 40.?osp-analytics
  - `scripts/weekly/options_track.py` `analytics()`, `scripts/weekly_review.py` (`--options-stamps-dir`, `--options-trace-dir`), `tests/test_weekly_review.py`, the dashboard builder only as needed.
- [ ] **40.?model-from-trace** The what-changed block takes an unknown model from the day's trace · S · closes A?model-from-trace · needs —
  - `scripts/weekly/analytics_blocks.py` `what_changed_block`, its tests.
- [ ] **40.?crypto-departures** The crypto track logs its departures from the skill · M · closes A?crypto-departures · needs —
  - `engine/cryptotrade/departures.py`, `crypto_order.py departures add`, `crypto_analytics.py`, `scripts/weekly/coin_track.py` `departures_block`, `.claude/skills/crypto-trader/SKILL.md`, `tests/test_crypto_trader_skill.py`, one dated line in the crypto stage's experiment entry.
~~~

## Add plan/42-ledger-reasons.md
~~~ acceptance
- **A?osp-old-lines** One fixture of each options ledger line as written today (refusal, decision, order, fill, close_request, marks, shadow_open, guard_run, assignment_seen) passes `engine.ledger verify` and is read by the pot, the day report, the what-if and the weekly options reader; the drop-added-fields helper knows the options fields.
- **A?osp-refusal-facts** A refusal written by `spread_order.py` carries `facts` for its own numeric checks, with limits read from `config/options_spread.yaml`, the governor's facts, and `order_size`; reasons, codes and the order path are unchanged.
- **A?osp-close-why** A `close_request` and a close's dry run carry `why` (kind, rule, at, mark, target_net, stop_net, exit_by, source) computed by the script from the unit's due list, the guard passing source guard; `reason` text and the order path are unchanged.
- **A?osp-hold** `spread_order.py hold add` writes one `agent_hold` note, refusing on an unheld unit, an unreadable ledger, a hold too soon after the last, the session's cap, or from the guard time, and builds no broker.
- **A?osp-hold-skill** The options-trader skill tells the session when to run `hold add`.
~~~
~~~ chunks
- [ ] **42.?osp-old-lines** Old options ledger lines stay valid, and the helper knows the options fields · S · closes A?osp-old-lines · needs 42.1
  - Fixtures, `engine/ledger` helper of 42.1, tests for pot, report, what-if and weekly reader.
- [ ] **42.?osp-refusal-facts** The options order script's refusals carry the facts and the order's size · M · closes A?osp-refusal-facts · needs 42.2, 42.?osp-old-lines
  - `scripts/spread_order.py`, `config/options_spread.yaml` read only, byte-equal request test.
- [ ] **42.?osp-close-why** An options close writes why it was due · S · closes A?osp-close-why · needs 42.?osp-old-lines
  - `scripts/spread_order.py` close, `scripts/spread_guard.py` passes source guard.
- [ ] **42.?osp-hold** `hold add` writes an options agent's hold, on a cap · M · closes A?osp-hold · needs 42.9
  - `scripts/spread_order.py`, `config/options_spread.yaml` (`hold_gap_minutes` 30, `hold_notes_per_session` 12) and its loader.
- [ ] **42.?osp-hold-skill** The options-trader skill tells the session to log a hold · S · closes A?osp-hold-skill · needs 42.10, 42.?osp-hold
  - `.claude/skills/options-trader/SKILL.md`, `tests/test_options_trader_skill.py`. Not built now: waits with 42.10 on spec 42 question 1.
~~~

## Decisions
- **D?osp-records-own-modules** · 2026-12-19 · The options pot gets its own `engine/spreadtrade/calllog.py` and `candidates.py`, copies of the crypto ones, and imports nothing from `engine/daytrade` or `engine/cryptotrade`; it shares only `engine/analytics_shapes.py` and the stamp and trace scripts. *Why:* the isolation tests, and the crypto precedent (D?crypto-records-own-modules). Confidence 90. `[needs-user-call]`
- **D?osp-guard-calls-own-file** · 2026-12-19 · `spread_guard.py` is wrapped with `calls_dir` `results/spreadtrade/calls/guard`, so its separate scheduled session writes its own day file named by the New York date. *Why:* two sessions writing one file would collide on a branch. Confidence 75. `[needs-user-call]`
- **D?osp-skip-codes** · 2026-12-19 · Allowed skip reasons are the shared list's subset no_setup, spread, cap, time, earnings_to_come, halt; a leg too wide, crossed or stale is `spread`; thin open interest or a stock under the floor seen before sending is `no_setup` and the note says which. The shared list gains no code. *Why:* the list is pinned by tests. Confidence 60. `[needs-user-call]`
- **D?osp-exit-kinds** · 2026-12-19 · Exit kind comes from the close's `why.kind` when present, else the reason text: "guard: exit_by" is `flatten` (the time exit), target is `target`, stop is `stop`, anything else `other`. *Why:* the shape has no exit_by kind and the guard's close is the time exit, as the stock flatten. Confidence 65. `[needs-user-call]`
- **D?osp-analytics-ledger-only** · 2026-12-19 · The options analytics reads the pot's ledger alone: no bars, key or network; the DAY benchmark return is null (SPY stays in the day report's daily closes); a skipped underlying names no spread, so passed_over is empty and says why. *Why:* spreads are held for days and quoted by the ledger's marks. Confidence 70. `[needs-user-call]`
- **D?osp-records-landing** · 2026-12-19 · The five record folders are git-ignored and the session lands its day's five files by name with `git add -f` beside the note, never the ledger. Whether they merge on their own stays the owner step already listed in spec 43. *Why:* the crypto precedent (D?crypto-records-ignored-landed-by-name). Confidence 70. `[needs-user-call]`
- **D?model-from-trace-reader-only** · 2026-12-19 · The model fix is in the weekly reader only: no skill or stamp change. *Why:* a scheduled session may not see its model id, and the trace already holds token counts by model. Confidence 75. `[needs-user-call]`
- **D?crypto-departures** · 2026-12-19 · The crypto track gets the stock track's departures log (copy, own folder, git-ignored, landed by name). *Why:* the owner asked on 2026-12-19 for every track to log its decisions and failures; the stock track already logs departures. Confidence 85.
- **D?options-records-slot** · 2026-12-19 · The chunks sit in table order, no Asap entry, and are built at once in the same pull request. *Why:* the owner's word of 2026-12-19: plan it, build it in parallel, merge it. Confidence 90.
- **D?osp-hold-skill-waits** · 2026-12-19 · The options skill's hold line waits with 42.10 for spec 42 question 1 and is not built now. *Why:* the stock and crypto skills' wording is the owner's open question. Confidence 85.

## Notes
- Plotted on the owner's ask of 2026-12-19 that every track log its decisions and failures; the chunks except 42.?osp-hold-skill are built in the same pull request (owner's word: plan it, build it in parallel, merge it). A chunk with no number cannot be closed, so their closes follow once they are numbered.
- Built in this pull request (no close files, ids are placeholders): 40.?osp-ignore, 40.?osp-calls, 40.?osp-candidates, 40.?osp-skill-records, 40.?osp-analytics, 40.?osp-weekly, 40.?model-from-trace, 40.?crypto-departures, 42.?osp-old-lines, 42.?osp-refusal-facts, 42.?osp-close-why, 42.?osp-hold. Not built: 42.?osp-hold-skill (waits on spec 42 question 1 with 42.10); 42.10 and 42.11 also wait on the owner.
- `[needs-user-call]` decisions made by the lanes: skip codes for options (D?osp-skip-codes, 60); calllog `subdir` for the guard file; spread_analytics trade is one unit cycle, exit kinds (exit_by is flatten), R and excursion rules, spread at entry; model-from-trace tie rule; why.kind order and `--source` flag; facts unit `count` for rules with no number; order_size before sizing; crypto coin_track imports engine.cryptotrade.departures; inputs is a list per rule layer (42.5); hold-number judgment calls in 42.9 apply to the options hold; cockpit limits.json regenerated for the hold keys.
