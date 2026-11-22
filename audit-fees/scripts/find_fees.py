"""Locate audit-fee lines, year-end, auditor and currency in extracted annual-report text."""
import re, sys, glob, json, collections, pathlib
FEE = re.compile(r"audit(?:or'?s?'?)?\s*(?:fees?|remuneration)|remuneration\s+of\s+(?:the\s+)?auditors?|external\s+audit\s+fees?|audit\s+and\s+(?:other\s+)?(?:assurance|related)\s+(?:fees|services)", re.I)
NUM = re.compile(r"\(?-?\d{1,3}(?:[ ,]\d{3})*(?:\.\d+)?\)?")
YE = re.compile(r"(?:year|period)s?\s+ended\s+(\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+20\d\d)", re.I)
AUD = re.compile(r"(Ernst\s*&\s*Young|EY\b|KPMG|Deloitte|Axcentium|Pricewaterhouse\w*|PwC|BDO|Grant\s+Thornton|Baker\s+Tilly|Forvis\s+Mazars|Mazars|Crowe|Moore|PKF|MGI|Nexia|Audex|Hlb|HLB)", re.I)
out = {}
for f in sorted(glob.glob(sys.argv[1] + "/*.txt")):
    t = open(f, encoding="utf-8", errors="ignore").read()
    lines = t.splitlines()
    hits = []
    for i, l in enumerate(lines):
        if FEE.search(l) and NUM.search(l) and not re.search(r"committee|independen|policy|tender|approve|rotation", l, re.I):
            hits.append((i, " ".join(l.split())[:180]))
    ye = collections.Counter(m.group(1).title() for m in YE.finditer(t)).most_common(2)
    aud = collections.Counter(m.group(1).upper().replace(" ", "") for m in AUD.finditer(t)).most_common(3)
    ccy = {k: len(re.findall(k, t)) for k in ["ZWG", "ZWL", "ZiG", "US\\$", "USD"]}
    out[pathlib.Path(f).stem] = {"chars": len(t), "ye": ye, "auditor_mentions": aud, "ccy": ccy, "fee_lines": hits[:12]}
json.dump(out, open(sys.argv[2], "w"), indent=1)
for k, v in out.items():
    print(f"{k:16} chars={v['chars']:>8} ye={v['ye'][:1]} fees={len(v['fee_lines'])} aud={v['auditor_mentions'][:2]}")
