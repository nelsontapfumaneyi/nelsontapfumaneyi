# Agent 5 - BI and BRD Pack
Inputs:
- **Agent 4 result tables** (run 2026-11-19, approved by Nelson 2026-11-19), in `umfdop/data/audit_fees/results/`:

  | File | Rows |
  |---|---|
  | `result_findings.csv` | 17 |
  | `result_metrics.csv` | 96 |
  | `result_drivers.csv` | 73 |
  | `result_fee_summary.csv` | 5 |
  | `result_switchers.csv` | 35 |

- **Agent 3 mart exports**, PostgreSQL 18.7 sandbox, 2026-11-19:
  - `panel_coverage.csv`, 245 rows from `mart.v_panel_coverage`;
  - `issuer.csv`, 56 rows from `mart.v_issuer`;
  - `agent4_input.csv`, 189 rows from `mart.v_audit_fee_usd`.
- **Agent 1 brief** of 2026-11-18 and register facts AUD-001 to AUD-008.

Agent 5 adds no new analytics.
- Every figure below is copied from these files, or is a sum, count, median or currency/percentage conversion of them.
- Each figure names its source row.
- Percentage premiums use (e^coefficient − 1) × 100, the same conversion Agent 4 used. The tie-out confirms it reproduces the findings.

## 1. BRD
[BRD - What drives audit fees on the ZSE and VFEX?](BRD.md), exported from the Claude Doc (the lineage diagram is summarised as text).

| Section | Contents |
|---|---|
| Executive summary | |
| Business problem | |
| Stakeholders | |
| Scope | |
| Questions and answers | |
| Requirements | FR-01 to FR-16, NFR-01 to NFR-04 |
| KPI definitions | 10 KPIs |
| Data sources, lineage and model | Includes a lineage diagram |
| Risks and controls | C1 to C10 |
| Recommendations | R1 to R6 |
| Acceptance criteria | Includes the tie-out table |
| Open questions | OQ1 to OQ10 |
| Sources | |

**Browser preview:** What drives audit fees on the ZSE and VFEX, FY2021-FY2025 (a Claude dashboard, kept private).
- It covers the same pages as the Power BI report.
- It includes an automated tie-out: 28 checks, recomputed on the page from the issuer-year rows and model coefficients.
- All 28 matched in the sandbox run (Node 22, jsdom, d3 7).

## 2. Power BI
### Build files
| Step | File | Status |
|---|---|---|
| 1. BI data | `prepare_bi_data_audit_fees.py <results_dir> <bi_data_dir>` writes 9 CSVs to `bi_data/` | Tested in sandbox |
| 2. PBIP | `pbip_gen_audit_fees.py <pbip_folder> <windows_bi_data_folder\>` overwrites the definitions of a PBIP that you save once from Power BI Desktop as `Audit Fees.pbip` | **Executed in Power BI Desktop, 2026-11-21:** the report opens with data loaded from `bi_data`; 7 pages; the tie-out page shows 13 of 13 Match. Saved as `Audit Fees.pbip` |

Output of `prepare_bi_data_audit_fees.py`:

| CSV | Rows |
|---|---|
| findings | 17 |
| fee_panel | 189 |
| fee_summary | 5 |
| drivers | 73 |
| switchers | 35 |
| metrics | 96 |
| coverage | 245 |
| dim_year | 5 |
| dim_issuer | 49 |

`fee_panel` has no partner names. `dim_issuer` holds only the issuers that appear in the panel or the coverage table.

Steps 1 and 2 follow the same format as the ZiG-returns project:
- PBIR report, page schema 2.1.0, visual container 2.4.0;
- TMDL compatibility level 1606.

### Data model (star)
**Facts**
- `fee_panel`: issuer × FY with a fee, 189 rows.
- `coverage`: all issuer × FY, 245 rows.
- `fee_summary`: FY, 5 rows.
- `switchers`: 35 rows.

**Dimensions**
- `dim_year` (fy, with fy_label sorted by fy).
- `dim_issuer` (ticker).

**Disconnected tables**
- `findings`, `drivers` and `metrics` (result tables).
- `conversion_basis`, a DAX DATATABLE ("By rule", "Closing rate") used as a slicer.
- `_Measures`, which holds every measure, in display folders, each with a description.

**Relationships** (all single-direction, one-to-many):

| From | To |
|---|---|
| fee_panel[fy] | dim_year[fy] |
| fee_summary[fy] | dim_year[fy] |
| coverage[fy] | dim_year[fy] |
| fee_panel[ticker] | dim_issuer[ticker] |
| coverage[ticker] | dim_issuer[ticker] |
| switchers[ticker] | dim_issuer[ticker] |

**Not needed here**
- No Date table: the grain is the fiscal year.
- No `mart.v_fx_daily` join: every fee arrives already converted by Agent 3's rule.
- The ZWG view (FR-15, Could) is not built. It would need the RBZ rate for each fiscal-year end from `mart.v_fx_monthly`.

To connect live instead of using the CSVs, use PostgreSQL as `bi_reader` and import the matching `mart` views:

| Table | View |
|---|---|
| fee_panel | `mart.v_audit_fee_usd` |
| coverage | `mart.v_panel_coverage` |
| dim_issuer | `mart.v_issuer` |

### DAX (not executed; proved by the tie-out)
All 44 measures are in `pbip_gen_audit_fees.py` (`MEASURES`). The key ones:

```dax
-- Headline: read Agent 4 rows
Size Elasticity = CALCULATE ( SUM ( findings[number] ), findings[row_id] = 0 )
Big 4 Premium % = CALCULATE ( SUM ( findings[number] ), findings[row_id] = 10 )
Forced Switch DiD % = CALCULATE ( SUM ( findings[number] ), findings[row_id] = 11 )

-- Fees: conversion basis chosen in a slicer
Selected Basis = SELECTEDVALUE ( conversion_basis[basis], "By rule" )
Fees Real 2025 USD =
    IF ( [Selected Basis] = "Closing rate",
         SUM ( fee_panel[audit_fee_usd_closing_real_2025] ),
         SUM ( fee_panel[audit_fee_usd_real_2025] ) )
Median Fee Real 2025 USD = MEDIAN ( fee_panel[audit_fee_usd_real_2025] )
Assets USD (size-checked) = CALCULATE ( SUM ( fee_panel[total_assets_usd] ), fee_panel[total_assets_status] = "ok" )
Fee Per USD1m Assets (summary) = SUM ( fee_summary[median_fee_per_usd1m_assets] )

-- Drivers: log-point coefficients shown as % premiums
Coefficient = SUM ( drivers[coef] )
Premium % = ( EXP ( [Coefficient] ) - 1 ) * 100
Premium % (M3 chart) =
    CALCULATE ( [Premium %], drivers[model] = "M3 full",
        KEEPFILTERS ( drivers[feature] IN { "is_big4", "ias29_applied", "loss_flag", "opinion_modified" } ) )

-- Forced switch
Mean Change ln Fee =
    IF ( [Selected Basis] = "Closing rate", AVERAGE ( switchers[d_ln_fee_closing] ), AVERAGE ( switchers[d_ln_fee] ) )
Mean Fee Change % = ( EXP ( [Mean Change ln Fee] ) - 1 ) * 100

-- Coverage
Issuer-Years With Fee = CALCULATE ( COUNTROWS ( coverage ), coverage[status_label] = "Fee in panel" )
Disclosure Coverage % = DIVIDE ( [Issuer-Years With Fee], COUNTROWS ( coverage ) )

-- Tie-out
Tie-out Total Fees FY2025 = CALCULATE ( [Fees Real 2025 USD (by rule)], dim_year[fy] = 2025 )
Tie-out Fee Per USD1m FY2025 =
    CALCULATE ( MEDIANX ( FILTER ( fee_panel, fee_panel[total_assets_status] = "ok" ),
                          DIVIDE ( fee_panel[audit_fee_usd], fee_panel[total_assets_usd] / 1000000 ) ), dim_year[fy] = 2025 )
Tie-out DiD % (from switchers) =
    VAR t = CALCULATE ( AVERAGE ( switchers[d_ln_fee] ), switchers[treated] = 1 )
    VAR c = CALCULATE ( AVERAGE ( switchers[d_ln_fee] ), switchers[treated] = 0 )
    RETURN ( EXP ( t - c ) - 1 ) * 100
```

Money measures use the format `#,0`. The currency is in every visual title ("US$", "real 2025 US$").

### Page specs (1280 × 720; all written by the generator)
```
Page: Summary   Question answered: BQ1-BQ4
Title: "Size drives ZSE/VFEX audit fees (elasticity 0.647); burden and risk premiums are not measurable"
Visuals:
  1-8. Cards: Size Elasticity, R2 Size Only, Big 4 Premium %, Forced Switch DiD %,
       Fee Per USD1m Assets FY2025 (finding), Tie-out Total Fees FY2025, Median Change Same Issuers %,
       Disclosure Coverage %. Each title states its unit and its p-value or "suggestive"
  9. Table: findings (row_id, question_id, finding, number, unit, confidence), sorted by row_id
Footer: Source: result_findings.csv, result_fee_summary.csv, mart.v_panel_coverage; data as of 2026-11-19

Page: Size   Question answered: BQ1
Title: "Bigger companies pay more, but less per dollar of assets: twice the assets, about 57% more fee"
Visuals:
  1. Scatter | Details: fee_panel[ticker], fee_panel[fy] | Legend: auditor_group | X: Assets USD (size-checked) |
     Y: Fees Real 2025 USD (by rule) | MANUAL: set X and Y axes to Log scale; add the model line (below)
  2. Slicer: dim_year[fy_label]
  3. Clustered bar: drivers[model] by Size Elasticity by Model | data labels on |
     MANUAL: Error bars from Elasticity CI Low / CI High; constant line at 1
  4. Table: model, elasticity, CI low, CI high
Footer: Source: mart.v_audit_fee_usd, result_drivers.csv
Model line (optional): add a line series from a calculated table
  GENERATESERIES(6, 10, 0.125) of log10 assets, with fee = EXP(0.7096 + 0.6472*LN(10^x) - 0.5821) for FY2025.
  Coefficients come from result_drivers rows 2-7. Tie-out: US$100m gives about 171,000.

Page: Market   Question answered: BQ1 (size of the market)
Title: "The median fee per US$1m of assets fell from US$2,936 (FY2021) to US$1,844 (FY2025)"
Visuals:
  1. Column: fy_label by Fee Per USD1m Assets (summary), labels on
  2. Column: fy_label by Total Fees Real 2025 USD (summary), labels on
  3. Table: fy_label, issuers, total, median, fee per US$1m
Footer: Source: result_fee_summary.csv. FY2021-FY2023 at official ZWL rates; not a like-for-like trend

Page: Burden and risk   Question answered: BQ3 (and the BQ4 network premium)
Title: "Only the Big 4 premium comes close to significance; IAS 29, opinion and loss premiums cannot be measured"
Visuals:
  1. Clustered bar: drivers[feature_label] by Premium % (M3 chart) | MANUAL: error bars from Premium CI Low % / High %;
     Big 4 bar in the accent colour, others grey
  2. Table: feature_label, premium, CI low, CI high, p-value (clustered)
  3. Cards: Big 4 Premium %, IAS 29 Premium %, Audit Lag Elasticity
Footer: Source: result_drivers.csv, result_findings rows 6-10. Associations, not causes

Page: Auditor switch   Question answered: BQ4
Title: "Clients forced off Deloitte and PwC saw fees grow 41% less than others (suggestive: 8 issuers, p = 0.08)"
Visuals:
  1. Column: switchers[group] by Mean Fee Change %, labels on
  2. Slicer: conversion_basis[basis] (single select). Closing rate: DiD -24%, p = 0.34
  3. Cards: Forced Switch DiD %, Forced Switch DiD ZWL Pairs %, Axcentium Gap %
  4. Table: issuer-level switchers rows
Footer: Source: result_switchers.csv, result_drivers.csv, result_findings rows 11-13

Page: Issuer explorer   Question answered: all (drill-down)
Title: "Issuer explorer: each fee as disclosed, in USD and in real 2025 USD"
Visuals: slicers for fiscal year, exchange and auditor group; table of fee_panel sorted by real fee, descending
Footer: Source: mart.v_audit_fee_usd

Page: Coverage and tie-out   Question answered: data quality (control C1) and sign-off
Title: "189 of 245 issuer-years have a usable fee; every dashboard figure ties out to Agent 4"
Visuals:
  1. Stacked column: fy_label by issuer-years, legend status_label
  2. Cards: with fee, in scope, coverage %
  3. Table of tie-out measures (Section 4)
Footer: Source: mart.v_panel_coverage, result tables
```

**Finishes done by the generator** (proven in Power BI, 2026-11-21): log X and Y axes on the Size scatter (`logAxisScale`); Big 4 blue, Axcentium orange, others grey; dropdown slicers; card display units; the tie-out page with 13 checks.
**Still optional, by hand:** error bars and the constant line at 1 on the Size and Burden pages; the model line on the scatter; alt text on each visual.

**Colour and accessibility.**
- One accent colour for Big 4 or forced switchers; grey for everything else.
- Add alt text to every visual: Format > General > Alt text. Use the visual title.

## 3. Tableau Public
### Build files
| Step | File | Status |
|---|---|---|
| Workbook and extracts | `twb_gen_audit_fees.py <out.twb> <device_csv_dir> <device_tableau_dir> <local_csv_dir> <local_hyper_out_dir>` (needs `pip install tableauhyperapi`) | **Executed in Tableau Public 2026.3, 2026-11-21:** opens without errors; all 13 sheets, the dashboard and the 6-point story render; exported as `tableau\Audit Fees.twbx` (91 KB, 6 extracts inside) |

What the workbook contains:
- 6 datasources. Each keeps its text connection (for refresh) and carries a Hyper extract (`tableau/<name>.hyper`, schema and table `Extract`), built by the generator. Tableau Public 2026.3 refuses live text connections (error 3C242D89: "Workbooks saved to Tableau Public must use extracts").
- Worksheets S1-S8 and tie-out sheets T1-T5, with captions, number formats, the accent palette and colour legends.
- The dashboard "Audit fees, ZSE and VFEX" (1200 × 800) and the story "What drives audit fees on the ZSE and VFEX" (6 points).

Proven in Tableau Public 2026.3: detail (`lod`) encodings, aggregate calculations, Count, fixed and log axes, palettes, one labelled pane per measure (S6), the dashboard zones and the story.

Lessons for the legacy (no manifest) workbook format: the `<extract>` element takes only `count`, `enabled` and `units`; omit the datasource `<layout>` element (it then needs `dim-percentage` and `measure-percentage`). Tableau lists any schema error on open, with line and column.

Tableau Public publishes the data openly. All files are built from public annual reports and public rate and CPI series, and they contain no partner names.

### Calculated fields
```text
// drivers
[Premium %]             = (EXP([coef]) - 1) * 100
[CI low % (clustered)]  = (EXP([ci_low_cluster]) - 1) * 100
[CI high % (clustered)] = (EXP([ci_high_cluster]) - 1) * 100
// switchers (aggregate)
[Mean fee change % (by rule)]      = (EXP(AVG([d_ln_fee])) - 1) * 100
[Mean fee change % (closing rate)] = (EXP(AVG([d_ln_fee_closing])) - 1) * 100
// fee_panel
[Fee per US$1m assets (nominal)] = IF [total_assets_status] = "ok" THEN [audit_fee_usd] / ([total_assets_usd] / 1000000) END
```

### Sheets
| Sheet | Mark | Columns | Rows | Colour / label / detail | Filters | Manual finish |
|---|---|---|---|---|---|---|
| S1 Size | Circle | SUM(total_assets_usd) | SUM(audit_fee_usd_real_2025) | Colour auditor_group; detail ticker, fy | total_assets_status = ok | Both axes logarithmic; tooltip with company, FY, fee, assets |
| S2 Elasticity by model | Circle | SUM(coef) | model | Label coef | feature = ln_assets; 7 models | Reference line at 1; error bars from ci_low_cluster / ci_high_cluster (dual axis) |
| S3 Fee per US$1m | Bar | fy | SUM(median_fee_per_usd1m_assets) | Label | — | FY2025 bar in the accent colour |
| S4 Total fees | Bar | fy | SUM(total_fee_usd_real_2025) | Label | — | Add n_fees to the tooltip |
| S5 Premiums | Bar | SUM(Premium %) | feature_label | Label | model = M3 full; 4 features | Reference line at 0; Big 4 in the accent colour |
| S6 Forced switch | Bar | group | Mean fee change % (by rule), (closing rate) | Label | — | Caption: DiD -41.1% (rule), -24% (closing); suggestive |
| S7 Coverage | Bar (stacked) | fy | CNT(ticker) | Colour status_label | — | "Fee in panel" in the accent colour |
| S8 Findings | Text | — | row_id, question_id, finding | Text SUM(number) | — | — |
| T1-T5 | Text | | | | | Tie-out values (Section 4) |

**Finishes now written by the generator:** S1 log axes (fixed 1m-10bn and 1k-10m) and the auditor palette; S2 axis fixed at 0-1; S5 Big 4 in the accent colour; S6 group colours with one labelled pane per measure; S7 status palette; captions and number formats. **Not done (optional):** reference lines, error bars and custom tooltips.

### Dashboard and story (written by the generator)
**Dashboard "Audit fees, ZSE and VFEX"** (1200 × 800; Tableau adds a default phone layout when it is published):

| Position | Sheets |
|---|---|
| Top row | S1 (with its colour legend) and S2 |
| Middle row | S3, S4 and S5 |
| Bottom row | S6 and S7 (each with its colour legend) |

Footer text: "Source: UMFDOP Agent 4 result tables and mart exports; data as of 2026-11-19. Amounts in US$; real = 2025 US$ (US CPI). Public annual reports, FY2021-FY2025."

**Story points.** The navigator shows about 50 characters, so the captions in the workbook are short:

| Point | Sheet | Caption in the workbook |
|---|---|---|
| 1 | S1 | Elasticity 0.647: fees rise less than size |
| 2 | S2 | Every model puts the elasticity at 0.59-0.68 |
| 3 | S3 | Fee per US$1m of assets: US$2,936 to US$1,844 |
| 4 | S5 | At equal size, only Big 4 (+50.8%) is borderline |
| 5 | S6 | Forced switchers: fees grew 41% less (8 issuers) |
| 6 | S7 | 189 of 245 issuer-years disclose a usable fee |

The full sentences, for the Tableau Public description:
1. S1: Fees rise with size, but less than proportionally: elasticity 0.647 (95% CI 0.50 to 0.79).
2. S2: Every model specification puts the elasticity between 0.59 and 0.68, well below 1.
3. S3: The median fee per US$1m of assets fell from US$2,936 in FY2021 to US$1,844 in FY2025.
4. S5: Once size is held constant, IAS 29, modified opinions and losses carry no measurable premium. The Big 4 premium (+50.8%) is borderline.
5. S6: Clients forced off Deloitte and PwC saw fees grow 41% less than others. This is suggestive only: 8 issuers, p = 0.08.
6. S7: 189 of 245 issuer-years disclose a usable fee. Wider fee disclosure would sharpen every result.

## 4. Tie-out table
Expected values come from Agent 4's tables. The browser preview also reproduces rows 1-11 from the underlying rows (28 of 28 checks match). Power BI values were read from the Coverage and tie-out page, and Tableau values from sheets T1-T5, S3, S6 and S7, on 2026-11-21. **Result: every row matches within rounding.**

| # | KPI | Visual / sheet | Expected (source) | Power BI | Tableau | Difference |
|---|---|---|---|---|---|---|
| 1 | Size elasticity | Summary card / T1 | 0.647 (findings row 0) | 0.647 | 0.647 | 0 |
| 2 | R², size only | Summary card / T1 | 0.437 (findings row 1) | 0.437 | 0.437 | 0 |
| 3 | Big 4 premium | Summary card / T1 | +50.8% (findings row 10) | 50.8 | 50.8 (T1, S5) | 0 |
| 4 | Forced-switch DiD, rule-based | Summary card / T1; S6 caption | -41.1% (findings row 11) | -41.1 | -41.1 | 0 |
| 5 | DiD recomputed from switchers | Tie-out table | -41.1% (findings row 11) | -41.098 | n/a (S6 group means -51.9 and -18.3 imply -41.1) | 0.0018 (rounding) |
| 6 | Median change, same issuers FY2024 to FY2025 | Summary card / T1 | -10.8% (findings row 15) | -10.8 | -10.8 | 0 |
| 7 | Fee per US$1m of assets, FY2025 | Summary card; Market / T1, S3 | 1,844 (findings row 14; fee_summary FY2025: 1,843.66) | 1,843.663 | 1,844 (T1, S3) | 0.003 (rounding) |
| 8 | Total disclosed fees FY2025, real 2025 US$ | Summary card / T2 | 11,844,389 (fee_summary FY2025) | 11,844,389.29 | 11,844,389 | 0 |
| 9 | Median fee FY2025, real 2025 US$ | Tie-out table / T3 | 162,675 (fee_summary FY2025) | 162,675.195 | 162,675 | 0 |
| 10 | Issuer-years with a fee / in scope | Coverage cards / T5, S7 | 189 / 245 (fee_panel; coverage) | 189 / 245 | 189 (T5) / 245 (S7 total) | 0 |
| 11 | Delta (DLTA.ZW) FY2025 fee | Tie-out table / T4 | 580,000 US$ (fee_panel; brief F14) | 580,000 | 580,000 | 0 |
| 12 | Benchmark median fee at US$100m of assets, FY2025 | Size page model line | about 171,000 (Agent 4 pack, Section 3) | 170,990.722 | n/a | within rounding |

Screenshots: `docs/img/powerbi-summary.jpg`, `docs/img/powerbi-tieout.jpg` and `docs/img/tableau-dashboard.jpg`.

Investigate any difference above rounding before sign-off.

## 5. Portfolio case study
`umfdop/case-study/audit-fees-README.md`: a one page for GitHub or a portfolio site.

## 6. Build record and how to rebuild
Built on Nelson's machine on 2026-11-21:

| Item | Path | Status |
|---|---|---|
| BI data | `bi_data\` (9 CSVs) | Done |
| Power BI report | `Audit Fees.pbip` (+ `.Report`, `.SemanticModel`) | Done; tie-out 13 of 13 |
| Tableau workbook | `tableau\Audit Fees.twb` + 6 `.hyper` extracts; packaged copy `tableau\Audit Fees.twbx` | Done; tie-out T1-T5 match; published to Tableau Public 2026-11-21 |
| Scripts | `scripts\` (prepare, PBIP and TWB generators) | Done |
| Docs and screenshots | `docs\` | Done |

To rebuild from scratch:
1. `python prepare_bi_data_audit_fees.py results bi_data`
2. Power BI: save a blank report once as `Audit Fees.pbip`, close it, run `python pbip_gen_audit_fees.py <that folder> C:\<path>\bi_data\`, reopen and refresh.
3. Tableau: `pip install tableauhyperapi`, then
   `python twb_gen_audit_fees.py "tableau/Audit Fees.twb" C:/<path>/bi_data C:/<path>/tableau bi_data tableau`, open the `.twb` in Tableau Public and use File > Export Packaged Workbook for the `.twbx`.
4. **Published to Tableau Public on 2026-11-21, with Nelson's approval** (File > Save to Tableau Public As..., opened on the story): [What drives audit fees on the ZSE and VFEX (FY2021-FY2025)](https://public.tableau.com/app/profile/nelson.mwerenga7376/viz/WhatdrivesauditfeesontheZSEandVFEXFY2021-FY2025/WhatdrivesauditfeesontheZSEandVFEX). The live story loads with all 6 captions and the S1 log axes. The data are public annual-report figures with no personal data. The Tableau Public description (the full story sentences in Section 3) is not set yet.

Known risk carried forward: the open data limitations in the Agent 2-4 packs. They are listed in the BRD as OQ2-OQ9 and risks C1-C7.

Pipeline: Complete - Deliverables: BRD, Power BI dashboard, Tableau story, case study
