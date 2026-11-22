# Agent 1 - Addendum 2 to the audit-fees brief: closing the FY2024/FY2025 report gaps
Date: 2026-11-18 (pass 2)   Parent: `umfdop/briefs/agent1-brief-2026-11-18-audit-fees.md` (Section 11)

## 1. What was done
- Re-pulled the ZSE document index (`/api/issuer-documents`) for all 37 issuers on the gap list. It added one full annual report (ZSEH FY2025). Everything else in the index for FY2024/25 is abridged results, which carry no fee line (F15).
- Queried the WordPress media libraries of the company sites the sandbox can reach (`wp_media_search.py`) and ran web searches for company-hosted PDFs.
- Downloaded 10 reports, checked each is a PDF with a text layer, detected the year-end, and scanned for fee lines (`find_fees.py`). All tested in the sandbox on 2026-11-18.

## 2. Reports added (`D2_annual_report_manifest_pass2.csv`)
| Ticker | File | Year-end | Pages | Fee line found | Note for Agent 2 |
|---|---|---|---|---|---|
| AFDS | AFDS_2024_AR.pdf | 2024-03-31 | 37 | yes | Label is "Current period audit fees and expenses": fee_scope includes expenses |
| AFDS | AFDS_2025_AR.pdf | 2025-03-31 | 41 | yes | Same label |
| AXIA | AXIA_2024_AR.pdf | 2024-06-30 | 167 | yes | Two lines (group and company) |
| AXIA | AXIA_2025_AR.pdf | 2025-06-30 | 170 | yes | Two lines (group and company) |
| DLTA | DLTA_2024_AR.pdf | 2024-03-31 | 102 | label only | Note 9.3; the two-column layout splits label and figures, so read the page rather than parse the line |
| DZL | DZL_2025_AR.pdf | 2025-12-31 | 66 | yes | Several lines (fee, prior-year fee, accrual). Pick the expense line, not the accrual |
| NMBZ | NMBZ_2024_AR.pdf | 2024-12-31 | 111 | yes | Four columns (inflation-adjusted and historical, group and company). Confirm headers |
| TURN | TURN_2024_AR.pdf | 2024-12-31 | 93 | yes | "Auditors remuneration - external audit" |
| ZBFH | ZBFH_2025_AR.pdf | 2025-12-31 | 344 | no | About 13% of text lines use a shifted font encoding. Decode or OCR the notes before concluding the fee is not disclosed |
| ZSEH | ZSEH_2025_AR.pdf | 2025-12-31 | 135 | yes | "Audit fees" |

## 3. Coverage of FY2024/FY2025, 49 core issuers
| | Before pass 2 | After pass 2 |
|---|---|---|
| Both years | 12 | 17 |
| One year | 10 | 10 |
| Neither | 27 | 22 |
| Issuer-years in hand (of 98) | 34 | 44 |

Two more issuer-years (MASH FY2024 and PHL FY2024) are already downloaded but image-only. They need OCR.

## 4. What remains (`coverage_gaps.csv`, 32 issuers)
- **26 need a browser download.** Nearly all are on AfricanFinancials, which returns HTTP 403 to scripts. CBZ, BAT and Zimpapers sit behind Cloudflare challenges, and about a dozen other company sites reset, refuse or time out on the sandbox's connection.
- **2 need OCR as well as a browser download:** MASH and PHL.
- **3 are open questions.**
  - RTG FY2025: only abridged results have been published.
  - HCCL: no annual report after FY2021 found.
  - BIND: no annual report after FY2023 found.
- **1 should probably be excluded.** INFR listed on the VFEX in about March 2026, after the Econet exit offer (AfricanFinancials, single_source). It has no FY2024/25 annual report as a listed issuer.
- **Correction to the first gap list.** AfricanFinancials uses `vx-` for VFEX issuers (e.g. `vx-phl-2025-ar-00`, `vx-zimw-2024-ar-00`), `zw-nmb` for NMBZ, and EHZL for TNCI. The first list used `zw-<ticker>` for all. Where a URL was seen in search results, the gap file marks it "(seen)".
- **Backfill source found.** fbc.co.zw lists FBC annual reports for 2013-2024 (useful for FY2021-2023).

## 5. Sample decisions for Nelson
1. **INFR:** exclude it from the FY2021-2025 panel? (Recommended: yes.)
2. **ZSEH FY2024:** this predates its 10 Jul 2025 self-listing (F13). Keep it as an unlisted comparator, or drop it?
3. **HCCL and BIND:** if no report exists, record each as "no report published", not as missing data. Non-publication is itself a governance signal, and silently dropping them would bias the sample toward healthier firms.

## 6. Register
No new register rows. AUD-008 (active issuer counts) is still waiting for your approval.

## 7. Files
- `umfdop/data/audit_fees/D2_annual_report_manifest_pass2.csv` (new; same columns as D2 plus `fee_lines_found`, `acquired` and `notes`)
- `umfdop/data/audit_fees/coverage_gaps.csv` (replaced; adds `status` and `notes`)
- `umfdop/scripts/audit_fees/get_audit_fee_data.py` (updated to read the pass-2 manifest; tested in the sandbox on two files, MD5 match)
- `umfdop/scripts/audit_fees/wp_media_search.py` (new; tested in the sandbox)
