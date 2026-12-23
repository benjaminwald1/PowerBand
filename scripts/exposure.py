#!/usr/bin/env python3
"""Weekly volatility target on the Nasdaq 100 (research: scripts/research/leverage.py, chosen 2026-12-05).
Once a week, forecast how much QQQ will swing over the next week with a GARCH(1,1) model fitted on the last
10 years of daily returns (scripts/garch.py; it replaced the plain 63-day swing on 2026-12-21), and hold
    exposure = max(1, min(3, 60% / that forecast))   (30% from 2026-12-05, 40% on 2026-12-21, then 60% "moonshot" the same day;
    the 1x floor since 2026-12-23: always fully in stocks, never in T-bills)
dollars of the Nasdaq 100 per $1 in the account. Calm markets borrow (through 2x and 3x funds), rough ones hold
plain QQQ (1x). The exposure is built from two neighbouring funds:
    0-1x: QQQ + SGOV (T-bills)     1-2x: QQQ + QLD (2x)     2-3x: QLD + TQQQ (3x)
Trend guard (added 2026-12-21, research: scripts/research/losses.py): while QQQ's close is below its 200-day
average, exposure is capped at 1x (plain QQQ; it was 0.5x with T-bills until 2026-12-23). Big crashes (2000-02, 2008, 2022) happened below that average.
Stock picks (added 2026-12-23, research: scripts/research/picks.py, picks_lev.py): the 1x part is not QQQ but the 10
Nasdaq 100 stocks with the biggest 6-month gain at the last month-end, each kept until it leaves the top 20 (scripts/ndx.py). Exposure E is built as
    (3 - E)/2 in the picks, equal weight  +  (E - 1)/2 in TQQQ (3x)      so picks + 3 x TQQQ = E, with no margin.
Writes data/seed/targets.json with a new version each week and each new month, which makes roll.py rebalance to it.
Usage: python3 scripts/exposure.py [--force]"""
import json, math, os, statistics, sys, datetime, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import garch, ndx
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TP = os.path.join(ROOT, "data", "seed", "targets.json")
TARGET, MAXL, DAYS = 0.60, 3.0, 63
TREND_DAYS, TREND_CAP, FLOOR = 200, 1.0, 1.0   # research: scripts/research/allstock.py
NAMES = {"QQQ": "Invesco QQQ Trust (Nasdaq 100)", "QLD": "ProShares Ultra QQQ (2x Nasdaq 100, daily)",
         "TQQQ": "ProShares UltraPro QQQ (3x Nasdaq 100, daily)", "SGOV": "iShares 0-3 Month Treasury Bond ETF (cash)"}

def closes():
    for host in ("query1", "query2"):
        try:
            r = urllib.request.Request(f"https://{host}.finance.yahoo.com/v8/finance/chart/QQQ?range=10y&interval=1d", headers={"User-Agent": "Mozilla/5.0"})
            d = json.load(urllib.request.urlopen(r, timeout=20))["chart"]["result"][0]
            off = d["meta"].get("gmtoffset", -18000); q = d["indicators"]["quote"][0]; m = d["meta"]
            end = m["currentTradingPeriod"]["regular"]["end"]
            if q["close"] and q["close"][-1] is None and m.get("regularMarketTime", 0) >= end:
                q["close"][-1] = m["regularMarketPrice"]   # Yahoo can leave the day's close empty for hours; its final market price is the close
            return [(datetime.datetime.fromtimestamp(t + off, datetime.timezone.utc).date(), c) for t, c in zip(d["timestamp"], d["indicators"]["quote"][0]["close"]) if c]
        except Exception as e: print("fail", host, e, file=sys.stderr)
    sys.exit("no QQQ prices; targets unchanged")

def split(e, pk):
    """Exposure (1-3x) -> weights that add to 1: the picks share (3-e)/2 equally, TQQQ holds (e-1)/2."""
    x = (e - 1) / 2; w = {t: (1 - x) / len(pk) for t, _, _ in pk}
    if x > 0: w["TQQQ"] = x
    return w

px = closes()
last = px[-1][0]; y, w, _ = last.isocalendar(); ver = f"vt-{y}-W{w:02d}-m{last.month:02d}"   # a week that crosses into a new month gets a second version: new picks
old = json.load(open(TP))
if old.get("version") == ver and "--force" not in sys.argv: sys.exit(f"{ver}: this week's targets are already set")
c = [x[1] for x in px[-(DAYS + 1):]]
v63 = statistics.pstdev([c[i] / c[i - 1] - 1 for i in range(1, len(c))]) * math.sqrt(252)
r = [px[i][1] / px[i - 1][1] - 1 for i in range(1, len(px))][-2520:]
vol, ga, gb, lr = garch.forecast(r)
ma = statistics.mean(x[1] for x in px[-TREND_DAYS:]); below = px[-1][1] < ma
e = round(max(FLOOR, min(MAXL, TARGET / vol, TREND_CAP if below else MAXL)), 3)
pk, pk_asof, pk_n = ndx.picks(last, [p["ticker"] for p in old.get("picks", [])])
for t, n, _ in pk: NAMES[t] = n
wts = {t: round(x * 100, 1) for t, x in split(e, pk).items() if x * 100 >= 0.1}
json.dump({
    "version": ver, "as_of": last.isoformat(),
    "source": f"Top 10 Nasdaq 100 stocks by momentum, plus a volatility target: {e:.2f}x exposure this week",
    "method": f"Each week, aim for {TARGET * 100:.0f}% yearly swings: exposure = {TARGET * 100:.0f}% / next week's forecast swing ({vol * 100:.1f}%, from a GARCH model fitted on 10 years of QQQ's daily moves; the plain {DAYS}-day swing is {v63 * 100:.1f}%), never below {FLOOR:.0f}x (always fully in stocks), capped at {MAXL:.0f}x, and at {TREND_CAP:.0f}x while QQQ is below its {TREND_DAYS}-day average (now {'below' if below else 'above'}: {px[-1][1]:.2f} vs {ma:.2f}). "
              f"The stock part is the {len(pk)} Nasdaq 100 stocks (of {pk_n} with prices) that rose most over the 6 months to {pk_asof}, equal weight, each kept until it falls out of the top {ndx.KEEP}; above 1x some of the money moves to the 3x Nasdaq 100 fund (TQQQ): (E-1)/2 in TQQQ and the rest in the picks.",
    "picks": [{"ticker": t, "name": n, "gain_6m_pct": g} for t, n, g in pk], "picks_as_of": pk_asof,
    "exposure": e, "vol_pct": round(vol * 100, 1), "target_vol_pct": TARGET * 100, "max_exposure": MAXL, "lookback_days": DAYS, "swing_63d_pct": round(v63 * 100, 1),
    "trend": {"days": TREND_DAYS, "cap": TREND_CAP, "average": round(ma, 2), "close": round(px[-1][1], 2), "below": below},
    "garch": {"alpha": round(ga, 4), "beta": round(gb, 4), "long_run_swing_pct": round(lr * 100, 1), "horizon_days": 5},
    "weights": [{"ticker": t, "name": NAMES[t], "weight": x} for t, x in sorted(wts.items(), key=lambda kv: -kv[1])],
    "caveats": [
        "The 2x and 3x funds reset every day, so in choppy markets they lose ground even when the index ends flat.",
        "It adjusts once a week. A sudden crash in between (like 1987's one-day 23% drop) would hit the borrowed part hard.",
        "Tested 2005 to 2026 with the Nasdaq 100 members of each year from QQQ's SEC filings: about 28% a year against QQQ's 14.6%, worst drop 76%. Companies that no longer trade are missing from the test (their prices are gone), which flatters the stock-picking part by roughly 3 to 5 points a year (checked against the equal-weight fund QQEW).",
        "It trailed QQQ in 9 of 22 years, including 2026 so far (-2% against +10%): 10 stocks and borrowed money can both go wrong.",
        "Past returns do not predict future ones. Paper money only.",
    ],
}, open(TP, "w"), indent=1)
print(ver, f"GARCH swing {vol * 100:.1f}% (63-day {v63 * 100:.1f}%, alpha {ga:.3f} beta {gb:.3f}) {' TREND GUARD ON' if below else ''} -> exposure {e}x", wts)
