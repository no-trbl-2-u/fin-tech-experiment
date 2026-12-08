import random, sys
from engine import overfit
random.seed(7)
T = 250
def series(mu, sd, base=None, mix=0.0):
    out = []
    for i in range(T):
        x = random.gauss(mu, sd)
        out.append(x if base is None else (1 - mix) * base[i] + mix * x)
    return out
# challenger: daily mean 0.0013, sd 0.01 -> daily Sharpe ~0.13 (about 2.1 a year)
ch = series(0.0013, 0.01)
print("challenger daily Sharpe %.3f" % overfit.sharpe(ch))
# forward file A: challenger + 4 near-copies of it (generated parameter neighbours)
A = [ch] + [series(0.0012, 0.01, base=ch, mix=0.15) for _ in range(4)]
# forward file B: same plus 4 unlike rules (other symbols / cash-heavy)
B = A + [series(m, s) for m, s in ((0.0, 0.012), (0.0004, 0.006), (-0.0003, 0.015), (0.0008, 0.02))]
print("Sharpes A:", [round(overfit.sharpe(r), 3) for r in A])
print("Sharpes B extra:", [round(overfit.sharpe(r), 3) for r in B[5:]])
for N in (10, 300, 3000):
    print("N=%5d  DSR with file A (alike rules) %.3f   file B (A plus 4 unlike) %.3f" % (
        N, overfit.dsr_of(ch, A, N), overfit.dsr_of(ch, B, N)))
