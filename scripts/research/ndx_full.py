"""Round 12: complete Nasdaq 100 member lists. Reads every row of the annual QQQ reports (2004-2018, all ~100 rows) and the
quarterly N-PORT filings, and names each company's security -> .local/learn/ndx/members_full.json {date: [id]}.
An id is the ticker it had then; ids in DEAD no longer trade (or their ticker was reused), so Yahoo has no prices for them."""
import json, os, re, html
D = ".local/learn/ndx"; idx = json.load(open(f"{D}/index.json"))
fn = lambda u: os.path.join(D, re.sub(r"[^A-Za-z0-9.]", "_", u[-120:]))
NUM = r"\$?\s*\d{1,3}(?:,\d{3})+"
def norm(n):
    n = re.sub(r"\([^)]*\)|\*|\s-{3,}[-\s]*|^-{3,}[-\s]*|\.{3,}.*", " ", n); n = re.sub(r"^.*(?:VALUE|Value)\s+", "", n)
    n = re.sub(r"^.*\bInterests\s+", "", n)
    n = re.sub(r"[’']", "", n.lower()); n = re.sub(r"[^a-z0-9&]+", " ", n)
    n = re.sub(r"\b(class [a-c]|series [a-c]|adr|inc|incorporated|corp|corporation|ltd|limited|plc|nv|n v|co|cos|company|companies|sa|s a|ag|llc|holdings?|group|the|sponsored|registered shares|new york shares)\b", " ", n)
    return re.sub(r"\s+", " ", n).strip()
T = {}   # norm name -> ticker, seeded from the first mapping
g = {}; s = open("scripts/research/ndx_members.py").read(); exec("import re\n" + s[s.index("def norm"):s.index("NP = f")], g)
for k, v in json.load(open(f"{D}/names.json")).items():
    if v: T[norm(k)] = v
DEAD = {"red hat": "RHT", "ansys": "ANSS", "ati technologies": "ATYT", "activision": "ATVI", "activision blizzard": "ATVI", "alexion pharmaceuticals": "ALXN", "altera": "ALTR", "american power conversion": "APCC",
 "amylin pharmaceuticals": "AMLN", "apollo": "APOL", "bea systems": "BEAS", "bmc software": "BMC", "bed bath & beyond": "BBBY", "biomet": "BMET", "ca": "CA", "catamaran": "CTRX", "celgene": "CELG",
 "cephalon": "CEPH", "cerner": "CERN", "checkfree": "CKFR", "chiron": "CHIR", "citrix systems": "CTXS", "compuware": "CPWR", "comverse technology": "CMVT", "dish network": "DISH", "echostar communications": "DISH",
 "directv": "DTV", "express scripts": "ESRX", "flir systems": "FLIR", "first health": "FHCC", "focus media": "FMCN", "foster wheeler": "FWLT", "genzyme": "GENZ", "green mountain coffee roasters": "GMCR",
 "keurig green mountain": "GMCR", "hologic": "HOLX", "iac interactivecorp": "IACI", "iac interactive": "IACI", "intersil": "ISIL", "invitrogen": "LIFE", "life technologies": "LIFE", "joy global": "JOY", "juniper networks": "JNPR",
 "kmart": "KMRT", "leap wireless international": "LEAP", "level 3 communications": "LVLT", "liberty interactive": "QVCA", "liberty interactive qvc": "QVCA", "liberty media interactive": "QVCA", "qurate retail": "QVCA",
 "liberty media": "LMCA", "lincare": "LNCR", "linear technology": "LLTC", "mci": "MCIP", "maxim integrated products": "MXIM", "medimmune": "MEDI", "mercury interactive": "MERQ", "millennium pharmaceuticals": "MLNM",
 "molex": "MOLX", "monster worldwide": "MWW", "mylan": "MYL", "nii": "NIHD", "ntl": "VMED", "virgin media": "VMED", "news": "NWSA", "twenty first century fox": "NWSA", "nextel communications": "NXTL", "novellus system": "NVLS",
 "novellus systems": "NVLS", "nuance communications": "NUAN", "petsmart": "PETM", "patterson": "PDCO", "peoplesoft": "PSFT", "pharmaceutical product development": "PPDI", "pixar": "PIXR", "qlogic": "QLGC",
 "randgold resources": "GOLD", "seagen": "SGEN", "seattle genetics": "SGEN", "sears": "SHLD", "sepracor": "SEPR", "shire": "SHPG", "siebel system": "SEBL", "siebel systems": "SEBL", "sigma aldrich": "SIAL",
 "smurfit stone container": "SSCC", "splunk": "SPLK", "staples": "SPLS", "stericycle": "SRCL", "sun microsystems": "JAVA", "tellabs": "TLAB", "veritas software": "VRTS", "viacom": "VIAB", "walgreens boots alliance": "WBA",
 "warner chilcott": "WCRX", "whole foods market": "WFM", "xm satellite radio": "XMSR", "xilinx": "XLNX", "yahoo": "YHOO", "career education": "CECO", "uti": "UTIW", "uti worldwide": "UTIW"}
LIVE = {"millicom intl cellular": "TIGO", "nxp semiconductor": "NXPI", "nxp semiconductors": "NXPI", "pinduoduo": "PDD", "pdd": "PDD", "fiserv": "FISV", "liberty global": "LBTYA", "discovery communications": "WBD", "discovery": "WBD", "sanmina sci": "SANM", "jds uniphase": "VIAV", "vimpelcom": "VEON", "millicom international cellular": "TIGO", "robinson worldwide": "CHRW",
 "nvidia": "NVDA", "marvell technology": "MRVL", "qiagen": "QGEN", "kraft foods": "MDLZ", "symantec": "GEN", "ebay": "EBAY", "o reilly automotive": "ORLY", "oreilly automotive": "ORLY", "priceline com": "BKNG", "level 3": "LVLT",
 "ulta salon cosmetics & fragrance": "ULTA", "baidu com": "BIDU", "ctrip com international": "TCOM", "kla tencor": "KLAC", "hansen natural": "MNST", "f5 networks": "FFIV", "f networks": "FFIV", "apple computer": "AAPL",
 "telefonaktiebolaget lm ericsson": "ERIC", "lm ericsson telephone": "ERIC", "erricsson telephone": "ERIC", "liberty ventures": "LVNTA", "lilac": "LILA", "liberty tripadvisor": "LTRPA", "steel dynamics": "STLD", "expedia": "EXPE", "cadence design systems": "CDNS"}
T.update(LIVE); T.update(DEAD)
def tick(n, d):
    k = norm(n)
    if k == "broadcom" and d < "2016": return "BRCM"
    if k == "dell" and d < "2016": return "DELL.OLD"
    if k == "sandisk" and d < "2017": return "SNDK.OLD"
    if k in T: return T[k]
    for p in sorted(T, key=len, reverse=True):          # leftover heading in front of the name, or a share class behind it
        if len(p) > 5 and (k.endswith(" " + p) or k.startswith(p + " ")): return T[p]
if __name__ == "__main__":
    np_ = {f["date"] for f in idx if f["form"] == "NPORT-P"}; out, miss = {}, {}
    for f in sorted(idx, key=lambda f: f["date"]):
        d = f["date"]; raw = open(fn(f["url"]), errors="ignore").read()
        if f["form"] == "NPORT-P": names = [html.unescape(n) for n, c in re.findall(r"<invstOrSec>\s*<name>(.*?)</name>.*?<assetCat>(.*?)</assetCat>", raw, re.S) if c == "EC"]
        elif d in np_: continue
        else:
            t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw)))
            i = max((m.start() for m in re.finditer("Schedule of Investments", t, re.I)), key=lambda k: len(re.findall(NUM, t[k:k + 9000]))); t = t[i:]
            z = re.search(r"Total (?:Common Stocks|Investments)", t, re.I); t = t[:z.start() if z else 12000]
            seg = [re.sub(r"^.*?(?:[—–-]\s?\d+\.\d+\s?%)\s*", "", x).strip() for x in re.split(NUM, t)]
            names = [x for x in seg if re.search(r"[A-Za-z]{2}", x) and not re.search(r"\d\.\d+\s?%", x)]
        got = set()
        for n in names:
            k = tick(n, d)
            if k: got.add(k)
            else: miss.setdefault(norm(n)[-60:], []).append(d[:4])
        out[d] = sorted(got)
    json.dump(out, open(f"{D}/members_full.json", "w"), indent=0)
    print({d: len(v) for d, v in out.items()}); print("not named:", miss)
