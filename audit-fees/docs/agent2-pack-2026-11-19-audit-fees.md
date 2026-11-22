# Agent 2 - Ingestion and Cleaning Pack
Brief: Agent 1, 2026-11-18, "Company size, group complexity and external audit fees" (with Addenda 2 and 3)
Run: sandbox, 2026-11-19. Script `umfdop/scripts/audit_fees/agent2_audit_fees.py` (tested in sandbox; idempotent - two runs give identical outputs apart from `loaded_at`).
**Updated 2026-11-19 (second run):** the 29 rejected review items were resolved by hand and 20 accepted rows were corrected (Section 5b). Agent 2 approved by Nelson on 2026-11-19.
**Third run 2026-11-19 (during the Agent 3 build):** the database checks found 7 more upstream problems, fixed here (Section 5c). The panel row count is unchanged.

## 1. File inventory
| ID | Requested dataset | File received | Status |
|---|---|---|---|
| D1 | Listed universe | `D1_listed_universe.csv` (56 issuers) | OK |
| D2 | Full annual reports | 296 PDFs, 251 unique (`D2_annual_report_manifest_v2.csv`) | OK. 16 image-only, all 16 OCR'd |
| D3 | Audit-fee panel | Built by this step: `clean/audit_fee_panel.csv` | Output |
| D4 | AGM notices | 152 PDFs (`D4_agm_notice_manifest.csv`) | OK. 31 image-only, not OCR'd |
| D5 | FX ZWL/ZWG per USD | `D5_imf_er_monthly.csv` (IMF monthly), extended back to 2020-01 at Agent 3 | OK. RBZ daily ZWL rates for 2021-2023 still not available |
| D6 | US CPI | `D6_fred_CPIAUCSL.csv` | OK |
| D7 | Audit-market events | `D7_audit_market_events.csv` | OK |
| D8 | Unlisted pilot | - | Phase 2, not requested yet |
| D9 | Ncube (2014) | - | Missing (Nice). Zenodo refuses the sandbox |
| - | Hand-verified values | `manual_overrides.csv` (344 rows: 33 issuer-year fee values, 16 "not disclosed", period and date fixes) | New in this run |

## 2. Data profile
- **D2 annual reports.** The 251 unique PDFs have 31,688 pages. Text was extracted with `pdftotext -layout` (poppler 24.02), which keeps columns separated by two or more spaces.
  - Year-end detected from the text in 275 of 296 files. The rest take the year from the file label.
  - Panel grain: 49 core issuers x FY2021-FY2025 = 245 issuer-years (INFR included, then excluded by rule).
  - Fee labels seen: "Audit fees", "Auditors' remuneration", "Independent auditors' remuneration", "External audit fees", "Financial statements audit fees", "Financial statement audit-current year fees", "Audit fees and expenses", "Auditing fees and related costs", "Accounting and auditing fees", "- Current year" under an "Auditors' remuneration" heading, and AGM resolutions printed inside the report.
  - Column layouts: 2 columns (current, prior); 4 columns (IAS 29 inflation-adjusted + historical cost, or group + company); 8 columns (IAS 29 x group/company). Some reports print the historical-cost notes as a separate set further back in the report.
  - Scale is stated as `ZWG'000`, `ZWL'000`, `US$'000`, `ZW$ 000` or not at all. It often appears only in the statement headers, not in the note.
- **D4 AGM notices.** 152 PDFs; 121 have a text layer. Auditor named in 107, fee amount stated in 13, tenure phrase in 61.
- **D5 FX.** 82 monthly rows, 2020-01 to 2026-09 plus a spurious 2027-M03 row. The first file started at 2020-12, which left FY2021 windows with year-ends before November 2021 short of months; 2020-01 to 2020-11 were added from the same IMF API on 2026-11-19 (the 2020-12 values match the first file exactly).
  - Units are USD per local unit; the clean file inverts them.
  - ZWL through 2024-03, ZWG from 2024-04: the IMF series switches unit in April 2024, 13.4 ZWG per USD.
- **D6 CPI.** 82 monthly rows, 2020-01 to 2026-10. The value for 2025-10 is missing in the FRED file.
- **D1:** 56 rows. **D7:** 7 rows, no issues.

## 3. Issues found
| ID | File | Column | Issue | Rows affected | Severity |
|---|---|---|---|---|---|
| I01 | D2 | fee | 9+ label variants; some labels include expenses, accounting or "related costs" | 27 accepted rows flagged | Medium |
| I02 | D2 | fee | IAS 29 notes show inflation-adjusted and historical columns (4 or 8 numbers); the header may say "historic cost", be font-encoded, or be missing on the fee page | 94 accepted rows on the historical basis | High |
| I03 | D2 | fee, total_assets | Scale (`'000`) stated only in statement headers, or not at all | 98 accepted rows assume units (checked by R09 and R19); 2 scale errors fixed by hand (CBZ FY2022-23) | High |
| I04 | D2 | all money | Currency changes by issuer-year: ZWL (to early 2024), ZWG (2024+), USD functional currency | All | High |
| I05 | D2 | fee | Two-column page layouts put unrelated text and numbers on the same line | about 15 rows | Medium |
| I06 | D2 | text | 16 image-only PDFs. OCR splits or merges digit groups ("6735 945", "11.938 440") | 16 files | Medium |
| I07 | D2 | text | Font private-use ligatures (U+F001/F002) break "Inflation"; ZBFH FY2025 uses a shifted font encoding | some files | Medium |
| I08 | D2 | fy | Year-ends in Feb, Mar, Jun, Sep, Oct and early January (Edgars, 52-week year) | All | Medium |
| I09 | D2 | fee | AGM resolution amounts can be company-only (SCIL FY2024: 123,567 vs group 314,529) | 1 | Low |
| I10 | D2 | file | 45 duplicate copies (same MD5) from different sources | 45 files | Low |
| I11 | D2 | fee | No audit-fee line in the report (checked by hand) | 16 issuer-years: EDGR FY2022-25, ZIMW FY2021-25, ZIMP FY2022-24, RIOZ FY2022, UNIF FY2022, WILD FY2022, TSL FY2022 | High (for those rows) |
| I12 | D2 | total_assets | Total assets column or scale inconsistent with the fee (fee/assets outside 0.001%-2%) | 22 review, 20 not found, 9 not comparable | Medium |
| I13 | D5 | rate | Units are USD per local unit; spurious 2027-M03 row; first file started 2020-12 | 82 / 1 | Medium |
| I14 | D6 | cpi_index | 2025-10 missing | 1 | Low |
| I15 | D4 | text | 31 image-only notices | 31 | Low |
| I16 | D2 | fee | Company-only note picked where a group note exists elsewhere in the report | 5 (CBZ FY2024-25, FBC FY2023-25), fixed by hand | High |
| I17 | D2 | fee | Separate historical-cost note set later in the report; the extractor took the inflation-adjusted note | 6 (DZL FY2021, MSHL FY2021, FIDL FY2021-23, ZBFH FY2021/2023), fixed by hand | High |

## 4. Cleaning rules
| Rule | File | Column | Issue | Rule | Rationale |
|---|---|---|---|---|---|
| R01 | D2 | file | I10 | Use one primary file per issuer-year. Prefer the file with the best-scoring fee line, then a detected year-end. Ignore MD5 duplicates | One source per row |
| R02 | D2 | fy, fy_end | I08 | `fy` = calendar year of the most frequent "year/period ended" date; `fy_end` is that date | Single, documented FY rule (brief Section 9) |
| R03 | D2 | fee | I01 | Match label variants with one regex. Exclude committee, policy, approval, rotation and tender text | Avoid governance text |
| R04 | D2 | fee | I02 | With IAS 29 headers ("historical" or "historic" cost): take the **historical-cost current-year** value (brief Section 9); keep the inflation-adjusted value in `audit_fee_alt`. Group/company layouts: group value; company in `audit_fee_alt`. 8 columns: historical group. Where only inflation-adjusted figures are published, keep them with `fee_basis = inflation_adjusted_or_single` | Brief rule |
| R05 | D2 | fee | year order | If the header years ascend, the current year is the later column | Some reports print prior year first |
| R06 | D2 | fee | heading-only notes | When the label line has no numbers, read the next 8 lines in the same text column. Prefer a "Total" line, else the first value line. Skip AGM resolution lines | Covers Delta, FCA, NMBZ, Cafca layouts |
| R07 | D2 | fee | I05 | Read numbers only to the right of the label, stop at the first text column, and drop a leading note reference (e.g. "10.1") | Two-column pages |
| R08 | D2 | scale, ccy | I03, I04 | Currency and scale come from the nearest header above the line on the same page. If the note states no scale, use the statement-of-financial-position scale when the currency matches (`fee_scale_from_statements`); otherwise units (`fee_scale_assumed_units`) | Never guess beyond the document |
| R09 | D2 | fee | gate | **Accept** a fee only if the currency is known and the fee converts to between USD 1,000 and 5,000,000 at the IMF FY-average rate (D5). The conversion is a validation only; the panel keeps the reported currency | Catches scale and column errors |
| R10 | D2 | total_assets | I12 | Fee/total assets must be 0.001%-2% for `total_assets_status = ok`. Otherwise `review`, kept, not used blind | Size check without dropping the fee |
| R11 | D2 | text | I06, I07 | Map ligatures and curly quotes; for OCR text, repair digit groups. OCR rows are capped at medium confidence. OCR rows with 4+ columns and no IAS 29 header are rejected for review | OCR errors are column errors |
| R12 | D2 | fee | cross-year | USD/ZWG fees must equal the next report's prior-year column (1% tolerance). On a mismatch, pick the candidate line that matches. If none matches, flag `cross_year_mismatch` and set confidence to medium. ZWL inflation-adjusted comparatives are restated, so ZWL rows are compared only. Hand-verified fees are compared, never replaced | Uses the audited comparative |
| R13 | D2 | fee | I11 | If no fee line is found and the next report gives a USD prior-year fee, or a ZWG one for a year ending on or after 2024-04-01, fill from it (`fee_mode = next_report_comparative`, medium). An AGM-resolution amount that disagrees with the comparative is replaced by it | Audited comparative beats a company-only amount; a ZWG comparative cannot stand in for a ZWL year |
| R14 | D2 | panel | decisions | INFR excluded; ZSEH FY2021-2024 pre-listing; HCCL, BIND, COTT and ARTD missing years coded `no_report_published`; others `no_report_found` | Decisions of 2026-11-18 |
| R15 | D2 | any | review | `ref/manual_overrides.csv` (ticker, fy, field, value, page, note) is applied after extraction. Overridden fields are listed in `override_fields` and flagged `manual_override`; a hand-read fee gets `fee_mode = manual` and confidence high. `field = status, value = fee_not_disclosed` keeps the row rejected with that reason | Hand-verified values win, with lineage |
| R16 | D5 | rate | I13 | Invert to local currency per USD; label ZWL to 2024-03, ZWG from 2024-04; reject periods after 2026-10 | Correct units, no spurious row |
| R17 | D6 | cpi_index | I14 | Reject the null month; no interpolation at this step | Agent 4 decides imputation |
| R18 | D4 | text | I15 | Keep notices with text; reject image-only notices with reason `needs_ocr` | Low value; fees are in D2 |
| R19 | D2 | fee | I03, I16 | Within each issuer (3+ years), flag `fee_usd_outlier_within_issuer` when the USD check value is below 0.1x or above 10x the issuer median, and set confidence to medium. 0 rows flagged after the hand review | Catches '000 errors and company-only picks that pass R09 |
| R21 | D2 | audit_report_date | lag | The report date is the first date in the auditor's signature block (after "Registered Public Auditor", "Chartered Accountants (<country>)", the PAAB certificate or "Date:") within 11 pages of the report start; it must fall after the year-end, within 450 days and not after the run date. Fallback: the first such date after "Chartered Accountants". `audit_report_date_method` records which | The first rule picked dates from key audit matters and directors' reports (DLTA FY2023 read 2024-03-31; the signature says 19 May 2023) |
| R22 | D4 | meeting_or_notice_date | date | The date in the ZSE document name first (the notice date), else the first text date between 2020-07-01 and 90 days after the run date; `notice_date_source` records which | The first rule took the first date in the text (TNCI notices read 2012-03-29) |
| R20 | D2 | fee | definition | The fee is the current-year charge for the audit of the financial statements. Where a report splits audit from half-year review or non-audit services, take the audit line (e.g. TANG FY2024-25); otherwise take the disclosed total and keep `fee_label_includes_other_costs` | Standard audit-fee definition |

## 5. Reconciliation
- **Cross-year check (R12):** 88 consecutive issuer-year pairs.
  - **USD/ZWG:** 31 of 36 agree. The 5 that disagree are flagged: NMBZ FY2024, DZL FY2024, PHL FY2022, SIM FY2023 and SIM FY2024.
  - **ZWL:** 45 of 52 agree. The rest are inflation-adjusted restatements, which are expected (for example ARTD FY2021).
- **Manual spot check (first run):** 34 accepted rows were compared with the cited PDF pages.
  - **Errors found:** 3 (GBH FY2024 took the inflation-adjusted value; MASH FY2021 had OCR digit errors; the CAFCA FY2022-23 OCR columns were wrong). Fixed by rules R11 and R04 and by the review below.

## 5b. Review of 2026-11-19 (29 rejected items and a sweep of accepted rows)
Every value below was read from the cited page; image-only pages were checked on the page image. The full lineage is in `manual_overrides.csv`.

**The 29 rejected items**
| Outcome | Issuer-years |
|---|---|
| Value recovered (13) | ARTD 2021, CAFCA 2021-2023, CBZ 2021, INN 2021, MASH 2023, SEED 2024, SIM 2022, TSL 2023, WILD 2021, ZBFH 2022, ZBFH 2025 |
| No audit-fee line in the report: `fee_not_disclosed` (16) | EDGR 2022-2025, ZIMW 2021-2025, ZIMP 2022-2024, RIOZ 2022, UNIF 2022, WILD 2022, TSL 2022 |

Notes on the recovered values:
- **CBZ 2021:** the queued line (18 577) was the company note; the consolidated note on p111 gives 80,041 thousand ZWL (historical cost).
- **SEED 2024:** the only historical-cost figure is in the directors' report: ZWL 1,357,365,374 "historical values".
- **TSL 2023 and WILD 2021:** inflation-adjusted only.
- **ZBFH 2025:** read after decoding the shifted font; company figure 4,631,125 on p256.

**Accepted rows corrected in the sweep (20)**
| Problem | Issuer-years | Fix |
|---|---|---|
| Inflation-adjusted column taken; historical cost in the same line | ZBFH 2021, ZBFH 2023, ZIMR 2022, TURN 2021-22, DLTA 2021-23 | Historical-cost value. DLTA fixed by R04 ("historic cost" header); others by override |
| Separate historical-cost note set later in the report | DZL 2021, MSHL 2021, FIDL 2021-23 | Historical-cost value from that set |
| Company note taken instead of group | CBZ 2024-25, FBC 2023-25 | Group value |
| Scale read as units | CBZ 2022-23 | x1000 (header "ZWL$ 000") |
| Audit-fee provision taken instead of the expense | SACL 2022 | Expense note p75 |

Each corrected historical-cost value equals the prior-year column of the next report where one exists (for example ZIMR 2022 -> 62,588,763; FIDL 2022 -> 21,931,736; CBZ 2023 -> 575,811 thousand).

Field fixes: BIND 2022 currency USD; RIOZ 2021 basis "as reported" (USD functional currency, no IAS 29); FCA 2023-24 scope labels.

**Still open:** 44 size checks in `review/review_queue.csv`. These concern total assets (scale, column or basis), not the fee. They do not block Agent 3. Agent 4 should use `total_assets_status = ok` rows for size models, or these rows get fixed in a later pass.

## 5c. Fixes found while building the database (Agent 3, 2026-11-19)
The PostgreSQL constraints and validation checks rejected or flagged these. Each was fixed here, upstream, not by relaxing a constraint.

| Found by | Problem | Fix |
|---|---|---|
| CHECK: no ZWG fee before April 2024 | RIOZ FY2023 had been filled (R13) with 1,198 ZWG'000, the FY2024 report's comparative, for a year that ended in December 2023 | R13 guard. The FY2023 report gives the fee on a line labelled "Current" (not "Current year"): 212,598 ZW$'000, read by hand (p71) |
| NOT NULL on `fy_end` | ZBFH FY2025 year-end not machine-readable (shifted font) | `fy_end` = 2025-12-31 by override; ZBFH reports to 31 December in every year and the note's prior column equals FY2024 |
| V12: short FX windows | D5 started at 2020-12, so 18 FY2021 rows averaged 3-11 months instead of 12. FY2021 March year-ends moved by +23% in USD | D5 extended to 2020-01 |
| V13: SQL vs Python USD check | TANG FY2024 and SCIL FY2024 kept the USD check of the fee before R12/R13 replaced it | The USD check and fee/assets ratio are recomputed after R12/R13 |
| Report-date review (audit lag) | Dates taken from key audit matters, directors' reports and a future date (ZIMP FY2025: 2026-12-31) | R21. 30 dates changed or filled; coverage 140 -> 151 rows; SCIL FY2023 set to blank (the auditor's report text is not extractable) |
| Period check | TNCI FY2025 is a 10-month period to 31 Dec 2025 (year-end moved from February). The panel had it as February 2025 | `fy_end` = 2025-12-31, report date 2026-03-30, flag `short_period_10m`. The prior column (4,832 ZWG'000) is the 12 months to February 2025 |
| AGM date range check | Notice dates such as 2012-03-29 and 2015-08-05 | R22 |

## 6. KNIME node sequence
PDF parsing stays in Python. KNIME's Tika Parser drops the column spacing that the fee and IAS 29 columns depend on. KNIME runs the script and handles the tabular steps.

| # | Node | Configuration | Purpose |
|---|---|---|---|
| 1 | Python Script (KNIME Python Integration) | `import runpy, sys; sys.argv=["agent2","--ocr"]; runpy.run_path("agent2_audit_fees.py", run_name="__main__")`; working dir = project folder | Text extraction, panel build and reference cleaning |
| 2 | CSV Reader | `clean/audit_fee_panel.csv`, UTF-8, header row | Load panel |
| 3 | CSV Reader | `rejects/audit_fee_panel_rejects.csv` | Load rejects |
| 4 | Table Validator | Required: ticker, fy, audit_fee, audit_fee_ccy; fy in 2021-2025; audit_fee_ccy in {USD, ZWG, ZWL} | Contract check |
| 5 | Rule Engine | `$extraction_confidence$ = "high" => "A"`; `TRUE => "B"` -> `quality_tier` | Tier for Agent 4 robustness runs |
| 6 | GroupBy | Group by fy, extraction_confidence; count | Run-log table |
| 7 | Concatenate | Panel (out) + rejects | Check rows in = out + rejected |
| 8 | CSV Writer | `clean/audit_fee_panel_knime.csv` | Hand-off copy |

## 7. Python script
`umfdop/scripts/audit_fees/agent2_audit_fees.py`: tested in sandbox (Python 3.12, pandas 3.0.5, poppler 24.02, tesseract for `--ocr`). It is in the project, too long to repeat here.
- **Assumptions:** run from the project folder holding `raw/` (filled by `get_audit_fee_data.py`) and `ref/` (the seven reference files listed in its docstring plus `manual_overrides.csv`).
- **Outputs:** `clean/`, `rejects/`, `review/` and the text cache `work/txt/`.

Run log (sandbox, 2026-11-19, third run):
```
D3 audit_fee_panel: in=245 out=189 rejected=56 -> clean/audit_fee_panel.csv
   reject reasons: {'no_report_found': 17, 'fee_not_disclosed': 16, 'pre_listing_year': 4, 'no_report_published': 14, 'excluded_issuer': 5}
   confidence: {'high': 107, 'medium': 82}
   review queue: 44 items -> review/review_queue.csv
D5 fx_monthly: in=82 out=81 rejected=1
D6 us_cpi_monthly: in=82 out=81 rejected=1
D1 issuer: in=56 out=56 rejected=0
D7 audit_market_event: in=7 out=7 rejected=0
D4 agm_notice: in=152 out=121 rejected=31
RUN OK
```

Panel by FY (accepted): 2021: 41, 2022: 32, 2023: 38, 2024: 36, 2025: 42 (45 issuers). Currency: ZWL 100, USD 69, ZWG 20. Fee basis: historical 94, as reported 84, inflation-adjusted only 11.

Coverage of the other fields:

| Field | Rows |
|---|---|
| auditor firm | 166 |
| opinion type | 152 |
| total assets | 169 (140 pass the size check) |
| net income | 163 |
| revenue | 154 |
| audit report date | 151 |
| partner PAAB number | 109 |

## 8. Data contract (for Agent 3)
| File | Grain | Column | Type | Unit | Nullable | Allowed values | Key |
|---|---|---|---|---|---|---|---|
| audit_fee_panel.csv | issuer x fiscal year | ticker | text | - | no | D1 tickers | PK (ticker, fy); FK issuer |
| | | fy | int | year | no | 2021-2025 | PK |
| | | fy_end | date | ISO | no | | |
| | | exchange | text | - | no | ZSE, VFEX | |
| | | audit_fee | numeric | base units of `audit_fee_ccy` | no | > 0 | |
| | | audit_fee_ccy | text | - | no | USD, ZWG, ZWL | |
| | | audit_fee_scale | int | multiplier applied | no | 1, 1000, 1000000 | |
| | | fee_basis | text | - | no | historical, as_reported, inflation_adjusted_or_single | |
| | | fee_scope | text | - | no | group, as_reported | |
| | | audit_fee_alt | numeric | same ccy | yes | inflation-adjusted or company value | |
| | | fee_mode | text | - | no | same_line, lookahead, manual, cross_year_selected, next_report_comparative | |
| | | fee_page, fee_line | int, text | - | yes | lineage | |
| | | audit_fee_prior_col | numeric | same ccy | yes | prior-year column of the same line | |
| | | total_assets, total_liabilities, revenue, net_income | numeric | base units of `<field>_ccy` | yes | | |
| | | `<field>_ccy`, `<field>_scale`, `<field>_page` | text, int, int | - | yes | | |
| | | total_assets_status | text | - | no | ok, review, not_found, not_comparable | |
| | | presentation_ccy | text | - | yes | USD, ZWG, ZWL | |
| | | ias29_applied | bool | - | no | | |
| | | auditor_firm | text | - | yes | Ernst & Young, KPMG, Deloitte, PwC, Axcentium, Grant Thornton, BDO, Baker Tilly, Forvis Mazars, MGI, ... | |
| | | auditor_network | text | - | yes | Big4, other (Deloitte after 2024-10-31 = Axcentium, per AUD-004) | |
| | | opinion_type | text | - | yes | unmodified, qualified, adverse, disclaimer | |
| | | audit_report_date, audit_report_date_method | date, text | ISO | yes | > fy_end; signature_block, first_date_after_anchor, manual | |
| | | audit_lag_days | int | days | yes | | |
| | | audit_partner, audit_partner_paab_no | text | - | yes | | |
| | | loss_flag | bool | - | no | | |
| | | fee_to_assets, audit_fee_usd_check | numeric | ratio, USD | yes | validation only; not for analysis | |
| | | fee_next_report_comparative, next_report_prior_match | numeric, bool | - | yes | R12 | |
| | | flags, extraction_confidence, text_source, override_fields | text | - | yes | high, medium; pdf_text, ocr | |
| | | source_id, source_file, source_url, primary_file, loaded_at | text | - | no | lineage | |
| audit_fee_panel_rejects.csv | issuer x fiscal year | ticker, fy, reject_reason, detail (+ any extracted fields) | | | | no_report_found, fee_not_disclosed, no_report_published, excluded_issuer, pre_listing_year | PK (ticker, fy) |
| issuer.csv | issuer | ticker, company, exchange, panel_status, first_listed_fy, listing_type, ... | text/int | | | | PK ticker |
| fx_monthly.csv | currency x month | period_start, period_end, currency, avg_lcu_per_usd, eop_lcu_per_usd, rate_source | date, text, numeric | local currency per USD | no | ZWL to 2024-03; ZWG from 2024-04 | PK (currency, period_start) |
| us_cpi_monthly.csv | month | period_start, cpi_index, index_base, series_id | date, numeric | 1982-84=100 | no | | PK period_start |
| audit_market_event.csv | event | event_date, event_type, firm_from, firm_to, client, detail, source_url, status | | | | | PK (event_date, event_type, client) |
| agm_notice.csv | notice | ticker, notice_file, doc_name, meeting_or_notice_date, notice_date_source, auditor_named, fee_stated, fee_stated_ccy, tenure_phrase | | | yes | notice_date_source: doc_name, text. `fee_stated` is a regex match and is not reliable (it picks up directors' fees) | PK notice_file; FK ticker |

Notes for Agent 3:
- **Currency conversion.** Money stays in the reported currency. Convert in a `mart` view from `fx_monthly`: FY-average rate for historical-cost fees, closing rate for inflation-adjusted figures (brief Section 9; MAC-007).
- **ZWL-era conversions are sensitive to the rate.** ZWL depreciated sharply inside some fiscal years (for example 2023), so the FY-average and closing rates give very different USD values for the same fee. Agent 4 should test the closing rate as a robustness check.
- **Rejects.** Load the rejects as a coverage table so "no report published" and "fee not disclosed" stay visible.

## 9. What to run and what to paste back
1. **Install:** Python 3.10+ with pandas; Poppler (`pdftotext`, `pdfinfo`, `pdftoppm`) on PATH; Tesseract only if you use `--ocr`.
2. **Folder:** download `get_audit_fee_data.py`, `agent2_audit_fees.py` and, into `ref/`, `D1_listed_universe.csv`, `D2_annual_report_manifest_v2.csv`, `D4_agm_notice_manifest.csv`, `D5_imf_er_monthly.csv`, `D6_fred_CPIAUCSL.csv`, the D7 events file renamed `D7_audit_market_events.csv`, and `manual_overrides.csv`.
3. **Run:** `python get_audit_fee_data.py`, then `python agent2_audit_fees.py --ocr`. The OCR step takes about 30 minutes the first time.
4. **Paste back:** the run log. It should match Section 7.

Pipeline: Step 2 of 5 - Agent 2 - Complete (approved 2026-11-19; third-run log above is the evidence)
