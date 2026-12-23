"""Round 10b: walk-forward. Every January, choose the momentum version (signal x how many stocks) that did best on
the 3 years before (Sharpe), hold it that year only. Also cost x3."""
import sys; sys.argv = ["x"]
g = {"__name__": "lib"}; exec(open("scripts/research/picks.py").read(), g)
sim, SIG, days, N, P, stats, yearly = g["sim"], g["SIG"], g["days"], g["N"], g["P"], g["stats"], g["yearly"]
import math, statistics
V = {(k, n): yearly(*sim(f, n, "2005-01-03")) for k, f in SIG.items() for n in (5, 10, 20)}
s0 = next(i for i, d in enumerate(days) if d >= "2005-01-03"); qq = [1.0]
for i in range(s0 + 1, N): qq.append(qq[-1] * P["QQQ"][days[i]] / P["QQQ"][days[i - 1]])
YQ = yearly(qq, s0)
def score(k, ys):
    r = [V[k][y] for y in ys]; return statistics.mean(r) / (statistics.pstdev(r) or 1)
out, ch = [], []
for Y in range(2008, 2027):
    ys = [str(y) for y in range(Y - 3, Y)]; best = max(V, key=lambda k: score(k, ys)); ch.append((Y, best)); out.append((V[best][str(Y)], YQ[str(Y)]))
cg = lambda r: math.prod(1 + x for x in r) ** (1 / len(r)) - 1
print("walk-forward 2008-2026 per yr:", f"{cg([a for a, b in out])*100:.1f}%", "QQQ:", f"{cg([b for a, b in out])*100:.1f}%", "beat in", sum(a > b for a, b in out), "of", len(out))
for (Y, k), (a, b) in zip(ch, out): print(Y, k, f"{a*100:+.0f}% vs QQQ {b*100:+.0f}%")
g["COST"] = 0.003
for k in [("6-month momentum", 10), ("6-month momentum", 20)]:
    c, dd, sh = stats(*sim(SIG[k[0]], k[1], "2005-01-03")); print("cost 0.3%:", k, f"{c*100:.1f}%/yr  worst {dd*100:.0f}%")
