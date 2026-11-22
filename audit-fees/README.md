# What drives audit fees on the Zimbabwe Stock Exchange and VFEX? (FY2021–FY2025)

**Short answer:** size, and less than proportionally. A listed company with twice the assets pays about 57% more for its audit, not 100% more. Once size is held constant, the hyperinflation and currency reporting burden carries no measurable premium, and the Big 4 premium is borderline.

![Tableau dashboard: fee against assets, elasticity by model, fee per US$1m of assets, premiums, the forced-switch comparison and data coverage](docs/img/tableau-dashboard.jpg)

**Explore:** [Interactive story on Tableau Public](https://public.tableau.com/app/profile/nelson.mwerenga7376/viz/WhatdrivesauditfeesontheZSEandVFEXFY2021-FY2025/WhatdrivesauditfeesontheZSEandVFEX) · [Business Requirements Document](docs/BRD.md) · [Power BI report](#power-bi-report) · [Code and SQL](#what-is-in-this-folder)

**The question:** how much of a listed company's audit fee is explained by its size? Did the IAS 29 and currency reporting burden, or the 2024 exit of Deloitte and PwC from Zimbabwe, change what companies pay?

**Why it matters:**
- Zimbabwean audits got harder between 2021 and 2025: hyperinflation accounting (IAS 29), two currency changes and frequent qualified opinions.
- Two of the Big 4 left the country in 2024, and the audit regulator (PAAB) warned that auditors are underbidding to win work.
- Audit committees approve a fee every year but have no public benchmark for what an audit of their size should cost. This project builds one from public data.

## Three findings
1. **Fees rise with size, but less than proportionally.**
   - The elasticity is **0.647** (95% CI 0.50 to 0.79). Every model specification puts it between 0.59 and 0.68.
   - The median fee per US$1m of assets fell from **US$2,936** in FY2021 to **US$1,844** in FY2025.
   - Size alone explains 44% of the variation, below the 50% I expected.
2. **No measurable premium for reporting burden or risk once size is held constant.**
   - The point estimates are IAS 29 +28%, modified opinion −5% and loss year +15%. Every confidence interval includes zero.
   - Most companies applied IAS 29 in FY2021–23, which leaves little variation to measure.
3. **Auditor market.**
   - Big 4 clients pay about **51%** more. This is borderline (p = 0.064).
   - Clients forced off Deloitte and PwC saw their fees grow **41%** less than other clients' from FY2023 to FY2025. This is suggestive only: just 8 companies were forced to switch (p = 0.08), and the gap shrinks to 24% at closing exchange rates.

## Built with
- **Data collection:** the ZSE website's issuer and document API, company websites and AfricanFinancials: 296 annual-report PDFs (251 unique) and 152 AGM notices.
- **Extraction and cleaning:** Python (pandas, Poppler `pdftotext`, Tesseract OCR for the 16 image-only reports). Audit fees were machine-read from full annual reports and checked by hand: 344 manual override entries, 329 of them with a page reference. Every rejected issuer-year is logged with its reason.
- **Database:** PostgreSQL 18. Star schema with a temporal FX table, CHECK constraints and `mart` views that convert fees to US$ and to real 2025 US$; 29 of 29 validation checks and 11 of 11 negative tests pass.
- **Analytics:** Python (statsmodels, scikit-learn). Log-log regression with issuer-clustered errors, checked out of sample against a mean baseline (issuer-grouped 5-fold cross-validation); difference-in-differences with a permutation test and a bootstrap interval.
- **Business intelligence:** Power BI (TMDL model, DAX, 7 pages) and Tableau (13 sheets, a dashboard and a 6-point story), both generated from Python scripts.
- **Assurance:** every headline figure ties out between the result tables, Power BI (13 of 13 checks) and Tableau (sheets T1–T5).

## Power BI report

| Page | What it shows |
| --- | --- |
| Summary | Eight headline KPIs and every finding with its confidence |
| Size | Fee against assets on log scales, by auditor group; the elasticity in every model with its interval |
| Market | Median fee per US$1m of assets and total disclosed fees by year |
| Burden and risk | Fee premiums for Big 4, IAS 29, loss years and modified opinions, with 95% intervals |
| Auditor switch | Fee change of forced switchers against other clients, by conversion basis |
| Issuer explorer | Every fee as disclosed, in US$ and in real 2025 US$ |
| Coverage and tie-out | Issuer-years by fee status, and 13 tie-out checks against the result tables |

![Power BI Summary page: eight headline KPIs and every finding with its confidence](docs/img/powerbi-summary.jpg)

<details>
<summary>The tie-out page</summary>

![Power BI Coverage and tie-out page: issuer-years by fee status and 13 checks against the result tables, all matching](docs/img/powerbi-tieout.jpg)

</details>

## What is in this folder

| Path | What it is |
| --- | --- |
| `Audit Fees.pbip`, `Audit Fees.Report/`, `Audit Fees.SemanticModel/` | Power BI report saved as a Power BI project (TMDL model, PBIR report) |
| `tableau/` | Tableau workbook (`Audit Fees.twb`) with its six Hyper extracts. The dashboard and story are [published on Tableau Public](https://public.tableau.com/app/profile/nelson.mwerenga7376/viz/WhatdrivesauditfeesontheZSEandVFEXFY2021-FY2025/WhatdrivesauditfeesontheZSEandVFEX) |
| `data/` | The 9 CSV files both BI tools read |
| `results/` | Analysis result tables (findings, drivers, metrics, fee summary, switchers), the analysis input and the `mart` exports |
| `clean/`, `rejects/` | Cleaned panel and reference data, and every rejected row with its reason |
| `ref/` | Source manifests (listed universe, annual reports, AGM notices), IMF rates, US CPI, audit-market events and the manual overrides |
| `sql/` | PostgreSQL 18 schema, load scripts, validation checks, negative tests and the analysis extract |
| `scripts/` | Python: get the documents, extract and clean the panel, run the analysis, prepare the BI data, generate the Power BI and Tableau files |
| `docs/` | The research brief, one hand-off pack per pipeline stage, the BRD and the images |

## Method

```
Request ─► 1 Research brief ─► 2 Extract and clean ─► 3 PostgreSQL 18 ─► 4 Analytics ─► 5 Dashboards and BRD
           (facts checked      (Python, pdftotext,     (star schema,      (Python:        (Power BI, Tableau,
            at source)          344 manual checks)      temporal FX)       regression,     BRD, tie-out)
                                                                           DiD)
```

- Built with the same five-stage AI-assisted pipeline (UMFDOP) as the ZiG project. I reviewed and approved each stage on the evidence it produced: row counts, a 29-item review of extracted values, validation output, result tables and a final tie-out.
- The panel holds 189 issuer-years with a usable fee, out of 245 in scope (49 core issuers × 5 years).

## Data (all public)
- Company annual reports, FY2021–FY2025: audit fee, auditor, opinion, total assets, IAS 29 flag
- [ZSE issuer list and documents](https://www.zse.co.zw): annual reports and AGM notices
- [IMF exchange-rate data](https://data.imf.org/en/datasets/IMF.STA:ER) (ZWL and ZWG, monthly), to convert fees and assets to US$
- [FRED CPIAUCSL](https://fred.stlouisfed.org/series/CPIAUCSL), to deflate fees to 2025 US$
- [ZSE Practice Note 3](https://www.zse.co.zw/wp-content/uploads/2020/01/PN-3-Tenure-of-Auditors.pdf) and the [PAAB IAS 29 pronouncement](https://www.irba.co.za/upload/report_files/62-PAAB-Pronouncement-on-the-application-of-IAS-29.pdf), with press reports on the Deloitte and PwC exits, kept in a fact register (see the brief)

Audit-partner names and registration numbers, which appear in the auditor's reports, are blank in `clean/` and `rejects/` and are not used anywhere in the analysis.

## Reproduce

Run from this folder. Python 3.10+ with pandas, numpy, statsmodels and scikit-learn; Poppler (`pdftotext`, `pdftoppm`) and Tesseract on the PATH; PostgreSQL 18; `tableauhyperapi` for the Tableau extracts.

1. `cp ref/D2_annual_report_manifest_v2.csv ref/D4_agm_notice_manifest.csv . && python scripts/get_audit_fee_data.py` downloads the annual reports and AGM notices into `raw/` (not committed; about 1 GB).
2. `python scripts/agent2_audit_fees.py --ocr` writes `clean/`, `rejects/` and `review/`, applying `ref/manual_overrides.csv` (`--ocr` reads the image-only reports with Tesseract).
3. `createdb -E UTF8 -T template0 umfdop_audit`, then `DB=umfdop_audit bash sql/run_db.sh` builds the schema, loads the files and runs the validation and negative tests.
4. `psql -d umfdop_audit -f sql/05_agent4_extract.sql`, then `python scripts/agent4_audit_fees.py` writes the result tables to `results/`.
5. Export the two `mart` views in psql: `\copy (SELECT * FROM mart.v_panel_coverage) TO 'results/panel_coverage.csv' CSV HEADER` and `\copy (SELECT * FROM mart.v_issuer) TO 'results/issuer.csv' CSV HEADER`. Then `python scripts/prepare_bi_data_audit_fees.py results data`.
6. Power BI: open `Audit Fees.pbip`, set the `DataFolder` parameter to your local `data\` folder (with a trailing backslash) in Transform data, then Refresh. To regenerate the report from code, run `python scripts/pbip_gen_audit_fees.py . C:\<path>\data\`.
7. Tableau: `python scripts/twb_gen_audit_fees.py "tableau/Audit Fees.twb" C:/<path>/data C:/<path>/tableau data tableau` writes the workbook and its extracts for your paths. Tableau Public needs the extracts; it refuses live text connections.

## Limits and next steps
- **Coverage.** The panel covers companies that disclose a fee. 56 issuer-years have no report or no fee disclosed, and delisted companies are not included.
- **Missing controls.** Group complexity (subsidiaries, segments, foreign operations) and industry are not yet in the data, so that question is open.
- **Currency conversion.** ZWL-era values depend on the conversion rate. Results are shown under both conversion rules.
- **Association, not cause.** Companies choose their auditors.
- **Next steps:** extract subsidiary and segment counts; add FY2026 fees to test whether the forced-switch effect lasts; pilot a comparison with unlisted companies.

Data as of 2026-11-19; dashboards built and published 2026-11-21. All figures are analysis, not advice on any company's audit fee.
