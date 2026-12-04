# 04 — Simulated broker

> Orders fill against recorded prices with spread, slippage and
> tax counted, so a simulated result is not flattered.

## Why

`ROADMAP.md` build step 3. Alpaca's practice account fills from
quotes and flatters results (ADR-0004), so the project needs
its own simulator; the practice account is a second check.
Nothing exists today (checked 2026-12-04).

## Design

- **Package:** `src/fintech/broker/`. A `Broker` interface with
  one implementation here, `SimBroker`. A later spec adds the
  Alpaca practice adapter behind the same interface.
- **Governor first.** `SimBroker` hands every order to the
  governor (spec 03) and submits only what it allows.
- **Costs.** Spread, slippage and tax are separate, named
  models with their parameters in a config file. Each fill
  records what each cost was.
- **Clock.** The broker reads prices only through the data
  layer's clock gate (spec 05).
- **Log.** Every order and fill is an event (spec 02).

## Contracts

- The `Broker` interface: submit, cancel, positions, cash.
- `order` and `fill` payload kinds in the event log.

## Acceptance

- **A1** Market and limit orders fill at prices the data layer
  allowed at that simulated time, with the spread applied.
- **A2** Slippage is applied per its model, and a fill records
  spread and slippage amounts separately.
- **A3** Realised gains carry a tax estimate from the tax
  model, and account value is reported before and after tax.
- **A4** An order the governor refuses never fills, and every
  order and fill is in the event log.

## Open questions

- Which tax rules apply to the owner. Until answered the tax
  model is a single configurable rate, labelled an estimate.

## Chunks
Measure: 4 open · 0 closed · next A5

Not chunked yet.
