"""Round 10: turn the QQQ filings in .local/learn/ndx into members by date -> .local/learn/ndx/members.json
(names), then names -> tickers with Yahoo's search (cached in names.json)."""
import json, os, re, html, time, urllib.request, urllib.parse
D = ".local/learn/ndx"; idx = json.load(open(f"{D}/index.json"))
fn = lambda u: os.path.join(D, re.sub(r"[^A-Za-z0-9.]", "_", u[-120:]))
SUF = r"(?:Inc\.?|Corp\.?|Corporation|Ltd\.?|PLC|plc|N\.V\.|Co\.|Company|Holdings?|Group|S\.A\.|AG|LLC|L\.P\.|S\.p\.A\.|SE|Limited|Incorporated|Trust|Technologies|\.com)"
PAT = re.compile(r"([A-Z][A-Za-z0-9&.,'’/\-() ]{1,60}?" + SUF + r"(?:,? (?:Class [A-C]|ADR|Ltd\.|Inc\.))*)[\s*.()a-d]*\s+\$?\s?\d{1,3}(?:,\d{3})+")
mem = {}
nport = {f["date"] for f in idx if f["form"] == "NPORT-P"}
for f in idx:
    if f["form"] != "NPORT-P" and f["date"] in nport: continue   # quarterly N-PORT is cleaner
    s = open(fn(f["url"]), errors="ignore").read()
    if f["form"] == "NPORT-P":
        names = re.findall(r"<invstOrSec>\s*<name>(.*?)</name>.*?<assetCat>(.*?)</assetCat>", s, re.S)
        names = [html.unescape(n) for n, c in names if c == "EC"]
    else:
        t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s)))
        i = t.find("Schedule of Investments"); t = t[i if i > 0 else 0:]
        names = [re.sub(r"^(?:[A-Za-z &,]+[—-]\s?[\d.]+%\s)", "", n).strip(" .") for n in PAT.findall(t)]
    mem.setdefault(f["date"], set()).update(n for n in names if 3 < len(n) < 80)
mem = {d: sorted(v) for d, v in sorted(mem.items())}
for d, v in mem.items(): print(d, len(v))
json.dump(mem, open(f"{D}/members.json", "w"), indent=0)

# names -> tickers
def norm(n):
    n = re.sub(r"\(.*?\)|\d[\d,]*|\*", " ", n)
    n = re.sub(r",?\s*(Class [A-C]|ADR|Inc\.?|Incorporated|Corp\.?|Corporation|Ltd\.?|Limited|PLC|plc|N\.?V\.?|Co\.|Company|S\.A\.|AG|LLC|L\.P\.|S\.p\.A\.|SE|Holdings?|Group)\b\.?", " ", n)
    n = re.sub(r"^.*?(?:Shares Value|VALUE -+ -+(?: -+)?|Industries - |Interests Internet |Direct Marketing Retail |September Common Stocks?|when-issued)\s*", "", n)
    n = re.sub(r"\s+", " ", n).strip(" ,.&")
    return FIX.get(n, n)
FIX = {"Apple Computer": "Apple", "Baidu.com": "Baidu", "Ctrip.Com International": "Trip.com", "Ctrip.com International": "Trip.com", "KLA -Tencor": "KLA", "KLA-Tencor": "KLA", "Kla-Tencor": "KLA",
       "Symantec": "Gen Digital", "Kraft Foods": "Mondelez", "Co. Mondelez International": "Mondelez International", "F Networks": "F5", "Level Communications": "Level 3", "Hansen Natural": "Monster Beverage",
       "Seattle Genetics": "Seagen", "Pinduoduo": "PDD Holdings", "Erricsson Telephone Co": "Ericsson", "Ericsson Telephone Co": "Ericsson", "Ulta Salon Cosmetics & Fragrance": "Ulta Beauty",
       "Liberty Ventures, Series A NetFlix": "Netflix", "Liberty Ventures, Series A Netflix": "Netflix", "NXP Semiconductors QUALCOMM": "QUALCOMM", "Kraft Heinz Co. Celgene": "Kraft Heinz",
       "Fastenal Co Maxim Integrated Products": "Fastenal", "Seagate Technology Kla-Tencor": "Seagate", "ASML Broadcom": "ASML", "International Cellular SA Fiserv": "Fiserv", "Lilac Sirius XM": "Sirius XM",
       "Millicom Int’l Cellular S. A. Red Hat": "Millicom", "Millicom Intl Cellular S.A": "Millicom", "Ericsson": "Ericsson", "Green Mountain Coffee Roasters": "Keurig Dr Pepper", "Discovery Co": "Warner Bros. Discovery"}
SYM = {"Electronic Arts": "EA", "Dexcom": "DXCM", "Hologic": "HOLX", "Ulta Beauty": "ULTA", "Zoom Video Communications": "ZM", "Warner Bros. Discovery": "WBD", "Gen Digital": "GEN", "MicroStrategy": "MSTR",
       "Expedia": "EXPE", "Microsoft": "MSFT", "Apple": "AAPL", "KLA": "KLAC", "Seagate": "STX", "Juniper Networks": "JNPR", "Mondelez": "MDLZ", "Mondelez International": "MDLZ", "Electronic Arts": "EA",
       "C. H. Robinson Worldwide": "CHRW", "CH Robinson Worldwide": "CHRW", "Microchip Technology": "MCHP", "Paychex": "PAYX", "Autodesk": "ADSK", "Synopsys": "SNPS", "Intuit": "INTU", "Garmin": "GRMN",
       "First Solar": "FSLR", "SanDisk": "SNDK", "Altera": None, "Cerner": None, "Trip.com": "TCOM", "Baidu": "BIDU", "JD.com": "JD", "Netflix": "NFLX", "QUALCOMM": "QCOM", "Kraft Heinz": "KHC",
       "Fastenal": "FAST", "ASML": "ASML", "Fiserv": "FI", "Sirius XM": "SIRI", "Monster Beverage": "MNST", "Ericsson": "ERIC", "Keurig Dr Pepper": "KDP", "PDD Holdings": "PDD", "F5": "FFIV",
       "Akamai Technologies": "AKAM", "Amgen": "AMGN", "Walgreens Boots Alliance": None, "Splunk": None, "Xilinx": None, "Nebius": "NBIS", "Stericycle": None, "DISH Network": None, "Viacom": None,
       "Twenty-First Century Fox": None, "Whole Foods Market": None, "Express Scripts": None, "Express Scripts Co": None, "Celgene": None, "Linear Technology": None, "Maxim Integrated Products": None,
       "Activision Blizzard": None, "Alexion Pharmaceuticals": None, "Citrix Systems": None, "ANSYS": None, "Seagen": None, "Mylan": None, "Shire": None, "Liberty Interactive": None, "Qurate Retail": None,
       "Patterson Companies": None, "Patterson Cos": None, "Sigma-Aldrich": None, "Staples": None, "Sears": None, "Kmart": None, "Millicom": None, "Level 3": None, "Nuance Communications": None, "Hologic": "HOLX", "Apollo": None, "Bay": "EBAY", "Biomet": None, "CA": None, "Chiron": None, "Global , Series C Sirius XM": None,
       "Life Technologies": None, "MCI": None, "NTL": None, "News": None, "Randgold Resources": None, "Liberty Global": None, "Liberty Media": None}
NP = f"{D}/names.json"; tick = json.load(open(NP)) if os.path.exists(NP) else {}
for n in sorted({norm(x) for v in mem.values() for x in v}):
    if n in SYM: tick[n] = SYM[n]; continue
    if n in tick or len(n) < 2: continue
    try:
        u = "https://query2.finance.yahoo.com/v1/finance/search?" + urllib.parse.urlencode({"q": n, "quotesCount": 5, "newsCount": 0})
        q = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20)).get("quotes", [])
        q = [x for x in q if x.get("quoteType") == "EQUITY" and x.get("exchange") in ("NMS", "NGM", "NCM", "NYQ", "ASE", "PCX", "BTS")]
        tick[n] = q[0]["symbol"] if q else None
    except Exception as e: tick[n] = None; print("fail", n, e)
    time.sleep(0.3)
json.dump(tick, open(NP, "w"), indent=0)
pick = lambda d, x: None if norm(x) == "Broadcom" and d < "2016" else tick.get(norm(x))   # before 2016 "Broadcom" is the old BRCM, not AVGO
bydate = {d: sorted({pick(d, x) for x in v} - {None}) for d, v in mem.items()}
json.dump(bydate, open(f"{D}/tickers_by_date.json", "w"), indent=0)
miss = sorted({norm(x) for v in mem.values() for x in v if not tick.get(norm(x))})
print("mapped per date:", {d: len(v) for d, v in list(bydate.items())[::6]}); print(len(miss), "unmapped:", miss)
