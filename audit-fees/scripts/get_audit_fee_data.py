"""Download the audit-fee project's annual reports (D2) and AGM notices (D4).

Run (Python 3.10+, Windows/Mac/Linux) from the folder holding the manifests:
    python get_audit_fee_data.py
Reads D2_annual_report_manifest_v2.csv (columns folder,file,url; rows with duplicate_of set are skipped)
and D4_agm_notice_manifest.csv (columns file,url -> raw/agm/). Skips files already downloaded and
checks every file starts with %PDF. Writes get_log.csv. AfricanFinancials copies download from their
Google Drive embeds (drive.usercontent.google.com).
"""
import csv, pathlib, time, urllib.parse, urllib.request, concurrent.futures as cf
UA = {"User-Agent": "Mozilla/5.0 (research; audit-fee study)"}
jobs = []
for r in csv.DictReader(open("D2_annual_report_manifest_v2.csv", encoding="utf-8")):
    if r["url"] and not r["duplicate_of"]:
        jobs.append((r["folder"], r["file"], r["url"]))
for r in csv.DictReader(open("D4_agm_notice_manifest.csv", encoding="utf-8")):
    if r["url"]:
        jobs.append(("raw/agm", r["file"], r["url"]))
def get(job):
    folder, name, url = job
    p = pathlib.Path(folder) / name; p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists() and p.stat().st_size > 0:
        return (name, "exists", url)
    status = "?"
    for attempt in range(3):
        try:
            data = urllib.request.urlopen(urllib.request.Request(urllib.parse.quote(url, safe=":/?=&%"), headers=UA), timeout=300).read()
            status = "ok" if data[:4] == b"%PDF" else "not_pdf"
            if status == "ok": p.write_bytes(data)
            break
        except Exception as e:
            status = f"error:{type(e).__name__}"; time.sleep(5)
    print(status, name, flush=True)
    return (name, status, url)
with cf.ThreadPoolExecutor(4) as ex:
    log = list(ex.map(get, jobs))
with open("get_log.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["file", "status", "url"]); w.writerows(log)
print(sum(s in ("ok", "exists") for _, s, _ in log), "of", len(log), "files present")
