# 42 — The three ledgers record why: refusal facts, the inputs behind an ETF weight, an exit reason and an agent's hold

> The ledger writers of the daily ETF run, the stock day trader
> and the crypto day trader record the reasons the cockpit's
> reason sheet cannot show today, each as an added field that
> old lines do without. Nothing is back-filled and no order path
> changes.

## Why

The owner asked (round 17, bundle 7, 2026-12-14) to click a
buy, sell, stop-out, governor refusal or agent decision on the
cockpit and read why. Asked what now (bundle 10, answer 26), the
owner chose "Plot the ledger changes now": a separate plan, no
code yet, while the cockpit build continues unchanged
(`docs/interview/round-17.md`).

What the three ledgers write today, read from the code and from
the last lines of `origin/paper-ledger`, `origin/daytrade-ledger`
and `origin/crypto-ledger` on 2026-12-14:

- **A refusal has sentences, not numbers.** The governor
  returns `Decision(allowed, reasons)`, `reasons` a list of text
  (`engine/governor.py`, `_check`, `check`). The adapter writes a
  `refusal` record with `source`, `reasons`, `order`, `broker`
  (`engine/alpaca_adapter.py`, `_refuse`). The two order scripts
  write `reasons` as `code: sentence` and `codes`, plus the
  decision (`scripts/daytrade_order.py` `_refusal`,
  `scripts/crypto_order.py` `_refusal`). The limit, the value
  measured and the order's size are inside the sentence, or not
  there (the sentence "order notional exceeds max_order_pct of
  equity" names no number).
- **The ETF `decision` line has the rule label and the target
  weights, not what made the weight.** It holds `source`,
  `experiment`, `strategy`, `symbol`, `targets`, `rules`,
  `signal_date`, `dry_run`, `intended_orders`, `skipped_small`
  (`scripts/daily_paper_run.py`, `write_decision`). For the rule
  in force (`QQQ hold + vol target 15%`) the weight comes from
  `VolTarget.scale` (`engine/strategies.py`): a realised
  volatility over a look-back, capped and cut to a step. None of
  those numbers is written.
- **A crypto stop fill and both day-trading flattens have no
  reason field.** The crypto stop is placed by `_place_stop`
  (`scripts/crypto_order.py`) with the id `<coid>-stop`; the
  order record the adapter writes carries `order`, `broker`,
  `client_order_id`, `sent_as` and the price fields
  (`submit_crypto_stop_limit_sell`, `_crypto_send` in
  `engine/alpaca_adapter.py`). The flattens send their sells with
  the id `<prefix><date>-f-<n>-<uuid>` (`scripts/daytrade_flatten.py`,
  `scripts/crypto_flatten.py`) and write one `flatten_run` note.
  The fill that follows carries the id and nothing else
  (`_refresh_one`).
- **An agent's hold is not logged anywhere.** The two traders
  log a candidate and a departure as local files that the
  cockpit's Worker cannot read (`results/daytrade/candidates`,
  `results/daytrade/departures`; skills `day-trader`,
  `crypto-trader`). A sell by the agent is a ledger `decision`
  with its `reason` (ADR-0062); a hold is not.
- Already enough: a buy decision carries `reason` and `inputs`;
  an agent sell carries its reason; a crypto target sell carries
  a `target_sell` note with `reason`; a stock bracket leg fill
  carries `leg`; the loop's keep-or-change is on
  `paper-config:log/decisions.jsonl`. This spec adds nothing to
  those.

No open spec owns all three writers. Spec 35 owns the stock
day trader, spec 37 the crypto one, the daily run has no open
spec, and the governor and ledger specs are complete. So the
work is a new spec, with spec 41 (the cockpit) read in its last
chunk only.

## Design

**Fields are added, never changed or removed** (the rule of
this spec; `docs/specs/ledger.md` says the ledger never looks
inside a payload). A record without the new fields is as valid
as before: `engine.ledger` `verify` and the head record are
untouched, the canonical JSON and the hash are the same
functions. A reader that does not know a field ignores it. Every
chunk after the first keeps its tests against the fixtures of
42.1.

**Reasons are recorded at the time.** The code or agent that
acts writes the reason in the same call that writes the record.
Nothing is back-filled and nothing is invented for lines already
written; an old line shows "No reason on record" on the sheet.

**No limit is typed into code.** A refusal's limit value is the
number the governor read from the `limits` dictionary it was
handed (loaded from `config/limits.yaml` by
`engine.governor.load_limits`), or the value the order script read
from its track's config file. Nothing edits `config/limits.yaml`.

**No order path changes.** Only what is written to the ledger
moves. Each chunk proves it three ways: the existing tests of
the path pass without an edit; one new test per writer runs the
path on a fixed input twice, once as before and once with the
new field, and checks that the request sent to the broker, the
order of the records and every record apart from the added
fields are equal byte for byte (the test helper of 42.1 drops
the added fields); and the chunk touches no function that
decides to send. These are paper-trading scripts: nothing here
places, cancels or modifies a real order.

**The added fields** (names are the contract; types in brackets):

| Gap | Record | Field |
|---|---|---|
| Refusal | `refusal` payload, all three writers | `facts` [list of `{code: str, rule: str, limit_key: str or null, limit: number or null, cap: number or null, measured: number or null, unit: "usd" or "pct" or "count" or "shares" or "coins"}`], `order_size` [`{symbol: str, side: str, qty: number, est_price: number or null, notional_usd: number or null}`] |
| ETF weight | `decision` payload of `daily_paper_run` | `inputs` [`{rule: str, as_of: str date, window: int, measured: {name: number}, steps: [{name: str, value: number}], weight: number}`] |
| Exit reason | `order` payload written by the adapter for a sell | `why` [`{kind: "stop" or "flatten", rule: str, at: str or null, stop_price: number or null, parent_client_order_id: str or null, source: str}`] |
| Hold | `note` payload with `msg` `agent_hold` | `source`, `symbol`, `qty_held`, `reason` [str, the agent's words], `inputs` [list of `{kind, ref, time}` as `sell --input` takes], `at` [UTC time] |

`facts[].code` is the order script's own code where one exists
(`zero_qty`, `position_cap`, `cash_short`, `governor`) and for a
governor reason a stable word of this spec's (`max_order`,
`max_position`, `risk_per_trade`, `daily_loss_stop`,
`drawdown_halt`, `derisk`, `permanent_stop`, `max_orders_per_day`,
`short`, `blocked_symbol`, `asset_class`, `not_armed`). `limit` is
the number as the file holds it (for example the percent),
`cap` the figure the measured value was compared with after any
share of equity (dollars), so the sheet shows both without a
sum. A rule with no number (a blocked symbol) has `null` for
`limit`, `cap` and `measured`.

**The refusal fields come from the governor.** `Decision` gains
`facts`, a tuple that defaults to empty and is filled in the same
`if` that adds each reason, from the variables that `if` already
compares. `allowed` and `reasons` are built as before. The two
order scripts add the same shape for their own checks that have a
number (sizing, the pot's position cap, cash), from the `sized`
values they already compute.

**The ETF inputs come from the rule.** Each strategy gets a
method that returns the numbers its weight was made from, using
the same helper as the weight (so the number written is the
number used; `VolTarget.scale` is split into a measuring part and
the cut, and `scale` returns the same value as before). The run
writes `inputs` next to `targets`.

**The exit reason comes from the caller.** The sell methods of
the adapter (`sell_by_prefix`, `submit_crypto_stop_limit_sell`,
`submit_crypto_market_sell`) take an optional `why` and write it
on the `order` record they already write. The fill is joined to
its order by `client_order_id`, as the sheet already joins a
decision to its fills; the fill record itself is not changed. A
stop's `why` is built by `_place_stop` from the decision's stop
and the parent id; a flatten's by the flatten script from the
time its config holds.

**A hold is written by the order script, on a cap.** Each order
script (`scripts/daytrade_order.py`, `scripts/crypto_order.py`)
gets `hold add --symbol S --reason TEXT --input KIND REF TIME`,
shaped like `sell`. It writes one ledger `note` with `msg`
`agent_hold` and nothing else: no broker is built, no order is
sent, no cancel is made. It refuses when the symbol is not held
by the pot, when the pot's ledger cannot be read, when the last
`agent_hold` for that symbol is younger than the gap, or when
the session has used its notes; and from the flat-by time on (the
flatten holds the ledger then, as for `sell`). The gap and the
count are keys of the track's own config file. A refused hold
writes nothing to the ledger, so the ledger cannot fill with
them. The session skills tell the agent when to run it (42.10).

**Decisions made upfront (do not ask).**

- The reason sheet joins by `client_order_id`: the exit reason
  sits on the order record, not on the fill.
- A hold is a `note`, not a new ledger `kind`: `KINDS` in
  `engine/ledger.py` stays closed (`docs/specs/ledger.md`).
- The hold is only for a position the pot holds. A candidate the
  agent skips is already in the local candidates file and stays
  there.
- The fields are written on a dry session's lines too, where the
  line is written at all.

## Contracts

- The six fields of a record, the canonical JSON, the hash and
  the head record do not change (`engine/ledger.py`).
- `Decision(allowed, reasons)` keeps its two fields, their order
  and meaning; `facts` is a third, with a default.
- The names of the added fields in the table above.

## Acceptance

- **A1** For each of the three writers a fixture of a line as
  written before this spec (taken from the shape on the ledger
  branch with ids and amounts changed, no key or account number)
  passes `engine.ledger` `verify`, is read by the pots
  (`engine/daytrade/pot.py`, `engine/cryptotrade/pot.py`,
  `engine/slice.py`), `engine/reconcile.py`, the weekly review
  and the dashboards, and a test helper drops the added fields
  from a record so a later test can compare a path before and
  after.
- **A2** `check` returns, beside the same `allowed` and
  `reasons` as before on every case of the governor's tests, a
  `facts` entry for each reason that compares a number, with the
  limit read from the `limits` it was given and the measured
  value; no limit number appears as a literal in the new code.
- **A3** A governor refusal written by the adapter (`submit`, the
  bracket, the crypto sends) carries `facts` and `order_size`, and
  a refusal that is not the governor's carries none.
- **A4** A refusal written by `daytrade_order.py` or
  `crypto_order.py` carries `facts` (the governor's, and the
  script's own for `zero_qty`, `position_cap` and `cash_short`)
  and `order_size`.
- **A5** The ETF `decision` line carries `inputs` for the rule
  that made `targets`, and `targets` are equal to what the run
  wrote before on every case of the run's tests.
- **A6** The adapter's sell methods take an optional `why` and
  write it on the `order` record; called without it, they write
  the record they wrote before.
- **A7** A crypto stop's order record and a crypto flatten's
  order record carry `why`, with the stop price read from the
  decision and the flat-from time read from the config.
- **A8** A stock flatten's order record carries `why`, with the
  flat-by time read from the config.
- **A9** `hold add` on both order scripts writes one `agent_hold`
  note, refuses past the gap and the count, and writes nothing
  when it refuses; no broker is built and no request is sent.
- **A10** The `day-trader` and `crypto-trader` skills tell the
  session when to run `hold add` and that a refusal or failure of
  it never stops or delays an order, as `departures add` does.
- **A11** The cockpit's reason sheet shows each new field when the
  record has it, shows "No reason on record" when it does not,
  and a test fails when the page shows reason text that is not in
  the fixture's records.

## Open questions

1. Does telling the agents to log a hold need the owner's word?
   It changes what a live session does (an extra command, and
   the agent's reason text lands on a public ledger branch,
   ADR-0060). Default: yes. The code (42.9) is built, the skill
   text (42.10) waits in Held until the owner agrees. Confidence
   65 that the owner wants to be asked.
2. How often may a hold be written? Default: one for a symbol
   in 30 minutes and 12 in a session, both keys of the track's
   config file (`hold_gap_minutes`, `hold_notes_per_session`).
   They limit a log, not money. Confidence 55 on the numbers.
3. What counts as a hold? Default: the agent looked at a held
   position and chose to keep it (no sell, stops untouched), with
   what it read. Not a skipped candidate (already in
   `results/.../candidates`) and not a day with no entry.
4. Should the exit reason also be copied onto the fill? Default:
   no; join by `client_order_id`. Copying makes the adapter read
   the ledger at every refresh. Confidence 70.
5. The daily ETF line: should `inputs` also be written on a dry
   run's `decision` line? Default: yes, the same function writes
   both lines.

## Chunks
Measure: 11 open · 0 closed · next A12

- [ ] **42.1** Old lines of the three ledgers stay valid, and a helper that drops the added fields · S · closes A1 · needs —
  - New fixtures and `tests/test_ledger_fields_old_lines.py`;
    the helper lives in `tests/` (a single list of the added
    field names, used by every later chunk).
  - Existing readers: `engine/daytrade/pot.py`,
    `engine/cryptotrade/pot.py`, `engine/slice.py`,
    `engine/reconcile.py`, the weekly review, the dashboards;
    `cockpit/public/core.js` is named in 42.11, not here.
- [ ] **42.2** The governor says what it measured · M · closes A2 · needs 42.1
  - `engine/governor.py` (`Decision.facts`, each rule's `if`),
    `tests/test_governor.py`: every existing case gives the same
    `allowed` and `reasons`; each numeric rule has a case that
    checks `limit`, `cap` and `measured` against the `limits` it
    was handed, and a test that the new code holds no number
    from `config/limits.yaml` as a literal.
  - `docs/specs/governor.md` gets one paragraph on `facts`.
- [ ] **42.3** The adapter's governor refusal carries the facts and the order's size · S · closes A3 · needs 42.2
  - `engine/alpaca_adapter.py` `_refuse` and its callers
    (`submit`, `submit_bracket`, `_crypto_checks`);
    `tests/test_alpaca_adapter.py`,
    `tests/test_alpaca_adapter_crypto.py`; the daily run's
    refusal (`tests/test_daily_paper_run.py`) is the same path.
- [ ] **42.4** The two order scripts' refusals carry the facts and the order's size · M · closes A4 · needs 42.2
  - `scripts/daytrade_order.py` and `scripts/crypto_order.py`:
    `Reasons.add`, `_refusal`, the governor reasons and the
    sizing codes; `tests/test_daytrade_order.py`,
    `tests/test_crypto_order.py`.
- [ ] **42.5** The ETF decision line carries the inputs behind the weight · M · closes A5 · needs 42.1
  - `engine/strategies.py` (the measuring part of
    `VolTarget.scale` and the same for the trend and hold
    rules), `scripts/daily_paper_run.py` `write_decision`;
    `tests/test_strategies.py`, `tests/test_daily_paper_run.py`.
- [ ] **42.6** The adapter's sell methods take an exit reason · S · closes A6 · needs 42.1
  - `engine/alpaca_adapter.py` `sell_by_prefix`,
    `submit_crypto_stop_limit_sell`, `submit_crypto_market_sell`,
    `_crypto_send`; `tests/test_alpaca_adapter.py`,
    `tests/test_alpaca_adapter_crypto.py`.
- [ ] **42.7** A crypto stop and a crypto flatten write their reason · M · closes A7 · needs 42.6
  - `scripts/crypto_order.py` `_place_stop`,
    `scripts/crypto_flatten.py`; `tests/test_crypto_order.py`,
    `tests/test_crypto_flatten.py`.
- [ ] **42.8** A stock flatten writes its reason · S · closes A8 · needs 42.6
  - `scripts/daytrade_flatten.py`; `tests/test_daytrade_flatten.py`.
- [ ] **42.9** `hold add` writes an agent's hold, on a cap · M · closes A9 · needs 42.1
  - `scripts/daytrade_order.py`, `scripts/crypto_order.py`, the
    two config loaders (`engine/daytrade/config.py`,
    `engine/cryptotrade/config.py`) and their config files for
    the two keys; `tests/test_daytrade_order.py`,
    `tests/test_crypto_order.py`. Open question 2 sets the
    numbers.
- [ ] **42.10** The two trader skills tell the session to log a hold · S · closes A10 · needs 42.9
  - `.claude/skills/day-trader/SKILL.md`,
    `.claude/skills/crypto-trader/SKILL.md`. Held for the
    owner's word (open question 1).
- [ ] **42.11** The reason sheet reads the new fields · M · closes A11 · needs 42.3, 42.4, 42.5, 42.7, 42.8, 42.9
  - `cockpit/public/core.js` and the sheet's page code,
    `cockpit/test/`: the facts, the inputs, the exit reason and
    the hold, each shown only when present. It extends the
    reason sheet of spec 41, whose chunk (in
    `plan/pending/plot-reason-sheet.md`, not numbered yet) is not
    a `needs` here because a pending id cannot be named. Held
    until that chunk is closed; when it settles, add its number
    to this chunk's `needs`.
