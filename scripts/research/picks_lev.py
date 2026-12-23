"""Round 10c: picks + the live leverage rule. Exposure E (1-3x, from the live 60% GARCH rule with the 200-day guard at 1x)
is built as  b = (3-E)/2 in the momentum basket + x = (E-1)/2 in TQQQ  (b + 3x = E, no margin). E = 1: all picks."""
import sys
g = {"__name__": "lib"}; exec(open("scripts/research/picks.py").read(), g)
ARGS = sys.argv[1:]; sys.argv = ["x", "none"]; h = {}; exec(open("scripts/research/losses.py").read().split("B=base(0.6)")[0], h)
base, trend, floor, lev_day, ldates, COSTL = h["base"], h["trend"], lambda e: (lambda i: max(1.0, e(i))), h["lev_day"], h["dates"], h["COST"]
E = trend(floor(base(0.6)), 200, 1.0); li = {d: i for i, d in enumerate(ldates)}
sim, SIG, days, N, stats, yearly = g["sim"], g["SIG"], g["days"], g["N"], g["stats"], g["yearly"]
def run(basket, start):
    s = next(i for i, d in enumerate(days) if d >= start); v = 1.0; e = None; eq = [1.0]
    for k, i in enumerate(range(s + 1, N)):
        j = li.get(days[i])
        if j is None: eq.append(v); continue
        if e is None or k % 5 == 0:
            ne = E(j - 1)
            if e is not None: v *= 1 - COSTL * abs(ne - e) / 2 * 2   # moving (E-1)/2 between basket and TQQQ, both legs
            e = ne
        x = (e - 1) / 2; b = 1 - x
        rb = basket[s + k + 1] / basket[s + k] - 1 if basket else lev_day(1, j)
        v *= 1 + b * rb + x * lev_day(3, j); eq.append(v)
    return eq, s
def live_rule(start):   # the live all-stock rule as the site holds it (QQQ/QLD/TQQQ blend)
    s = next(i for i, d in enumerate(days) if d >= start); v = 1.0; e = None; eq = [1.0]
    for k, i in enumerate(range(s + 1, N)):
        j = li.get(days[i])
        if j is None: eq.append(v); continue
        if e is None or k % 5 == 0:
            ne = E(j - 1); v *= 1 - COSTL * abs(ne - e) if e is not None else 1; e = ne
        v *= 1 + lev_day(e, j); eq.append(v)
    return eq, s
for start in (() if "page" in ARGS else ("2005-01-03", "2016-01-04")):
    print(f"\nfrom {start}                                  per yr  worst drop  +100% yrs  -50% yrs  2008   2022   2025")
    rows = [("LIVE: all-stock 60% rule (QQQ/QLD/TQQQ)", live_rule(start))]
    for k, n in (("6-month momentum", 10), ("6-month momentum", 20), ("3-month momentum", 10), ("12-1 momentum", 10)):
        b, s = sim(SIG[k], n, "2005-01-03" if start < "2016" else start)
        bb = [None] * (s) + b
        rows.append((f"rule + {k} top {n}", run(bb, start)))
    for lab, (eq, s) in rows:
        c, dd, sh = stats(eq, s); y = yearly(eq, s)
        print(f"{lab:46s} {c*100:6.1f}%  {dd*100:7.1f}%     {sum(x >= 1 for x in y.values()):2d}        {sum(x <= -.5 for x in y.values()):2d}    {y.get('2008',0)*100:+4.0f}%  {y['2022']*100:+4.0f}%  {y['2025']*100:+4.0f}%")

if "page" in ARGS:
    import json
    start = "2005-01-03"; b, s = sim(SIG["6-month momentum"], 10, start, keep=20); eq, s = run([None] * s + b, start); lq, _ = live_rule(start)
    rs, ld = h["g"]["rs"], {d: i for i, d in enumerate(ldates)}
    qq, sp = [1.0], [1.0]
    for i in range(s + 1, N):
        qq.append(qq[-1] * g["P"]["QQQ"][days[i]] / g["P"]["QQQ"][days[i - 1]]); j = ld.get(days[i]); sp.append(sp[-1] * (1 + (rs[j] if j else 0)))
    cv = {"new": eq, "qqq": qq, "spy": sp}; r1 = lambda x: round(x * 100, 1)
    years = [{"year": int(y), **{k: r1(yearly(c, s)[y]) for k, c in cv.items()}, **({"partial": True} if y == days[-1][:4] else {})} for y in sorted(yearly(eq, s))]
    def span(lab, a, z):
        ia = next(i for i, d in enumerate(days) if d >= a) - s; iz = (next(i for i, d in enumerate(days) if d >= z) - s) if z else len(eq) - 1
        return {"label": lab, **{k: r1((c[iz] / c[ia]) ** (252 / (iz - ia)) - 1) for k, c in cv.items()}}
    dd = {k: r1(stats(c, s)[1]) for k, c in cv.items()}
    full = [y for y in years if not y.get("partial")]
    json.dump({"tested": days[-1], "name": "Top 10 Nasdaq 100 stocks by momentum, with a volatility target (up to 3x)",
        "rules": ["Stocks: once a month, rank the Nasdaq 100 members by their gain over the last 6 months (126 trading days, dividends included) and hold the top 10 in equal amounts. A stock already held stays until it falls out of the top 20, so winners run and there are fewer trades. Momentum: stocks that have been rising tend to keep rising for a while.",
                  "How much: once a week, forecast how much the Nasdaq 100 (QQQ) will swing next week with a GARCH(1,1) model fitted on 10 years of daily moves, and hold 60% divided by that forecast in exposure, between 1x and 3x.",
                  "Trend guard: while QQQ closes below its 200-day average, hold 1x: all of it in the 10 picks, no borrowing.",
                  "Above 1x, part of the money moves from the picks to the 3x Nasdaq 100 fund (TQQQ): (exposure - 1)/2 in TQQQ, the rest in the picks. At 3x it is all TQQQ. No margin is used.",
                  "History: chosen on 2026-12-05 as a volatility target on QQQ; GARCH, the 60% target and the trend guard came on 2026-12-21; on 2026-12-23 the owner chose to stay fully in stocks (no Treasury bills) and to pick stocks instead of holding the whole index. The same day the picks got the rule that a winner stays until it leaves the top 20, which did better in both halves of the test (scripts/research/improve.py, improve2.py)."],
        "cols": [["new", "Top 10 momentum + volatility target"], ["qqq", "Nasdaq 100 (QQQ)"], ["spy", "S&P 500"]], "years": years,
        "summary": [span("2005 to now, per year", "2005-01-03", None), span("2016 to now, per year", "2016-01-04", None), span("2008", "2008-01-02", "2009-01-02"), {"label": "Worst drop since 2005", **dd}],
        "takeaway": f"It made +100% or more in {sum(y['new'] >= 100 for y in full)} of {len(full)} full years and lost half or more in {sum(y['new'] <= -50 for y in full)}. It beat QQQ in {sum(y['new'] > y['qqq'] for y in full)} of {len(full)} years. The gain comes from borrowing in calm years and from riding the strongest stocks. Years it trailed QQQ: {', '.join(str(y['year']) + (' so far' if y.get('partial') else '') for y in years if y['new'] < y['qqq'])}.",
        "caveats": ["Members of each year come from QQQ's own SEC filings (yearly to 2018, quarterly since), used only 60 days after their date. Prices of companies that no longer trade were added on 2026-12-23 from public data sets and SEC filings: the test now covers about 75% of members in 2005, 90% from 2008 and nearly all from 2013. The rest still flatter the early years a little. With this fuller data the picks earned less than QQQ inside this rule in 2005 to 2015 (11.7% against 14.0% a year) and more in 2016 to 2026 (42.8% against 36.8%).",
                    "TQQQ is modelled as 3x QQQ's daily return minus borrowing (T-bill rate + 0.5%) and a 0.95% fee; trades cost 0.1% per dollar. About 25 versions of the stock rule were tried before this one was chosen, so expect less than the test shows.",
                    "Past returns do not predict future ones. Paper money only."]}, open("data/strategy.json", "w"), indent=1)
    print("wrote data/strategy.json")
