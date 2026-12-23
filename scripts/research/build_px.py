"""Round 12 prices, part 2. Joins every source into one adjusted daily series per company -> .local/learn/ndx/px_full.json.
Order: Yahoo (live companies), else Quandl WIKI (public domain, to early 2018), Kaggle (to Nov 2021), Hugging Face (to Jan 2025), and last QQQ's own
quarter-end values from SEC filings, held flat between filings (no peeking ahead). Sources are chained on their daily returns, so levels never jump at a join."""
import csv, io, json, os, re, html, zipfile, sys
D = ".local/learn/ndx"; sys.argv = ["x"]; g = {"__name__": "l"}; exec(open("scripts/research/ndx_full.py").read(), g)
M = json.load(open(f"{D}/members_full.json")); ALL = {t for v in M.values() for t in v}
OLD = {"EA": "EA", "WBD": "DISCA", "CDW": "CDW", "TIGO": "TIGO", "LVNTA": "LVNTA"}                # Yahoo's history is gone or starts too late
DEAD = (set(g["DEAD"].values()) | {"BRCM", "DELL.OLD", "SNDK.OLD"} | set(OLD)) & ALL
WT = {"DELL.OLD": ["DELL"], "SNDK.OLD": ["SNDK"], "WBD": ["DISCA"], "NWSA": ["FOXA", "NWSA"], "QVCA": ["QVCA", "LINTA"], "IACI": ["IACI", "IAC"], "GOLD": ["GOLD"], "JAVA": ["JAVA", "SUNW"], "JOY": ["JOY", "JOYG"], "WBA": ["WBA", "WAG"], "SHLD": ["SHLD"], "LMCA": ["LMCA", "STRZA"], "CECO": ["CECO"]}
AT = {"WBD": ["DISCA"], "NWSA": ["FOXA"], "QVCA": ["QRTEA"], "VIAB": ["VIAC"], "ALXN": [], "MXIM": []}
want = {w for t in DEAD for w in WT.get(t, [t])}; wiki = {}
CACHE = f"{D}/wiki_part.json"
if os.path.exists(CACHE): wiki = json.load(open(CACHE))
else:
    z = zipfile.ZipFile(".local/learn/wiki/wiki.zip")
    with z.open(z.namelist()[0]) as f:
        head = f.readline().decode().strip().split(","); a, b = head.index("date"), head.index("adj_close"); tk = head.index("ticker"); W = {w.encode() for w in want}
        for line in f:
            p = line.rstrip().split(b",")
            if p[tk] in W and p[a] >= b"2003" and p[b]: wiki.setdefault(p[tk].decode(), {})[p[a].decode()] = float(p[b])
    json.dump(wiki, open(CACHE, "w"))
def alt(t):
    p = f"{D}/alt/{t}.json"
    return {r["Date"][:10]: float(r["Close"]) for r in json.load(open(p)) if r["Close"] and r["Date"] >= "2003"} if os.path.exists(p) else {}
def hf(t):
    p = f"{D}/alt/{t}.hf.json"; return {k[:10]: v for k, v in json.load(open(p)).items() if v} if os.path.exists(p) else {}
sec = {}
for f in g["idx"]:
    if f["form"] != "NPORT-P": continue
    for n, b, v in re.findall(r"<invstOrSec>\s*<name>(.*?)</name>.*?<balance>(.*?)</balance>.*?<valUSD>(.*?)</valUSD>", open(g["fn"](f["url"])).read(), re.S):
        t = g["tick"](html.unescape(n), f["date"])
        if t in DEAD: sec.setdefault(t, {})[f["date"]] = float(v) / float(b)
def chain(ser, x):
    """Add x's later days to ser, scaled so both agree on ser's last day."""
    if not x: return ser, 0
    if not ser: return dict(x), len(x)
    end = max(ser); before = [d for d in x if d <= end]; k = max(before) if before else min(x)
    f = ser[max(d for d in ser if d <= max(k, min(ser)))] / x[k] if before else ser[end] / x[k]
    new = {d: v * f for d, v in x.items() if d > end}; return {**ser, **new}, len(new)
Q = json.load(open(f"{D}/px/QQQ.json")); days = sorted(Q); out = {}; rep = {}; flat = {}   # flat: first day a company's prices are only quarter-end steps
for t in ALL | {"QQQ"}:
    p = f"{D}/px/{t}.json"
    if t not in DEAD:
        if os.path.exists(p): out[t] = json.load(open(p))
        continue
    if t == "DELL.OLD": wiki["DELL"] = {d: v for d, v in wiki["DELL"].items() if d <= "2013-10-29"}   # went private; the rows after that are noise
    if t == "LMCA":                                                                             # share distributions the source did not adjust for
        x = wiki["LMCA"]
        for cut in ("2014-07-24", "2016-04-18"):
            k = max(d for d in x if d < cut); r = x[cut] / x[k]
            if r < 0.7: x.update({d: v * r for d, v in x.items() if d < cut})
    src = [("wiki", wiki[w]) for w in WT.get(t, [t]) if w in wiki] + [("kaggle", alt(a)) for a in AT.get(t, [t])] + [("hf", hf(a)) for a in {"WBD": ["DISCA", "WBD"]}.get(t, [t])]
    if t in OLD and os.path.exists(p): src.append(("yahoo", json.load(open(p)))) if t in ("CDW", "TIGO") else None
    ser, use = {}, []
    for n, x in src:
        ser, added = chain(ser, {d: x[d] for d in days if d in x})
        if added: use.append(n)
    pts = sec.get(t, {})
    if pts and (not ser or max(pts) > max(ser)):
        # scale filings to our level on the last filing date both have; then hold the last known price until each new filing
        both = [d for d in pts if ser and min(ser) <= d <= max(ser)]; end = max(ser) if ser else ""
        f = ser[max(d for d in ser if d <= max(both))] / pts[max(both)] if both else (ser[end] / pts[min(pts)] if ser else 1.0); cur = ser.get(end)
        for d in days:
            if d <= end: continue
            q = max((k for k in pts if end < k <= d), default=None)
            if q: cur = pts[q] * f
            if cur: ser[d] = cur; flat.setdefault(t, d)
            if q == max(pts): break
        use.append("sec")
    if ser: out[t] = ser; rep[t] = (min(ser), max(ser), "+".join(use))
json.dump(out, open(f"{D}/px_full.json", "w"))
json.dump(flat, open(f"{D}/flat.json", "w")); print(len(out), "companies"); print({t: r for t, r in sorted(rep.items())})
for d in list(M)[:16] + list(M)[16::6]:
    ok = [t for t in M[d] if t in out and any(x >= d for x in [max(out[t])]) and min(out[t]) <= d]; print(d, len(ok), "of", len(M[d]), "missing:", sorted(set(M[d]) - set(ok)))
