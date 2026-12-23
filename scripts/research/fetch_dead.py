"""Round 12 prices, part 1. New live tickers from Yahoo -> px/, and companies that vanished 2018-2025 from public research sets:
Kaggle thehss/us-market-stock-data... (to Nov 2021) and Hugging Face 2084Collective/deepstock (ANSS, WBA to Jan 2025) -> alt/."""
import csv, io, json, os, time, urllib.request, urllib.parse, datetime, zipfile, concurrent.futures as cf
D = ".local/learn/ndx"; os.makedirs(f"{D}/alt", exist_ok=True)
import sys; sys.argv = ["x"]; g = {"__name__": "l"}; exec(open("scripts/research/ndx_full.py").read(), g)
M = json.load(open(f"{D}/members_full.json")); ALL = {t for v in M.values() for t in v}; DEAD = set(g["DEAD"].values()) | {"BRCM", "DELL.OLD", "SNDK.OLD"}
def get(u, n=3):
    for k in range(n):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=40).read()
        except Exception as e:
            if k == n - 1: raise
            time.sleep(1 + k)
def yahoo(t):
    p = f"{D}/px/{t}.json"
    if os.path.exists(p): return
    d = json.loads(get(f"https://query1.finance.yahoo.com/v8/finance/chart/{t}?period1=1072915200&period2=1798675200&interval=1d&events=div,split"))["chart"]["result"][0]
    json.dump({datetime.datetime.fromtimestamp(s - 18000, datetime.timezone.utc).strftime("%Y-%m-%d"): c for s, c in zip(d["timestamp"], d["indicators"]["adjclose"][0]["adjclose"]) if c}, open(p, "w")); return "yahoo " + t
KG = "https://www.kaggle.com/api/v1/datasets/download/thehss/us-market-stock-datasp500-nasdaq-russell-dow/"
def kaggle(t):
    p = f"{D}/alt/{t}.json"
    if os.path.exists(p): return
    for folder in ("Nasdaq 100", "Russell 3000", "S&P 500", "Dow Johns"):
        try: b = get(KG + urllib.parse.quote(f"Stock Data/{folder}/{t}.csv", safe=""), 1)
        except Exception: continue
        if b[:2] == b"PK": z = zipfile.ZipFile(io.BytesIO(b)); b = z.read(z.namelist()[0])
        r = list(csv.DictReader(io.StringIO(b.decode("utf-8", "ignore")))); 
        if r: json.dump(r, open(p, "w")); return f"kaggle {t} {folder} {len(r)} {list(r[0])} {r[0]} {r[-1]}"
def hf(t):
    p = f"{D}/alt/{t}.hf.json"
    if os.path.exists(p): return
    out = {}; off = 0
    while True:
        q = urllib.parse.urlencode({"dataset": "2084Collective/deepstock-stock-historical-prices-dataset-processed", "config": "default", "split": "train", "where": f"\"stock\"='{t}' AND \"date\">='2018-01-01'", "orderby": '"date" ASC', "offset": off, "length": 100})
        r = json.loads(get("https://datasets-server.huggingface.co/filter?" + q)); out.update({x["row"]["date"]: x["row"]["close"] for x in r["rows"]}); off += 100
        if off >= r["num_rows_total"]: break
    json.dump(out, open(p, "w")); return f"hf {t} {len(out)} {max(out)}"
late = {t for d, v in M.items() if d >= "2017" for t in v if t in DEAD}
def safe(f, t):
    try: return f(t)
    except Exception as e: return f"FAIL {f.__name__} {t} {str(e)[:50]}"
with cf.ThreadPoolExecutor(5) as ex:
    J = [ex.submit(safe, yahoo, t) for t in ALL - DEAD] + [ex.submit(safe, kaggle, t) for t in late] + [ex.submit(safe, hf, t) for t in ("ANSS", "WBA")]
    for j in J:
        if j.result(): print(j.result()[:330])
print("vanished since 2017:", sorted(late)); print("no file:", sorted(t for t in late if not os.path.exists(f"{D}/alt/{t}.json")))
P = {t: json.load(open(f"{D}/px/{t}.json")) for t in ALL - DEAD if os.path.exists(f"{D}/px/{t}.json")}; gap = {}
for d, v in M.items():
    for t in v:
        if t not in DEAD and (t not in P or min(P[t]) > d): gap.setdefault(t, []).append(d[:4])
print("live ticker but no price that year:", {t: (v[0], v[-1], min(P[t]) if t in P else None) for t, v in gap.items()})
