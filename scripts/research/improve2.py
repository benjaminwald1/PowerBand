"""Round 11b: is "keep a pick until it leaves the top K" robust, and do the picks help where the member list is nearly complete?"""
src = open("scripts/research/improve.py").read()
g = {"__name__": "lib"}; exec(src[:src.index('print(f"{\'(per yr')], g)
basket, rule, st, M6, R, S, N, MID, days, MEM = (g[k] for k in ("basket", "rule", "st", "M6", "R", "S", "N", "MID", "days", "MEM"))
at = lambda d: next(i for i, x in enumerate(days) if x >= d)
W = [("2005-15", S + 1, MID), ("2016-26", MID, N), ("2016-19", MID, at("2020-01-02")), ("2020-26", at("2020-01-02"), N), ("2022-26", at("2022-01-03"), N)]
def line(lab, r): print(f"{lab:34s}" + "".join(f" | {n} {st(r,a,z)[0]*100:5.1f}% {st(r,a,z)[1]*100:4.0f}%" for n, a, z in W))
print("members with prices:", {days[i][:4]: len(MEM[i]) for i in MEM if days[i][5:7] == "01"})
for lab, f in (("NO LEVERAGE", lambda b, l: b), ("FULL RULE", lambda b, l: rule(b, l))):
    print(lab); line("QQQ instead of picks", f(R["QQQ"], 0))
    for n in (10, 15):
        for k in (0, 15, 20, 25, 30): line(f"top {n}, keep to {k or n}", f(basket(M6, n, keep=k), 0))
    line("QQQ, one day late", f(R["QQQ"], 1)); line("top 10, one day late", f(basket(M6, lag=1), 1)); line("top 10 keep 20, one day late", f(basket(M6, keep=20, lag=1), 1))
t = {k: 0 for k in (0, 20)}
for k in t:
    held = []; ch = 0
    for i in MEM:
        o = sorted(M6[i], key=lambda x: -M6[i][x]); new = [x for x in held if x in o[:k]][:10]; new += [x for x in o if x not in new][:10 - len(new)]
        ch += len(set(new) - set(held)); held = new
    print("keep", k or 10, "new stocks per month:", round(ch / len(MEM), 1))
