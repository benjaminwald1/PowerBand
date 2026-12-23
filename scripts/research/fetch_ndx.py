"""Round 10 data: Nasdaq 100 members over time, from Invesco QQQ Trust's own SEC filings (CIK 1067839):
annual reports (N-30B-2, holdings at Sept 30) 2004-2018 and quarterly N-PORT 2019+. Cached in .local/learn/ndx."""
import json, os, re, time, urllib.request
UA = open(".local/sec_user_agent").read().strip(); OUT = ".local/learn/ndx"
def get(u):
    p = os.path.join(OUT, re.sub(r"[^A-Za-z0-9.]", "_", u[-120:]))
    if os.path.exists(p): return open(p, "rb").read()
    time.sleep(0.15); b = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=60).read()
    open(p, "wb").write(b); return b
d = json.loads(get("https://data.sec.gov/submissions/CIK0001067839.json"))["filings"]["recent"]
docs = []
for f, dt, a, p in zip(d["form"], d["reportDate"], d["accessionNumber"], d["primaryDocument"]):
    if f in ("NPORT-P", "N-30B-2"):
        p = p.split("/")[-1] if f == "NPORT-P" else p
        u = f"https://www.sec.gov/Archives/edgar/data/1067839/{a.replace('-', '')}/{p}"
        get(u); docs.append({"form": f, "date": dt, "url": u})
json.dump(docs, open(os.path.join(OUT, "index.json"), "w"), indent=1); print(len(docs), "filings")
