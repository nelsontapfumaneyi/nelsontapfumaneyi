# Agent 1 - Addendum 3 to the audit-fees brief: Step 1 data acquisition complete
Date: 2026-11-18 (pass 3)   Parent: `umfdop/briefs/agent1-brief-2026-11-18-audit-fees.md` (Sections 11-12 and Addendum 2)

## 1. Decisions applied (Nelson approved 2026-11-18)
- **Register:** AUD-001 to AUD-008 added to `umfdop/reference_register.csv`.
- **INFR:** excluded from the FY2021-2025 panel (it listed on the VFEX in about March 2026).
- **HCCL and BIND:** missing years are coded "no report published" rather than dropped. The same rule is applied to COTT and ARTD, which also have no annual reports for the missing years.
- **ZSEH FY2021-FY2024:** no recommendation was approved, so the default was applied. These pre-listing years (it self-listed 10 Jul 2025) are out of the listed panel. Their reports are kept, flagged as candidates for the Phase 2 unlisted comparison.
- **Browser use:** Nelson authorised Claude to use his browser to collect the AfricanFinancials copies.

## 2. How the remaining reports were obtained
- AfricanFinancials embeds each annual report as a Google Drive preview.
- Claude opened the AfricanFinancials company page for each issuer in the built-in browser on Nelson's computer and read the annual-report links there. It then read the Drive file ID from each report page, pacing requests at about 2.5 seconds after an early rate-limit response.
- The sandbox downloaded the PDFs from Google Drive. Every file was checked to start with `%PDF`.
- AfricanFinancials slugs differ from ZSE tickers for four issuers: `zw-fmhl` (FML), `vx-westp` (WPHL), `zw-ehzl` and `zw-cszl` (TNCI, earlier names), and `zw-nmb` (NMBZ). VFEX issuers use `vx-` from about 2023, with `zw-` before that.

## 3. What is now in hand
| Dataset | Content | File |
|---|---|---|
| D1 | 56 issuers; 48 in the core panel after excluding INFR | `D1_listed_universe.csv` (unchanged) |
| D2 | 296 annual-report PDFs (251 unique by MD5): 79 from the ZSE document index and company sites, 217 from AfricanFinancials | `D2_annual_report_manifest_v2.csv` |
| D4 | 152 AGM notices, 2021-2026, regenerated from the ZSE index (the earlier list had 149) | `D4_agm_notice_manifest.csv` |
| D5 | IMF ER monthly average and end-of-period, 2020-12 to 2026-09. **Units are USD per ZWL/ZWG: invert before use.** Drop the spurious 2027-M03 row | `D5_imf_er_monthly.csv` |
| D6 | FRED CPIAUCSL, 2020-01 to 2026-10 | `D6_fred_CPIAUCSL.csv` |
| D7 | 7 audit-market events | `audit_fees_D7_audit_market_events.csv` (unchanged) |
| D8 | Phase 2, after the D3 pilot | not started |
| D9 | Ncube (2014) PDF. Zenodo refuses the sandbox (HTTP 403); download it from https://zenodo.org/records/3457743 if wanted | not obtained |

## 4. Coverage: 48 core issuers x FY2021-FY2025 (240 issuer-years; `coverage_matrix.csv`)
| Status | Issuer-years |
|---|---|
| Report in hand, fee line found by the first scan | 130 |
| Report in hand with a text layer, fee line not yet found | 65 |
| Report in hand, image-only (needs OCR) | 13 |
| No annual report found | 32 |

| FY | Reports in hand | With a fee line on first scan |
|---|---|---|
| 2021 | 43 | 27 |
| 2022 | 39 | 20 |
| 2023 | 42 | 29 |
| 2024 | 40 | 22 |
| 2025 | 44 | 32 |

FY2024/FY2025 pilot coverage:
- **40 issuers have both years** (before pass 3: 17).
- **4 have one year:** NPKZ, ZECO, CFI and WPHL (FY2025 only).
- **4 have neither:** ARTD, HCCL, COTT and BIND, all coded "no report published".

## 5. Notes for Agent 2
- **Fiscal year.** `fy` is the calendar year of the most frequent "year/period ended" date in the text. `fy_source` = `label` for the 21 files where no date was detected (the year comes from the file or AfricanFinancials label). Verify the year against the statement headers before extraction.
- **Duplicates.** 45 files repeat another file's MD5 (`duplicate_of`); use the primary copy only. A company-site report and its AfricanFinancials copy can also differ in MD5 yet contain the same report: dedupe on (ticker, fy).
- **Fee lines.** The first-scan pattern is narrow. "Text, no fee line yet" means the label differs ("professional fees", "audit and other services", a fee table in the governance section) or the layout splits label and figures. Examples are DLTA FY2024 (two columns) and ZBFH FY2025 (shifted font encoding).
- **OCR.** 13 issuer-years are image-only: CAFCA (all five years), MASH, PHL and WILD.
- **Currency.** Apply the currency rules in brief Section 9. D5 is USD per local unit.
- **Sources.** AfricanFinancials copies are secondary copies of the company's own report. Where a company-site or ZSE copy of the same year exists, prefer it as the cited source.

## 6. Reproducing locally
`umfdop/scripts/audit_fees/get_audit_fee_data.py` now reads `D2_annual_report_manifest_v2.csv` and `D4_agm_notice_manifest.csv`. It downloads every non-duplicate file into `raw/reports/`, `raw/af/` and `raw/agm/`. It was tested in the sandbox on three files (S3, Google Drive and an AGM notice), and the MD5 checksums match the manifest.

Pipeline: Step 1 of 5 - Agent 1 - complete. Next: Agent 2 (Data Ingestion) on Nelson's approval.
