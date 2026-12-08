import sys, math, copy, tempfile, os
sys.path.insert(0, "/home/user/fin-tech-experiment/tests")
from datetime import date, timedelta
from engine.broker import SimBroker, Order, Rejection, Fill
from engine.ledger import Ledger
from engine import options as opt
from engine.data import SessionClock, build_bar
from helpers import relaxed_limits, costs

CLOCK = SessionClock(use_calendar=False)
def bar(sym, d, o, c): return build_bar(sym, d, o, max(o,c)+1, min(o,c)-1, c, 1000, CLOCK)
def days(start, n):
    out=[]; d=start
    while len(out)<n:
        if d.weekday()<5: out.append(d)
        d+=timedelta(days=1)
    return out
OPTS = {"fill_point":"far","half_spread":0.05,"vol_window_days":5,"vol_premium_kind":"add","vol_premium":0.0,
        "fees":{"commission_per_contract":0.0,"orf_per_contract":0.01,"occ_per_contract":0.02,"cat_per_contract":0.0,
                "taf_per_contract_sell":0.0,"sec_fee_rate_sell":0.001}}
LIM = relaxed_limits(allowed_asset_classes=["us_equity","us_option"])
def mk(opts=OPTS):
    t=tempfile.mkdtemp()
    led=Ledger(os.path.join(t,"l.jsonl")); return SimBroker(100000, LIM, costs(), led, options=opts), led

# 2024-03-04 Mon .. ; expiry Fri 2024-03-15
D = days(date(2024,2,26), 20)
closes = [100 + (1 if i%2 else -1)*0.5*i**0.5 for i in range(20)]
def day_run(b, i, sub=None):
    b.begin_session(bar("SPY", D[i], closes[i]-0.2, closes[i]))
    r = sub(b) if sub else None
    b.mark_close(bar("SPY", D[i], closes[i]-0.2, closes[i]))
    return r

print("days", D[:16])
# --- test A: call bought, held to expiry ITM, multiplier and fees
b, led = mk()
CALL="SPY240315C00098000"
for i in range(7): day_run(b, i)
cash0=b.cash()
f = day_run(b, 7, lambda b: b.submit(Order(CALL,"buy",2,asset_class="us_option",signal_date=D[6])))
print("A fill", f)
mid = opt.model_price(opt.parse_occ(CALL), closes[7]-0.2, D[7], closes[:7], 0.0, 5, 0.0, "add")
exp_price = mid*1.05; exp_fee = 2*0.03
print("A expected price", exp_price, "fee", exp_fee, "cash change exp", -(2*100*exp_price+exp_fee), "got", b.cash()-cash0)
# run to expiry 2024-03-15 index?
ie = D.index(date(2024,3,15))
for i in range(8, ie+1): day_run(b, i)
print("A positions on expiry close", b.positions(), "equity", b.equity(), "cash", b.cash(),
      "expected eq", b.cash()+2*100*max(closes[ie]-98,0))
cash_before=b.cash()
day_run(b, ie+1)
print("A after settle positions", b.positions(), "cash delta", b.cash()-cash_before, "expected", 2*100*max(closes[ie]-98,0))
print("A realised", b.realised_pnl, "expected", 2*100*max(closes[ie]-98,0) - (2*100*exp_price+exp_fee))
print("A equity==cash", b.equity(), b.cash())

# --- test B: put sold before expiry; sign of premium and sec fee on notional
b, led = mk(); PUT="SPY240315P00101000"
for i in range(7): day_run(b,i)
c0=b.cash()
f1=day_run(b,7,lambda b: b.submit(Order(PUT,"buy",3,asset_class="us_option",signal_date=D[6])))
f2=day_run(b,8,lambda b: b.submit(Order(PUT,"sell",3,asset_class="us_option",signal_date=D[7])))
mid2=opt.model_price(opt.parse_occ(PUT), closes[8]-0.2, D[8], closes[:8], 0.0, 5, 0.0, "add")
sp=mid2*0.95; sfee=3*0.03+0.001*3*100*sp
print("B sell", f2, "exp price", sp, "exp fee", sfee)
print("B cash net", b.cash()-c0, "expected", 3*100*sp - sfee - (3*100*f1.price+f1.fee), "realised", b.realised_pnl)

# --- test C: padded vs compact symbol
b, led = mk()
for i in range(7): day_run(b,i)
day_run(b,7,lambda b: b.submit(Order("SPY   240315C00098000","buy",1,asset_class="us_option",signal_date=D[6])))
r=day_run(b,8,lambda b: b.submit(Order("SPY240315C00098000","sell",1,asset_class="us_option",signal_date=D[7])))
print("C sell compact after padded buy ->", r, "positions", b.positions())

# --- test D: expiry on a holiday-like gap: no session on expiry date; last close before
b, led = mk(); C2="SPY240315C00099000"
for i in range(7): day_run(b,i)
day_run(b,7,lambda b: b.submit(Order(C2,"buy",1,asset_class="us_option",signal_date=D[6])))
for i in range(8, ie): day_run(b,i)   # skip expiry day session
c1=b.cash()
day_run(b, ie+1)
print("D settle delta", b.cash()-c1, "expected", 100*max(closes[ie-1]-99,0), "pos", b.positions())

# --- test E: buy on expiry day -> priced at intrinsic, then settle at close
b, led = mk()
for i in range(ie): day_run(b,i)
f=day_run(b, ie, lambda b: b.submit(Order(CALL,"buy",1,asset_class="us_option",signal_date=D[ie-1])))
print("E expiry-day buy price", f.price if isinstance(f,Fill) else f, "intrinsic at open*1.05", max(closes[ie]-0.2-98,0)*1.05)
r=None
b.begin_session(bar("SPY", D[ie+1], 100, 100))
print("E after settle pos", b.positions())
r=b.submit(Order(CALL,"buy",1,asset_class="us_option",signal_date=D[ie]))
print("E buy after expiry ->", r)
