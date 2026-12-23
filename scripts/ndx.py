"""Nasdaq 100 members and the monthly momentum picks (research: scripts/research/picks.py, picks_lev.py; chosen 2026-12-23).
Members come from Invesco QQQ Trust's latest quarterly N-PORT filing on SEC EDGAR, matched to tickers by CUSIP through
data/seed/nasdaq100.json (a new member's ticker is looked up on Yahoo by name). If SEC can't be reached, the saved list is used.
Picks: the TOP stocks by 6-month gain (126 trading days, dividends included) measured at the last close of the previous
month, so they change once a month. A stock already held stays until it falls out of the top KEEP (research:
scripts/research/improve.py, improve2.py; added 2026-12-23), which means fewer trades and lets winners run."""
import datetime, html, json, os, re, sys, time, urllib.parse, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MP = os.path.join(ROOT, "data", "seed", "nasdaq100.json")
TOP, KEEP, LOOKBACK = 10, 20, 126

def _get(u, ua, timeout=30):
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": ua}), timeout=timeout).read()

def _yahoo_ticker(name):
    n = re.sub(r",?\s*\b(Class [A-C]|ADR|Inc\.?|Corp\.?|Corporation|Ltd\.?|PLC|plc|N\.?V\.?|Co\.|S\.A\.|AG|SE|Holdings?|Group)\b\.?", " ", name)
    u = "https://query2.finance.yahoo.com/v1/finance/search?" + urllib.parse.urlencode({"q": re.sub(r"\s+", " ", n).strip(" ,."), "quotesCount": 5, "newsCount": 0})
    q = json.loads(_get(u, "Mozilla/5.0", 20)).get("quotes", [])
    q = [x for x in q if x.get("quoteType") == "EQUITY" and x.get("exchange") in ("NMS", "NGM", "NCM", "NYQ")]
    return q[0]["symbol"] if q else None

def members():
    """Current members as {ticker: name}. Refreshes data/seed/nasdaq100.json from SEC when SEC_USER_AGENT is set."""
    saved = json.load(open(MP)); ua = os.environ.get("SEC_USER_AGENT", "")
    if ua:
        try:
            r = json.loads(_get("https://data.sec.gov/submissions/CIK0001067839.json", ua))["filings"]["recent"]
            k = next(i for i, f in enumerate(r["form"]) if f == "NPORT-P")
            if r["reportDate"][k] > saved["as_of"]:
                doc = _get(f"https://www.sec.gov/Archives/edgar/data/1067839/{r['accessionNumber'][k].replace('-', '')}/primary_doc.xml", ua).decode("utf-8", "ignore")
                rows = re.findall(r"<invstOrSec>\s*<name>(.*?)</name>.*?<cusip>(.*?)</cusip>.*?<assetCat>(.*?)</assetCat>", doc, re.S)
                new = {}
                for n, c, cat in rows:
                    if cat != "EC": continue
                    n = html.unescape(n); t = saved["cusips"].get(c, {}).get("ticker")
                    if not t:
                        try: t = _yahoo_ticker(n); time.sleep(0.3)
                        except Exception as e: print("no ticker for", n, e, file=sys.stderr)
                    new[c] = {"name": n, "ticker": t}
                if len(new) >= 90:
                    saved = {"as_of": r["reportDate"][k], "cusips": new}; json.dump(saved, open(MP, "w"), indent=1)
                    print("members updated to", saved["as_of"], file=sys.stderr)
        except Exception as e: print("SEC members not refreshed:", e, file=sys.stderr)
    return {v["ticker"]: v["name"] for v in saved["cusips"].values() if v["ticker"]}

def _closes(t):
    for host in ("query1", "query2"):
        try:
            d = json.loads(_get(f"https://{host}.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(t)}?range=1y&interval=1d&events=div,split", "Mozilla/5.0", 20))["chart"]["result"][0]
            off = d["meta"].get("gmtoffset", -18000)
            return [(datetime.datetime.fromtimestamp(s + off, datetime.timezone.utc).date(), c) for s, c in zip(d["timestamp"], d["indicators"]["adjclose"][0]["adjclose"]) if c]
        except Exception: time.sleep(0.5)
    return None

def choose(ranked, held):
    """ranked: tickers, best first. Keep held ones still in the top KEEP, then fill up to TOP with the best of the rest."""
    keep = [t for t in ranked[:KEEP] if t in held][:TOP]
    return keep + [t for t in ranked if t not in keep][:TOP - len(keep)]

def picks(today, held=()):
    """[(ticker, name, 6-month gain)] of the chosen members, measured at the last close before today's month began."""
    m = members(); month0 = today.replace(day=1); sc = []
    for t, n in sorted(m.items()):
        c = [x for x in (_closes(t) or []) if x[0] < month0]
        if len(c) > LOOKBACK: sc.append((c[-1][1] / c[-1 - LOOKBACK][1] - 1, t, n, c[-1][0]))
        time.sleep(0.1)
    if len(sc) < 0.8 * len(m): raise RuntimeError(f"prices for only {len(sc)} of {len(m)} members")
    sc.sort(reverse=True)
    ch = set(choose([x[1] for x in sc], set(held)))
    return [(t, n, round(g * 100, 1)) for g, t, n, _ in sc if t in ch], sc[0][3].isoformat(), len(sc)
