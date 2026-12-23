"""Round 10: pick the strongest Nasdaq 100 stocks (momentum) instead of holding the whole index.
Members come from QQQ's own SEC filings (fetch_ndx.py, ndx_members.py), each used only from 60 days after its date
(when it was public). Monthly rebalance, equal weight, 0.1% per dollar traded. Prices: adjusted closes (fetch_px.py).
Control: equal weight of every member we have prices for - whatever it beats QQQ by is the bias from the
companies Yahoo no longer has, not skill. (Beating QQQ is a poor yardstick for that: improve.py compares the control with
QQEW, the real equal-weight fund, and finds a bias of roughly 3 to 5 points a year.)"""
import json, os, math, statistics, datetime, sys
D = ".local/learn/ndx"; COST = 0.001
P = json.load(open(f"{D}/px_full.json"))   # every member incl. vanished companies (ndx_full.py, fetch_dead.py, build_px.py; since round 12)
days = sorted(P["QQQ"]); N = len(days)
mem = sorted((datetime.date.fromisoformat(d) + datetime.timedelta(days=60), set(v)) for d, v in json.load(open(f"{D}/members_full.json")).items())
def members(day):
    m = None
    for avail, v in mem:
        if avail.isoformat() <= day: m = v
    return m
def px(t, i):
    return P.get(t, {}).get(days[i])
def ret(t, i, back, skip=0):
    a, b = px(t, i - back), px(t, i - skip)
    return b / a - 1 if a and b else None
def vol(t, i, n=126):
    r = [px(t, k) / px(t, k - 1) - 1 for k in range(i - n + 1, i + 1) if px(t, k) and px(t, k - 1)]
    return statistics.pstdev(r) * math.sqrt(252) if len(r) > n * 0.8 else None
SIG = {"12-1 momentum": lambda t, i: ret(t, i, 252, 21), "6-month momentum": lambda t, i: ret(t, i, 126),
       "12-1 mom / swing": lambda t, i: (lambda r, v: r / v if r is not None and v else None)(ret(t, i, 252, 21), vol(t, i)),
       "3-month momentum": lambda t, i: ret(t, i, 63)}
def sim(sig, n, start, keep=0):
    s = next(i for i, d in enumerate(days) if d >= start); v, w, eq, pickd = 1.0, {}, [1.0], []
    for i in range(s + 1, N):
        if days[i][5:7] != days[i - 1][5:7] or i == s + 1:       # first day of each month: rebalance at yesterday's close
            m = members(days[i - 1]) or set()
            if sig is None: pickd = [t for t in m if px(t, i - 1)]
            else:
                sc = sorted(((sig(t, i - 1), t) for t in m if px(t, i - 1)), key=lambda x: -(x[0] if x[0] is not None else -9))
                o = [t for x, t in sc if x is not None]; kp = [t for t in pickd if t in o[:keep]][:n]; pickd = kp + [t for t in o if t not in kp][:n - len(kp)]
            nw = {t: 1 / len(pickd) for t in pickd} if pickd else {}
            v *= 1 - COST * sum(abs(nw.get(t, 0) - w.get(t, 0)) for t in set(nw) | set(w)); w = nw
        g = 0.0; nw = {}
        for t, x in w.items():
            a, b = px(t, i - 1), px(t, i)
            r = b / a - 1 if a and b else 0.0           # no price (left the market): hold flat until the next rebalance
            g += x * r; nw[t] = x * (1 + r)
        tot = sum(nw.values()) or 1; w = {t: x / tot for t, x in nw.items()}
        v *= 1 + g; eq.append(v)
    return eq, s
def stats(eq, s):
    yrs = (N - 1 - s) / 252; dd = 0; pk = 0
    for x in eq: pk = max(pk, x); dd = min(dd, x / pk - 1)
    r = [eq[k] / eq[k - 1] - 1 for k in range(1, len(eq))]
    return eq[-1] ** (1 / yrs) - 1, dd, statistics.mean(r) / statistics.pstdev(r) * math.sqrt(252)
def yearly(eq, s):
    out = {}
    for k in range(1, len(eq)):
        y = days[s + k][:4]; out.setdefault(y, [eq[k - 1], eq[k]])[1] = eq[k]
    return {y: b / a - 1 for y, (a, b) in out.items()}
if __name__ == "__main__":
    for start in ("2005-01-03", "2016-01-04"):
        print(f"\nfrom {start}                     per yr  worst drop  sharpe   beat QQQ (years)")
        q, s = sim(None, 0, start) if False else (None, None)
        qq = [1.0]; s0 = next(i for i, d in enumerate(days) if d >= start)
        for i in range(s0 + 1, N): qq.append(qq[-1] * P["QQQ"][days[i]] / P["QQQ"][days[i - 1]])
        yq = yearly(qq, s0); c, dd, sh = stats(qq, s0); print(f"{'QQQ':34s} {c*100:6.1f}%  {dd*100:7.1f}%   {sh:5.2f}")
        rows = [("All members, equal weight (control)", None, 0)] + [(f"{k}, top {n}", f, n) for k, f in SIG.items() for n in (5, 10, 20)]
        for lab, f, n in rows:
            eq, s = sim(f, n, start); c, dd, sh = stats(eq, s); y = yearly(eq, s)
            print(f"{lab:34s} {c*100:6.1f}%  {dd*100:7.1f}%   {sh:5.2f}   {sum(y[k] > yq[k] for k in y)}/{len(y)}")
