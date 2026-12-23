"""Round 12: the live rule on the complete data. Does picking stocks beat holding QQQ inside the same leverage rule? Also: hold QQQ instead of the
picks while the trend guard is on (momentum is known to fail in rebounds after crashes), and no picks that only have quarter-end prices."""
import json
src = open("scripts/research/improve.py").read(); g = {"__name__": "lib"}; exec(src[:src.index('print(f"{\'(per yr')], g)
basket, rule, st, M6, R, S, N, MID, days, li, E0, lev = (g[k] for k in ("basket", "rule", "st", "M6", "R", "S", "N", "MID", "days", "li", "E0", "lev"))
Q, MA = g["h"]["Q"], g["h"]["MA"][200]; flat = json.load(open(".local/learn/ndx/flat.json"))
at = lambda d: next(i for i, x in enumerate(days) if x >= d); W = [("2005+", S + 1, N), ("2005-15", S + 1, MID), ("2016-26", MID, N), ("2013-26", at("2013-01-02"), N), ("2020-26", at("2020-01-02"), N)]
below = lambda i: (j := li.get(days[i - 1])) is not None and MA[j] is not None and Q[j] < MA[j]
def mix(b):          # picks above the 200-day average, QQQ below it; switched weekly, 0.2% per switch
    out, on = [0.0] * N, None
    for k, i in enumerate(range(S + 1, N)):
        c = 0.0
        if on is None or k % 5 == 0: n = not below(i); c = 0.002 if on is not None and n != on else 0; on = n
        out[i] = (1 + (b[i] if on else R["QQQ"][i])) * (1 - c) - 1
    return out
def line(lab, r): print(f"{lab:36s}" + "".join(f" | {n} {(x:=st(r,a,z))[0]*100:5.1f}% {x[1]*100:4.0f}% {x[2]:.2f}" for n, a, z in W))
MF = {i: {t: x for t, x in v.items() if t not in flat or days[i] < flat[t]} for i, v in M6.items()}
for lab, f in (("NO LEVERAGE", lambda b: b), ("FULL RULE", rule)):
    print(lab, "(per yr, worst drop, sharpe)"); line("QQQ", f(R["QQQ"]))
    for n, k in ((10, 0), (10, 15), (10, 20), (10, 25), (15, 25)):
        b = basket(M6, n, keep=k); line(f"top {n} keep {k or n}", f(b)); line("   QQQ while below 200-day avg", f(mix(b)))
    line("top 10 keep 20, no step-priced", f(basket(MF, keep=20)))
