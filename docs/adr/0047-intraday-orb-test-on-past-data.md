# ADR-0047: An opening-range day-trading rule is tested once on past data, as a side experiment kept apart from the daily work

- Status: Proposed (owner's answers, 2026-12-08)
- Date: 2026-12-08
- Decided by: owner

The owner chose the first six terms below in a question dialog on 2026-12-08, after reading `docs/experiments/analysis-day-trader-skill-2026-12-08.md`. The same day, two more question dialogs gave terms 7 to 11 (account size, risk per trade, the day-trade cap, the price feed and the count correction). It stays Proposed until the owner sets it to Accepted. Until then no chunk of plan spec 29 is built: the whole spec is on the Held lane of `plan/README.md`.

## Context

The owner asked whether day trading is worth it, and said: "I might do that separately on a different account so we don't mess up our data for our daily trades". The analysis of the day-trader-skill pack (pinned commit `3d0f4ef6986f4984b7c6bd46f7ff4f87744c3abd`) found that its trade rule, an opening-range breakout on 5-minute bars, cannot run in our engine, which has daily bars and market orders only (analysis, section 4). It wrote a 7-point protocol for a fair test and gave no favourite on whether to build it, because it changes scope and spends the owner's allowance (analysis, section 6, questions S1 and C1).

The charter does not say whether intraday trading is in scope. `CHARTER.md` s2 lists the asset classes (ETFs, single stocks, crypto, options) and is silent on holding periods. Nothing in the repo holds intraday data: `docs/specs/data-clock-gate.md:27` lists intraday bars as not covered.

## Decision

A day-trading rule may be tested once on past data as a side experiment, on these terms (the owner's answers, 2026-12-08):

1. **Form:** a coded, costed replay of an opening-range breakout rule on 5-minute bars dated on or before 2024-12-02, scored against SPY.
2. **Pass mark:** "beats SPY after costs": the gate of `CHARTER.md` s1, all three limbs, the same gate the daily rules face.
3. **Attempt list:** a separate list. Day-trading attempts go in their own file. The daily rules' trial registry and the ADR-0036 evidence bar do not move.
4. **Symbols:** a morning scan "like theirs": each day, rank stocks by gap and volume and trade the top few. Price and volume only.
5. **Versions:** a small grid of at most 6 versions, each one attempt, with the count corrected for in the reading.
6. **After a pass:** decided after the result. This ADR covers the past-data test only.
7. **Virtual account:** $2,000.
8. **Risk per trade:** two settings, 0.25% and 0.5% of equity, kept as a dial. The pass mark is read at 0.5%. The 0.25% run is reported beside it and is not an attempt, the same way the 2x cost runs are not.
9. **Day trades:** no cap. The replay does not obey the old limit of 3 day trades in 5 business days.
10. **Prices:** Alpaca's free full-market (SIP) history older than 15 minutes, for this test only. The daily work stays on IEX. `CHARTER.md` s3 reads "Free only (IEX data, GitHub Actions)"; this feed is free, and this ADR records the owner's choice of it for this test. The feed is not certain: Alpaca's own pages disagree on whether a free account is served it (see Evidence). The intake therefore asks for `feed=sip` and starts with a probe of one small request dated before 2024-12-03. If the probe is refused, the intake stops with a clear message and fetches nothing on IEX by itself. The run waits for the owner. No fallback is assumed, because the owner's answer was conditional on the account being entitled to the feed.
11. **Count correction:** part of the pass mark. A version passes only if its Deflated Sharpe is at least 0.95, with N the number of lines on the intraday attempt list (6 for the first run).

**In:** the eleven terms above; long trades only; free Alpaca 5-minute and daily bars on the SIP feed (term 10), dated on or before 2024-12-02; costs at 1x and 2x; both risk settings of term 8; SPY buy-and-hold on the same dates as the yardstick.

**Out:** a forward paper run of the rule; a second paper account or any account plumbing; any real money; news, filings or any input that is not price and volume (ADR-0012); shorting (`CHARTER.md` s2, ADR-0010); paid data (`CHARTER.md` s3, ADR-0022), and SIP data at a fee; IEX bars as a fallback chosen by the intake or by an agent (only the owner chooses a fallback); any bar dated after 2024-12-02 (ADR-0039); installing, running or importing anything from the outside pack.

**Kept apart from the daily work:**

- Its attempts go in their own append-only file. They never enter `log/trials.jsonl`, so the daily N and the evidence bar are unchanged by any run.
- Its data, results and code live in their own folders and modules. The daily loop, the evidence bar, the forward simulation, the check-in and daily dashboards and the paper run read none of them. Each of these is a test in plan spec 29 (contract "Isolation").
- It writes nothing to `config/limits.yaml`, `config/paper_rules.yaml`, `config/candidates.yaml`, the `paper-config`, `paper-ledger` or `daily-sim` branches, or the daily Alpaca paper account. It places no order of any kind.

**What a pass means.** The default reading is that a pass here is evidence for a later decision, not a pass of the charter gate for real-money purposes. `CHARTER.md` s5 stage 1 ("Backtest: rules only, costs included, all available history") does not say whether a day-trading replay on 5-minute bars counts as that stage. Whether it does is an owner question (plan spec 29, question 4). Until a later ADR says so, no real-money choice may rest on this result. The owner's answer to that question (plan spec 29, question 4) is still open and holds nothing in the build.

**ADR-0028.** Item 5 of ADR-0028 lets the owner install the pack for manual paper play, with results that do not count. This is a different thing: our own replay, written from a plain-words description of the rule, in our engine, with nothing of theirs installed, run or copied. ADR-0028 is not edited and not superseded. Its open change clause (analysis question R1) is not answered here.

The experiment entry, written before any data is seen, is `docs/experiments/intraday-orb-test-2026-12-08.md`. The build is plan spec 29, `plan/29-intraday-orb-test.md`.

## Options considered

The owner chose among these in four question dialogs on 2026-12-08. The options are listed as they were offered.

- Form (no favourite given, rule 12): a coded test on past data (chosen); manual paper play of the pack on a second Alpaca paper account (ADR-0028 item 5; results do not count); play first, then decide on a coded test after a set number of weeks; park it.
- Pass mark (no favourite given, rule 12): beats SPY after costs, "the same gate our daily rules face (charter section 1)" (chosen); any profit after costs; beats our daily rule on the same dates; learning only, no pass mark.
- Attempts: a separate list (chosen; the favourite offered, confidence 70); the shared list, where every version also makes the daily rules' bar harder.
- Symbols: a morning scan like theirs (chosen; the owner was told it is the largest build, the closest to the outside pack, and that volume ranking on IEX's about 2.5% of trades is unreliable); SPY and QQQ only (the favourite offered, confidence 65); a fixed list of about 12 named before the run.
- Versions: a small grid of up to 6 (chosen; the owner was told the chance one passes by luck is higher and that the count is corrected for); one fixed rule (the favourite offered, confidence 80).
- After a pass: decide after the result (chosen; the favourite offered, confidence 75); allow a forward paper run on a separate paper account now.
- Virtual account size (no favourite given, rule 12): $2,000; $25,000; $100,000; not sure yet. Chosen: "$2,000".
- Risk per trade (no favourite given, rule 12): 0.25%; 0.5%; not sure yet. The owner typed: "Do both in sim and add a knob" (chosen: two settings as a dial).
- Which risk setting the pass mark is read at (no favourite given, rule 12). The owner was told that on $2,000 one stock is capped at $500, so both settings will often give the same trades. Offered: read at 0.5% (0.25% shown beside, still 6 attempts); read at 0.25%; must pass at both; either counts (12 attempts). Chosen: "Read at 0.5%".
- The old cap of 3 day trades in 5 business days (no favourite given, rule 12): no cap; the old cap; not sure yet. The first answer was: "Can you elaborate on this? For now, no cap but I'm not sure what I'm agreeing to". After an explanation the owner was offered: keep no cap; use the old cap; no cap with the cap shown beside. Chosen: "Keep no cap".
- Price feed (no favourite given, rule 12): IEX only; free full-market history ("Alpaca's free bars older than 15 minutes, if your account is entitled to them (confidence 60 that it is). Needs a new ADR."); not sure yet. Chosen: "Free full-market history". The offer said it needs a new ADR; this ADR (still Proposed) is where it is recorded.
- The count correction (the favourite offered was part of the pass mark, confidence 65): part of the pass mark; shown beside it. Chosen: "Part of the pass mark" (the favourite).

## Evidence

- `docs/experiments/analysis-day-trader-skill-2026-12-08.md`, sections 3, 4 and 6: what the pack does, the 7-point protocol, the questions put to the owner. Confidence 85 on the protocol rows.
- Their only printed result: 33 trades in 59 sessions, average -0.062 R before costs, at a 1R target (`TH/trader-timemachine/SKILL.md:129-130`, in the analysis, section 1). Too few trades to tell a small edge from a small loss (confidence 85).
- Base rates for day traders: `docs/experiments/analysis-day-trader-skill-2026-12-08/sources.md`, items 1 and 2 (Brazil, Taiwan). They set a prior, not a verdict (confidence 60 that they transfer).
- Free minute data: Alpaca's Basic plan serves 5-minute bars with history since 2016; a paper-only account is entitled to IEX data, about 2.5% of market volume (`sources.md` item 4, confidence 90; `docs/ACCOUNT-FACTS.md` lines 62-63).
- The SIP feed on a free account is not certain. Alpaca's pages read on 2026-12-08 disagree. `https://docs.alpaca.markets/us/docs/about-market-data-api` lists for the free Basic plan "Historical data limitation: latest 15 minutes" and says free plans are "real time IEX or 15 mins delayed SIP". `https://docs.alpaca.markets/us/docs/historical-stock-data-1` says of IEX "This is the only feed that can be used without a subscription". Confidence 70 that a free account is served SIP bars older than 15 minutes. The probe in term 10 settles it before anything is fetched in bulk.
- Weak or missing: no point-in-time list of listed stocks exists in the repo or in free data, so the universe carries survivorship bias (the experiment entry states its direction). The daily cost model in `config/costs.yaml` was measured on SPY only and does not describe a small stock in its first hour.

## Consequences

- A large build: a new intake with a probe, an intraday clock, a scan, a simulator with stop and target fills and a risk dial, a second attempt list and a scorer (plan spec 29, 10 chunks).
- A second attempt count, reported beside the daily one, never summed into the daily bar's N.
- The pattern day trader rule (FINRA Rule 4210) may bear on any real-money reading. A web check on 2026-12-08 found it replaced by an intraday margin rule from 2026-06-04 (the experiment entry gives the sources and what was not confirmed); it is checked again before any real-money reading, because the first live stake is $500 (ADR-0006). It does not change this past-data test: the owner chose no cap (term 9).
- The virtual account is $2,000 and the risk per trade is 0.25% or 0.5% of equity (terms 7 and 8). `CHARTER.md` s4 caps risk per trade at 0.5% of equity; the replay's orders pass the governor with `config/limits.yaml` unchanged. On $2,000 the 25% position cap (ADR-0017) is $500 a stock. For a stop nearer than 2% of the price (at 0.5% risk) or 1% (at 0.25% risk), the cap, not the risk setting, sets the size. So the two risk runs may trade the same sizes on most days, and the 0.25% run may add little. Confidence 70. A stock priced above $500 buys 0 shares and is not traded (counted).
- Free SIP bars bring far more volume than IEX, so the scan's volume reading is less thin. They also depend on the account being entitled to the feed (term 10). If the probe is refused, the run waits for the owner.
- The count correction is part of the pass mark (term 11), so a version with a strong return but a low Deflated Sharpe fails.
- ADR-0014 (where runs happen), ADR-0037 (what paper proves) and ADR-0036 (the evidence bar) are unchanged. Each names intraday work only as a reason to revisit, and this test is not a scheduled intraday strategy.
- Open questions for the owner are listed once, in plan spec 29 ("Open questions"), and queued as `[needs-user-call]` rows in `plan/AUDIT.md`.

## What would change this

- The result, read once: a pass reopens term 6 (a forward run, a second account) by a new ADR; a fail closes the experiment as logged.
- The probe of term 10 being refused: the owner then decides whether to use IEX bars (a new ADR, or an edit of this one while it is Proposed), to stop, or to do something else.
- The intake showing free 5-minute bars too thin to fill a stop or target honestly (for example, most scan picks missing range bars).
- The owner allowing paid data by a new ADR, or a dated list of listed stocks becoming available free.
- The owner reading the 0.25% run as a real second attempt (a changed count of attempts).
- The owner deciding intraday trading is out of scope, by a new ADR or a re-signed charter.
