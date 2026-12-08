"""S2: order qty rounding. Spec strategies.md:10 'qty rounded down to 6 decimals'. Engine strategies.py:319-321 floors
the target, then floors the difference; frozen sim floors |target - held|. A sell differs by 1e-6 share."""
from _common import *
from engine.strategies import weights_to_orders
held, eq, px = 17.53088, 1956.9239723279536, 111.0
o = weights_to_orders({"QQQ": 0.75}, {"QQQ": held}, eq, {"QQQ": px}, date(2016, 2, 19), buffer=0.00515)
raw = 0.75 * eq / (px * 1.00515)
print("engine sell qty", o[0].qty, "| frozen sim", mine._round_down(abs(raw - held)))
