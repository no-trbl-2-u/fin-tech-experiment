---
date: 2026-12-23
---

## Add plan/35-ai-day-trading-paper-stage.md
~~~ acceptance
- **A?read-window** The adapter's position reads by prefix (stock, crypto, spread) go further back (10, 20, 40, 80 days) when the default window nets short because it cuts a buy from its sell; a net short that stays, a full page, a read error or a given `since` still fails closed.
~~~
~~~ chunks
- [ ] **35.?read-window** The flatten no longer fails when a sale is in the reading window and its buy is not (#285) · S · closes A?read-window · needs —
  - `engine/alpaca_adapter.py` (`_net_from_fills`, `WIDER_DAYS`, `NetShortError`), `tests/test_alpaca_adapter.py`. No limit or config change.
~~~

## Add plan/43-options-spread-paper-stage.md
~~~ acceptance
- **A?osp-guard-levels** From `guard_from` the guard also closes a unit whose mark, on both legs' fresh and uncrossed quotes read then, has reached its target or its stop; with no such quotes it judges the date only and warns.
- **A?osp-session-stays** The session's prompt and skill keep it in one turn with foreground waits; no wait rests on a scheduler that dies with the session.
- **A?osp-stock-bars** The stock floor reads the whole market's daily bars (SIP) ending at least 15 minutes back.
~~~
~~~ chunks
- [ ] **43.?osp-guard-levels** The guard closes at the target and the stop as well as the date · S · closes A?osp-guard-levels · needs —
  - `scripts/spread_guard.py`, `tests/test_spread_guard.py`, the OSP-0001 entry.
- [ ] **43.?osp-session-stays** The options session stays alive between its looks · S · closes A?osp-session-stays · needs —
  - `.claude/skills/options-trader/SKILL.md`, `docs/scheduled-tasks/options-trader-session.md`; the two live tasks' prompts follow the files.
- [ ] **43.?osp-stock-bars** A liquid stock is no longer refused for want of bars · S · closes A?osp-stock-bars · needs —
  - `engine/spreadtrade/quotes.py`, `tests/test_spread_trade_quotes.py`. The floor's number is unchanged.
~~~

## Add plan/31-loop-plumbing.md
~~~ acceptance
- **A?start-cash-correct** The starting-cash repair may correct a note that is itself a repair, only when every fill matches the broker and the figure is more than $1.00 away; reconcile then uses the correction. A normal note is never corrected.
~~~
~~~ chunks
- [ ] **31.?start-cash-correct** The buy-and-hold cash gap of 19 dollars is corrected at its source (#289) · S · closes A?start-cash-correct · needs —
  - `engine/reconcile.py`, `tests/test_reconcile.py`, `docs/specs/reconcile.md`. After the merge: one hand-run of `paper-run` with `repair_starting_cash`.
~~~

## Edit plan/43-options-spread-paper-stage.md
~~~ old
6. **Stops when a session is missed.** Default: the guard
   enforces only the date; the 5% a spread is the backstop.
~~~
~~~ new
6. **Stops when a session is missed.** Answered by the owner on
   2026-12-23: the guard also closes at the target and the stop
   (A?osp-guard-levels).
~~~

## Edit plan/43-options-spread-paper-stage.md
~~~ old
    session's; the guard enforces only the date. The 5% a spread
~~~
~~~ new
    session's first; the guard closes at them too, as the
    backstop (owner, 2026-12-23). The 5% a spread
~~~

## Edit plan/README.md
~~~ old
- **99.2** · automate footgun `crlf-broker-py` (seen 2×), spec 99's ladder chunk.
~~~
~~~ new
- **35.?read-window** · the flatten no longer fails on a cut reading window (#285; owner, 2026-12-23).
- **43.?osp-guard-levels** · the guard closes at the target and the stop (owner, 2026-12-23).
- **43.?osp-session-stays** · the options session stays alive between its looks (owner, 2026-12-23).
- **43.?osp-stock-bars** · a liquid stock is no longer refused for want of bars (owner, 2026-12-23).
- **31.?start-cash-correct** · the 19 dollar cash gap is corrected at its source (#289; owner, 2026-12-23).
- **99.2** · automate footgun `crlf-broker-py` (seen 2×), spec 99's ladder chunk.
~~~

## Notes
- The five chunks are built in the same pull request as this plot, on the owner's word of 2026-12-23. A chunk with no number cannot be closed, so its close file follows once it is numbered. Built with no claim, on the session's own branch.

## Decisions
- **D?read-window-widen** · 2026-12-23 · On a net short the position reads go back 10, 20, 40, then 80 days instead of starting at 80. *Why:* a full page (500 orders) fails closed, and the short window keeps the normal read far from it. *Would change it:* a net short that needs more than 80 days, or an account with over 500 orders in the wider window. Confidence 90. `[needs-user-call]`
- **D?osp-guard-levels** · 2026-12-23 · The guard closes at the target and the stop too. The owner's choice, over date only and over hourly tasks. *Why:* the session of 2026-12-22 died after its entry. ADR-0069's consequence line "exits watched by the session" still holds; the guard is the backstop.
- **D?osp-stock-bars-sip** · 2026-12-23 · The stock floor reads SIP bars ending 16 minutes back, not IEX. *Why:* the floor is a stock's whole dollar volume and IEX shows a few percent of it. *Would change it:* a paid data plan. Confidence 90. `[needs-user-call]`
- **D?start-cash-correct** · 2026-12-23 · A repair's note is corrected by a second note that names it; nothing in the ledger is rewritten. *Why:* the ledger is append-only and the wrong figure stays readable. Confidence 85. `[needs-user-call]`
