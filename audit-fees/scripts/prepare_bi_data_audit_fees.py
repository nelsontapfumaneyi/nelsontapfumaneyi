"""UMFDOP Agent 5 - audit fees - build the BI data files (helper columns only; no new analytics).

Run: python prepare_bi_data_audit_fees.py <results_dir> <data_dir>
Inputs (results_dir): result_findings.csv, result_fee_summary.csv, result_drivers.csv, result_switchers.csv,
                      result_metrics.csv, agent4_input.csv, panel_coverage.csv (mart.v_panel_coverage export),
                      issuer.csv (mart.v_issuer export)
Outputs (data_dir):   findings, fee_panel, fee_summary, drivers, switchers, metrics, coverage, dim_year, dim_issuer
                      (.csv, UTF-8)
Helper columns are labels, row ids and copies; every number is copied from Agent 3 or Agent 4 output unchanged.
Audit partner names are not carried over (personal data; the files may go to Tableau Public).
"""
import os
import sys

import pandas as pd

RES, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)


def tf(s):
    return s.map({"t": "true", "f": "false", True: "true", False: "false"})


f = pd.read_csv(f"{RES}/result_findings.csv")
f.insert(0, "row_id", range(len(f)))
f.to_csv(f"{OUT}/findings.csv", index=False)

p = pd.read_csv(f"{RES}/agent4_input.csv")
p["auditor_label"] = p["auditor_firm"].fillna("Not identified")
grp = p["auditor_network"].map({"Big4": "Big 4"})
grp = grp.fillna(p["auditor_firm"].map({"Axcentium": "Axcentium"}))
grp = grp.fillna(p["auditor_firm"].notna().map({True: "Other firm", False: "Not identified"}))
p["auditor_group"] = grp
p["opinion_label"] = p["opinion_type"].fillna("not identified")
for c in ("is_big4", "opinion_modified", "ias29_applied", "loss_flag"):
    p[c] = tf(p[c])
keep = ["ticker", "company", "exchange", "fy", "fy_end", "auditor_label", "auditor_group", "auditor_network", "is_big4",
        "opinion_label", "opinion_modified", "ias29_applied", "loss_flag", "audit_lag_days", "audit_fee", "audit_fee_ccy",
        "fee_basis", "fee_conversion_rule", "audit_fee_usd", "audit_fee_usd_fy_avg", "audit_fee_usd_closing",
        "audit_fee_usd_real_2025", "audit_fee_usd_closing_real_2025", "total_assets_usd", "total_assets_status",
        "extraction_confidence"]
p[keep].to_csv(f"{OUT}/fee_panel.csv", index=False)

pd.read_csv(f"{RES}/result_fee_summary.csv").to_csv(f"{OUT}/fee_summary.csv", index=False)

d = pd.read_csv(f"{RES}/result_drivers.csv")
labels = {"ln_assets": "Size: ln total assets (elasticity)", "is_big4": "Big 4 auditor", "opinion_modified": "Modified opinion",
          "ias29_applied": "IAS 29 applied", "loss_flag": "Loss year", "ln_lag": "Audit lag: ln days (elasticity)",
          "forced_switch_deloitte_pwc": "Forced switch (Deloitte/PwC clients)", "fy2022": "FY2022", "fy2023": "FY2023",
          "fy2024": "FY2024", "fy2025": "FY2025", "const": "Constant"}
d["feature_label"] = d["feature"].map(labels).fillna(d["feature"])
d.insert(0, "row_id", range(len(d)))
d.to_csv(f"{OUT}/drivers.csv", index=False)

s = pd.read_csv(f"{RES}/result_switchers.csv")
s["group"] = s["treated"].map({1: "Forced to switch (Deloitte/PwC in FY2023)", 0: "Other auditors"})
s.to_csv(f"{OUT}/switchers.csv", index=False)

m = pd.read_csv(f"{RES}/result_metrics.csv")
m.insert(0, "row_id", range(len(m)))
m.to_csv(f"{OUT}/metrics.csv", index=False)

c = pd.read_csv(f"{RES}/panel_coverage.csv")
c["status_label"] = c["panel_status"].map({"fee_accepted": "Fee in panel", "fee_not_disclosed": "Fee not disclosed",
                                            "no_report_found": "Report not found", "no_report_published": "No report published",
                                            "pre_listing_year": "Before listing", "excluded_issuer": "Excluded"})
c.to_csv(f"{OUT}/coverage.csv", index=False)

pd.DataFrame({"fy": [2021, 2022, 2023, 2024, 2025], "fy_label": ["FY2021", "FY2022", "FY2023", "FY2024", "FY2025"]}) \
    .to_csv(f"{OUT}/dim_year.csv", index=False)
i = pd.read_csv(f"{RES}/issuer.csv")
i["in_core_sample"] = tf(i["in_core_sample"])
i = i[i["ticker"].isin(c["ticker"]) | i["ticker"].isin(p["ticker"])]      # issuers that appear in the panel or coverage
i.to_csv(f"{OUT}/dim_issuer.csv", index=False)
print("ok", sorted(os.listdir(OUT)))
