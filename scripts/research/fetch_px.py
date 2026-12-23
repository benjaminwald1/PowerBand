"""Round 10: daily adjusted closes (dividends included) for every Nasdaq 100 member found -> .local/learn/ndx/px/"""
import json, os, time, urllib.request
D = ".local/learn/ndx"; os.makedirs(f"{D}/px", exist_ok=True)
T = sorted({t for v in json.load(open(f"{D}/tickers_by_date.json")).values() for t in v} | {"QQQ"})
for t in T:
    p = f"{D}/px/{t}.json"
    if os.path.exists(p): continue
    try:
        u = f"https://query1.finance.yahoo.com/v8/finance/chart/{t}?period1=1072915200&period2=1798675200&interval=1d&events=div,split"
        d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))["chart"]["result"][0]
        import datetime
        ac = d["indicators"]["adjclose"][0]["adjclose"]
        json.dump({datetime.datetime.utcfromtimestamp(ts - 18000).strftime("%Y-%m-%d"): c for ts, c in zip(d["timestamp"], ac) if c}, open(p, "w"))
    except Exception as e: print("fail", t, e)
    time.sleep(0.25)
print(len(os.listdir(f"{D}/px")), "of", len(T))
