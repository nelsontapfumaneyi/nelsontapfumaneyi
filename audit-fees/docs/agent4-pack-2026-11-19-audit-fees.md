# Agent 4 - Analytics Pack
Inputs:
- **Agent 3 validation:** 29 of 29 PASS and 11 of 11 negative tests on 2026-11-19 (sandbox, PostgreSQL 18.7). Nelson approved on 2026-11-19.
- **Business questions:** BQ1-BQ4 from the Agent 1 brief of 2026-11-18. BQ5 (unlisted) is Phase 2.
- **Mode:** autonomous. Extract, models and result tables were run in Claude's workspace: Python 3.13, pandas 3.0.5, numpy 2.5.3, statsmodels 0.15.0, scikit-learn 1.9.1, SciPy 1.18.1, seed 42.

## 1. Method plan
| Question | Method | Baseline | Data used (mart view) | Readiness check |
|---|---|---|---|---|
| BQ1 size | Log-log regression: ln(fee, real 2025 USD) on ln(total assets, USD) (M1), plus year effects (M2). Robustness R1-R4 | Mean of ln fee, issuer-grouped 5-fold CV | `v_audit_fee_usd`, rows with `total_assets_status = 'ok'` | 140 rows, 42 issuers, 5 predictors: 28 rows per predictor. PASS |
| BQ2 complexity | Not run | - | No complexity column exists in the mart | **No data: stopped for this question** |
| BQ3 reporting burden and risk | M3 = M2 + Big 4, modified opinion, IAS 29, loss year, ln(audit lag) | Mean of ln fee; also M2 on the same rows | `v_audit_fee_usd` | 111 complete rows, 37 issuers, 10 predictors: 11.1 per predictor. PASS (just) |
| BQ4 network premium | Big 4 coefficient in M3 | As BQ3 | `v_audit_fee_usd` | As BQ3 |
| BQ4 forced switch | Difference in differences: change in ln real fee FY2023 to FY2025, clients of Deloitte/PwC in FY2023 vs clients of other firms. Permutation test (10,000) and bootstrap CI | Zero difference | `v_audit_fee_usd` (auditor and fee by year) | 8 treated vs 27 control. **Below what supports a firm conclusion**; reported as suggestive |

**Standard errors**
- HC3 (as in the template).
- Clustered by issuer, because the panel repeats issuers. Findings quote the clustered intervals, which are the more cautious.

**Validation: issuer-grouped 5-fold cross-validation, instead of the template's single time-ordered holdout**
- A time-ordered holdout would put all of FY2025, and its year effect, outside the training data.
- Grouping by issuer stops the same company appearing in both training and test folds.

## 2. Code
### SQL extraction
`umfdop/sql/audit_fees/05_agent4_extract.sql` (tested in sandbox, PostgreSQL 18.7). It writes two files from the mart:
- `results/agent4_input.csv`: 189 rows from `mart.v_audit_fee_usd`. It includes the closing-rate fee in 2025 USD, calculated as `audit_fee_usd_closing x cpi_factor_to_2025`.
- `results/agent4_events.csv`: 7 rows.

```
psql -d umfdop_audit -v ON_ERROR_STOP=1 -f sql/05_agent4_extract.sql
```

### KNIME workflow (Analytics Platform 5.x; not executed)
| # | Node | Settings | Purpose |
|---|---|---|---|
| 1 | PostgreSQL Connector | Host and port of your server; database `umfdop_audit`; a login granted `bi_reader` | Connect read-only |
| 2 | DB Query Reader | The SELECT inside `05_agent4_extract.sql` | Read the analysis rows |
| 3 | Math Formula (x3) | `ln($audit_fee_usd_real_2025$)` -> ln_fee; `ln($total_assets_usd$)` -> ln_assets; `ln($audit_lag_days$)` -> ln_lag | Log transforms |
| 4 | Row Filter | `total_assets_status` = ok | Size-checked rows only |
| 5 | One to Many | Column `fy` (drop fy=2021 as the base) | Year effects |
| 6 | Linear Regression Learner | Target ln_fee; include ln_assets and fy_2022 to fy_2025 (M2) | Point estimates |
| 7 | X-Partitioner, Regression Predictor, X-Aggregator, Numeric Scorer | 5 folds, random seed 42 | Cross-validated RMSE vs the mean |
| 8 | Python Script | `runpy.run_path("agent4_audit_fees.py")` | Clustered errors, M3, DiD permutation test and all result tables (KNIME has no clustered-error or grouped-CV node) |
| 9 | CSV Writer | `results/` | Hand-off to Agent 5 |

KNIME's X-Partitioner cannot group by issuer, so its RMSE will be slightly optimistic. The Python node gives the reference figures.

### Python
`umfdop/scripts/audit_fees/agent4_audit_fees.py` (tested in sandbox). It is adapted from the template's `driver_regression`:
- OLS, HC3 errors and VIF as in the template;
- issuer-clustered errors and issuer-grouped CV added;
- a DiD with permutation and bootstrap;
- market-size tables.

Run from the run folder: `python agent4_audit_fees.py`. It prints the run log in `results/agent4_run_log.txt`.

## 3. Results and validation
| Question | Model | Metric | Value | Baseline | Verdict |
|---|---|---|---|---|---|
| BQ1 | M1 size only | CV RMSE (ln fee) | 0.861 | 1.141 (mean) | Beats baseline |
| BQ1 | M1 size only | R² | 0.437 | - | Below the 0.50 in the hypothesis |
| BQ1 | **M2 size + year (selected benchmark)** | CV RMSE | **0.815** | 1.141 | Beats baseline. R² 0.518; max VIF 1.57 |
| BQ1 | R1 closing-rate fee | CV RMSE | 0.797 | 1.102 | Beats. Elasticity 0.650 |
| BQ1 | R2 USD/ZWG fees, FY2023-25 | CV RMSE | 0.795 | 1.168 | Beats. Elasticity 0.682; R² 0.583; n=67 |
| BQ1 | R3 high-confidence rows | CV RMSE | 0.789 | 1.069 | Beats. Elasticity 0.634; n=90 |
| BQ1 | R4 audit-only fee labels | CV RMSE | 0.845 | 1.202 | Beats. Elasticity 0.680; n=116 |
| BQ3/4 | M3 full | CV RMSE | 0.847 | 1.149 (mean); **0.831 (M2, same 111 rows)** | Beats the mean, **not M2**. Used for inference only. Max VIF 2.41 |
| BQ4 | DiD, rule-based USD | Permutation p | 0.079 | 0 | Not significant at 5% |
| BQ4 | DiD, closing-rate USD | Permutation p | 0.337 | 0 | Not significant |

Adding the risk and auditor variables does not improve out-of-sample prediction. The selected benchmark model is therefore M2:

`ln(fee, 2025 USD) = 0.7096 + 0.6472 x ln(total assets, USD) + year effect`, where the year effects are FY2022 +0.3278, FY2023 -0.0021, FY2024 -0.3705 and FY2025 -0.5821.

FY2025 median predictions are e^(0.7096 - 0.5821 + 0.6472 x ln assets):
- US$10m of assets -> about US$38,500;
- US$100m -> about US$171,000;
- US$1bn -> about US$759,000.

These are median, not mean, predictions: no smearing correction is applied.

## 4. Findings
| Question | What we found | How sure | What it means | Limits |
|---|---|---|---|---|
| BQ1 | **Fees rise less than proportionally with size.** Elasticity 0.65: 10% more assets -> about 6.4% higher fee; twice the assets -> about 57% higher (2^0.647 = 1.57). It holds at 0.63 to 0.68 in every robustness run | 95% CI 0.50 to 0.79 (clustered); n=140, 42 issuers | The first half of the hypothesis holds. Large groups pay less per dollar of assets: the median fee per US$1m of assets was US$1,844 in FY2025 (US$2,936 in FY2021 at official rates). M2 gives audit committees a benchmark fee for their size | Size alone explains 44% (52% with year effects; 58% in the USD/ZWG years), so the "50% or more from size alone" part is **not met** in the full sample. No industry control: the mart has no sector field |
| BQ1 | Median change in the real fee for the same 36 issuers, FY2024 to FY2025: -10.8% (20 fell, 16 rose) | 95% CI -22% to +14%: no clear change | No sign of fee inflation after dollarisation | Descriptive; some FY2024 fees are ZWG/ZWL at official rates |
| BQ2 | **Not tested** | - | The question stays open | Needs subsidiary, foreign-subsidiary and segment counts extracted from the reports (Agent 2), then a reload (Agent 3) |
| BQ3 | **No measurable premium for reporting burden or risk once size, year and auditor are held constant:** IAS 29 applied +28%; modified opinion -5%; loss year +15%; audit lag elasticity 0.19 | All 95% CIs include zero (IAS 29: -15% to +93%, p=0.23; modified opinion: -39% to +47%, p=0.82) | The hypothesis is not supported by this data. It is not evidence that the burden is free: in FY2021-23, about 90% of issuers applied IAS 29 and about 75% had modified opinions, so there is little variation to measure | IAS 29 status moves with the currency regime and is machine-read; the year effects absorb part of it. Association, not cause |
| BQ4 | **Big 4 premium about +51%** | 95% CI -2% to +133% (clustered, p=0.064); HC3 p=0.026 | Consistent with the literature (L3: Ghana Big 4 coefficient 1.63), but borderline here | Clients choose their auditors, so this is selection plus price. Deloitte counts as Big 4 only while it was in the network |
| BQ4 | **Forced switchers' fees fell more.** Clients of Deloitte/PwC in FY2023 saw fees grow 41% less than other clients by FY2025 (rule-based USD) | 95% bootstrap CI -62% to -6%; permutation p=0.08 (8 vs 27). Closing-rate version -24% (p=0.34). ZWL-start pairs only: -46% (p=0.09). Excluding TNCI's 10-month year: -45% (p=0.03) | The direction matches the hypothesis (flat or lower fees after the forced switch) and the PAAB underbidding concern (brief F10). The size is not robust to the conversion choice | Before/after with a comparison group, but only 8 treated issuers. The FY2023 fees are mostly ZWL at official rates. With one pre-year, parallel trends cannot be tested. Successors include EY, Grant Thornton and BDO, not only Axcentium |
| BQ4 | Axcentium-audited years sit 12.5% below the M2 prediction | 95% bootstrap CI -48% to +47%; n=6 | Inconclusive | Six rows |

Market size, descriptive (`result_fee_summary.csv`). Total disclosed fees in the panel, in real 2025 USD:

| FY | Issuers | Total fees |
|---|---|---|
| 2021 | 41 | US$17.0m |
| 2022 | 32 | US$19.9m |
| 2023 | 38 | US$16.1m |
| 2024 | 36 | US$13.0m |
| 2025 | 42 | US$11.8m |

The issuer set differs by year, and FY2021-23 values use official ZWL rates, so this is not a like-for-like trend.

## 5. Result tables for Agent 5
Written to `results/` (also saved in `umfdop/data/audit_fees/results/`):

| File | Rows | Content |
|---|---|---|
| `result_metrics.csv` | 96 | Rows, R², adjusted R², CV RMSE vs baseline and max VIF per model; DiD counts and p-values; Axcentium residual |
| `result_drivers.csv` | 73 | Every coefficient with HC3 and clustered 95% CIs, p-values and VIF; DiD estimates |
| `result_findings.csv` | 17 | The findings above, with numbers, units, confidence and limits |
| `result_fee_summary.csv` | 5 | Extra: per-FY count, total and median fee, and median fee per US$1m of assets |
| `result_switchers.csv` | 35 | Extra: issuer-level DiD data (auditor FY2023 and FY2025, currency, change in ln fee) |
| `agent4_input.csv` | 189 | The extract the models used |

Agent 5 can read everything else (fees by issuer, year, auditor and currency) directly from `mart.v_audit_fee_usd`.

## 6. What to run and what to paste back
1. `psql -d umfdop_audit -v ON_ERROR_STOP=1 -f sql/05_agent4_extract.sql`
2. `python agent4_audit_fees.py` (it needs pandas, numpy, statsmodels and scikit-learn).

Paste back `results/result_metrics.csv` and `results/result_findings.csv`, or the printed run log. The sandbox run above is the evidence if you approve it without re-running.

Pipeline: Step 4 of 5 - Agent 4 - Waiting for: approval to start Agent 5 (or your local result_metrics.csv and result_findings.csv)
