#!/usr/bin/env python3
"""Weekly volatility target on the Nasdaq 100 (research: scripts/research/leverage.py, chosen 2026-12-05).
Once a week, measure how much QQQ swung over the last 63 trading days (annualised) and hold
    exposure = min(3, 40% / that swing)   (30% from 2026-12-05, raised to 40% on 2026-12-21)
dollars of the Nasdaq 100 per $1 in the account. Calm markets borrow (through 2x and 3x funds), rough ones hold
less and keep the rest in a Treasury-bill fund. The exposure is built from two neighbouring funds:
    0-1x: QQQ + SGOV (T-bills)     1-2x: QQQ + QLD (2x)     2-3x: QLD + TQQQ (3x)
Writes data/seed/targets.json with a new version each week, which makes roll.py rebalance to it.
Usage: python3 scripts/exposure.py [--force]"""
import json, math, os, statistics, sys, datetime, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TP = os.path.join(ROOT, "data", "seed", "targets.json")
TARGET, MAXL, DAYS = 0.40, 3.0, 63
NAMES = {"QQQ": "Invesco QQQ Trust (Nasdaq 100)", "QLD": "ProShares Ultra QQQ (2x Nasdaq 100, daily)",
         "TQQQ": "ProShares UltraPro QQQ (3x Nasdaq 100, daily)", "SGOV": "iShares 0-3 Month Treasury Bond ETF (cash)"}

def closes():
    for host in ("query1", "query2"):
        try:
            r = urllib.request.Request(f"https://{host}.finance.yahoo.com/v8/finance/chart/QQQ?range=6mo&interval=1d", headers={"User-Agent": "Mozilla/5.0"})
            d = json.load(urllib.request.urlopen(r, timeout=20))["chart"]["result"][0]
            off = d["meta"].get("gmtoffset", -18000)
            return [(datetime.datetime.fromtimestamp(t + off, datetime.timezone.utc).date(), c) for t, c in zip(d["timestamp"], d["indicators"]["quote"][0]["close"]) if c]
        except Exception as e: print("fail", host, e, file=sys.stderr)
    sys.exit("no QQQ prices; targets unchanged")

def split(e):
    """Exposure -> fund weights in percent that add to 100."""
    if e <= 1: return {"QQQ": e, "SGOV": 1 - e}
    if e <= 2: return {"QQQ": 2 - e, "QLD": e - 1}
    return {"QLD": 3 - e, "TQQQ": e - 2}

px = closes()
last = px[-1][0]; y, w, _ = last.isocalendar(); ver = f"vt-{y}-W{w:02d}"
old = json.load(open(TP))
if old.get("version") == ver and "--force" not in sys.argv: sys.exit(f"{ver}: this week's targets are already set")
c = [x[1] for x in px[-(DAYS + 1):]]
vol = statistics.pstdev([c[i] / c[i - 1] - 1 for i in range(1, len(c))]) * math.sqrt(252)
e = round(max(0.0, min(MAXL, TARGET / vol)), 3)
wts = {t: round(x * 100, 1) for t, x in split(e).items() if x * 100 >= 0.1}
json.dump({
    "version": ver, "as_of": last.isoformat(),
    "source": f"Nasdaq 100 with a volatility target: {e:.2f}x exposure this week",
    "method": f"Each week, aim for {TARGET * 100:.0f}% yearly swings: exposure = {TARGET * 100:.0f}% / QQQ's last-{DAYS}-day swing ({vol * 100:.1f}%), capped at {MAXL:.0f}x. "
              "Above 1x it borrows through the 2x and 3x Nasdaq 100 funds; below 1x the rest sits in Treasury bills.",
    "exposure": e, "vol_pct": round(vol * 100, 1), "target_vol_pct": TARGET * 100, "max_exposure": MAXL, "lookback_days": DAYS,
    "weights": [{"ticker": t, "name": NAMES[t], "weight": x} for t, x in sorted(wts.items(), key=lambda kv: -kv[1])],
    "caveats": [
        "The 2x and 3x funds reset every day, so in choppy markets they lose ground even when the index ends flat.",
        "It adjusts once a week. A sudden crash in between (like 1987's one-day 23% drop) would hit the borrowed part hard.",
        "Tested 2003 to now: about 23.5% a year against QQQ's 15.6%, but its worst drop since 1999 was 77% and it lost 68% from 2000 to 2002.",
        "Past returns do not predict future ones. Paper money only.",
    ],
}, open(TP, "w"), indent=1)
print(ver, f"vol {vol * 100:.1f}% -> exposure {e}x", wts)
