# QuantConnect cross-check port: SPY buy-and-hold (control rule).
# fin-tech-experiment, plan spec 06 chunk 06.2; ADR-0026, ADR-0041; contract docs/specs/quantconnect-crosscheck.md.
#
# Paper only. This file places no real order: QuantConnect's free plan runs it as a backtest, with no account
# link and no broker. The sealed holdout dates are never in this file (a test in the repo reads it and checks).
#
# OWNER: paste-and-run steps (about 10 minutes)
#   1. Sign in at quantconnect.com (free plan). Open Algorithm Lab and create a new Python project.
#   2. Open the project's main.py, delete everything in it, and paste this whole file.
#   3. Click Backtest (the play button) and wait for it to finish.
#   4. On the result page, Overview (or Statistics) panel, read these TWO numbers exactly as shown:
#        - Compounding Annual Return   (a percent, e.g. 12.877%)
#        - Drawdown                    (a percent, e.g. 33.700%)
#   5. Hand those two numbers back to Claude. Optional: the statistics JSON too.
#   6. Do not change the dates, the cash or the cost lines below. If QuantConnect shows an error, hand back the
#      error text instead.
#
# What it does, matched to our engine (scripts/run_backtest.py --strategy buyhold, engine/broker.py SimBroker):
#   - Window: 2016-01-04 to 2024-11-29, daily bars, SPY split- and dividend-adjusted (ours: Alpaca adjustment=all).
#   - Cash: 100,000, earning nothing. Ours runs with --capital 100000: QuantConnect buys whole shares, and at
#     100,000 the idle remainder is under about 0.2% (at 2,000 it could be about 8%).
#   - Decide at a session's close, fill at the next session's official open (market-on-open order).
#   - Costs from config/costs.yaml (us_equity): commission 0 USD per order; half-spread 0.5 bps plus slippage
#     1.0 bps = 1.5 bps against every fill. QuantConnect's default slippage is zero, so it is set here.
#   - Buy SPY with all the cash once (QuantConnect's default 0.25% cash buffer kept), then hold to the end.
#     A buy the broker model rejects (for example a gap up at the open) is tried again the next session.

# region imports
from AlgorithmImports import *
# endregion

# Costs: must equal config/costs.yaml (us_equity). tests/test_quantconnect_port.py checks it.
HALF_SPREAD_BPS = 0.5
SLIPPAGE_BPS = 1.0
COMMISSION_USD = 0.0
STARTING_CASH = 100000


class SpyBuyHoldCrosscheck(QCAlgorithm):

    def initialize(self):
        self.set_start_date(2016, 1, 4)
        self.set_end_date(2024, 11, 29)
        self.set_cash(STARTING_CASH)
        # Before the subscription, so the cost models apply to SPY.
        self.add_security_initializer(self._match_costs)
        self._spy = self.add_equity("SPY", Resolution.DAILY,
                                    data_normalization_mode=DataNormalizationMode.ADJUSTED).symbol
        self.set_benchmark(self._spy)

    def _match_costs(self, security):
        security.set_fee_model(ConstantFeeModel(COMMISSION_USD))
        security.set_slippage_model(ConstantSlippageModel((HALF_SPREAD_BPS + SLIPPAGE_BPS) / 10000.0))

    def on_data(self, data):
        # Daily bars arrive after the close; a market-on-open order then fills at the next session's open.
        if self.portfolio[self._spy].invested or self.transactions.get_open_orders(self._spy):
            return
        if not data.bars.contains_key(self._spy):
            return
        quantity = self.calculate_order_quantity(self._spy, 1.0)
        if quantity > 0:
            self.market_on_open_order(self._spy, quantity)
