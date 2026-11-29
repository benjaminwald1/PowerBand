"""Round 3 (2026-11-28): strategies built only from index, sector and factor funds, tested walk-forward 2011 to now.
Prices: ~/clones/PowerBand/.local/learn/etf/<TICKER>.json (dividend-adjusted closes since 2006).
Each family's settings are picked each year on the 4 years before, then scored on that year. 0.1% cost per dollar traded.
Usage: python3 scripts/research/funds.py [first_test_year]"""
import json, os, statistics, sys
E = os.path.expanduser("~/clones/PowerBand/.local/learn/etf")
COST = float(os.environ.get("COSTV", "0.001"))
PX = {f[:-5]: json.load(open(os.path.join(E, f))) for f in os.listdir(E) if f.endswith(".json")}
dates = sorted(PX["SPY"])
def series(t):
    last, out = None, []
    for d in dates: last = PX[t].get(d, last); out.append(last)
    return out
A = {t: series(t) for t in PX}
start = {t: min(PX[t]) for t in PX}
SECTORS = ["XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI", "XLB", "XLU", "XLRE", "XLC"]
FACTORS = ["MTUM", "QUAL", "USMV", "VLUE", "IWM", "SPY", "QQQ"]
CASH = "SHY"

def ok(t, i, need=253): return A[t][i] is not None and i >= need and A[t][i - need] is not None and dates[i - need] >= start[t]
def mom(t, i, look, skip=0): return A[t][i - skip] / A[t][i - look] - 1
def ma(t, i, n): return statistics.mean(A[t][i - n + 1:i + 1])

def simulate(target):
    cash, sh, eq, last = 1.0, {}, [], ""
    for i, d in enumerate(dates):
        if d[:7] != last and i > 260:
            V = cash + sum(n * A[t][i] for t, n in sh.items())
            w = {t: x for t, x in target(i).items() if x > 0}
            s = sum(w.values()); w = {t: x / s for t, x in w.items()}
            traded = sum(abs(w.get(t, 0) * V - sh.get(t, 0) * A[t][i]) for t in set(w) | set(sh))
            V -= traded * COST; sh = {t: w[t] * V / A[t][i] for t in w}; cash = 0.0
        last = d[:7]
        eq.append(cash + sum(n * A[t][i] for t, n in sh.items()))
    return eq

hold = lambda t: (lambda i: {t: 1})
def rotation(pool, k, look, skip, guard):
    """Hold the k funds in `pool` with the best past `look`-day return (skipping the last `skip` days).
    guard: a fund only counts if it beat short-term Treasuries (SHY) over the same window; empty slots go to IEF."""
    def t(i):
        c = sorted([(mom(x, i, look, skip), x) for x in pool if ok(x, i, look + 1)], reverse=True)[:k]
        out = {}
        for m, x in c:
            y = x if (not guard or m > mom(CASH, i, look, skip)) else "IEF"
            out[y] = out.get(y, 0) + 1
        return out or {"SPY": 1}
    return t
def trend(x, n, alt):
    """Hold x while it is above its n-day average, else alt."""
    return lambda i: {x: 1} if A[x][i] >= ma(x, i, n) else {alt: 1}
def trend_gate(base, n):
    """Run base, but move everything to IEF while the S&P 500 is below its n-day average."""
    return lambda i: base(i) if A["SPY"][i] >= ma("SPY", i, n) else {"IEF": 1}
def gem(look):
    def t(i):
        r = {x: mom(x, i, look) for x in ("SPY", "QQQ", "EFA", CASH)}
        return {"IEF": 1} if r["SPY"] <= r[CASH] else {max(("SPY", "QQQ", "EFA"), key=r.get): 1}
    return t
def mix(*parts):
    def t(i):
        out = {}
        for fn, wgt in parts:
            x = fn(i); s = sum(x.values())
            for k, v in x.items(): out[k] = out.get(k, 0) + v / s * wgt
        return out
    return t

FAM = {
    "S&P 500 (SPY)": {"-": hold("SPY")},
    "Nasdaq 100 (QQQ)": {"-": hold("QQQ")},
    "Sector rotation": {f"top{k}/{lk}d": rotation(SECTORS, k, lk, 21, False) for k in (2, 3, 4) for lk in (126, 252)},
    "Sector rotation + Treasury guard": {f"top{k}/{lk}d": rotation(SECTORS, k, lk, 21, True) for k in (2, 3, 4) for lk in (126, 252)},
    "Sector rotation + S&P trend gate": {f"top{k}/{lk}d/ma{n}": trend_gate(rotation(SECTORS, k, lk, 21, False), n) for k in (2, 3) for lk in (126, 252) for n in (150, 200)},
    "Nasdaq 100 with trend filter": {f"ma{n}/{alt}": trend("QQQ", n, alt) for n in (100, 150, 200) for alt in ("IEF", "SHY")},
    "S&P 500 with trend filter": {f"ma{n}/{alt}": trend("SPY", n, alt) for n in (100, 150, 200) for alt in ("IEF", "SHY")},
    "Factor rotation": {f"top{k}/{lk}d": rotation(FACTORS, k, lk, 21, False) for k in (1, 2) for lk in (126, 252)},
    "Global momentum (SPY/QQQ/EFA or bonds)": {f"{lk}d": gem(lk) for lk in (126, 252)},
    "Half QQQ trend, half sector rotation": {f"ma{n}/top{k}": mix((trend("QQQ", n, "IEF"), .5), (rotation(SECTORS, k, 252, 21, False), .5)) for n in (150, 200) for k in (2, 3)},
}
curves = {(f, k): simulate(fn) for f, d in FAM.items() for k, fn in d.items()}

def stats(eq, a, b):
    seg = eq[a:b]; r = [seg[i] / seg[i - 1] - 1 for i in range(1, len(seg))]
    tot = seg[-1] / seg[0]; yrs = len(r) / 252; peak, dd = seg[0], 0
    for v in seg: peak = max(peak, v); dd = min(dd, v / peak - 1)
    return {"ret": tot - 1, "cagr": tot ** (1 / yrs) - 1, "dd": dd}
yr = lambda y: [i for i, d in enumerate(dates) if d[:4] == str(y)]
Y0 = int(sys.argv[1]) if len(sys.argv) > 1 else 2011
YEARS = list(range(Y0, int(dates[-1][:4]) + 1))
def walk(keys):
    chain, rows, eqo = 1.0, [], [1.0]
    for Y in YEARS:
        te = yr(Y); tr = [i for i, x in enumerate(dates) if str(Y - 4) <= x[:4] < str(Y) and i > 260]
        best = max(keys, key=lambda k: stats(curves[k], tr[0], tr[-1] + 1)["cagr"])
        c = curves[best]; r = stats(c, te[0], te[-1] + 1)["ret"]; chain *= 1 + r; rows.append((Y, best[1], round(r * 100, 1)))
        for j in te[1:]: eqo.append(eqo[-1] * c[j] / c[j - 1])
    n = sum(len(yr(Y)) for Y in YEARS) / 252; peak, dd = 1, 0
    for v in eqo: peak = max(peak, v); dd = min(dd, v / peak - 1)
    return {"cagr": round((chain ** (1 / n) - 1) * 100, 1), "dd": round(dd * 100, 1), "years": rows}
res = {f: walk([(f, k) for k in d]) for f, d in FAM.items()}
res["ALL (best family each year)"] = walk(list(curves))
spy = res["S&P 500 (SPY)"]
for f, o in sorted(res.items(), key=lambda x: -x[1]["cagr"]):
    w = sum(a[2] > b[2] for a, b in zip(o["years"], spy["years"]))
    print(f'{o["cagr"]:5.1f}%/yr  worst drop {o["dd"]:6.1f}%  beats S&P {w:2d}/{len(YEARS)} yrs  {f}')
    if "-v" in sys.argv: print("        " + "  ".join(f"{y}:{p}" for y, _, p in o["years"]))
