import copy
import os

from engine.governor import load_limits

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIMITS_PATH = os.path.join(ROOT, "config", "limits.yaml")
COSTS_PATH = os.path.join(ROOT, "config", "costs.yaml")


def relaxed_limits(**kw):
    """Real limits file with the size caps opened so sim runs can trade. Test use only."""
    d = copy.deepcopy(load_limits(LIMITS_PATH))
    d.pop("daily_loss_stop_pct", None)    # exactly one daily-stop key allowed
    d.pop("max_order_pct", None)          # exactly one order-cap key allowed
    d.update(max_position_pct=100, max_order_usd=1e9, daily_loss_stop_usd=1e9,
             max_orders_per_day=1000, permanent_stop_usd=1e9)
    d.update(kw)
    return d


def costs(**kw):
    d = {"half_spread_bps": 0.0, "slippage_bps": 0.0, "commission_usd": 0.0, "short_term_tax_rate": 0.0}
    d.update(kw)
    return d
