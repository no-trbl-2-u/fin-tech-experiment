# Limit changes of interview round 18 (2026-12-17)

What changed, why, and what is known of the result. The owner's answers are in `docs/interview/round-18.md`. Paper only; no order was sent for any of this.

| What | Before | After | Why | Source |
|---|---|---|---|---|
| Crypto pot, largest position in one coin (`config/crypto_daytrade.yaml`, `max_position_pct`) | 50% of the pot's equity ($1,000 on $2,000) | 25% ($500) | The owner's number, answer 7 | ADR-0063, Accepted 2026-12-17 |
| Position-cap exempt list (`config/limits.yaml`, `index_etf_symbols`) | SPY, VOO, VTI, IVV, QQQ, IWM, IEF | the same and BIL | The fund that will hold idle cash must be allowed above 25% of the sleeve | ADR-0043, Accepted 2026-12-17; answer 14 |
| Drawdown numbers (`config/limits.yaml`) | defaults in `engine/governor.py`: 15, 10, 22, 0.5 | the same four numbers as keys in the file | The owner: "write them into the limits file", answer 10 | ADR-0038 |
| `CHARTER.md` s4 and s9 | order size and orders a day listed as not decided | listed in s4 as limits (100% of equity a buy; 50 orders a day) | The owner: "They are limits", answer 11 | ADR-0027 |

Not changed: the ETF rule's target (15%) and step (0.25); the stock pot's risk a trade (0.5%) and position cap (50%); the crypto pot's risk a trade (0.5%); the daily loss stop (3%); the drawdown lines (15% and 22%).

## Result

- **Crypto cap.** Takes effect for buys decided after the change is on `main`; a coin already held is not cut. No session has traded at 25% yet. What the ledger says it would have done to the 12 closed trades of 2026-12-11 to 2026-12-17, each trade's own result scaled to the size the cap gives: -$55.91 in place of -$112.16, and the broker failure of 13 Dec at -$24.42 in place of -$48.84. That is the same 12 trades at half size, 2 of them winners; it is not evidence that the pot does better at 25%, only that it loses half as much when it loses. ADR-0063 names what would change the number: cash left idle most of the day, entries refused with `cap`, or tight-stop trades too small to cover fees.
- **BIL exempt.** No effect until spec 23 is built: no code buys BIL today. A test shows the governor passing a $1,500 BIL order on a $2,000 sleeve and refusing the same order in a fund that is not on the list.
- **Drawdown keys.** No effect: the file's numbers equal the defaults. A test pins that they are equal.
- **Charter.** Wording only; the governor already enforced both order limits.

Tests: `tests/test_crypto_trade_config.py`, `tests/test_crypto_trade_decision.py`, `tests/test_crypto_trade_pot.py`, `tests/test_crypto_order.py` (the numbers that pinned 50%; two sizing cases were given a wider stop so that risk, not the cap, still decides them), `tests/test_governor.py` (the drawdown keys and BIL), `cockpit/public/limits.json` rebuilt by `scripts/cockpit_limits.py`.
