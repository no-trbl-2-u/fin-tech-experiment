import sys, tempfile, os, json
from datetime import date
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from engine.ledger import Ledger
from engine import sim_gap as sg
from engine.broker import load_costs
from scripts import sim_gap as run
costs = load_costs("config/costs.yaml")
tmp = tempfile.mkdtemp()
lp = os.path.join(tmp, "l.jsonl")
led = Ledger(lp)
def order(coid, sym, side, sig, ac="us_equity"):
    led.append("order", {"order": {"symbol": sym, "side": side, "qty": 1, "signal_date": sig, "asset_class": ac}, "client_order_id": coid, "broker": "alpaca_paper"})
def fill(coid, sym, side, qty, price):
    led.append("fill", {"symbol": sym, "side": side, "qty": qty, "price": price, "client_order_id": coid, "broker": "alpaca_paper"})
order("a", "QQQ", "buy", "2026-12-04"); fill("a", "QQQ", "buy", 2, 200.13)
order("b", "QQQ", "sell", "2026-12-07"); fill("b", "QQQ", "sell", 2, 199.90)
order("c", "QQQ", "buy", "2026-12-02"); fill("c", "QQQ", "buy", 1, 100)   # holdout signal
order("d", "QQQ", "buy", "2026-12-08"); fill("d", "QQQ", "buy", 1, 100)  # last day in opens
opens = {"QQQ": [["2026-12-03", 199.0], ["2026-12-04", 200.0], ["2026-12-07", 201.0], ["2026-12-08", 202.0]]}
g = sg.gap(list(led), opens, costs)
for r in g["rows"]: print(r["session_date"], r["side"], r["sim_price"], r["gap_bps"], r["gap_usd"])
print("left out", [(x["client_order_id"], x["reason"]) for x in g["left_out"]], "total", g["total_gap_usd"])
# hand: buy sim = 200*(1+1.5/1e4)=200.03 ; gap=(200.13-200.03)*2=0.2 ; sell sim=201*(1-1.5e-4)=200.96985 ; gap=(200.96985-199.90)*2=2.1397
# adjusted-opens basis: dividend ex-date after fills -> fetched opens lower by 0.35% than raw paper prices
adj = {"QQQ": [[d, round(o*0.9965, 4)] for d, o in opens["QQQ"]]}
g2 = sg.gap(list(led), adj, costs)
print("with dividend-adjusted opens (-0.35%): bps", [r["gap_bps"] for r in g2["rows"]], "total", g2["total_gap_usd"])

# truncated last ledger line
txt = open(lp).read().rstrip("\n").split("\n")
open(lp + ".t", "w").write("\n".join(txt[:-1]) + "\n" + txt[-1][:30])
fw = os.path.join(tmp, "f.json"); json.dump({"opens": opens}, open(fw, "w"))
print("truncated ledger exit:", run.main(["--ledger", lp + ".t", "--forward", fw, "--out", os.path.join(tmp, "o.json")]))
# ledger missing newline-only truncated at record boundary (lost last record entirely) passes verify?
open(lp + ".u", "w").write("\n".join(txt[:-1]) + "\n")
print("ledger missing last records exit:", run.main(["--ledger", lp + ".u", "--forward", fw, "--out", os.path.join(tmp, "o2.json")]))
# forward file stale: fill after last_date of the forward file, or opens for a symbol absent
json.dump({"opens": {"SPY": [["2026-12-03", 1.0], ["2026-12-04", 1.0]]}, "last_date": "2026-12-04"}, open(fw, "w"))
g3 = sg.gap(list(led), json.load(open(fw))["opens"], costs)
print("stale forward: compared", g3["fills_compared"], "left", [(x["client_order_id"], x["reason"]) for x in g3["left_out"]])
