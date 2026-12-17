# 43 — An options trader holds two-leg spreads in a separate $2,000 paper pot, picked by a daily AI session, each spread one unit of risk with a capped loss

> A scheduled Claude session, once each market day, picks debit
> and credit spreads on SPY, QQQ, IWM and liquid stocks, writes a
> decision file for each and sends it only through a spread order
> script, as one two-leg order at a net price. A spread is held
> days to weeks and closed before its expiry day. The pot is
> $2,000 of virtual money with its own ledger, apart from the
> other three. One spread may lose 5% of the pot, all open spreads
> 75%, and new spreads stop for the day at a 10% loss. Paper only.
> Built beside plan 44's past-data test, not after it (ADR-0069).

## Why

On 2026-12-17 the owner asked for an options track, chose two-leg
spreads, answered an interview round (`docs/interview/round-19.md`;
ADR-0069, Proposed) and said "Plot and build now". None of the
three tracks can do it:

- The Alpaca adapter refuses every `us_option` order
  (`engine/alpaca_adapter.py`, `submit`).
- The governor takes one symbol, one quantity and one price, and
  refuses any sale of more than is held (`engine/governor.py`).
  A spread sells one option.
- Both pots keep one lot per symbol, long only, with no x100
  (`engine/daytrade/pot.py`, `engine/cryptotrade/pot.py`).
- Both pots are flat by the day's end and rest a stop at the
  broker. A spread is held for weeks and Alpaca has no stop order
  for a spread.

## What exists

Mapped 2026-12-17, with a rough share that carries over:

- `engine/ledger.py` and the pot ledger scripts: a hash-chained
  ledger on its own branch, append-only, never forced (95%).
- The order scripts' skeleton: refusal records, ledger-first
  writes, injected dependencies for tests, `status`, `refresh`
  (60%).
- The pots: equity from the pot's own ledger, the day's loss,
  the peak and the 15%, 10% and 22% latches (50%). Lots, fills
  and marks are single-leg.
- The adapter: paper-only guards, ledger-first send, the
  pending-order follow-up, prefix reads, cancel by id (55%).
  `alpaca-py` 0.45.0 has `OptionLegRequest` and
  `OrderClass.MLEG`.
- The governor: block list, latches, the daily stop, the order
  count, OCC symbols (45%).
- `engine/options.py`: OCC parsing (`parse_occ`, `compact_occ`).
- The paper account: options level 3, read 2026-12-17.

The smallest version on what exists is the stock pot's order
cycle (decision file, script, ledger, report) with new parts only
where a spread differs: the two-leg order, the spread check, the
pot's units, the marks and the exits.

## Design

### Decisions made upfront (do not ask)

1. **Separate pot, same account.** Orders carry the client order
   id prefix `osp-`; ledger records carry
   `broker: "alpaca_paper_osp"`; the ledger lives on the branch
   `spread-ledger`. Code is in `engine/spreadtrade/` and
   `scripts/spread_*.py`, copied from the other pots, not
   imported (their isolation tests forbid a shared import).
   `engine/dt_filter.py` learns the prefix, so the daily paper
   run does not read the pot's options or cash as its own.
2. **A spread is one unit.** Its key is underlying, expiry,
   right and the two strikes. The pot, the governor, the
   reports and the ledger count units, never single legs. No
   script has a single-leg order path.
3. **Orders.** One Alpaca multi-leg order (`order_class: mleg`),
   limit, `day`, two legs at ratio 1:1, whole contracts. Opening
   buys one leg and sells the other; closing is the reverse,
   again as one order. The price is the net price a share,
   always positive in our records, with `net_side` debit or
   credit. An order that does not fill lapses at the close; the
   session may cancel it and send a new decision at a new price
   (D?osp-orders).
4. **The governor.** A new pure function `check_spread` in
   `engine/governor.py`, failing closed like `check`, which is
   unchanged. It applies the shared rules (mode, asset class,
   block list, permanent stop, halt latch, daily stop, order
   count), then the spread's own: both legs are OCC symbols of
   one underlying, one expiry and one right; two strikes; the
   net price is above 0 and below the width; the kind matches
   the strikes. An opening order's most possible loss
   (debit: the net price; credit: the width less the net price;
   times 100, times contracts) must fit three rooms: 5% of
   equity for this spread, 75% of equity for all open spreads
   together, and the pot's free cash. Both shares halve under
   the de-risk latch. A closing order must match a held unit
   and passes under any latch. `allow_short` stays false and is
   not read: the sold leg passes only because the bought leg of
   the same order covers it. With no `spread_max_loss_pct` or
   `spread_open_risk_pct` in the limits every spread is refused,
   so the shared `config/limits.yaml` alone allows none
   (D?osp-governor).
5. **Limits.** The pot's numbers are in
   `config/options_spread.yaml` and are passed to the governor in
   memory, as the other pots do. `config/limits.yaml` is not
   edited. 5% a spread, 75% in open spreads, a 10% day stop
   (closing stays allowed), de-risk at 15% below the peak until
   within 10%, halt at 22% until the owner clears it.
6. **The day is the New York date.** The session may send orders
   from 10:00 to 15:30 New York on a market day; the scheduled
   start is 10:15.
7. **Marks are ledger records.** A spread held for weeks moves
   without any fill, so the script writes a `marks` note with
   every open unit's net value each time it reads quotes
   (`refresh`, `status --mark`, the guard). Equity, the day's
   loss and the latches are computed from fills and marks alone,
   so a replay from the ledger gives the same numbers. The day's
   start is the equity at the last fill or marks record before
   today. A unit's value a share is the bought leg's mid less
   the sold leg's mid, kept between 0 and the width (the free
   feed read $100 for a spread that can be worth at most $100,
   and $35 for its neighbour). A leg with no fresh quote keeps
   the unit's last mark and the equity is flagged `stale`
   (D?osp-marks).
8. **Quotes.** Alpaca's free option feed (`indicative`). An open
   needs both legs quoted, neither crossed, each no older than
   `max_quote_age_s`, each leg's quoted width inside the floor,
   and a net mid inside 0 and the width. The script refuses when
   the net mid has moved past the decision's limit by more than
   `max_price_move_frac` of the width.
9. **Underlyings and the floor.** SPY, QQQ and IWM always. A
   stock passes when its 20-day median dollar volume is at least
   $500 million and its price at least $20. Every leg, ETF or
   stock, needs open interest of at least 500 contracts and a
   quoted width of at most 10% of its mid or $0.10, whichever is
   larger. Each number is a dial in the pot file (D?osp-floor).
10. **The decision file.** Keys: `underlying`, `kind` (debit or
    credit), `right` (call or put), `expiry`, `long_strike`,
    `short_strike`, `limit_net`, `target_net`, `stop_net`,
    `exit_by`, `reason`, `inputs`, `written_at`. The expiry is 14
    to 42 days away; `exit_by` is no later than the last market
    day before the expiry. The script, not the session, sets the
    number of contracts: the most that fits the three rooms of
    item 4, at least 1, else `zero_qty`. A unit already held is
    not added to (`already_held`).
11. **Exits.** There is no resting order. `status` lists each
    open unit with its mark, target, stop and `exit_by` and says
    which are due. The session closes a due unit with `close`.
    A scheduled guard (`scripts/spread_guard.py`, from 15:15 New
    York each market day) writes the closing marks, closes any
    unit whose `exit_by` is today or past, and reads the
    account's option activities. The target and the stop are the
    session's; the guard enforces only the date. The 5% a spread
    is the backstop when a session is missed (D?osp-exits).
12. **Assignment and expiry.** The guard reads the account's
    activity list for assignments, exercises and expiries of
    `osp-` contracts. On one, it writes a note, the pot halts,
    and the report says so. It sends no stock order: the pot has
    no stock path, and the owner decides the unwind
    (D?osp-assignment).
13. **The session decides; scripts check.** The session reads
    bars, quotes and option chains, and no news or filings until
    Q-R19-2 is answered (`docs/QUESTIONS.md`). It writes one
    decision file a spread and sends it only through
    `scripts/spread_order.py`. A dry mode sends nothing.
14. **What could have been** (ADR-0069 item 12). A decision
    refused only for a limit (a room, the day stop, a latch)
    becomes a shadow unit: it is marked each day beside the real
    ones and never traded. `scripts/spread_whatif.py` replays the
    ledger's decisions at other limit numbers (2.5, 5, 10% a
    spread; 50, 75, 90% in open spreads; 3, 6, 10% day stop) from
    the recorded entry prices, marks and exits. It is arithmetic
    on the ledger, marked hypothetical, and feeds no gate, rule
    or count. It changes sizes and refusals, not which spreads
    the session picked (D?osp-whatif).
15. **Idle cash stays cash** (ADR-0069 item 11). A credit
    spread's width times 100 a contract is held back from free
    cash until it closes.
16. **Yardstick and gate.** Charter stage 3 for this pot: at
    least a month on live prices and 30 filled spread orders; a
    plumbing and gross-failure check, not an edge test; the
    charter's gate against SPY on the same dates (ADR-0069 item
    13). An experiment entry fixes these before the first order.

### Isolation

The daily loop, the paper run, the two day-trading pots, the
dashboards and plan 44's run read nothing of this pot, and this
pot reads nothing of theirs. `dt-`, `cdt-` and `osp-` orders
never mix. The weekly review and the cockpit read it only through
their own named readers (plans 38 and 41).

### Owner steps (not chunks)

- Accept ADR-0069. No paper order is sent before that: it changes
  ADR-0010 and `CHARTER.md` s4 for this pot.
- Re-sign `CHARTER.md` s2, s3 and s4 when the ADR is accepted.
- Say go for the first session with paper orders (43.16).
- Arm the two scheduled tasks (43.16 writes them).
- Say whether the pot's day records merge on their own like the
  other pots' (`.github/data-automerge.json`, ADR-0068).

### Later (not built by this spec)

- Real money for this track (Q-R19-1).
- News and filings in the session (Q-R19-2).
- The session trace and call log of plan 40 for this pot.
- More than two legs; single bought options; rolling a spread.

## Contracts

- `config/options_spread.yaml`: `pot_usd` 2000,
  `spread_max_loss_pct` 5, `spread_open_risk_pct` 75,
  `daily_loss_stop_pct` 10, `session_open` 10:00 and
  `session_close` 15:30 New York, `guard_from` 15:15,
  `expiry_min_days` 14, `expiry_max_days` 42, `etfs` SPY QQQ IWM,
  `min_stock_dollar_volume` 500000000, `min_stock_price` 20,
  `min_open_interest` 500, `max_leg_width_frac` 0.10,
  `max_leg_width_usd` 0.10, `max_quote_age_s`,
  `max_price_move_frac` 0.10, `prefix` `osp-`, `broker`
  `alpaca_paper_osp`, `ledger_branch` `spread-ledger`.
- Decision file: the 13 keys of item 10; path
  `data/spreadtrade/decisions/<NYdate>-<n>-<UNDERLYING>.json`.
- Ledger records: `decision`, `order`, `fill`, `refusal` and
  `note` (`marks`, `shadow_open`, `guard_run`, `assignment_seen`,
  `dry_run`, latch set and cleared). An `order` and its `fill`
  carry the unit's key, both OCC symbols, contracts, `net_side`,
  the net price and the most possible loss.
- Day files: `results/spreadtrade/<NYdate>.json|.md`; session
  note `docs/experiments/spread-sessions/<NYdate>.md`.

### Record shapes (every chunk builds against these)

Every payload carries `broker: "alpaca_paper_osp"`. A unit's key
is `engine.governor.spread_key`'s: `SPY|2027-01-15|call|717|722`
(underlying, expiry, right, bought strike, sold strike). Prices
are dollars a share and never negative; `net_side` is the unit's
kind (debit or credit) on every record, open or close.

- `order`: `client_order_id` (`osp-<NYdate>-<n>-<uuid8>`),
  `intent` (open or close), `unit`, `underlying`, `expiry`,
  `right`, `long_symbol`, `short_symbol`, `long_strike`,
  `short_strike`, `qty`, `net_side`, `limit_net`, `max_loss_usd`,
  `order_class: "mleg"`; an open also carries `target_net`,
  `stop_net` and `exit_by` from its decision.
- `fill`: `client_order_id`, `intent`, `unit`, `qty` (contracts
  in this record), `net_side`, `net_price`, `long_price`,
  `short_price`, `fees_usd`, `filled_at`. Cash: an open debit and
  a close of a credit unit pay `qty x 100 x net_price`; an open
  credit and a close of a debit unit receive it; fees always
  come off.
- `note` with `msg: "marks"`: `at`, `units` (unit key to
  `value`, `long_mid`, `short_mid`, `basis` of quote or stale)
  and `shadow` (the same for shadow units).
- `note` with `msg: "order_final"`: `client_order_id`, `status`;
  an opening order holds its `max_loss_usd` against the rooms and
  free cash from its `order` record until its fills cover it or
  this note ends it.
- `note` with `msg: "assignment_seen"`: the activity as read;
  the pot is halted from this record on.
- Latch notes: the names the crypto pot uses.

The pot's `governor_state()` gives `check_spread` its
`account_state`: `equity`, `cash`, `positions` (empty),
`cumulative_loss_usd`, `today_loss_usd`, `orders_today`,
`derisk`, `halt_latched`, `peak_equity`, `free_cash`,
`open_spread_risk_usd`, `spreads` (unit key to contracts).
Equity is cash plus each debit unit's value and less each credit
unit's value (`value x 100 x qty`), the value being the last
mark, or the entry price until a first mark. Free cash is cash
less the width times 100 a contract of every credit unit and
less every pending opening order's `max_loss_usd`.

## Acceptance

- **A1** The experiment entry for the options paper stage exists
  before any option paper order: the pot, the limits, the session
  and guard times, the order kind, the exits, the floor, the feed,
  the stage 3 gate, what counts as a gross failure, and the known
  biases (the free feed's error on a narrow spread; paper fills
  are Alpaca's simulation; no news is read).
- **A2** `config/options_spread.yaml` and its loader: every key
  of the Contracts, validated (times in order, percentages in
  range, the prefix, broker and branch differ from both other
  pots'); a test that the other pots' configs and
  `config/limits.yaml` are unchanged.
- **A3** `check_spread` does what Design item 4 says, fails
  closed on anything malformed, and refuses every spread under
  the shared limits file alone. Tests cover each refusal, both
  kinds and both rights, the three rooms, the halved rooms under
  de-risk, a close under a latch, and a sold leg with no covering
  leg. `check` gives the same answers as before on its pinned
  cases. `docs/specs/governor.md` says the same.
- **A4** The pot: cash, free cash, units, equity, the day's loss
  and the latches from its own ledger, with x100, a credit's cash
  held back, a partial fill, and marks records; a replay of one
  ledger gives the same state twice; a unit closed for more than
  it holds, or a leg fill with no unit, fails closed.
- **A5** The decision file and sizing: the 13 keys, the kind
  matched to the strikes, the expiry and `exit_by` windows, the
  price order (debit: stop below limit below target, at most the
  width; credit: target below limit below stop), duplicate keys
  and bad numbers refused; contracts from the three rooms.
- **A6** The quote reader: both legs' quotes and each contract's
  open interest from Alpaca's option data, the net mid, the
  floor checks, the mark kept between 0 and the width, and the
  stock floor from daily bars. Tests use a fake client.
- **A7** The adapter sends a two-leg limit order for the day
  (open and close), follows it to a final state with each leg's
  fill, cancels by id, and counts a prefix's units from its own
  fills; a `us_option` order through `submit` is still refused;
  the stock bracket and the crypto methods are unchanged; nothing
  in it can send outside paper.
- **A8** `scripts/spread_order.py open|status`: every refusal of
  the Design written as a ledger record, the decision record
  before the order, the governor called before the adapter,
  `--dry` sending nothing, and `status` listing each unit with
  what is due.
- **A9** `scripts/spread_order.py close|cancel|refresh`: `close`
  sends the reverse two-leg order for a held unit and nothing
  else; `cancel` cancels only an unfilled `osp-` order;
  `refresh` records new fills and writes the marks; the held
  units agree with the account's `osp-` fills or the script says
  to refresh.
- **A10** `scripts/spread_guard.py` acts only from `guard_from`
  to the close on a market day: writes the marks, closes each
  unit due by date, reads the option activities and halts the pot
  on an assignment, exercise or expiry, and records a `guard_run`.
  `scripts/spread_ledger.py pull|push` moves the ledger on
  `spread-ledger`, never forced.
- **A11** The daily paper run's reconcile, sizing, limits and
  loss figures are the same with and without `osp-` orders and
  option positions in a fake account.
- **A12** The options trader skill
  (`.claude/skills/options-trader/SKILL.md`): the times, how
  underlyings and strikes are found, prices and volume only, the
  decision file, orders only through the script, a look at every
  open unit each session, the dry mode, the session note, the
  never list; a test pins its scripts and limits.
- **A13** The day's report: decisions, orders, fills, refusals,
  each open unit with its mark, the pot's equity and latches, the
  reconcile of the ledger against the account's `osp-` orders leg
  by leg, and SPY on the same dates.
- **A14** A decision refused only for a limit is kept as a shadow
  unit and marked daily; `scripts/spread_whatif.py` prints the
  pot's path at each set of limit numbers of Design item 14,
  marked hypothetical; a test shows the real numbers reproduce
  the real pot to the cent, and that no gate or count reads it.
- **A15** Isolation tests: the other tracks name and import
  nothing of this pot (the named readers excepted) and this pot
  nothing of theirs; each pot's state ignores the others'
  records; the two existing isolation tests ban this pot's names.
- **A16** One dry session, then one session with paper orders on
  the owner's go after ADR-0069 is accepted, both recorded in the
  entry; the session and guard tasks written and armed by the
  owner. The first filled credit spread confirms the sign Alpaca
  takes for a credit's limit price.
- **A17** The free feed's quote age, read in market hours on both
  legs of at least three spreads, is recorded with its source in
  `docs/ACCOUNT-FACTS.md` and sets `max_quote_age_s`.

## Open questions

Each is the owner's; the default is what the build takes.

1. **The session's time.** Default: one session a market day,
   starting 10:15 New York.
2. **The floor.** Default: the numbers of Design item 9
   (confidence 50; none is measured).
3. **After an assignment.** Default: the pot halts and waits for
   the owner. The other choice is that the guard closes the
   remaining leg and the shares at once.
4. **Who runs the guard.** Default: a scheduled Claude task, as
   the crypto flatten. The other choice is a GitHub workflow, as
   the stock flatten.
5. **Earnings.** Default: a stock spread may be held through an
   earnings date, since the session reads prices and volume only.
6. **Stops when a session is missed.** Default: the guard
   enforces only the date; the 5% a spread is the backstop.
7. **The day's records.** Default: each day's pull request waits
   for review until the owner adds the pot's folders to the
   auto-merge list.

## Conflicts and ordering

- Built under a Proposed ADR, as plan 37 was; no order is sent
  before it is accepted.
- 43.3 adds to `engine/governor.py`, which 42.2 also changes;
  `check_spread` is a new function and `check` is pinned.
- 43.7 adds to `engine/alpaca_adapter.py`, which plans 35, 37
  and 42 touch; the stock and crypto paths are pinned by test.
- 44.4 needs 43.3. The fourth track in the weekly review and the
  cockpit is added to plans 38 and 41.

## Chunks
Measure: 17 open · 0 closed · next A18
Rough total: about 4 days of building (confidence 35).

- [ ] **43.1** The experiment entry for the options paper stage fixes the pot, limits, times, orders, exits, floor, feed and the stage 3 gate before any order · S · closes A1 · needs —
  - New `docs/experiments/options-spread-paper-stage-<date written>.md`
    (id OSP-0001), a row in `docs/experiments/README.md`, a test.
- [ ] **43.2** The options pot's config file and loader, with the other pots' configs pinned · S · closes A2 · needs 43.1
  - New `config/options_spread.yaml`, `engine/spreadtrade/config.py`,
    `tests/test_spread_trade_config.py`.
- [ ] **43.3** The governor checks a spread as one unit of risk and lets a covered sold leg through · M · closes A3 · needs 43.1
  - `engine/governor.py` (`check_spread`; `check` pinned),
    `docs/specs/governor.md`, `tests/test_governor_spread.py`.
- [ ] **43.4** The pot counts spreads as units from its own ledger, with marks, held-back cash and the latches · M · closes A4 · needs 43.2
  - New `engine/spreadtrade/pot.py`, `tests/test_spread_trade_pot.py`.
- [ ] **43.5** The spread decision file and sizing by the three rooms · M · closes A5 · needs 43.2
  - New `engine/spreadtrade/decision.py`, tests.
- [ ] **43.6** Two-leg quotes, open interest, the floor and the mark from Alpaca's free option feed · M · closes A6 · needs 43.2
  - New `engine/spreadtrade/quotes.py`; the option activity type
    names read and recorded in `docs/ACCOUNT-FACTS.md`; tests with
    a fake client.
- [ ] **43.7** The adapter sends, follows and cancels a two-leg limit order and counts units by prefix · M · closes A7 · needs 43.3
  - `engine/alpaca_adapter.py` (new spread methods; the other
    paths pinned), `tests/test_alpaca_adapter_spread.py`.
- [ ] **43.8** The spread order script opens a spread and shows the pot · M · closes A8 · needs 43.4, 43.5, 43.6, 43.7
  - New `scripts/spread_order.py` (`open`, `status`), tests.
- [ ] **43.9** The spread order script closes, cancels, refreshes and writes the marks · M · closes A9 · needs 43.8
  - `scripts/spread_order.py` (`close`, `cancel`, `refresh`), tests.
- [ ] **43.10** The guard closes what is due by date, writes the closing marks and halts on an assignment; the ledger's branch · M · closes A10 · needs 43.9
  - New `scripts/spread_guard.py`, `scripts/spread_ledger.py`, tests.
- [ ] **43.11** The daily paper run does not see the options pot · S · closes A11 · needs 43.7
  - `engine/dt_filter.py` (the `osp-` prefix, option symbols),
    a test beside `tests/test_daily_run_ignores_daytrade.py`.
- [ ] **43.12** The options trader skill, with a dry mode · M · closes A12 · needs 43.9, 43.10
  - New `.claude/skills/options-trader/SKILL.md`, a test.
- [ ] **43.13** The day's report for the options pot, reconciled leg by leg, SPY beside · M · closes A13 · needs 43.9
  - New `scripts/spread_report.py`, tests.
- [ ] **43.14** Shadow units and the what-could-have-been report at other limit numbers · M · closes A14 · needs 43.9
  - `scripts/spread_order.py` (shadow units in the marks), new
    `scripts/spread_whatif.py`, tests.
- [ ] **43.15** Tests prove the other tracks read nothing of the options pot, and it nothing of theirs · S · closes A15 · needs 43.11, 43.12, 43.13, 43.14
  - New `tests/test_spread_trade_isolation.py`; the ban lists of
    the two existing isolation tests gain this pot's names.
- [ ] **43.16** A dry session, then one session with paper orders on the owner's go, then the two scheduled tasks · M · closes A16 · needs 43.15, 43.17
  - The entry's Result lines; the session and guard task prompts
    in `plan/pending/43.16.md`; the owner arms them. Not before
    ADR-0069 is Accepted.
- [ ] **43.17** The free feed's quote age is read in market hours and sets the quote-age limit · S · closes A17 · needs 43.6
  - `docs/ACCOUNT-FACTS.md`, `config/options_spread.yaml`
    (`max_quote_age_s`, 60 until then). Plotted 2026-12-17 after
    the close, so the reading could not be part of 43.6.
