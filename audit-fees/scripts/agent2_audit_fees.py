"""UMFDOP Agent 2 - audit-fee panel extraction and cleaning (brief 2026-11-18, audit fees).

Python 3.10+, pandas 2.x or 3.x, poppler `pdftotext` on PATH (Windows: install Poppler and add its bin folder to PATH).
Folder layout (run from the project folder):
    raw/reports/  raw/af/  raw/agm/      PDFs from get_audit_fee_data.py (never modified)
    ref/D1_listed_universe.csv  ref/D2_annual_report_manifest_v2.csv  ref/D4_agm_notice_manifest.csv
    ref/D5_imf_er_monthly.csv   ref/D6_fred_CPIAUCSL.csv               ref/D7_audit_market_events.csv
    ref/manual_overrides.csv    (optional: ticker,fy,field,value,page,note - hand-verified values win)
Outputs: work/txt/ (text cache), clean/, rejects/, review/. Run: python agent2_audit_fees.py
The script is idempotent: the text cache is reused and every output is rewritten.
"""
from __future__ import annotations
import collections, csv, re, subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import pandas as pd

BASE = Path(".")
RAW, REF = BASE / "raw", BASE / "ref"
WORK, CLEAN, REJECTS, REVIEW = BASE / "work" / "txt", BASE / "clean", BASE / "rejects", BASE / "review"
LOADED_AT = datetime.now(timezone.utc).isoformat(timespec="seconds")
RUN_DATE = datetime.now(timezone.utc).date()
FYS = [2021, 2022, 2023, 2024, 2025]
EXCLUDED = {"INFR": "listed on VFEX about 2026-03-31; no listed-issuer reports for FY2021-2025 (decision 2026-11-18)"}
PRE_LISTING = {"ZSEH": 2025}          # first listed FY; earlier years are out of the listed panel (decision 2026-11-18)
NO_REPORT_CODE = {"HCCL", "BIND", "COTT", "ARTD"}   # missing years coded "no report published" (decision 2026-11-18)

MON = "january february march april may june july august september october november december".split()
DATE_RX = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(" + "|".join(MON) + r")\s*,?\s+(20\d\d)\b", re.I)
YE_RX = re.compile(r"(?:year|period)s?\s+ended\s+(\d{1,2})\s+(" + "|".join(MON) + r")\s+(20\d\d)", re.I)
FEE_RX = re.compile(r"audit(?:or)?s?['’`]?s?['’`]?\s*(?:fees?|remuneration)|remuneration\s+of\s+(?:the\s+)?(?:external\s+)?auditors?"
                    r"|external\s+audit\s+fees?|auditing\s+fees?", re.I)
AGM_FEE_RX = re.compile(r"remuneration\s+of\s+the\s+(?:external\s+)?auditors?\s+(?:amounting\s+to|of)\s*(US\$|USD|ZWG|ZWL|ZiG|\$)?\s?(\d[\d,\. ]*\d)", re.I)
FEE_EXCLUDE = re.compile(r"committee|polic|approv|rotation|tender|underbid|resolution|to fix|fix the|IESBA|disclosure of the audit"
                         r"|were paid|amount(?:ed)? to|charter|terms of reference|non-audit services (?:were|are)", re.I)
NUMSEG = re.compile(r"^\(?-?\s?(?:\d{1,3}(?:[ ,]\d{3})+|\d+)(?:\.\d+)?\)?$")
CCY_RX = re.compile(r"(ZWG|ZiG|ZWL|ZW\$|RTGS\$?|US\s?\$|USD)\s*['’`]?\s*(000['’`]?s?|'000|million|mn\b|m\b)?", re.I)
THOUSAND_RX = re.compile(r"in\s+thousands|\(\s*000['’`]?s?\s*\)|['’`]000", re.I)
FIRMS = [("Ernst & Young", r"Ernst\s*&\s*Young|\bEY\b"), ("KPMG", r"\bKPMG\b"), ("Deloitte", r"Deloitte"),
         ("Axcentium", r"Axcentium"), ("PwC", r"Pricewaterhouse\s*Coopers|\bPwC\b"), ("BDO", r"\bBDO\b"),
         ("Grant Thornton", r"Grant\s+Thornton"), ("Baker Tilly", r"Baker\s+Tilly"), ("Forvis Mazars", r"Mazars"),
         ("Crowe", r"\bCrowe\b"), ("Moore", r"\bMoore\b"), ("PKF", r"\bPKF\b"), ("MGI", r"\bMGI\b"),
         ("Nexia", r"\bNexia\b"), ("HLB", r"\bHLB\b"), ("Audex", r"\bAudex\b")]
BIG4 = {"Ernst & Young", "KPMG", "Deloitte", "PwC"}


# ---------------------------------------------------------------- text helpers
OCR = "--ocr" in __import__("sys").argv     # optional: OCR image-only PDFs with pdftoppm + tesseract


def ocr_pdf(pdf: Path, out: Path) -> None:
    """OCR an image-only PDF page by page (200 dpi, greyscale); pages joined with form feeds like pdftotext."""
    import tempfile
    n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout).group(1))
    texts = []
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(1, n + 1):
            img = Path(tmp) / f"p{i}"
            subprocess.run(["pdftoppm", "-r", "200", "-gray", "-png", "-f", str(i), "-l", str(i), "-singlefile", str(pdf), str(img)], capture_output=True)
            r = subprocess.run(["tesseract", f"{img}.png", "stdout", "--psm", "6", "-c", "preserve_interword_spaces=1"], capture_output=True, text=True)
            texts.append(r.stdout)
    out.write_text("\f".join(texts), encoding="utf-8")
    out.with_suffix(".ocr").touch()          # marker: this text came from OCR


def pdf_text(pdf: Path) -> list[str]:
    """Layout text per page (cached). Pages are split on form feeds."""
    WORK.mkdir(parents=True, exist_ok=True)
    out = WORK / f"{pdf.parent.name}__{pdf.stem}.txt"
    if not out.exists() or out.stat().st_mtime < pdf.stat().st_mtime:
        subprocess.run(["pdftotext", "-layout", str(pdf), str(out)], check=False, capture_output=True, timeout=900)
    if OCR and out.exists() and len(out.read_text(encoding="utf-8", errors="ignore").strip()) < 2000 and pdf.parent.name != "agm":
        ocr_pdf(pdf, out)
    if not out.exists():
        return []
    text = out.read_text(encoding="utf-8", errors="ignore")
    if out.with_suffix(".ocr").exists():          # OCR digit-grouping fixes: "11.938 440" -> "11 938 440", "6735 945" -> "6 735 945"
        text = re.sub(r"(?<=\d)\.(?=\d{3}\s\d{3}\b)", " ", text)
        text = re.sub(r"(?<![\d,.])(\d{1,3})(\d{3}) (?=\d{3}\b)", r"\1 \2 ", text)
    for lig, rep in {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl", "\uf001": "fi", "\uf002": "fl", "\u2019": "'", "\u2018": "'"}.items():
        text = text.replace(lig, rep)
    return text.split("\f")


def parse_num(seg: str) -> float | None:
    s = seg.strip()
    neg = s.startswith("(") and s.endswith(")") or s.startswith("-")
    s = s.strip("()-").replace(" ", "").replace(",", "").replace(" ", "")
    try:
        v = float(s)
    except ValueError:
        return None
    return -v if neg else v


def split_run_together(seg: str) -> list[str]:
    """'741 349 700 396' is two columns printed with single spaces. When a numeric segment has an even number of
    space-separated groups and reads as more than 100 billion, split it into two equal halves (flagged downstream)."""
    neg = seg.startswith("(") and seg.endswith(")")
    groups = seg.strip("()").split(" ")
    if len(groups) >= 4 and len(groups) % 2 == 0 and all(re.fullmatch(r"\d{1,3}", g) for g in groups) \
            and all(len(g) == 3 for g in groups[1:]) and float("".join(groups)) > 1e11:
        h = len(groups) // 2
        parts = [" ".join(groups[:h]), " ".join(groups[h:])]
        return [f"({p})" for p in parts] if neg else parts
    return [seg]


def numbers_after(line: str, start: int) -> list[float]:
    """Numeric column values that follow position `start`, stopping at the first text segment."""
    vals = []
    segs = [x for seg in re.split(r"\s{2,}", line[start:].strip()) for x in split_run_together(seg.strip())]
    if len(segs) >= 3 and re.fullmatch(r"\d{1,2}\.\d{1,2}", segs[0].strip()):   # leading note reference, e.g. "10.1"
        segs = segs[1:]
    if len(segs) >= 2 and re.fullmatch(r"\d{1,2}\.\d{1,2}", segs[0].strip()) and re.search(r"[A-Za-z]", segs[1]):
        return []
    for seg in segs:
        seg = seg.strip().rstrip("*")
        if not seg:
            continue
        if seg in {"-", "–", "—"}:
            vals.append(0.0); continue
        if NUMSEG.match(seg):
            v = parse_num(seg)
            if v is not None:
                vals.append(v); continue
        if vals or len(seg) > 25 or re.search(r"[A-Za-z]{3,}", seg):
            if vals:
                break
            if re.search(r"[A-Za-z]{3,}", seg):   # note references such as "10.4" are allowed before numbers
                continue
        else:
            continue
    return vals


def ccy_scale_above(lines: list[str], idx: int, page_text: str) -> tuple[str | None, int | None]:
    """Nearest currency/scale marker above line idx on the page; falls back to the whole page."""
    def read(s: str):
        m = CCY_RX.search(s)
        if not m:
            return None, None
        c = m.group(1).upper().replace(" ", "")
        ccy = "ZWG" if c in ("ZWG", "ZIG") else "ZWL" if c.startswith(("ZWL", "ZW$", "RTGS")) else "USD"
        sc = m.group(2) or ""
        scale = 1_000_000 if re.match(r"million|mn|m", sc, re.I) else 1000 if "000" in sc else None
        if scale is None and THOUSAND_RX.search(s):
            scale = 1000
        return ccy, scale
    for j in range(idx, max(-1, idx - 80), -1):
        ccy, sc = read(lines[j])
        if ccy:
            if sc is None and any(THOUSAND_RX.search(lines[k]) for k in range(max(0, j - 3), min(len(lines), j + 3))):
                sc = 1000
            return ccy, sc                      # sc is None when the page states no scale
    ccy, sc = read(page_text)
    if ccy and sc is None and THOUSAND_RX.search(page_text):
        sc = 1000
    return (ccy, sc) if ccy else (None, None)


def header_info(lines: list[str], idx: int) -> dict:
    """Column header context above a value line: years, IAS 29 and group/company labels."""
    block = "\n".join(lines[max(0, idx - 80):idx])
    years = []
    for l in reversed(lines[max(0, idx - 80):idx]):
        ys = re.findall(r"\b(20\d\d)\b", l)
        if len(ys) >= 2 and not re.search(r"[a-z]{4,}.*[a-z]{4,}.*[a-z]{4,}", l):
            years = [int(y) for y in ys]; break
    return {"years": years, "ia": bool(re.search(r"in(?:fl)?ation[\s-]*adjust", block, re.I)) and bool(re.search(r"historic(?:al)?\b", block, re.I)),
            "grp": bool(re.search(r"\bgroup\b", block, re.I)) and bool(re.search(r"\bcompany\b", block, re.I))}


def pick_current(vals: list[float], hdr: dict, fy: int) -> tuple[float | None, str, str, float | None]:
    """Return (value, fee_basis, fee_scope, alternative value) from the numeric columns."""
    if not vals:
        return None, "", "", None
    ys = hdr["years"]
    cur = 0
    if len(ys) >= 2 and ys[0] < ys[1]:      # ascending year order: current year is the later column
        cur = 1
    if len(vals) >= 8 and hdr["ia"]:                                     # IA group, IA company, HC group, HC company
        return abs(vals[4 + cur]), "historical", "group", abs(vals[cur])
    if len(vals) >= 4 and hdr["ia"]:
        return abs(vals[2 + cur]), "historical", "group", abs(vals[cur])     # brief: record historical-cost fee
    if len(vals) >= 4 and hdr["grp"]:
        return abs(vals[cur]), "", "group", abs(vals[2 + cur])
    if len(vals) >= 4:
        return abs(vals[cur]), "", "first_of_4_columns", None
    return abs(vals[min(cur, len(vals) - 1)]), "", "", None


# ---------------------------------------------------------------- field extractors
def find_auditor_report(pages: list[str]) -> int | None:
    for i, p in enumerate(pages):
        if re.search(r"independent\s+auditor", p, re.I) and re.search(r"\bopinion\b", p, re.I) and re.search(r"we have audited", p, re.I):
            return i
    for i, p in enumerate(pages):
        if re.search(r"independent\s+auditor['’`]?s?\s+report", p, re.I):
            return i
    return None


def auditor_fields(pages: list[str], ar: int | None, fy_end: date | None) -> dict:
    out = {"auditor_firm": None, "opinion_type": None, "audit_report_date": None, "audit_report_date_method": None, "audit_partner": None,
           "audit_partner_paab_no": None, "auditor_report_page": None}
    if ar is None:
        return out
    txt = "\n".join(pages[ar:ar + 7])
    out["auditor_report_page"] = ar + 1
    head = "\n".join(pages[ar:ar + 2])
    if re.search(r"adverse\s+opinion", head, re.I):
        out["opinion_type"] = "adverse"
    elif re.search(r"disclaimer\s+of\s+opinion", head, re.I):
        out["opinion_type"] = "disclaimer"
    elif re.search(r"qualified\s+opinion", head, re.I):
        out["opinion_type"] = "qualified"
    elif re.search(r"\bopinion\b", head, re.I):
        out["opinion_type"] = "unmodified"
    # firm: mentions near "Chartered Accountants" first, else the most frequent in the report pages
    near = [txt[max(0, m.start() - 300):m.end() + 50] for m in re.finditer(r"chartered\s+accountants", txt, re.I)]
    for scope in (near, [txt]):
        counts = collections.Counter()
        for chunk in scope:
            for name, rx in FIRMS:
                counts[name] += len(re.findall(rx, chunk, re.I if name != "Ernst & Young" else 0))
        if counts and counts.most_common(1)[0][1] > 0:
            out["auditor_firm"] = counts.most_common(1)[0][0]; break
    flat = " ".join(txt.split())
    m = re.search(r"PAAB\s+(?:Practi[cs]ing\s+)?(?:Certificate\s+)?(?:Number|No\.?)\s*:?\s*(\d{3,5})|Practi[cs]ing\s+Certificate\s+(?:Number|No\.?)\s*:?\s*(\d{3,5})", flat, re.I)
    out["audit_partner_paab_no"] = (m.group(1) or m.group(2)) if m else None
    m = re.search(r"engagement\s+partner\s+(?:on|for|responsible\s+for)\s+the\s+audit\s+resulting\s+in\s+this\s+independent\s+auditor'?s'?\s+report\s+is\s+"
                  r"(?:Mr\.?\s+|Mrs\.?\s+|Ms\.?\s+)?([A-Z][A-Za-z'\-]+(?:\s+[A-Z][A-Za-z'\-\.]+){0,3})", flat)
    out["audit_partner"] = re.split(r"\s+(?:PAAB|Practi|Registered|Partner)\b|\.", m.group(1))[0].strip(" .") if m else None
    # report date: first plausible date in the signature block (after "Registered Public Auditor", "Chartered Accountants
    # (Zimbabwe)", the PAAB practising certificate or a "Date:" label); fallback: first plausible date after the first
    # "Chartered Accountants". Plausible = after the year-end, within 450 days, and not after the run date.
    def plausible(dt: date) -> bool:
        return bool(fy_end) and fy_end < dt <= min(fy_end + timedelta(days=450), RUN_DATE)

    def first_date(seg: str) -> date | None:
        for d in DATE_RX.finditer(seg):
            try:
                dt = date(int(d.group(3)), MON.index(d.group(2).lower()) + 1, int(d.group(1)))
            except ValueError:
                continue
            if plausible(dt):
                return dt
        return None
    found, method = None, None
    sig_txt = "\n".join(pages[ar:ar + 11])          # long key-audit-matter sections push the signature past 7 pages
    for m in re.finditer(r"registered\s+public\s+auditors?|chartered\s+accountants?\s*\(\s*[a-z ]{4,20}\)|practi[cs]ing\s+certificate|\bdate\s*:", sig_txt, re.I):
        found = first_date(sig_txt[m.end():m.end() + 400])
        if found:
            method = "signature_block"; break
    if not found:
        anchor = re.search(r"chartered\s+accountants", txt, re.I)
        found = first_date(txt[anchor.start():] if anchor else txt)
        method = "first_date_after_anchor" if found else None
    out["audit_report_date"] = found.isoformat() if found else None
    out["audit_report_date_method"] = method
    return out


def statement_value(pages: list[str], start: int, page_rx: str, line_rx: str) -> dict:
    """First value on a line matching line_rx, on a page matching page_rx, at or after page `start`."""
    order = list(range(start, len(pages))) + list(range(0, start))
    for i in order:
        p = pages[i]
        if not re.search(page_rx, p, re.I):
            continue
        lines = p.split("\n")
        for j, l in enumerate(lines):
            m = re.match(line_rx, l, re.I)
            if not m:
                continue
            vals = numbers_after(l, m.end())
            if not vals:
                continue
            hdr = header_info(lines, j)
            ccy, scale = ccy_scale_above(lines, j, p) or (None, None)
            cur = 1 if len(hdr["years"]) >= 2 and hdr["years"][0] < hdr["years"][1] else 0
            if len(vals) >= 4 and hdr["ia"]:
                v = vals[2 + cur]
            else:
                v = vals[min(cur, len(vals) - 1)]
            if not (1e3 <= abs(v) * (scale or 1) <= 1e15):
                continue
            return {"value": v, "ccy": ccy, "scale": scale, "page": i + 1, "ia_columns": hdr["ia"] and len(vals) >= 4}
    return {}


def fee_candidates(pages: list[str], fy: int) -> list[dict]:
    cands = []
    for i, p in enumerate(pages):
        lines = p.split("\n")
        notes_page = bool(re.search(r"notes\s+to\s+the|for\s+the\s+year\s+ended", p, re.I))
        for j, l in enumerate(lines):
            m = FEE_RX.search(l)
            if not m or FEE_EXCLUDE.search(l):
                continue
            vals = numbers_after(l, m.end())
            mode = "same_line"
            if not vals:   # heading only: read the value lines below, in the same text column
                col = max(0, m.start() - 6)
                found = []
                for k in range(j + 1, min(j + 9, len(lines))):
                    part = lines[k][col:] if len(lines[k]) > col else ""
                    if FEE_EXCLUDE.search(part) or re.search(r"appoint|resolution|ordinary business|special business", part, re.I):
                        continue
                    lm = re.search(r"(total|group|statutory|current\s+year|financial\s+statements?|audit[a-z ]*?(?:fees?|services)|external)", part, re.I)
                    v = numbers_after(part, lm.end()) if lm else []
                    if not v and not lm and re.match(r"^\s*[\d(]", part):
                        v = numbers_after(part, 0)
                    if v:
                        found.append((k, bool(lm and re.match(r"total", lm.group(1), re.I)), v))
                    if lm and FEE_RX.search(part) is None and re.match(r"^\s*\d+(\.\d+)?\s+[A-Z]", part):
                        break
                if found:
                    k, _, vals = sorted(found, key=lambda f: (not f[1], f[0]))[0]
                    mode = "lookahead"; l = lines[k][col:]
            if not vals:
                continue
            hdr = header_info(lines, j)
            ccy, scale = ccy_scale_above(lines, j, p) or (None, None)
            fee, basis, scope, alt = pick_current(vals, hdr, fy)
            if not fee:
                continue
            cur = 1 if len(hdr["years"]) >= 2 and hdr["years"][0] < hdr["years"][1] else 0
            prior_idx = (5 - cur if len(vals) >= 8 and hdr["ia"] else 3 - cur if len(vals) >= 4 and hdr["ia"] else 1 - cur) if len(vals) >= 2 else None
            prior = abs(vals[prior_idx]) if prior_idx is not None and prior_idx < len(vals) else None
            score = 3 + (2 if notes_page else 0) + (1 if re.search(r"statutory|financial statement|current year|external", l, re.I) else 0) \
                - (2 if re.search(r"non-?audit|other services|tax|consult", l, re.I) else 0) - (1 if mode == "lookahead" else 0)
            split = any((parse_num(x) or 0) > 1e11 for x in re.split(r"\s{2,}", l.strip()) if NUMSEG.match(x.strip()))
            cands.append({"page": i + 1, "line": " ".join(l.split())[:200], "values": vals, "split": split, "fee": fee, "fee_basis": basis, "fee_scope": scope,
                          "fee_alt": alt, "prior": prior, "ccy": ccy, "scale": scale, "mode": mode, "score": score, "years": hdr["years"]})
    if not cands:   # fallback: AGM resolution printed inside the annual report
        for i, p in enumerate(pages):
            for m in AGM_FEE_RX.finditer(" ".join(p.split())):
                v = parse_num(m.group(2).replace(" ", ""))
                if v:
                    c = (m.group(1) or "").upper()
                    ccy = "USD" if c in ("US$", "USD", "$") else ("ZWG" if c in ("ZWG", "ZIG") else ("ZWL" if c == "ZWL" else None))
                    cands.append({"page": i + 1, "line": m.group(0)[:200], "values": [v], "fee": v, "fee_basis": "", "fee_scope": "agm_resolution",
                                  "fee_alt": None, "prior": None, "ccy": ccy, "scale": 1, "mode": "agm_resolution", "score": 2, "years": []})
                    break
    return cands


def ye_from_text(text: str) -> date | None:
    c = collections.Counter()
    for m in YE_RX.finditer(text):
        try:
            c[date(int(m.group(3)), MON.index(m.group(2).lower()) + 1, int(m.group(1)))] += 1
        except ValueError:
            pass
    return c.most_common(1)[0][0] if c else None


# ---------------------------------------------------------------- main panel build
def fy_avg_rate(fx: pd.DataFrame, ccy: str, fy_end: str | None) -> float | None:
    """Average LCU per USD over the 12 months to fy_end, using only months quoted in the same currency."""
    if ccy == "USD":
        return 1.0
    if not fy_end or fx is None:
        return None
    end = pd.Timestamp(fy_end)
    w = fx[(fx["currency"] == ccy) & (pd.to_datetime(fx["period_start"]) > end - pd.DateOffset(months=12)) & (pd.to_datetime(fx["period_start"]) <= end)]
    return float(w["avg_lcu_per_usd"].mean()) if len(w) else None


def build_panel(fx: pd.DataFrame | None = None):
    d1 = pd.read_csv(REF / "D1_listed_universe.csv", dtype=str, keep_default_na=False)
    d1["tk"] = d1["ticker"].str.split(".").str[0]
    core = d1[d1["in_core_sample"] == "yes"]
    man = pd.read_csv(REF / "D2_annual_report_manifest_v2.csv", dtype=str, keep_default_na=False)
    man = man[man["duplicate_of"] == ""]
    ovr = pd.read_csv(REF / "manual_overrides.csv", dtype=str, keep_default_na=False) if (REF / "manual_overrides.csv").exists() else \
        pd.DataFrame(columns=["ticker", "fy", "field", "value", "page", "note"])

    docs = []   # one row per unique PDF with detected year-end
    for _, r in man.iterrows():
        pdf = BASE / r["folder"] / r["file"]
        if not pdf.exists():
            continue
        pages = pdf_text(pdf)
        text = "\n".join(pages)
        ye = ye_from_text(text)
        label = re.search(r"_AF(\d{4})_|_(\d{4})_AR", r["file"])
        fy = ye.year if ye else int(next(g for g in label.groups() if g)) if label else None
        ocr = (WORK / f"{pdf.parent.name}__{pdf.stem}.ocr").exists()
        docs.append({"tk": r["ticker"], "fy": fy, "ye": ye, "pdf": pdf, "pages": pages, "chars": len(text), "n_pages": len(pages), "ocr": ocr,
                     "url": r["url"], "row": r})
    cand_rows, panel, rejects = [], [], []
    for _, iss in core.iterrows():
        tk = iss["tk"]
        for fy in FYS:
            key = {"ticker": iss["ticker"], "tk": tk, "exchange": iss["exchange"], "fy": fy}
            if tk in EXCLUDED:
                rejects.append({**key, "reject_reason": "excluded_issuer", "detail": EXCLUDED[tk]}); continue
            if tk in PRE_LISTING and fy < PRE_LISTING[tk]:
                rejects.append({**key, "reject_reason": "pre_listing_year", "detail": f"first listed FY {PRE_LISTING[tk]}"}); continue
            ds = [d for d in docs if d["tk"] == tk and d["fy"] == fy]
            if not ds:
                reason = "no_report_published" if tk in NO_REPORT_CODE else "no_report_found"
                rejects.append({**key, "reject_reason": reason, "detail": "no annual report for this FY in D2"}); continue
            best, best_c, best_score = None, [], -1
            for d in ds:
                if d["chars"] < 200 * max(d["n_pages"], 1) // 10:
                    continue
                cs = fee_candidates(d["pages"], fy)
                s = max([c["score"] for c in cs], default=0) * 10 + (1 if d["ye"] else 0)
                if s > best_score:
                    best, best_c, best_score = d, cs, s
            if best is None:
                rejects.append({**key, "reject_reason": "needs_ocr", "detail": "; ".join(d["pdf"].name for d in ds)}); continue
            pages = best["pages"]
            for c in best_c:
                cand_rows.append({"ticker": iss["ticker"], "fy": fy, "file": best["pdf"].name, **{k: c[k] for k in ("page", "score", "mode", "fee", "fee_basis", "fee_scope", "fee_alt", "ccy", "scale", "line")}, "values": " | ".join(f"{v:,.0f}" for v in c["values"])})
            ar = find_auditor_report(pages)
            aud = auditor_fields(pages, ar, best["ye"])
            start = ar if ar is not None else 0
            ta = statement_value(pages, start, r"statement\s+of\s+financial\s+position|balance\s+sheet", r"^\s*total\s+assets\b")
            tl = statement_value(pages, start, r"statement\s+of\s+financial\s+position|balance\s+sheet", r"^\s*total\s+liabilities\b")
            rev = statement_value(pages, start, r"profit\s+or\s+loss|income\s+statement|comprehensive\s+income", r"^\s*(revenue|turnover|total\s+income|insurance\s+revenue)\b")
            ni = statement_value(pages, start, r"profit\s+or\s+loss|income\s+statement|comprehensive\s+income",
                                 r"^\s*\(?(?:profit|loss)\)?\s*(?:/\s*\(?(?:profit|loss)\)?)?\s+for\s+the\s+(?:year|period)\b")
            text = "\n".join(pages)
            row = {**key, "_cands": best_c, "text_source": "ocr" if best["ocr"] else "pdf_text",
                   "fy_end": best["ye"].isoformat() if best["ye"] else None, "primary_file": best["pdf"].name,
                   "source_url": best["url"], "n_candidate_lines": len(best_c)}
            top = sorted(best_c, key=lambda c: (-c["score"], c["page"]))[0] if best_c else None
            flags = []
            if top:
                sc = top["scale"]
                if sc is None and ta and ta.get("scale") and ta.get("ccy") == top["ccy"]:
                    sc = ta["scale"]; flags.append("fee_scale_from_statements")
                elif sc is None:
                    sc = 1; flags.append("fee_scale_assumed_units")
                row.update({"audit_fee": top["fee"] * sc if top["fee"] is not None else None, "audit_fee_ccy": top["ccy"],
                            "audit_fee_scale": sc, "fee_basis": top["fee_basis"] or ("inflation_adjusted_or_single" if "ZWL" == top["ccy"] else "as_reported"),
                            "fee_scope": top["fee_scope"] or "as_reported", "audit_fee_alt": (top["fee_alt"] * sc) if top["fee_alt"] is not None else None,
                            "fee_page": top["page"], "fee_line": top["line"], "fee_mode": top["mode"],
                            "audit_fee_prior_col": top["prior"] * sc if top.get("prior") is not None else None})
            for name, d in (("total_assets", ta), ("total_liabilities", tl), ("revenue", rev), ("net_income", ni)):
                if d:
                    row[name] = d["value"] * (d["scale"] or 1)
                    row[f"{name}_scale"] = d["scale"] or 1
                    row[f"{name}_ccy"] = d["ccy"]
                    row[f"{name}_page"] = d["page"]
            row["presentation_ccy"] = ta.get("ccy") if ta else None
            row["ias29_applied"] = bool(ta.get("ia_columns")) or bool(re.search(r"in(?:fl)?ation[\s-]*adjust", text, re.I) and re.search(r"IAS\s*29", text))
            row.update(aud)
            row["auditor_network"] = ("Big4" if aud["auditor_firm"] in BIG4 else "other") if aud["auditor_firm"] else None
            row["loss_flag"] = (row.get("net_income") is not None and row["net_income"] < 0)
            # ---------------- manual overrides
            o = ovr[(ovr["ticker"] == iss["ticker"]) & (ovr["fy"] == str(fy))]
            row["override_fields"] = ";".join(o["field"]) if len(o) else ""
            status_override = None
            for _, orow in o.iterrows():
                v = orow["value"]
                if orow["field"] == "status":          # e.g. fee_not_disclosed: hand-checked, final reject reason
                    status_override = v
                    continue
                if orow["field"] == "add_flag":        # e.g. short_period_10m: appended to the computed flags
                    flags.append(v)
                    continue
                row[orow["field"]] = float(v) if re.fullmatch(r"-?\d+(\.\d+)?", v) else v
            if "audit_report_date" in row["override_fields"]:
                row["audit_report_date_method"] = "manual" if row.get("audit_report_date") else None
                row["audit_report_date"] = row.get("audit_report_date") or None
            if row.get("audit_report_date") and row.get("fy_end"):
                row["audit_lag_days"] = (date.fromisoformat(row["audit_report_date"]) - date.fromisoformat(row["fy_end"])).days
            # ---------------- validation
            reason = None
            if row.get("audit_fee") in (None, 0):
                reason = "fee_not_found"
            elif not row.get("audit_fee_ccy"):
                if row.get("presentation_ccy"):
                    row["audit_fee_ccy"] = row["presentation_ccy"]; flags.append("fee_ccy_from_statements")
                else:
                    reason = "currency_unknown"
            row["total_assets_status"] = "not_found" if not row.get("total_assets") else "not_comparable"
            if reason is None and row.get("total_assets") and row.get("total_assets_ccy") == row.get("audit_fee_ccy"):
                ratio = row["audit_fee"] / abs(row["total_assets"])
                row["fee_to_assets"] = ratio
                row["total_assets_status"] = "ok" if 1e-5 <= ratio <= 0.02 else "review"
                if row["total_assets_status"] == "review":
                    flags.append("fee_to_assets_out_of_range")
            elif reason is None:
                flags.append("fee_assets_not_comparable")
            rate = fy_avg_rate(fx, row.get("audit_fee_ccy"), row.get("fy_end")) if reason is None else None
            if rate:
                row["audit_fee_usd_check"] = row["audit_fee"] / rate
                row["usd_check_rate_source"] = "IMF ER FY-average (validation only)"
                if reason is None and not (1_000 <= row["audit_fee_usd_check"] <= 5_000_000):
                    reason = "fee_usd_implausible"
            elif reason is None:
                flags.append("no_fx_for_check")
            if top and top["mode"] == "agm_resolution":
                flags.append("fee_from_agm_resolution")
            if top and top.get("split"):
                flags.append("run_together_columns_split")
            if best["ocr"]:
                flags.append("ocr_text")
            if top and re.search(r"expenses|related\s+costs|accounting|and\s+other|other\s+services", top["line"], re.I):
                flags.append("fee_label_includes_other_costs")
            if reason is None and best["ocr"] and top and len(top["values"]) >= 4 and top["fee_basis"] != "historical":
                reason = "ocr_columns_unverified"
            if top and top["fee_scope"] == "first_of_4_columns":
                flags.append("four_columns_unlabelled")
            if row.get("fy_end") is None:
                flags.append("fy_from_label")
            if "audit_fee" in row["override_fields"]:
                reason = None if row.get("audit_fee") else reason
                flags = [f for f in flags if f not in ("four_columns_unlabelled", "fee_scale_assumed_units", "fee_scale_from_statements")] + ["manual_override"]
            elif row["override_fields"]:
                flags.append("manual_override")
            if status_override:
                reason = status_override
            row["flags"] = ";".join(flags)
            row["extraction_confidence"] = ("high" if (reason is None and row.get("total_assets_status") == "ok" and top and top["mode"] == "same_line"
                                                       and top["score"] >= 5 and not set(flags) - {"fee_scale_from_statements", "fee_scale_assumed_units"} and not best["ocr"]) else "medium" if reason is None else "low")
            if reason is None and "audit_fee" in row["override_fields"]:
                row["extraction_confidence"] = "high"          # value read from the page by hand (see manual_overrides.csv)
            row.update({"source_id": "D2", "source_file": best["pdf"].name, "loaded_at": LOADED_AT})
            if reason:
                rejects.append({**row, "reject_reason": reason, "detail": row.get("fee_line", "")})
            else:
                panel.append(row)
    # cross-year check (rule R12): a fee in USD or ZWG should equal the prior-year column of the next year's report.
    # ZWL inflation-adjusted comparatives are restated, so ZWL rows are compared but never changed.
    by = {(r["ticker"], r["fy"]): r for r in panel}
    for r in panel:
        nxt = by.get((r["ticker"], r["fy"] + 1))
        if not (nxt and nxt.get("audit_fee_prior_col") and nxt.get("audit_fee_ccy") == r.get("audit_fee_ccy") and r.get("audit_fee")):
            continue
        target = nxt["audit_fee_prior_col"]
        r["fee_next_report_comparative"] = target
        ok = abs(target - r["audit_fee"]) <= 0.01 * r["audit_fee"]
        if "audit_fee" in r["override_fields"]:          # hand-verified value: compare only, never replace
            r["next_report_prior_match"] = ok
            if not ok and r["audit_fee_ccy"] in ("USD", "ZWG"):
                r["flags"] = ";".join(filter(None, [r["flags"], "cross_year_mismatch"]))
            continue
        if not ok and r.get("fee_mode") == "agm_resolution" and r["audit_fee_ccy"] in ("USD", "ZWG"):
            r.update({"audit_fee": target, "fee_mode": "next_report_comparative", "fee_scope": nxt.get("fee_scope") or "as_reported",
                      "fee_line": f"prior-year column of {nxt['primary_file']} p{nxt.get('fee_page')} (AGM resolution amount was company-only)"})
            ok = True
        if not ok and r["audit_fee_ccy"] in ("USD", "ZWG"):
            alt = [c for c in r["_cands"] if c["fee"] and abs(c["fee"] * (c["scale"] or r["audit_fee_scale"]) - target) <= 0.01 * target]
            if alt:
                c = alt[0]
                r.update({"audit_fee": c["fee"] * (c["scale"] or r["audit_fee_scale"]), "fee_page": c["page"], "fee_line": c["line"],
                          "fee_mode": "cross_year_selected", "fee_scope": c["fee_scope"] or "as_reported"})
                ok = True
            else:
                r["flags"] = ";".join(filter(None, [r["flags"], "cross_year_mismatch"]))
                r["extraction_confidence"] = "medium"
        r["next_report_prior_match"] = ok
    # fill fee_not_found years from the next report's audited comparative (USD/ZWG only)
    keep = []
    for r in rejects:
        nxt = by.get((r["ticker"], r["fy"] + 1))
        # a ZWG comparative cannot stand in for a fiscal year that ended before ZWG existed (April 2024)
        ccy_ok = nxt and (nxt.get("audit_fee_ccy") == "USD" or (nxt.get("audit_fee_ccy") == "ZWG" and (r.get("fy_end") or "") >= "2024-04-01"))
        if r["reject_reason"] == "fee_not_found" and nxt and nxt.get("audit_fee_prior_col") and ccy_ok \
                and nxt.get("fee_basis") != "historical":
            r = {k: v for k, v in r.items() if k not in ("reject_reason", "detail")}
            r.update({"audit_fee": nxt["audit_fee_prior_col"], "audit_fee_ccy": nxt["audit_fee_ccy"], "audit_fee_scale": nxt["audit_fee_scale"],
                      "fee_basis": "as_reported", "fee_scope": nxt.get("fee_scope"), "fee_page": None, "fee_mode": "next_report_comparative",
                      "fee_line": f"prior-year column of {nxt['primary_file']} p{nxt.get('fee_page')}", "extraction_confidence": "medium",
                      "flags": ";".join(filter(None, [r.get("flags", ""), "fee_from_next_report"]))})
            panel.append(r)
        else:
            keep.append(r)
    rejects[:] = keep
    # R12/R13 can change a fee after validation: recompute the USD check and the size ratio so they describe the final fee
    for r in panel:
        rate = fy_avg_rate(fx, r.get("audit_fee_ccy"), r.get("fy_end"))
        if rate and r.get("audit_fee"):
            r["audit_fee_usd_check"] = r["audit_fee"] / rate
        if r.get("total_assets") and r.get("total_assets_ccy") == r.get("audit_fee_ccy") and r.get("audit_fee"):
            r["fee_to_assets"] = r["audit_fee"] / abs(r["total_assets"])
            r["total_assets_status"] = "ok" if 1e-5 <= r["fee_to_assets"] <= 0.02 else "review"
    # rule R19: within-issuer outlier on the USD validation value (catches '000 scale and company-only picks)
    by_tk = collections.defaultdict(list)
    for r in panel:
        if r.get("audit_fee_usd_check"):
            by_tk[r["ticker"]].append(r["audit_fee_usd_check"])
    for r in panel:
        vals = by_tk.get(r["ticker"], [])
        if len(vals) >= 3 and r.get("audit_fee_usd_check"):
            med = sorted(vals)[len(vals) // 2]
            if not (0.1 <= r["audit_fee_usd_check"] / med <= 10):
                r["flags"] = ";".join(filter(None, [r.get("flags", ""), "fee_usd_outlier_within_issuer"]))
                if "audit_fee" not in r.get("override_fields", ""):
                    r["extraction_confidence"] = "medium"
    for r in panel + rejects:
        r.pop("_cands", None)
    return panel, rejects, cand_rows


# ---------------------------------------------------------------- reference files
def clean_reference():
    log = {}
    fx = pd.read_csv(REF / "D5_imf_er_monthly.csv", dtype=str)
    p = pd.PeriodIndex(fx["period"].str.replace("-M", "-"), freq="M")
    fx["period_start"], fx["period_end"] = p.start_time.strftime("%Y-%m-%d"), p.end_time.strftime("%Y-%m-%d")
    fx["currency"] = ["ZWL" if s < "2024-04-01" else "ZWG" for s in fx["period_start"]]
    fx["avg_lcu_per_usd"] = 1 / pd.to_numeric(fx["avg_usd_per_lcu"])
    fx["eop_lcu_per_usd"] = 1 / pd.to_numeric(fx["eop_usd_per_lcu"])
    fx["rate_source"], fx["source_id"], fx["source_file"], fx["loaded_at"] = "IMF ER ZWE.USD_XDC PA_RT/EOP_RT (inverted)", "D5", "D5_imf_er_monthly.csv", LOADED_AT
    bad = fx["period_start"] > "2026-10-31"
    cols = ["period_start", "period_end", "currency", "avg_lcu_per_usd", "eop_lcu_per_usd", "rate_source", "source_id", "source_file", "loaded_at"]
    fx[~bad][cols].to_csv(CLEAN / "fx_monthly.csv", index=False)
    fx[bad].assign(reject_reason="period_after_data_vintage")[cols + ["reject_reason"]].to_csv(REJECTS / "fx_monthly_rejects.csv", index=False)
    log["D5 fx_monthly"] = (len(fx), int((~bad).sum()), int(bad.sum()))

    cpi = pd.read_csv(REF / "D6_fred_CPIAUCSL.csv", dtype=str)
    cpi.columns = ["period_start", "cpi_index"]
    cpi["cpi_index"] = pd.to_numeric(cpi["cpi_index"], errors="coerce")
    cpi["index_base"], cpi["series_id"] = "1982-84=100", "CPIAUCSL"
    cpi["source_id"], cpi["source_file"], cpi["loaded_at"] = "D6", "D6_fred_CPIAUCSL.csv", LOADED_AT
    bad = cpi["cpi_index"].isna()
    cpi[~bad].to_csv(CLEAN / "us_cpi_monthly.csv", index=False)
    cpi[bad].assign(reject_reason="missing_value").to_csv(REJECTS / "us_cpi_monthly_rejects.csv", index=False)
    log["D6 us_cpi_monthly"] = (len(cpi), int((~bad).sum()), int(bad.sum()))

    d1 = pd.read_csv(REF / "D1_listed_universe.csv", dtype=str, keep_default_na=False)
    d1["tk"] = d1["ticker"].str.split(".").str[0]
    d1["panel_status"] = ["excluded: " + EXCLUDED[t] if t in EXCLUDED else ("core" if c == "yes" else "not core: " + lt)
                          for t, c, lt in zip(d1["tk"], d1["in_core_sample"], d1["listing_type"])]
    d1["first_listed_fy"] = d1["tk"].map(PRE_LISTING)
    d1["source_id"], d1["source_file"], d1["loaded_at"] = "D1", "D1_listed_universe.csv", LOADED_AT
    d1.drop(columns=["tk", "fy_ends_with_report"]).to_csv(CLEAN / "issuer.csv", index=False)
    log["D1 issuer"] = (len(d1), len(d1), 0)

    ev = pd.read_csv(REF / "D7_audit_market_events.csv", dtype=str, keep_default_na=False)
    ev["source_id"], ev["source_file"], ev["loaded_at"] = "D7", "D7_audit_market_events.csv", LOADED_AT
    ev.to_csv(CLEAN / "audit_market_event.csv", index=False)
    log["D7 audit_market_event"] = (len(ev), len(ev), 0)

    agm = pd.read_csv(REF / "D4_agm_notice_manifest.csv", dtype=str, keep_default_na=False)
    rows, bad = [], []
    for _, r in agm.iterrows():
        pdf = RAW / "agm" / r["file"]
        if not pdf.exists():
            bad.append({**r, "reject_reason": "file_missing"}); continue
        t = " ".join("\n".join(pdf_text(pdf)).split())
        if len(t) < 200:
            bad.append({**r, "reject_reason": "needs_ocr"}); continue
        firm = next((n for n, rx in FIRMS if re.search(rx, t, re.I if n != "Ernst & Young" else 0)), None)
        fee = re.search(r"remuneration[^.]{0,200}?(US\$|USD|ZWG|ZWL|ZiG)\s?([\d][\d ,]*(?:\.\d+)?)", t, re.I)
        ten = re.search(r"\b(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|\d{1,2}(?:st|nd|rd|th)?)\s+(?:consecutive\s+)?year", t, re.I)
        # notice date: the date in the ZSE document name ("... - 01 Nov 2023") first; else the first date in the text
        # between 2020-07-01 and 90 days after the run date (older dates in a notice are history, not the notice date)
        dates, date_src = [], None
        dn = re.search(r"\b(\d{1,2})\s+([A-Za-z]{3,9})\s+(20\d\d)\b", r["doc_name"])
        if dn and dn.group(2)[:3].lower() in [x[:3] for x in MON]:
            try:
                dates, date_src = [date(int(dn.group(3)), [x[:3] for x in MON].index(dn.group(2)[:3].lower()) + 1, int(dn.group(1)))], "doc_name"
            except ValueError:
                pass
        if not dates:
            for d, m, y in DATE_RX.findall(t):
                try:
                    dt = date(int(y), MON.index(m.lower()) + 1, int(d))
                except ValueError:
                    continue
                if date(2020, 7, 1) <= dt <= RUN_DATE + timedelta(days=90):
                    dates, date_src = [dt], "text"; break
        rows.append({"ticker": r["ticker"], "notice_file": r["file"], "doc_name": r["doc_name"],
                     "meeting_or_notice_date": dates[0].isoformat() if dates else None, "notice_date_source": date_src, "auditor_named": firm,
                     "fee_stated_ccy": fee.group(1).upper().replace("US$", "USD") if fee else None,
                     "fee_stated": parse_num(fee.group(2)) if fee else None,
                     "tenure_phrase": ten.group(0) if ten else None, "source_id": "D4", "source_file": r["file"], "loaded_at": LOADED_AT})
    pd.DataFrame(rows).to_csv(CLEAN / "agm_notice.csv", index=False)
    pd.DataFrame(bad).to_csv(REJECTS / "agm_notice_rejects.csv", index=False)
    log["D4 agm_notice"] = (len(agm), len(rows), len(bad))
    return log


if __name__ == "__main__":
    for d in (CLEAN, REJECTS, REVIEW):
        d.mkdir(exist_ok=True)
    log = clean_reference()
    fx = pd.read_csv(CLEAN / "fx_monthly.csv")
    panel, rejects, cands = build_panel(fx)
    pd.DataFrame(panel).drop(columns=["tk"]).to_csv(CLEAN / "audit_fee_panel.csv", index=False)
    pd.DataFrame(rejects).drop(columns=["tk"], errors="ignore").to_csv(REJECTS / "audit_fee_panel_rejects.csv", index=False)
    pd.DataFrame(cands).to_csv(REVIEW / "fee_candidate_lines.csv", index=False)
    # review queue: every rejected issuer-year that has a report, plus accepted rows whose size or columns need a look
    q = []
    todo = {"fee_not_found": "Find the audit-fee note (labels vary: auditors' remuneration, professional fees, audit and other services).",
            "fee_usd_implausible": "Check the scale (units vs '000) and currency of the fee line; the page header may state ZWG'000.",
            "currency_unknown": "Read the currency and scale from the statement header on the fee page.",
            "needs_ocr": "Image-only report: run with --ocr or read the fee note on screen.",
            "ocr_columns_unverified": "OCR text with 4+ columns and no IAS 29 header found: read the fee note and give the historical-cost current-year value."}
    for r in rejects:
        if r["reject_reason"] in todo:
            q.append({"ticker": r["ticker"], "fy": r["fy"], "issue": r["reject_reason"], "file": r.get("primary_file") or r.get("detail"),
                      "page": r.get("fee_page"), "extracted": r.get("audit_fee"), "ccy": r.get("audit_fee_ccy"), "line": r.get("fee_line"), "action": todo[r["reject_reason"]]})
    for r in panel:
        if r.get("total_assets_status") in ("review", "not_found") or "four_columns_unlabelled" in r.get("flags", ""):
            q.append({"ticker": r["ticker"], "fy": r["fy"], "issue": "size_or_columns", "file": r["primary_file"], "page": r.get("total_assets_page") or r.get("fee_page"),
                      "extracted": r.get("total_assets"), "ccy": r.get("total_assets_ccy"), "line": r.get("fee_line"),
                      "action": "Confirm total assets (current year, group, same basis as the fee) and the fee column."})
    pd.DataFrame(q).to_csv(REVIEW / "review_queue.csv", index=False)
    if not (REF / "manual_overrides.csv").exists():
        pd.DataFrame(columns=["ticker", "fy", "field", "value", "page", "note"]).to_csv(REF / "manual_overrides.csv", index=False)
    n_in = len(panel) + len(rejects)
    print(f"D3 audit_fee_panel: in={n_in} out={len(panel)} rejected={len(rejects)} -> clean/audit_fee_panel.csv")
    print("   reject reasons:", dict(collections.Counter(r['reject_reason'] for r in rejects)))
    print("   confidence:", dict(collections.Counter(r['extraction_confidence'] for r in panel)))
    print(f"   review queue: {len(q)} items -> review/review_queue.csv")
    for k, (i, o, r) in log.items():
        print(f"{k}: in={i} out={o} rejected={r}")
        assert i == o + r, f"row count mismatch in {k}"
    print("RUN OK", LOADED_AT)
