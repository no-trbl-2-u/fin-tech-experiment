# Archive

> Append-only: one line per finished chunk, added in the commit
> that closes it. Never edited or reordered. Mark this file
> `merge=union` in `.gitattributes` so parallel closes never
> conflict.

---

Format: `- <date> · <chunk> · <what now works, ≤ 10 words> ·
<commit or range>`. A finished spec gets one more line,
`- <date> · <NN> · spec complete: <title> · absorbed into
identity · deleted in <sha>`; recover its text with
`git log --diff-filter=D -- plan/<NN>-*.md`. A spec `/expand`
promoted on its own and vetoed in its window leaves as
`- <date> · <NN> · spec vetoed: <title> (#<issue>) · plan
only` (`/march`'s veto sweep writes it).
- 2026-12-04 · 01.1 · Stop flag fails closed on Windows; full suite passes · 5d6baee4..9569fa93
- 2026-12-04 · 02.1 · Governor has a written spec: every rule, key, test · 69acc9aa..96a3fdfb
- 2026-12-04 · 08.1 · Decision record: one checked line per loop day · 3fe6fd2d..3fe6fd2d
- 2026-12-04 · 10.1 · Hold rule answers plot or auto from changed files · 421aaca7..421aaca7
- 2026-12-04 · 01.2 · pnpm verify runs green on Windows from .venv · 77f35e14..77f35e14
- 2026-12-04 · 09.3 · Main requires the tests check; auto-merge allowed · 33888838..33888838
- 2026-12-04 · 01 · spec complete: The gate is green on the owner's PC · absorbed into bearings · deleted in the settle commit after 424e8a1
- 2026-12-04 · 08.2 · Scorecard scores each rule change against old rule, SPY · 14bdb823..14bdb823
- 2026-12-04 · 08.3 · Daily loop logs decisions, reads scorecard before deciding · 732265b8..bd21aade
- 2026-12-04 · 08.4 · Scorecard names the benchmark series; no beat without dividends · bdf678e1..bdf678e1
- 2026-12-04 · 09.1 · Loop workflows exist, switched off, with no trading secret · 6ff02c8b..fa1dd704
- 2026-12-04 · 10.2 · Review skill posts the check, labels plots, switches auto-merge · 685a704d..685a704d
- 2026-12-04 · 02.2 · Stop-flag spec covers the flag, its readers, the kill switch · ac4a5a16..868aff4d
- 2026-12-04 · 02.3 · Alerts report an uncheckable stop flag as set · 3bb42447..3bb42447
- 2026-12-04 · 02.4 · ANT stays blocked however the symbol is written · 84a8bc21..45e327a7
- 2026-12-04 · 08.5 · Scorecard and dashboard show the luck panel · 630de3d3..f2ef87cd
- 2026-12-04 · 02 · spec complete: Specs for the governor and the stop flag · absorbed into bearings · deleted in the settle commit after e86b15e
- 2026-12-04 · 08 · spec complete: The daily loop keeps score of its own rule changes · absorbed into bearings · deleted in the settle commit after e86b15e
- 2026-12-04 · 03.1 · Every append leaves a head record beside the ledger · 5efb0e21..05051af4
- 2026-12-04 · 04.1 · A fractional stock buy reaches Alpaca paper as dollars · 23ba3297..f700a313
- 2026-12-04 · 07.1 · Check-in build writes a page that opens from the repo · 43c8ca8c..3b04b7b6
- 2026-12-04 · 09.2 · Loop branches touching ADR-0032's fenced paths are refused · 393b299d..ad8ecd69
- 2026-12-04 · 11.1 · An idea record is checked by code · 8f4e2ea6..92e31450
- 2026-12-04 · 15.2 · Dual momentum exists as a strategy, source cited · 57da05d8..847adc26
- 2026-12-04 · 16.1 · Months needed allows for a 9 in 10 chance · 0ae6d7fe..e89aa478
- 2026-12-04 · 16.2 · Under 60 forward days luck panel gives no verdict · 63becdb1..ad4c35d6
- 2026-12-04 · 03.2 · A ledger cut short beside its head fails verify · ead6553e..b0f5dcd8
- 2026-12-04 · 04.2 · A dollar buy's fill is in the ledger and reconciles · 5577e21a..4ddefa46
- 2026-12-04 · 07.2 · Repo page shown to match the check-in page · b23e24bf..3d6fcb71
- 2026-12-04 · 13.1 · Governor spec maps each pre-trade check to a rule · d44d04a6..b318ae3f
- 2026-12-04 · 03 · spec complete: The ledger notices a missing tail · absorbed into bearings · deleted in the settle commit after 81f02e1
- 2026-12-04 · 04 · spec complete: Notional buys on Alpaca paper · absorbed into bearings · deleted in the settle commit after 81f02e1
- 2026-12-04 · 07 · spec complete: The check-in dashboard as a page in the repo · absorbed into bearings · deleted in the settle commit after 81f02e1
- 2026-12-04 · 11.2 · loop_idea.py files a checked idea, refuses past the cap · 31ac5dba..c6d98027
- 2026-12-04 · 12.1 · Decision file has a contract, checker and writer · e11c07ff..ccabc890
- 2026-12-04 · 12.2 · Replay turns a decision log into governed orders · 02b72a40..d3a14974
- 2026-12-04 · 14.1 · A gap report prices each paper fill · 818b1505..6dffe3aa
- 2026-12-04 · 15.1 · Two SPY baselines run in the forward simulation · f561bddd..e57e2f04
- 2026-12-04 · 15.4 · Scorecard says if the rule is ahead of each baseline · ea15fbb4..12c0156a
- 2026-12-04 · 11.3 · Daily loop files an idea by pull request · c86f9ee3..4fda1571
- 2026-12-04 · 11.4 · A new strategy type is one table entry · 17e33a40..944e3cb4
- 2026-12-04 · 13.2 · A set, unreadable or empty stop path lets no order through · 1299072e..086bcf35
- 2026-12-04 · 16.3 · Panel is about the new rule on a change day · d5e92828..25c67a95
- 2026-12-04 · 11 · spec complete: Claude proposes new trading rules from the daily results · absorbed into bearings · deleted in the settle commit after 74917dc
- 2026-12-04 · 16 · spec complete: The luck panel's "months needed" is an estimate, not a floor · absorbed into bearings · deleted in the settle commit after 74917dc
- 2026-12-04 · 12.3 · Forward sim scores the AI trader beside the rules · 8a9cb0dd..fbc07cb9
- 2026-12-04 · 14.3 · Forward sim shows doubled costs and marks fragile rules · 27862778..546ae465
- 2026-12-04 · 14.5 · Scorecard works out after-tax returns from a rate file · 119fca58..c3e183ce
- 2026-12-04 · 12.5 · Scorecard has an AI trader section; dashboard shows it · d58f4316..34fa2621
- 2026-12-04 · 14.2 · Daily loop shows the gap per fill and in total · fdd8ba58..7615b10c
- 2026-12-04 · 14.4 · Backtests and grids show doubled costs and fragile mark · f846518f..92f26cfd
- 2026-12-04 · 15.3 · Dual momentum and Bitcoin trend run as baselines · c9e991e8..3ea0a4cf
- 2026-12-04 · 15 · spec complete: Published simple rules as baselines to beat · absorbed into bearings · deleted in the settle commit after 72bd6f9
- 2026-12-05 · 13.3 · Dropped by the owner; order-path changes are not held · 67e09a8c..67e09a8c
- 2026-12-05 · 12.4 · Daily loop writes the AI trader's decision file each day · f2dae78c..a306aa70
- 2026-12-05 · 12.6 · Daily simulation carries the AI trader and fetches baseline bars · 46907826..9cf8e194
- 2026-12-05 · 12 · spec complete: An AI paper trader competes in the forward simulation · absorbed into bearings · deleted in the settle commit after 90a8d45
- 2026-12-05 · 09.4 · Cloud tick dry run done; minutes and notes recorded · be7df9cc..d9d4c6f9
- 2026-12-05 · 09.5 · Local simulation output is ignored, .env.example is tracked · c8e66941..c8e66941
- 2026-12-05 · 09 · spec complete: The build loop runs unattended on GitHub Actions · absorbed into bearings · deleted in the settle commit after 7f3e070
- 2026-12-06 · 13.4 · Permanent stop latches across runs until the owner deletes its file · 2058f13d..2058f13d
- 2026-12-06 · 13.5 · 3% daily loss stop proven on the real limits file · ecbe51a8..ecbe51a8
- 2026-12-06 · 13.6 · At 15% below peak the run cuts targets to 50% until within 10% · 7849c5f5..7849c5f5
- 2026-12-06 · 13.7 · At 22% below peak buys stay blocked until the owner clears it · 439e26ff..439e26ff
- 2026-12-06 · 17.1 · Daily-loop scripts are checked against the unattended allow-list · aa18f34f..aa18f34f
- 2026-12-06 · 17.2 · A model-refused cloud tick ends red and opens one issue · c7f3a505..c7f3a505
- 2026-12-06 · 17.3 · No test depends on what is filed in a live plan file · 9af94a72..9af94a72
- 2026-12-06 · 17.4 · Bitcoin baseline at 21:23 UTC proven; spec says what it does · 648017cd..648017cd
- 2026-12-06 · 17.5 · Dead spec paths and the TBD-owner text are gone · 6c5f7009..6c5f7009
- 2026-12-06 · 17.6 · Daily-loop skill covers what its first run guessed · 0e4e4973..0e4e4973
- 2026-12-06 · 17.7 · The daily loop says whether paper orders are being sent · 0e4e4973..0e4e4973
- 2026-12-06 · 18.1 · Every evaluation is counted in an append-only trial registry · 50034978..50034978
- 2026-12-06 · 18.10 · Grid-0011 non-reproduction has a written cause · 63d8d924..63d8d924
- 2026-12-06 · 18.12 · The loop tags each day's regime and keeps a loss post-mortem · f4ba29c8..f4ba29c8
- 2026-12-06 · 18.2 · The scorecard shows DSR at N and effective N, and PBO · 5e81418a..5e81418a
- 2026-12-06 · 18.3 · Grid, backtest and dashboard report the loss basket · 905d0c72..905d0c72
- 2026-12-06 · 18.4 · Grid verdict fails a CVaR95 above 0.75x SPY's · 24ca3c65..24ca3c65
- 2026-12-06 · 18.5 · Tuning loaders stop at 2024-12-02; holdout bars sealed · ea43b002..ea43b002
- 2026-12-06 · 18.6 · CI fails result files ending inside the holdout · 32ad865d..32ad865d
- 2026-12-06 · 18.7 · A rule change is refused unless the evidence bar is met · 3f78363e..3f78363e
- 2026-12-06 · 18.8 · A never-change shadow runs beside the loop · 32a1eab5..32a1eab5
- 2026-12-06 · 18.9 · New result files pin engine commit, limits and data hashes · e38c98f1..e38c98f1
- 2026-12-06 · 13 · spec complete: Safety rails before any real money · absorbed into bearings · deleted in the settle commit after c43c095
- 2026-12-06 · 17 · spec complete: What the first real runs showed · absorbed into bearings · deleted in the settle commit after c43c095
- 2026-12-06 · 05.1 · Options fill spec and validated config/options.yaml exist · 052658eb..052658eb
- 2026-12-06 · 05.2 · Black-Scholes call and put price from the underlying's bars · 405e0114..405e0114
- 2026-12-06 · 05.3 · SimBroker fills long calls and puts, x100, with fees · 7e736901..a9645a1c
- 2026-12-06 · 05.4 · Options held to expiry settle in cash at the difference · 8b7bcff6..bf6e50c5
- 2026-12-06 · 06.1 · crosscheck_gap.py prints PASS or BLOCK from both results · 2005bcf3..2005bcf3
- 2026-12-06 · 06.2 · SPY buy-and-hold port ready for the owner to paste · 08a540d2..08a540d2
- 2026-12-06 · 18.11 · 0015 and 0016 re-run on one basis, cash at T-bills · c02ed679..49fe26f5
- 2026-12-06 · 05.5 · Option model checked against Alpaca's free 2024 option bars · 2ee9a69f..2ee9a69f
- 2026-12-07 · 05.6 · Option volatility fitted; call miss accepted by owner · 9b2998a..1405e46
- 2026-12-07 · 05 · spec complete: A simple options fill model · absorbed into bearings · deleted in (this commit)
- 2026-12-07 · 06.3 · QuantConnect re-run recorded: PASS, gaps 0.13 and 0.04 · (this commit)
- 2026-12-07 · 06 · spec complete: QuantConnect re-run for a finalist · absorbed into bearings · deleted in (this commit)
- 2026-12-07 · 19.1 · The generator proposes up to 3 neighbours a day · 62bb8e5d..5bdfe09a
- 2026-12-07 · 19.2 · The generator also proposes regime-tag signals · ff80bcc6..5bc6d284
- 2026-12-07 · 19.3 · The daily sim scores generated rules; N counts them · e8ca2b5b..0a985066
- 2026-12-07 · 19.4 · Trailing generated rules are archived, never deleted; floor shown · a20dcd7f..a20dcd7f
- 2026-12-09 · 19 · spec complete: The paper loop generates new candidate rules, and every try is counted · absorbed into bearings · deleted in (this commit)
