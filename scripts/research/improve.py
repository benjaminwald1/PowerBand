"""Round 11: can the top-10 momentum rule be improved? Fixed list of ideas, judged on both halves of the record.
Also checks the test itself: missing-company bias (against QQEW, the real equal-weight Nasdaq 100 fund), random picks, one-day-late trades."""
import sys, json, math, random, statistics, datetime, urllib.request
g = {"__name__": "lib"}; exec(open("scripts/research/picks.py").read(), g)
sys.argv = ["x", "none"]; h = {}; exec(open("scripts/research/losses.py").read().split("B=base(0.6)")[0], h)
days, N, P, members, ret, vol = (g[k] for k in ("days", "N", "P", "members", "ret", "vol"))
E0 = h["trend"](lambda i, b=h["base"](0.6): max(1.0, b(i)), 200, 1.0); lev = h["lev_day"]; li = {d: i for i, d in enumerate(h["dates"])}
S = next(i for i, d in enumerate(days) if d >= "2005-01-03"); MID = next(i for i, d in enumerate(days) if d >= "2016-01-04")
R = {t: [0.0] + [(p[b] / p[a] - 1) if a in p and b in p else 0.0 for a, b in zip(days, days[1:])] for t, p in P.items()}
MS = [i for i in range(S + 1, N) if i == S + 1 or days[i][:7] != days[i - 1][:7]]
MEM = {i: sorted(t for t in (members(days[i - 1]) or ()) if days[i - 1] in P.get(t, {})) for i in MS}
def table(f): return {i: {t: x for t in MEM[i] if (x := f(t, i - 1)) is not None} for i in MS}
M3, M6, M12 = table(lambda t, i: ret(t, i, 63)), table(lambda t, i: ret(t, i, 126)), table(lambda t, i: ret(t, i, 252, 21) if i >= 252 else None)
V = table(lambda t, i: vol(t, i, 63))
def ranks(d): o = sorted(d, key=d.get); return {t: k / max(1, len(o) - 1) for k, t in enumerate(o)}
BL = {}
for i in MS:
    rr = [ranks(x[i]) for x in (M3, M6, M12) if x[i]]; BL[i] = {t: statistics.mean(r[t] for r in rr if t in r) for t in M6[i]}
ADJ = {i: {t: x / V[i][t] for t, x in M6[i].items() if V[i].get(t)} for i in MS}
def basket(score, n=10, keep=0, inv=False, lag=0, cost=0.001):
    out = [0.0] * N; w = {}; held = []; due = {i + lag: i for i in MS}
    for i in range(S + 1, N):
        c = 0.0
        if i in due:
            k = due[i]; o = sorted(score[k], key=lambda t: -score[k][t])
            held = [t for t in held if t in o[:keep]][:n]; held += [t for t in o if t not in held][:n - len(held)]
            z = {t: (1 / max(0.1, V[k].get(t, 0.4)) if inv else 1.0) for t in held}; tot = sum(z.values()); nw = {t: x / tot for t, x in z.items()}
            c = cost * sum(abs(nw.get(t, 0) - w.get(t, 0)) for t in set(nw) | set(w)); w = nw
        r = sum(x * R[t][i] for t, x in w.items()); out[i] = (1 + r) * (1 - c) - 1
        w = {t: x * (1 + R[t][i]) / (1 + r) for t, x in w.items()}
    return out
def rule(b, lag=0):
    out = [0.0] * N; e = None
    for k, i in enumerate(range(S + 1, N)):
        j = li.get(days[i])
        if j is None: continue
        c = 0.0
        if e is None or k % 5 == 0: ne = E0(j - 1 - lag); c = 0.001 * abs(ne - e) if e else 0; e = ne
        x = (e - 1) / 2; out[i] = (1 + (1 - x) * b[i] + x * lev(3, j)) * (1 - c) - 1
    return out
def st(r, a, z):
    v = pk = 1.0; dd = 0
    for x in r[a:z]: v *= 1 + x; pk = max(pk, v); dd = min(dd, v / pk - 1)
    return v ** (252 / (z - a)) - 1, dd, statistics.mean(r[a:z]) / statistics.pstdev(r[a:z]) * math.sqrt(252)
def line(lab, r):
    print(f"{lab:44s}" + "".join(f" | {c*100:5.1f}% {d*100:6.1f}% {s:4.2f}" for c, d, s in (st(r, S + 1, N), st(r, S + 1, MID), st(r, MID, N))))
print(f"{'(per yr, worst drop, sharpe)':44s} |      all 2005+      |      2005-2015      |      2016-2026")
print("--- checks, no leverage ---"); line("QQQ", R["QQQ"])
try:
    d = json.load(urllib.request.urlopen(urllib.request.Request("https://query1.finance.yahoo.com/v8/finance/chart/QQEW?period1=1072915200&period2=1798675200&interval=1d", headers={"User-Agent": "Mozilla/5.0"}), timeout=30))["chart"]["result"][0]
    q = {datetime.datetime.fromtimestamp(t - 18000, datetime.timezone.utc).strftime("%Y-%m-%d"): c for t, c in zip(d["timestamp"], d["indicators"]["adjclose"][0]["adjclose"]) if c}
    a = next(i for i in range(N) if days[i] in q) + 1; re_ = [0.0] + [q[y] / q[x] - 1 if x in q and y in q else 0.0 for x, y in zip(days, days[1:])]
    ew = basket({i: {t: 1.0 for t in MEM[i]} for i in MS}, n=200)
    for lab, lo, hi in (("start-2015", a, MID), ("2016-now", MID, N)): print(f"equal weight, {lab}: our member list {st(ew, lo, hi)[0]*100:.1f}%  real fund QQEW {st(re_, lo, hi)[0]*100:.1f}% (fund fee ~0.6%)")
except Exception as x: print("QQEW failed", x)
live = basket(M6); line("top 10 by 6-month gain", live); line("  same, traded one day later", basket(M6, lag=1))
random.seed(1); rnd = [basket({i: {t: random.random() for t in M6[i]} for i in MS}) for _ in range(200)]
for lab, a, z in (("2005+", S + 1, N), ("2016+", MID, N)):
    q = sorted(st(r, a, z)[0] for r in rnd); print(f"200 random 10-stock rules {lab}: median {q[100]*100:.1f}%, best 5% above {q[190]*100:.1f}%; ours beats {sum(x < st(live, a, z)[0] for x in q)/2:.0f}%")
print("--- full rule with TQQQ ---")
C = {"LIVE: top 10, 6-month": live, "blend of 3, 6 and 12 months": basket(BL), "blend, top 20": basket(BL, 20), "keep winners until out of top 20": basket(M6, keep=20), "blend + keep to top 20": basket(BL, keep=20),
     "steadier picks get more money": basket(M6, inv=True), "blend + steadier get more": basket(BL, inv=True), "6-month gain per unit of swing": basket(ADJ), "top 15, 6-month": basket(M6, 15)}
line("no picks: 1x part is QQQ", rule(R["QQQ"]))
for k, b in C.items(): line(k, rule(b))
line("LIVE, all trades one day later", rule(basket(M6, lag=1), 1))
line("LIVE, costs 0.3% on picks", rule(basket(M6, cost=0.003)))
