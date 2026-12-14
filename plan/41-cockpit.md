# 41 — One cockpit site shows the three tracks live, their trends, and how each one works

> One login-gated site on Cloudflare shows the three paper
> tracks together and one by one: dollars won and lost now,
> the orders, fills, positions, decisions and limits behind
> them, the day-to-day trend, and each track's pipeline with
> what is shared and what differs. It reads and never trades.
> The whole spec waits on ADR-0066.

## Why

The owner asked on 2026-12-14 for "a website I can go to that
shows me all three tracks combined, separately at high level,
separately at the low level in real time, and the architecture
of each track with similarities and differences of each", with
"how much money they're winning/losing in real-time" and "the
trends day-to-day over time" (`docs/interview/round-17.md`).

Checked on 2026-12-14:

- **Nothing shows the tracks live.** The daily loop's page is
  rebuilt once a day, the stock and crypto traders write a
  report at session end, and the weekly page (spec 38) adds a
  week up. Each is a snapshot of one track or one week.
- **The three tracks share one Alpaca paper account.** The
  account held $99,981.21 and two positions (BTCUSD, QQQ) at
  the check. The only thing that tells the tracks' orders
  apart is the `client_order_id`: `dt-` for the stock day
  trader, `cdt-` for the crypto trader, a bare UUID for the
  daily run (`engine/dt_filter.py`, `engine/daytrade/config.py`,
  `engine/cryptotrade/config.py`). A bracket's legs carry no
  prefix and belong to their parent.
- **The broker's own order list is enough to rebuild each
  pot.** A read of the order list returned `client_order_id`,
  `filled_qty`, `filled_avg_price` and `filled_at` on every
  row. Each pot starts at $2,000 (ADR-0024, ADR-0049,
  ADR-0056, ADR-0058).
- **The why is only in the ledgers.** A decision's reason,
  entry, stop and target, and every refusal, are ledger lines
  on `paper-ledger`, `daytrade-ledger` and `crypto-ledger`
  (`ledger.jsonl` on each). The loop's kept-or-changed line is
  `paper-config:log/decisions.jsonl`. The repository is public
  (ADR-0060), so these files can be read with no key.
- **A Claude artifact cannot do this unattended.** A page there
  may not fetch another host, so the ledgers would have to be
  copied in by a Claude session on a schedule. The owner chose
  Cloudflare instead (round 17).
- **Cloudflare cannot read Robinhood.** Robinhood's stock
  accounts are reached only through the Claude connector
  (confidence 70). The owner chose a daily copy by a Claude
  session (round 17).
- **The stack is locked and nothing is deployed**
  (`plan/bearings.md` "Stack", ADR-0014, ADR-0015). A hosted
  site, a browser language and a broker key held outside
  GitHub are each new. ADR-0066 (Accepted 2026-12-14)
  allows them.
- **The daily track's governor does not measure its pot.** It
  is handed the whole paper account (`engine/alpaca_adapter.py`
  `_account_state`; chunk 24.8 is held on ADR-0046). The page
  must say so on that track, not show a distance that cannot
  be reached.
- **The paper ledger has no starting-cash record**, so its own
  reconcile says `ok: false` (spec 31 owns the fix). The page
  shows that state as it is.

## Design

**One Worker, one page, no build step for the page.** A folder
`cockpit/` holds a Cloudflare Worker (`cockpit/src/worker.js`)
and static files (`cockpit/public/`). The page is plain HTML,
CSS and JavaScript with no framework and no package to
install at run time. Wrangler is a development tool only.

**The Worker only reads.** Every route is `GET`. Any other
method is answered 405 before anything else runs. A route maps
to one fixed upstream path from a list in the code; nothing a
browser sends chooses the upstream host or path. The broker
key is a Worker secret and never reaches the browser. The
Worker passes each upstream body through without parsing it,
so it stays inside the free plan's 10 ms of CPU, and keeps a
10 second cache so two open tabs cost one broker call.

| Route | Upstream | Poll |
|---|---|---|
| `/api/live` | Alpaca paper: account, positions, open orders, clock | 30 s (15, 30 or 60 on the page) |
| `/api/orders?after=` | Alpaca paper: all orders, oldest first, 500 a page, legs nested | 30 s for the newest page |
| `/api/fees?after=` | Alpaca paper: fee activities | 5 min |
| `/api/account-history` | Alpaca paper: portfolio history, 1 day bars | 5 min |
| `/api/bars?symbols=&from=` | Alpaca market data: stock day bars, crypto hour bars | 5 min |
| `/api/ledger/{etf,stock,crypto}` | `raw.githubusercontent.com`: the branch's `ledger.jsonl` | 60 s |
| `/api/loop-decisions` | `raw.githubusercontent.com`: `paper-config:log/decisions.jsonl` | 5 min |
| `/api/stop-flag` | `raw.githubusercontent.com`: `main:config/STOP` (404 means not set) | 60 s |
| `/api/real` | D1 table `real_money` | on load |
| `/api/health` | none: the deployed commit and the time | on load |

**The browser does the sums, in one tested module.**
`cockpit/public/core.js` is pure functions with no network and
no clock of its own:

- `attribute(orders)`: each order to `etf`, `stock` or
  `crypto` by its `client_order_id`, a leg through its parent.
- `replay(orders, fees, startUsd)`: cash, positions at average
  cost, realized P&L and fees for one track, the same sums as
  `engine/daytrade/pot.py`, `engine/cryptotrade/pot.py` and
  `engine/slice.py`.
- `mark(state, prices)`: unrealized P&L and equity.
- `slippage(fills, ledger)`: fill price against the order's
  `est_price` or the decision's quote, in dollars.
- `days(orders, fees, bars, startUsd)`: equity at each
  00:00 UTC, one boundary for all tracks.
- `twr(days, flows)`, `drawdown(days)`, `spyHold(bars, startUsd,
  firstDay)`.
- `limitsView(state, limits, ledger)`: for each limit, the
  value now, the limit, and the distance in dollars and
  percent; latches from the ledger's notes.
- `freshness(now, fetchedAt)`: `live` under 60 s, `stale`
  from 60 s, `dead` from 5 min.
- `reconcile(tracks, live, ledgers)`: the three checks below.

**Limits are not retyped.** `scripts/cockpit_limits.py` writes
`cockpit/public/limits.json` from `engine.governor.load_limits`,
`governor.drawdown_limits`, `engine.daytrade.config.load` and
`engine.cryptotrade.config.load`. The file is committed, and a
test fails when it differs from a fresh run. The site deploys
from `main`, so the limits shown are `main`'s.

**Five views, one page.** Named by the hash, so each can be
bookmarked.

1. `#overview`: the three pots as one. Equity, today, since
   the start, beside SPY held over the same days (ADR-0018).
   One tile for each track. The checks strip. The real-money
   strip.
2. `#etf`, `#stock`, `#crypto`: one track. Equity, today,
   drawdown. P&L split into realized, unrealized, fees and
   slippage. A gauge for each limit. Positions. The live tape
   of orders and fills. The decisions and refusals feed, each
   decision joined to its order by `client_order_id`.
3. `#trends`: day by day. One curve for each track and one
   for all three, time-weighted return, the drawdown under
   each, and daily P&L bars.
4. `#architecture`: three lanes from trigger to report. A step
   every track shares spans the lanes; a step that differs is
   drawn in the track's colour. Dots move along each lane.
   Drawn from `cockpit/public/architecture.json`.
5. `#real`: the two Robinhood accounts as last copied, with
   the copy's time, and one empty slot for each of the three
   real-money tracks of ADR-0064.

**Every number says how old it is.** Each panel carries the
time its data was fetched and one of `live`, `stale`, `dead`.
A ledger panel also carries the time of the ledger's last
line. A failed read greys its own panel and leaves the rest.

**Three checks, always on the page.**

- Positions: for each symbol, the three tracks' quantities
  added up equal the broker's position.
- Money: the three pots' P&L added up equals the paper
  account's equity less its $100,000 base, to the cent; the
  difference is shown.
- Ledgers: for each track, the ledger's fills equal the
  broker's fills, by count and by dollars; a ledger behind the
  broker shows how far.

**Real money by a daily copy.** A scheduled Claude session
reads both Robinhood accounts through the owner's connector
and writes one row for each account to the D1 table
`real_money` through the owner's Cloudflare connector. The row
holds the account's nickname or type and the last four digits
of its number, never the number. The session reads and never
trades.

**Login.** Cloudflare Access on the Worker itself, one policy:
the owner's email. No preview deployments.

**Deploy.** Cloudflare's own Git integration builds
`cockpit/` from `main`. No Cloudflare token is stored in
GitHub and no workflow file changes.

**The look.** The house palette of
`docs/dashboard/weekly-template.html`, plus one colour for
each track. Gain and loss are told apart by sign and arrow as
well as colour. The design system and the wireframes are
Claude artifacts named in the pull request that adds this
spec; the tokens are below.

| Token | Light | Dark | Use |
|---|---|---|---|
| `bg` | `#fbfbf8` | `#111317` | Page |
| `card` | `#ffffff` | `#1a1d23` | Panels |
| `ink` | `#15171c` | `#eceef2` | Text |
| `mute` | `#5a606b` | `#a3a9b5` | Labels, stamps |
| `rule` | `#dcdcd4` | `#2c313a` | Lines |
| `good` | `#1c7c4f` | `#4cc58b` | Gain, live |
| `bad` | `#b3402a` | `#f08a6f` | Loss, dead |
| `warn` | `#8a6100` | `#e3b341` | Stale, near a limit |
| `track-etf` | `#2a6fb0` | `#6aa6e6` | Daily ETF loop |
| `track-stock` | `#b3561a` | `#f0a35e` | Stock day trader |
| `track-crypto` | `#6b4fa3` | `#b39ae6` | Crypto day trader |
| `spy` | `#7a8494` | `#8d96a6` | The yardstick |

**Decisions made upfront (do not ask).**

- Polling, not a stream: the owner chose 15 to 60 seconds.
- The pots are rebuilt from the broker's orders; the ledgers
  are the second opinion, not the source.
- One day boundary, 00:00 UTC.
- The page computes; the Worker stores nothing but the
  real-money rows.
- No number is drawn without its age.

## Contracts

- `GET` only. The upstream list is a constant in
  `cockpit/src/routes.js`; a test reads it and refuses any
  entry whose method is not `GET` or whose host is not one of
  `paper-api.alpaca.markets`, `data.alpaca.markets`,
  `raw.githubusercontent.com`.
- Query values a browser may send: `after` (an ISO time),
  `symbols` (letters, digits, `/`, `,`), `from` (a date). Any
  other key, or a value outside its pattern, is answered 400.
- `cockpit/public/core.js` loads in a browser as a script and
  in Node as a module, from one file.
- `real_money` columns: `as_of_utc`, `account_label`, `last4`,
  `total_value`, `cash`, `equity_value`, `crypto_value`,
  `positions_json`. No other column.
- No secret, key or account number in `cockpit/`, in a test
  fixture or in a log line.

## Acceptance

- **A1** A fixture of each upstream shape (account, positions,
  orders with a bracket, fees, bars, one ledger of each track)
  is in `cockpit/test/fixtures/`, taken from the real shapes
  with ids and amounts changed, and a test refuses a fixture
  that holds a key-shaped or account-number-shaped string.
- **A2** `cockpit/public/limits.json` equals what
  `scripts/cockpit_limits.py` writes from the config files,
  and a test fails when a limit changes and the file does not.
- **A3** `attribute` puts every fixture order on one track,
  a bracket leg on its parent's track, and an order it cannot
  place under `unknown`, which the page shows.
- **A4** On the fixtures, `replay` and `mark` give the same
  cash, positions, realized P&L and equity as
  `engine/daytrade/pot.py`, `engine/cryptotrade/pot.py` and
  `engine/slice.py` give on the matching ledger, to the cent.
- **A5** A track's P&L is shown as four parts (realized,
  unrealized, fees, slippage) that add up to its total.
- **A6** `days` gives each track's equity at each 00:00 UTC,
  and `twr` over a period with a deposit equals the return of
  the same period without it.
- **A7** `limitsView` gives, for each limit of a track, the
  value, the limit and the distance; on the daily track it
  marks each governor limit as measured on the whole paper
  account.
- **A8** `freshness` returns `live`, `stale` and `dead` at the
  three ages, and the page's poller, run with a fetch that
  stops answering, marks every panel `stale` within 60 seconds.
- **A9** The Worker answers 405 to every method but `GET` on
  every route, and 404 to a path outside the route table.
- **A10** No route's upstream is outside the three hosts, and
  no value from the browser reaches an upstream path except
  the three query values, each checked against its pattern.
- **A11** A response from the Worker never holds the broker
  key, and an upstream failure is passed on as its status with
  the route's name, not as an empty success.
- **A12** `#overview` shows the combined equity, today's P&L,
  the P&L since the start and SPY over the same days, one tile
  for each track, the checks strip and the real-money strip.
- **A13** Each track view shows its equity, today's P&L,
  drawdown, the four-part split, a gauge for each limit, its
  positions and its live tape.
- **A14** Each track view shows its decisions and refusals
  from the ledger, each decision with its reason, entry, stop
  and target and its order, and the daily track also shows the
  loop's last kept-or-changed line.
- **A15** `#trends` shows one day-by-day curve for each track
  and one for the three together, the drawdown under each,
  daily P&L bars and SPY.
- **A16** `#architecture` draws the three lanes from
  `architecture.json`; a test fails when a file the diagram
  names does not exist, or when a step marked shared names a
  different file on any track.
- **A17** The checks strip shows the positions, money and
  ledgers checks with each difference, and is red when a
  difference is not zero.
- **A18** `#real` shows each Robinhood account's last copied
  value, cash and positions with the copy's time, marks a copy
  older than 36 hours as stale, and shows three empty
  real-money track slots.
- **A19** The daily copy session writes one row for each
  account, stores the last four digits only, and sends no
  order: its skill names read tools only.
- **A20** A push to `main` that changes `cockpit/` is live
  within 10 minutes, `/api/health` names that commit, and
  `pnpm deploy:check` fails when Cloudflare's build check on
  the commit fails.
- **A21** Opened signed out, the site shows Cloudflare's login
  and no number.
- **A22** After one market day live, the measured lag of each
  feed (broker, ledgers, real money) and the day's request
  count are written down in `docs/experiments/`.

## Open questions

1. Is the paper key read-only capable? Alpaca's Broker API has
   read-only keys; the Trading API paper key was not confirmed
   to. Default: store the paper key as it is and rely on the
   `GET`-only routes. Confidence 60 that no read-only paper
   key exists.
2. How long does a ledger line take to reach the page?
   GitHub's raw host caches for about 5 minutes (confidence
   75), and a session pushes its ledger at its own steps.
   Default: accept the lag, show it, and measure it in 41.11.
3. The Cloudflare connector the copy session would write
   through is marked deprecated by its own notes. Default: use
   it while it works; if it stops, the Worker gains one
   `POST /api/real` route guarded by a secret, which needs the
   owner's word because it ends "`GET` only".
4. Does the owner want the real-money copy more than once a
   day? Each copy is a Claude session and counts against
   ADR-0009. Default: once, after the stock close.
5. Which email logs in? Default: the owner's own, set by the
   owner in Cloudflare.

## Chunks
Measure: 22 open · 0 closed · next A23

- [ ] **41.1** The fixtures, the route table and the limits file · S · closes A1, A2 · needs —
  - New `cockpit/test/fixtures/`, `cockpit/src/routes.js`,
    `scripts/cockpit_limits.py`, `cockpit/public/limits.json`,
    `tests/test_cockpit_fixtures.py`, `tests/test_cockpit_limits.py`.
  - The node tests of `cockpit/` run from pytest, and fail,
    not skip, when Node is missing on a CI run.
- [ ] **41.2** Orders become three pots · M · closes A3, A4, A5 · needs 41.1
  - `attribute`, `replay`, `mark`, `slippage` in
    `cockpit/public/core.js`; `cockpit/test/core.test.mjs`;
    `tests/test_cockpit_matches_engine.py` runs both sides on
    one ledger.
- [ ] **41.3** Days, returns, limits and freshness · M · closes A6, A7, A8 · needs 41.2
  - `days`, `twr`, `drawdown`, `spyHold`, `limitsView`,
    `freshness`, and the poller with an injected fetch and
    clock.
- [ ] **41.4** The Worker that only reads · M · closes A9, A10, A11 · needs 41.1
  - `cockpit/src/worker.js`, `cockpit/wrangler.jsonc`,
    `cockpit/test/worker.test.mjs` on the pure router.
- [ ] **41.5** The overview and the track views · L · closes A12, A13, A14 · needs 41.3, 41.4
  - `cockpit/public/index.html`, `cockpit.css`, `page.js`;
    the wireframes and the design system named in the pull
    request.
- [ ] **41.6** The trends view · M · closes A15 · needs 41.5
- [ ] **41.7** The architecture view · M · closes A16 · needs 41.5
  - `cockpit/public/architecture.json`, written from the
    code; `tests/test_cockpit_architecture.py`.
- [ ] **41.8** The checks strip · M · closes A17 · needs 41.5
  - `reconcile` in `core.js`.
- [ ] **41.9** Real money by a daily copy · M · closes A18, A19 · needs 41.5
  - D1 table, `/api/real`, `.claude/skills/cockpit-real-money/SKILL.md`,
    the scheduled task. The owner starts the schedule.
- [ ] **41.10** The site goes live · M · closes A20, A21 · needs 41.4, 41.5
  - The owner's steps, written as a runbook in
    `docs/specs/cockpit.md`: connect the repository, enter the
    two key values, switch Access on, create the database.
  - `pnpm deploy:check` reads Cloudflare's check on the commit.
    `plan/bearings.md` "Live at", "Surface", "Auth" and
    "Hosting" change through this chunk's pending file.
- [ ] **41.11** One live day, measured · S · closes A22 · needs 41.10
