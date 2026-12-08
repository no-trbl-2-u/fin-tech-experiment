"""Governor limits at exactly their thresholds; drawdown percent float edges."""
import copy
from engine.governor import check, drawdown_pct

LIM = {"permanent_stop_usd": 2000, "mode": "paper", "armed": False, "allow_short": False,
       "allowed_asset_classes": ["us_equity", "crypto"], "blocked_symbols": ["ANT"],
       "max_position_pct": 25, "max_orders_per_day": 10, "daily_loss_stop_pct": 3,
       "max_order_pct": 100, "index_etf_symbols": ["SPY"]}


def st(**kw):
    s = {"equity": 10000.0, "cash": 10000.0, "positions": {}, "cumulative_loss_usd": 0.0,
         "today_loss_usd": 0.0, "orders_today": 0}
    s.update(kw)
    return s


def buy(sym="SPY", qty=1, px=100.0):
    return {"symbol": sym, "asset_class": "us_equity", "side": "buy", "qty": qty, "est_price": px,
            "order_type": "market"}


def show(name, d):
    print(f"{name:55s} allowed={d.allowed} {d.reasons}")


show("perm stop: cum loss 1999.99", check(buy(), st(cumulative_loss_usd=1999.99), LIM))
show("perm stop: cum loss 2000 (should refuse)", check(buy(), st(cumulative_loss_usd=2000.0), LIM))
show("daily stop: loss 299.99 of 10000 @3%", check(buy(), st(today_loss_usd=299.99), LIM))
show("daily stop: loss 300 of 10000 @3% (refuse)", check(buy(), st(today_loss_usd=300.0), LIM))
show("max_order_pct 100: notional == equity (pass)", check(buy(qty=100, px=100.0), st(), LIM))
show("max_order_pct 100: notional > equity (refuse)", check(buy(qty=100.01, px=100.0), st(), LIM))
show("pos cap 25%: QQQ 2500 of 10000 (pass)", check(buy("QQQ", 25, 100.0), st(), LIM))
show("pos cap 25%: QQQ 2500.01 (refuse)", check(buy("QQQ", 25.0001, 100.0), st(), LIM))
show("orders_today 9 of 10 (pass)", check(buy(), st(orders_today=9), LIM))
show("orders_today 10 of 10 (refuse)", check(buy(), st(orders_today=10), LIM))
show("halt: equity 7800 peak 10000 (22%, refuse)", check(buy(), st(equity=7800.0, peak_equity=10000.0), LIM))
show("halt: equity 7801 peak 10000 (pass halt)", check(buy(), st(equity=7801.0, peak_equity=10000.0), LIM))
show("derisk: SPY 51% of eq at 15% dd (refuse 5b)", check(buy("SPY", 0.51 * 8500 / 100, 100.0),
                                                       st(equity=8500.0, peak_equity=10000.0), LIM))
show("reducing sell during halt (pass)", check({**buy(), "side": "sell"},
                                               st(equity=7000.0, peak_equity=10000.0, positions={"SPY": 1}), LIM))

# Float edge: exactly 22% / 15% below peak but drawdown_pct comes out under the threshold
miss22, miss15 = [], []
for peak_c in range(100000, 1000000, 7):         # peaks in cents
    peak = peak_c / 100
    eq22 = round(peak * 0.78, 2)
    if abs((peak - eq22) / peak - 0.22) < 1e-12 and drawdown_pct(eq22, peak) < 22:
        miss22.append((peak, eq22, drawdown_pct(eq22, peak)))
    eq15 = round(peak * 0.85, 2)
    if abs((peak - eq15) / peak - 0.15) < 1e-12 and drawdown_pct(eq15, peak) < 15:
        miss15.append((peak, eq15, drawdown_pct(eq15, peak)))
print("exact-22% cases read under 22:", len(miss22), miss22[:3])
print("exact-15% cases read under 15:", len(miss15), miss15[:3])
for peak, eq, dd in miss22[:1]:
    show(f"halt at exact 22%: peak {peak} equity {eq}", check(buy(), st(equity=eq, peak_equity=peak), LIM))

# daily stop float edge: today_loss == 3% of equity exactly in decimal
m = 0
for e_c in range(100000, 400000, 3):
    e = e_c / 100
    loss = round(e * 0.03, 2)
    if abs(loss - e * 3 / 100) < 1e-9 and loss == round(loss, 2) and loss < e * 3 / 100:
        m += 1
print("daily stop: cases where a loss equal to 3% (to the cent) reads under the stop:", m)
