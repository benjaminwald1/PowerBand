"""Round 4 (2026-12-05): can leverage on the Nasdaq 100 earn much more, and at what risk?
Data: ~/clones/PowerBand/.local/learn/lev (QQQ, SPY, 13-week T-bill rate ^IRX, real QLD and TQQQ) since 1999.
Leveraged exposure is rebuilt from QQQ's daily returns: L x QQQ - (L-1) x (T-bill + SPREAD) - FEE, reset daily,
which is how QLD (2x) and TQQQ (3x) work. check() compares that model with the real funds.
Usage: python3 scripts/research/leverage.py [check|walk|page]   (page writes data/strategy.json for the live strategy)"""
import json, math, os, statistics, sys
D = os.path.expanduser("~/clones/PowerBand/.local/learn/lev")
P = {t: json.load(open(os.path.join(D, t + ".json"))) for t in ("QQQ", "SPY", "IRX", "QLD", "TQQQ")}
dates = [d for d in sorted(P["QQQ"]) if d in P["SPY"]]
def fill(t):
    last, out = None, []
    for d in dates: last = P[t].get(d, last); out.append(last)
    return out
Q, S, IRX = fill("QQQ"), fill("SPY"), fill("IRX")
rq = [0.0] + [Q[i] / Q[i - 1] - 1 for i in range(1, len(Q))]
rs = [0.0] + [S[i] / S[i - 1] - 1 for i in range(1, len(S))]
rf = [(x or 0) / 100 / 252 for x in IRX]   # daily T-bill return
FEE, SPREAD, COST = 0.0095 / 252, 0.005 / 252, 0.001   # fund fee 0.95%/yr, borrowing 0.5%/yr above T-bills, 0.1% per dollar traded

def lev_day(L, i): return L * rq[i] - (L - 1) * (rf[i] + SPREAD) - (FEE if L > 1 else 0) if L >= 1 else L * rq[i] + (1 - L) * rf[i]

def run(exposure, every=1):
    """exposure(i) -> how many dollars of QQQ per $1 (0..3), decided with data up to the close of day i-1."""
    eq, v, e = [1.0], 1.0, None
    for i in range(1, len(dates)):
        if e is None or i % every == 0:
            ne = exposure(i - 1)
            if e is not None: v *= 1 - abs(ne - e) * COST
            e = ne
        v *= 1 + lev_day(e, i); eq.append(v)
        if v <= 0: eq += [0.0] * (len(dates) - len(eq)); break
    return eq

def vol(i, n): return statistics.pstdev(rq[i - n + 1:i + 1]) * math.sqrt(252) if i >= n else None
def ma(i, n): return statistics.mean(Q[i - n + 1:i + 1]) if i >= n else None
const = lambda L: (lambda i: L)
def voltarget(target, maxL, n):
    def e(i):
        v = vol(i, n)
        return 1.0 if v is None else max(0.0, min(maxL, target / v))
    return e
def trendlev(L, n, off):
    def e(i):
        m = ma(i, n)
        return 1.0 if m is None else (L if Q[i] >= m else off)
    return e

def stats(eq, a, b):
    seg = eq[a:b]
    if seg[0] <= 0: return {"cagr": -1, "dd": -1, "ret": -1}
    yrs = (b - a - 1) / 252; tot = seg[-1] / seg[0]
    peak, dd = seg[0], 0
    for x in seg: peak = max(peak, x); dd = min(dd, x / peak - 1 if peak > 0 else -1)
    return {"cagr": (tot ** (1 / yrs) - 1) if tot > 0 else -1, "dd": dd, "ret": tot - 1}
idx = lambda d: next(i for i, x in enumerate(dates) if x >= d)

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "walk"
    if mode == "check":   # does the model match the real QLD and TQQQ?
        for t, L in (("QLD", 2), ("TQQQ", 3)):
            a = idx(min(P[t])) + 1; b = len(dates)
            real = [P[t].get(d) for d in dates[a:b]]
            m = run(const(L))
            print(f"{t}: real {((real[-1] / real[0]) ** (252 / (b - a - 1)) - 1) * 100:.1f}%/yr, model {stats(m, a, b)['cagr'] * 100:.1f}%/yr since {dates[a]}")
        sys.exit()
    if mode == "page":   # the live strategy (scripts/exposure.py): 60% target, up to 3x, GARCH swing forecast, weekly
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
        import garch   # same model as the live step, refitted each January on the 10 years before (no look-ahead)
        G, ys = [None] * len(dates), None
        for i in range(1, len(dates)):
            if dates[i][:4] != dates[i - 1][:4] and i >= 750: ys = garch.fit(rq[max(1, i - 2520):i]); a_, b_, v0 = ys; h = v0
            if ys is None: continue
            if dates[i][:4] != dates[i - 1][:4]:
                for x in rq[max(1, i - 2520):i]: h = v0 * (1 - a_ - b_) + a_ * x * x + b_ * h
            h = v0 * (1 - a_ - b_) + a_ * rq[i] ** 2 + b_ * h
            G[i] = math.sqrt(sum(v0 + (a_ + b_) ** k * (h - v0) for k in range(5)) / 5 * 252)
        def live(i):
            v = G[i] if G[i] is not None else vol(i, 63)
            cap = 1.0 if i >= 200 and Q[i] < ma(i, 200) else 3.0   # trend guard
            return 1.0 if v is None else max(1.0, min(3.0, cap, 0.60 / v))   # 1x floor: always in stocks
        cv = {"new": run(live, 5), "qqq": run(const(1))}
        cv["spy"] = [1.0]
        for i in range(1, len(dates)): cv["spy"].append(cv["spy"][-1] * (1 + rs[i]))
        r1 = lambda x: round(x * 100, 1)
        years = []
        for Y in range(2000, int(dates[-1][:4]) + 1):
            I = [i for i, x in enumerate(dates) if x[:4] == str(Y)]
            years.append({"year": Y, **{k: r1(c[I[-1]] / c[I[0] - 1] - 1) for k, c in cv.items()}, **({"partial": True} if Y == int(dates[-1][:4]) else {})})
        span = lambda lab, a, b: {"label": lab, **{k: r1(stats(c, idx(a) - 1, idx(b) if b else len(dates))["cagr"]) for k, c in cv.items()}}
        s3 = span('', '2003-01-02', None); dd = {k: r1(stats(c, 1, len(dates))['dd']) for k, c in cv.items()}
        beat = sum(y["new"] > y["qqq"] for y in years if y["year"] >= 2003)
        json.dump({"tested": dates[-1], "name": "Nasdaq 100 with a volatility target (up to 3x)",
            "rules": ["Once a week, forecast how much the Nasdaq 100 (QQQ) will swing next week with a GARCH(1,1) model, fitted by maximum likelihood on the last 10 years of daily moves. It reacts fast to big days and fades back toward the long-run level, unlike a plain 63-day average.",
                      "Hold 60% divided by that forecast in Nasdaq 100 exposure, never more than 3x. If QQQ is expected to swing 20% or less, that is the full 3x; at 40%, 1.5x; at 60%, 1x.",
                      "Trend guard: while QQQ closes below its 200-day average, hold plain QQQ (1x), no borrowing. The big crashes (2000 to 2002, 2008, 2022) all happened below that average.",
                      "Always fully in stocks: never below 1x, never in Treasury bills. Above 1x it borrows through the 2x (QLD) and 3x (TQQQ) Nasdaq 100 funds.",
                      "Chosen on 2026-12-05 after testing constant leverage, trend rules and volatility targets on the record since 1999. Constant 2x and 3x were nearly wiped out in 2000 to 2002. The target was raised from 30% to 40% on 2026-12-21 for higher returns with deeper crashes, and the same day the GARCH forecast replaced the 63-day swing after beating it in a test on unseen years (scripts/research/models.py). Later that day the target went to 60%, a moonshot setting chosen to aim for +100% years, which also brings much deeper crashes. The trend guard was added the same day to cut those losses: it kept 5 of the 6 years of +100% and cut the years losing half or more from 4 to 1. On 2026-12-23 the owner chose to stay fully in stocks: the floor went to 1x and the guard holds plain QQQ instead of half T-bills. That earns more (25% a year since 2003 instead of 23%) with deeper crashes (worst 90% instead of 81%, two years losing half instead of one); scripts/research/allstock.py."],
            "cols": [["new", "All-stock moonshot 60% + trend guard"], ["qqq", "Nasdaq 100 (QQQ)"], ["spy", "S&P 500"]], "years": years,
            "summary": [span("2003 to now, per year", "2003-01-02", None), span("1999 to now, per year", "1999-03-11", None), span("2000 to 2002, per year", "2000-01-03", "2003-01-02"),
                        {"label": "Worst drop since 1999", **{k: r1(stats(c, 1, len(dates))["dd"]) for k, c in cv.items()}}],
            "takeaway": f"It made +100% or more in {sum(y['new'] >= 100 for y in years)} of {len(years) - 1} full years and lost half or more in {sum(y['new'] <= -50 for y in years)}. Since 2003 it earned about {s3['new'] - s3['qqq']:.0f} points a year more than QQQ, but it beat QQQ in only {beat} of {len(years) - 3} years, and its worst drop since 1999 was {-dd['new']:.0f}%. The gain comes from borrowing in calm years and holding less in rough ones, not from winning every year. A crash that comes in one day, between weekly checks, would hit hard.",
            "caveats": ["Before 2002 there is not enough history to fit the model, so those years use the 63-day swing. The 2000 to 2026 figures are a model: QQQ's daily returns times the exposure, minus borrowing cost (T-bill rate + 0.5%), the 2x and 3x funds' 0.95% fee and 0.1% per dollar traded. The model matches the real QLD and TQQQ within 0.2% a year.",
                        "The settings were picked with hindsight on this same record, so expect less in the future.",
                        "Leveraged funds reset every day and lose ground in choppy markets.",
                        "Past returns do not predict future ones."]}, open(os.path.join(os.path.dirname(D), "..", "..", "data", "strategy.json"), "w"), indent=1)
        sys.exit("wrote data/strategy.json")
    FAM = {
        "QQQ (now)": {"1x": const(1)},
        "S&P 500": {"spy": None},
        "Constant leverage": {f"{L}x": const(L) for L in (1.5, 2, 3)},
        "Volatility target": {f"t{t}/max{m}/{n}d": voltarget(t, m, n) for t in (0.15, 0.20, 0.25, 0.30) for m in (1.5, 2, 3) for n in (21, 63)},
        "Trend + leverage": {f"{L}x/ma{n}/off{o}": trendlev(L, n, o) for L in (1.5, 2, 3) for n in (100, 200) for o in (0, 1)},
    }
    spy_eq = [1.0]
    for i in range(1, len(dates)): spy_eq.append(spy_eq[-1] * (1 + rs[i]))
    curves = {}
    for f, d in FAM.items():
        for k, fn in d.items():
            curves[(f, k)] = spy_eq if fn is None else run(fn, every=5 if f != "Constant leverage" and f != "QQQ (now)" else 1)
    yr = lambda y: [i for i, x in enumerate(dates) if x[:4] == str(y)]
    Y0 = int(sys.argv[2]) if len(sys.argv) > 2 else 2003
    YEARS = list(range(Y0, int(dates[-1][:4]) + 1))
    def walk(keys):
        chain, rows, eqo = 1.0, [], [1.0]
        for Y in YEARS:
            te = yr(Y); tr = [i for i, x in enumerate(dates) if str(Y - 4) <= x[:4] < str(Y)]
            best = max(keys, key=lambda k: stats(curves[k], tr[0], tr[-1] + 1)["cagr"])
            c = curves[best]; r = stats(c, te[0] - 1, te[-1] + 1)["ret"]; chain *= 1 + r; rows.append((Y, best[1], round(r * 100, 1)))
            for j in te: eqo.append(eqo[-1] * (c[j] / c[j - 1] if c[j - 1] > 0 else 0))
        n = sum(len(yr(Y)) for Y in YEARS) / 252; peak, dd = 1, 0
        for v in eqo: peak = max(peak, v); dd = min(dd, v / peak - 1 if peak > 0 else -1)
        return {"cagr": round(((chain ** (1 / n)) - 1) * 100 if chain > 0 else -100, 1), "dd": round(dd * 100, 1), "worst": min(rows, key=lambda r: r[2]), "years": rows, "end": chain}
    res = {f: walk([(f, k) for k in d]) for f, d in FAM.items()}
    print(f"Walk-forward {Y0} to now (settings picked each year on the 4 years before; $10,000 grows to):")
    for f, o in sorted(res.items(), key=lambda x: -x[1]["cagr"]):
        print(f'  {o["cagr"]:6.1f}%/yr  worst drop {o["dd"]:6.1f}%  worst year {o["worst"][0]} {o["worst"][2]:+.1f}%  ${10000 * o["end"]:>12,.0f}  {f}')
        if "-v" in sys.argv: print("      " + "  ".join(f"{y}:{p}[{b}]" for y, b, p in o["years"]))
    print("\nEvery fixed setting, whole record 1999-now, including the dot-com crash (hindsight, for context):")
    a = 1
    for k, c in sorted(curves.items(), key=lambda x: -stats(x[1], a, len(dates))["cagr"])[:12]:
        s = stats(c, a, len(dates)); s0 = stats(c, a, idx("2003-01-02"))
        print(f'  {s["cagr"]*100:6.1f}%/yr  worst drop {s["dd"]*100:6.1f}%  1999-2002 {s0["ret"]*100:+6.1f}%  {k[0]} [{k[1]}]')
