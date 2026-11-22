"""UMFDOP Agent 4 - audit-fee determinants, ZSE/VFEX FY2021-FY2025 (brief 2026-11-18, BQ1-BQ4).

Input : results/agent4_input.csv  (sql/05_agent4_extract.sql, from mart.v_audit_fee_usd)
Output: results/result_metrics.csv, result_drivers.csv, result_findings.csv, result_switchers.csv
Python 3.10+, pandas 2+, numpy, statsmodels 0.14+, scikit-learn 1.3+. Run from the run folder: python agent4_audit_fees.py
Adapted from umfdop/agents/agent4_templates.py (driver_regression): OLS, HC3 errors and VIF as in the template, plus
issuer-clustered errors (the panel repeats issuers) and issuer-grouped 5-fold cross-validation instead of a single
holdout (a time-ordered holdout would put a whole fiscal year, and its year effect, outside the training data).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.model_selection import GroupKFold
from statsmodels.stats.outliers_influence import variance_inflation_factor

RNG_SEED = 42
OUT = "results"
rng = np.random.default_rng(RNG_SEED)

d = pd.read_csv(f"{OUT}/agent4_input.csv")
for c in ["is_big4", "opinion_modified", "ias29_applied", "loss_flag"]:
    d[c] = d[c].map({"t": 1.0, "f": 0.0, True: 1.0, False: 0.0})
d["ln_fee"] = np.log(d["audit_fee_usd_real_2025"])
d["ln_fee_closing"] = np.log(d["audit_fee_usd_closing_real_2025"])
d["ln_assets"] = np.log(d["total_assets_usd"])
d["ln_lag"] = np.log(d["audit_lag_days"])
for y in (2022, 2023, 2024, 2025):
    d[f"fy{y}"] = (d["fy"] == y).astype(float)
YEAR = ["fy2022", "fy2023", "fy2024", "fy2025"]
size_ok = d[d["total_assets_status"] == "ok"].copy()

metrics, drivers, findings = [], [], []


def fit_model(data: pd.DataFrame, target: str, features: list[str], qid: str, model: str, folds: int = 5):
    """OLS on the full sample (HC3 and issuer-clustered errors), VIF, and issuer-grouped CV RMSE vs the mean baseline."""
    data = data.dropna(subset=[target] + features).reset_index(drop=True)
    X = sm.add_constant(data[features])
    ols = sm.OLS(data[target], X)
    hc3 = ols.fit(cov_type="HC3")
    cl = ols.fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(data["ticker"])[0]})
    vif = {f: variance_inflation_factor(X.to_numpy(), i) for i, f in enumerate(X.columns) if f != "const"}
    sse_m = sse_b = 0.0
    for tr, te in GroupKFold(n_splits=folds).split(data, groups=data["ticker"]):
        f = sm.OLS(data.loc[tr, target], sm.add_constant(data.loc[tr, features])).fit()
        pred = f.predict(sm.add_constant(data.loc[te, features], has_constant="add"))
        sse_m += float(((data.loc[te, target] - pred) ** 2).sum())
        sse_b += float(((data.loc[te, target] - data.loc[tr, target].mean()) ** 2).sum())
    rmse, rmse_b = np.sqrt(sse_m / len(data)), np.sqrt(sse_b / len(data))
    for metric, value, base in (("n_rows", len(data), None), ("n_issuers", data["ticker"].nunique(), None),
                                ("rows_per_predictor", len(data) / len(features), 10),
                                ("r2", hc3.rsquared, 0.0), ("adj_r2", hc3.rsquared_adj, 0.0),
                                ("cv_rmse_ln_fee", rmse, rmse_b), ("max_vif", max(vif.values()), 5)):
        beats = None
        if metric == "cv_rmse_ln_fee":
            beats = bool(rmse < rmse_b)
        metrics.append({"question_id": qid, "model": model, "metric": metric, "value": round(float(value), 4),
                        "baseline_value": None if base is None else round(float(base), 4), "beats_baseline": beats})
    ci_h, ci_c = hc3.conf_int(), cl.conf_int()
    for f in X.columns:
        drivers.append({"question_id": qid, "model": model, "feature": f, "coef": hc3.params[f],
                        "ci_low": ci_h.loc[f, 0], "ci_high": ci_h.loc[f, 1], "p_value": hc3.pvalues[f],
                        "ci_low_cluster": ci_c.loc[f, 0], "ci_high_cluster": ci_c.loc[f, 1], "p_value_cluster": cl.pvalues[f],
                        "vif": vif.get(f), "n": len(data)})
    return hc3, cl, rmse, rmse_b, data


def pct(b: float) -> float:
    """Log-point coefficient of a 0/1 variable -> % premium."""
    return (np.exp(b) - 1) * 100


# ---------------------------------------------------------------- BQ1 size
m1, m1c, r1, r1b, d1 = fit_model(size_ok, "ln_fee", ["ln_assets"], "BQ1", "M1 size only")
m2, m2c, r2, r2b, d2 = fit_model(size_ok, "ln_fee", ["ln_assets"] + YEAR, "BQ1", "M2 size + year")
# robustness: closing-rate conversion; USD/ZWG fees only; high-confidence rows only; fee label without other costs
rob = {
    "R1 closing-rate fee": (size_ok, "ln_fee_closing"),
    "R2 USD/ZWG fees FY2023-25": (size_ok[(size_ok["audit_fee_ccy"] != "ZWL") & (size_ok["fy"] >= 2023)], "ln_fee"),
    "R3 high confidence only": (size_ok[size_ok["extraction_confidence"] == "high"], "ln_fee"),
    "R4 audit-only fee labels": (size_ok[~size_ok["flags"].fillna("").str.contains("fee_label_includes_other_costs")], "ln_fee"),
}
rob_res = {}
for name, (data, target) in rob.items():
    feats = ["ln_assets"] + [y for y in YEAR if data[y].sum() > 0 and (data["fy"] < int(y[2:])).any()]   # drop the base year's dummy
    rob_res[name] = fit_model(data, target, feats, "BQ1", f"M2 {name}")

# ---------------------------------------------------------------- BQ3 + BQ4 full model
FULL = ["ln_assets"] + YEAR + ["is_big4", "opinion_modified", "ias29_applied", "loss_flag", "ln_lag"]
m3, m3c, r3, r3b, d3 = fit_model(size_ok, "ln_fee", FULL, "BQ3_BQ4", "M3 full")
# fair predictive comparison: the size + year model on exactly the rows the full model uses
m2s, m2sc, r2s, r2sb, d2s = fit_model(d3, "ln_fee", ["ln_assets"] + YEAR, "BQ3_BQ4", "M2 size + year on the M3 rows")
m3r, m3rc, *_ = fit_model(size_ok, "ln_fee_closing", FULL, "BQ3_BQ4", "M3 full, closing-rate fee")
FULL_NOLAG = [f for f in FULL if f != "ln_lag"]
m3b, m3bc, *_ = fit_model(size_ok, "ln_fee", FULL_NOLAG, "BQ3_BQ4", "M3b full without audit lag")

# ---------------------------------------------------------------- BQ4 forced switch: difference in differences
# Treated: issuers audited by Deloitte or PwC in FY2023 (both networks left Zimbabwe in 2024: AUD-004, AUD-005).
# Control: issuers audited by any other firm in FY2023. Outcome: change in ln real 2025 USD fee, FY2023 -> FY2025.
w = d.pivot_table(index="ticker", columns="fy", values=["ln_fee", "ln_fee_closing", "auditor_firm", "audit_fee_ccy"],
                  aggfunc="first")
did = pd.DataFrame({
    "auditor_fy2023": w[("auditor_firm", 2023)], "auditor_fy2025": w[("auditor_firm", 2025)],
    "fee_ccy_fy2023": w[("audit_fee_ccy", 2023)], "fee_ccy_fy2025": w[("audit_fee_ccy", 2025)],
    "d_ln_fee": w[("ln_fee", 2025)] - w[("ln_fee", 2023)],
    "d_ln_fee_closing": w[("ln_fee_closing", 2025)] - w[("ln_fee_closing", 2023)],
}).dropna(subset=["d_ln_fee", "auditor_fy2023"])
did["treated"] = did["auditor_fy2023"].isin(["Deloitte", "PwC"]).astype(int)


def did_stats(col: str) -> dict:
    t, c = did.loc[did.treated == 1, col], did.loc[did.treated == 0, col]
    est = t.mean() - c.mean()
    lab = did["treated"].to_numpy()
    perm = np.array([did[col].to_numpy()[p == 1].mean() - did[col].to_numpy()[p == 0].mean()
                     for p in (rng.permutation(lab) for _ in range(10_000))])
    boot = np.array([rng.choice(t.to_numpy(), len(t)).mean() - rng.choice(c.to_numpy(), len(c)).mean() for _ in range(10_000)])
    return {"estimate": est, "ci_low": np.percentile(boot, 2.5), "ci_high": np.percentile(boot, 97.5),
            "p_perm": float(np.mean(np.abs(perm) >= abs(est))), "n_treated": len(t), "n_control": len(c),
            "mean_treated": t.mean(), "mean_control": c.mean()}


did_main, did_close = did_stats("d_ln_fee"), did_stats("d_ln_fee_closing")
did_all = did
did = did_all[did_all["fee_ccy_fy2023"] == "ZWL"]                       # same starting currency in both groups
did_zwl, did_zwl_close = did_stats("d_ln_fee"), did_stats("d_ln_fee_closing")
did = did_all[did_all.index != "TNCI.ZW"]                               # TNCI FY2025 is a 10-month period
did_ex_tnci = did_stats("d_ln_fee")
did = did_all
for name, s in (("DiD FY2023->FY2025 (rule-based USD)", did_main), ("DiD FY2023->FY2025 (closing-rate USD)", did_close),
                ("DiD ZWL-in-FY2023 pairs (rule-based USD)", did_zwl), ("DiD ZWL-in-FY2023 pairs (closing-rate USD)", did_zwl_close),
                ("DiD excluding TNCI short period (rule-based USD)", did_ex_tnci)):
    drivers.append({"question_id": "BQ4", "model": name, "feature": "forced_switch_deloitte_pwc", "coef": s["estimate"],
                    "ci_low": s["ci_low"], "ci_high": s["ci_high"], "p_value": s["p_perm"], "ci_low_cluster": None,
                    "ci_high_cluster": None, "p_value_cluster": None, "vif": None, "n": s["n_treated"] + s["n_control"]})
    for metric, value in (("n_treated", s["n_treated"]), ("n_control", s["n_control"]),
                          ("mean_change_ln_fee_treated", s["mean_treated"]), ("mean_change_ln_fee_control", s["mean_control"]),
                          ("permutation_p", s["p_perm"])):
        metrics.append({"question_id": "BQ4", "model": name, "metric": metric, "value": round(float(value), 4),
                        "baseline_value": None, "beats_baseline": None})
did.reset_index().round(4).to_csv(f"{OUT}/result_switchers.csv", index=False)


# ---------------------------------------------------------------- market sizing (brief Section 3) and Axcentium gap
summ = d.groupby("fy").agg(n_fees=("ticker", "size"), total_fee_usd=("audit_fee_usd", "sum"),
                           total_fee_usd_real_2025=("audit_fee_usd_real_2025", "sum"),
                           median_fee_usd_real_2025=("audit_fee_usd_real_2025", "median")).reset_index()
per_m = size_ok.assign(fee_per_usd1m_assets=size_ok["audit_fee_usd"] / (size_ok["total_assets_usd"] / 1e6)) \
    .groupby("fy")["fee_per_usd1m_assets"].median().rename("median_fee_per_usd1m_assets").reset_index()
summ = summ.merge(per_m, on="fy", how="left")
summ.insert(0, "question_id", "BQ1")
summ.round(2).to_csv(f"{OUT}/result_fee_summary.csv", index=False)
resid = d2.assign(resid=m2.resid.to_numpy(), firm=size_ok.dropna(subset=["ln_fee", "ln_assets"])["auditor_firm"].to_numpy())
ax = resid[resid["firm"] == "Axcentium"]["resid"]
ax_boot = np.array([rng.choice(ax.to_numpy(), len(ax)).mean() for _ in range(10_000)]) if len(ax) else np.array([np.nan])
metrics.append({"question_id": "BQ4", "model": "M2 residual, Axcentium-audited rows", "metric": "mean_residual_ln_fee",
                "value": round(float(ax.mean()), 4), "baseline_value": 0.0, "beats_baseline": None})

# ---------------------------------------------------------------- findings
def coef(m, f):
    return m.params[f], m.conf_int().loc[f, 0], m.conf_int().loc[f, 1]


b1, l1, h1 = coef(m2c, "ln_assets")
findings += [
    {"question_id": "BQ1", "finding": "Elasticity of the audit fee (real 2025 USD) to total assets (USD), size + year model",
     "number": round(b1, 3), "unit": "elasticity", "confidence": f"95% CI {l1:.2f} to {h1:.2f} (issuer-clustered); n={len(d2)}, {d2.ticker.nunique()} issuers",
     "limits": "Pooled panel; ZWL-era fees and assets converted at IMF official rates; no industry control (no sector field in the mart)"},
    {"question_id": "BQ1", "finding": "Share of variance in ln fee explained by size alone (M1)", "number": round(m1.rsquared, 3),
     "unit": "R2", "confidence": f"Issuer-grouped 5-fold CV RMSE {r1:.3f} vs mean baseline {r1b:.3f}",
     "limits": "In-sample R2; the CV RMSE is the out-of-sample check"},
]
for name, (mh, mc, rr, rb, dd) in rob_res.items():
    b, lo, hi = coef(mc, "ln_assets")
    findings.append({"question_id": "BQ1", "finding": f"Size elasticity, robustness {name}", "number": round(b, 3),
                     "unit": "elasticity", "confidence": f"95% CI {lo:.2f} to {hi:.2f} (clustered); n={len(dd)}",
                     "limits": "Smaller sample" if len(dd) < len(d2) else "Same sample, different conversion"})
for f, label in (("ias29_applied", "IAS 29 applied"), ("opinion_modified", "Modified audit opinion"),
                 ("loss_flag", "Loss year"), ("ln_lag", "Audit lag (elasticity, not %)")):
    b, lo, hi = coef(m3c, f)
    num, unit = (round(b, 3), "elasticity") if f == "ln_lag" else (round(pct(b), 1), "% fee premium")
    ci = f"{lo:.2f} to {hi:.2f}" if f == "ln_lag" else f"{pct(lo):.0f}% to {pct(hi):.0f}%"
    findings.append({"question_id": "BQ3", "finding": f"{label}, holding size, year and auditor type constant", "number": num,
                     "unit": unit, "confidence": f"95% CI {ci} (clustered); p={m3c.pvalues[f]:.3f}; n={len(d3)}",
                     "limits": "Association, not cause; IAS 29 status is close to the currency regime; flags are machine-read"})
b, lo, hi = coef(m3c, "is_big4")
findings.append({"question_id": "BQ4", "finding": "Big 4 network premium, holding size, year and risk constant", "number": round(pct(b), 1),
                 "unit": "% fee premium", "confidence": f"95% CI {pct(lo):.0f}% to {pct(hi):.0f}% (clustered); p={m3c.pvalues['is_big4']:.3f}; n={len(d3)}",
                 "limits": "Clients choose auditors (selection), so this is an association; Deloitte counts as Big 4 only while in the network"})
findings.append({"question_id": "BQ4", "finding": "Change in fee for clients forced to leave Deloitte/PwC vs other clients, FY2023 to FY2025 (DiD)",
                 "number": round(pct(did_main["estimate"]), 1), "unit": "% (difference in fee growth)",
                 "confidence": f"95% bootstrap CI {pct(did_main['ci_low']):.0f}% to {pct(did_main['ci_high']):.0f}%; permutation p={did_main['p_perm']:.2f}; "
                               f"{did_main['n_treated']} treated vs {did_main['n_control']} control; closing-rate version {pct(did_close['estimate']):.0f}% (p={did_close['p_perm']:.2f})",
                 "limits": "Very small treated group; FY2023 fees are mostly ZWL at the official rate, FY2025 mostly USD; parallel-trends not testable with one pre-year in USD terms"})
findings.append({"question_id": "BQ4", "finding": "Same DiD, issuers whose FY2023 fee was in ZWL in both groups",
                 "number": round(pct(did_zwl["estimate"]), 1), "unit": "% (difference in fee growth)",
                 "confidence": f"95% bootstrap CI {pct(did_zwl['ci_low']):.0f}% to {pct(did_zwl['ci_high']):.0f}%; permutation p={did_zwl['p_perm']:.2f}; "
                               f"{did_zwl['n_treated']} vs {did_zwl['n_control']}; closing-rate version {pct(did_zwl_close['estimate']):.0f}% (p={did_zwl_close['p_perm']:.2f})",
                 "limits": "Removes the currency-mix difference between groups; still a very small treated group"})
findings.append({"question_id": "BQ4", "finding": "Axcentium-audited issuer-years: fee vs the size + year model (mean residual)",
                 "number": round(pct(ax.mean()), 1) if len(ax) else None, "unit": "% vs predicted fee",
                 "confidence": f"95% bootstrap CI {pct(np.percentile(ax_boot, 2.5)):.0f}% to {pct(np.percentile(ax_boot, 97.5)):.0f}%; n={len(ax)}",
                 "limits": "Few rows; residuals also carry everything the model leaves out"})
y0, y1 = summ.iloc[0], summ.iloc[-1]
findings.append({"question_id": "BQ1", "finding": f"Median fee per US$1m of total assets, FY{int(y1.fy)} (FY{int(y0.fy)}: {y0.median_fee_per_usd1m_assets:,.0f})",
                 "number": round(float(y1.median_fee_per_usd1m_assets), 0), "unit": "USD per US$1m assets",
                 "confidence": "Descriptive median; rows passing the size check only",
                 "limits": "Covers the issuers in the panel, not the whole market; ZWL-era values at official rates"})
# same issuers in both years (USD/ZWG era): change in the real fee FY2024 -> FY2025
bal = d.pivot_table(index="ticker", columns="fy", values="ln_fee")[[2024, 2025]].dropna()
chg = np.exp(bal[2025] - bal[2024]) - 1
bal_boot = np.array([np.median(rng.choice(chg.to_numpy(), len(chg))) for _ in range(10_000)])
findings.append({"question_id": "BQ1", "finding": "Median change in the real fee, same issuers FY2024 to FY2025",
                 "number": round(float(chg.median()) * 100, 1), "unit": "%",
                 "confidence": f"95% bootstrap CI {np.percentile(bal_boot, 2.5) * 100:.0f}% to {np.percentile(bal_boot, 97.5) * 100:.0f}%; "
                               f"{len(chg)} issuers; {int((chg < 0).sum())} fell, {int((chg > 0).sum())} rose",
                 "limits": "Descriptive; FY2024 fees in ZWG or ZWL for some issuers are converted at official rates"})
findings.append({"question_id": "BQ2", "finding": "Group complexity (subsidiaries, segments, foreign operations) - not testable",
                 "number": None, "unit": None, "confidence": "No complexity variable exists in the mart",
                 "limits": "Needs n_subsidiaries, n_foreign_subsidiaries and n_segments extracted from the annual reports (Agent 2), then a reload (Agent 3)"})

pd.DataFrame(metrics).to_csv(f"{OUT}/result_metrics.csv", index=False)
dr = pd.DataFrame(drivers)
dr[[c for c in dr.columns if c not in ("question_id", "model", "feature", "n")]] = dr[[c for c in dr.columns if c not in ("question_id", "model", "feature", "n")]].astype(float).round(4)
dr.to_csv(f"{OUT}/result_drivers.csv", index=False)
pd.DataFrame(findings).to_csv(f"{OUT}/result_findings.csv", index=False)

# ---------------------------------------------------------------- printed summary
pd.set_option("display.width", 200)
print("M1 size only     : b=%.3f R2=%.3f CV RMSE %.3f vs baseline %.3f n=%d" % (m1.params["ln_assets"], m1.rsquared, r1, r1b, len(d1)))
print("M2 size + year   : b=%.3f [%.3f, %.3f] R2=%.3f CV RMSE %.3f vs %.3f n=%d" % (b1, l1, h1, m2.rsquared, r2, r2b, len(d2)))
for name, (mh, mc, rr, rb, dd) in rob_res.items():
    print(f"  {name:28s}: b={mc.params['ln_assets']:.3f} [{mc.conf_int().loc['ln_assets', 0]:.3f}, {mc.conf_int().loc['ln_assets', 1]:.3f}] R2={mh.rsquared:.3f} CV {rr:.3f} vs {rb:.3f} n={len(dd)}")
print("M3 full: R2=%.3f CV RMSE %.3f vs %.3f n=%d issuers=%d" % (m3.rsquared, r3, r3b, len(d3), d3.ticker.nunique()))
print("M2 on the M3 rows: R2=%.3f CV RMSE %.3f vs %.3f n=%d" % (m2s.rsquared, r2s, r2sb, len(d2s)))
print(pd.DataFrame({"coef": m3c.params, "p_cluster": m3c.pvalues, "p_hc3": m3.pvalues}).round(3).to_string())
print("M3 closing-rate fee:"); print(pd.DataFrame({"coef": m3rc.params, "p_cluster": m3rc.pvalues}).round(3).T.to_string())
print("M3b without lag (n=%d):" % m3b.nobs); print(pd.DataFrame({"coef": m3bc.params, "p_cluster": m3bc.pvalues}).round(3).T.to_string())
print("DiD rule-based :", {k: round(v, 3) for k, v in did_main.items()})
print("DiD closing    :", {k: round(v, 3) for k, v in did_close.items()})
print("DiD ZWL pairs   :", {k: round(v, 3) for k, v in did_zwl.items()})
print("DiD ZWL closing :", {k: round(v, 3) for k, v in did_zwl_close.items()})
print("DiD ex TNCI     :", {k: round(v, 3) for k, v in did_ex_tnci.items()})
print("Axcentium mean residual: %.3f (n=%d)" % (ax.mean(), len(ax)), ax.round(3).tolist())
print(summ.round(0).to_string(index=False))
print(pd.DataFrame(metrics).query("metric in ['max_vif','cv_rmse_ln_fee','r2']").to_string(index=False))
print("RUN OK")
