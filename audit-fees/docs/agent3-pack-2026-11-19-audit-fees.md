# Agent 3 - Database Build Pack
Inputs: Agent 2 pack 2026-11-19 (`umfdop/packs/agent2-pack-2026-11-19-audit-fees.md`), approved by Nelson on 2026-11-19, third-run log. Rows out:

| File | Rows out |
|---|---|
| issuer | 56 |
| fx_monthly | 81 |
| us_cpi_monthly | 81 |
| audit_market_event | 7 |
| agm_notice | 121 |
| audit_fee_panel | 189 |
| audit_fee_panel_rejects | 56 |

Business questions: Agent 1 brief 2026-11-18, BQ1-BQ4 (BQ5 is Phase 2).
Mode: autonomous. Built, loaded and validated in Claude's workspace on PostgreSQL 18.7, database `umfdop_audit`.
Files: `umfdop/sql/audit_fees/` holds 01_ddl.sql, 02_load_*.sql (7), 03_validate.sql, 04_negative_tests.sql and run_db.sh. All are tested in sandbox (PostgreSQL 18.7).

## 1. Model summary
| Table | Type | Grain | Natural key |
|---|---|---|---|
| core.dim_date | dim | One calendar day, 2015-2030 | date_key |
| core.dim_currency | dim | One currency (USD, ZWG, ZWL) | currency_code |
| core.dim_source | dim | One source dataset (D1, D2, D4-D7) | source_id |
| core.dim_issuer | dim | One listed issuer (56; 49 in the core sample) | ticker |
| core.dim_audit_firm | dim | One audit firm as named in reports, notices and events (10) | firm_name |
| core.fx_rate | temporal reference | One IMF rate per currency, rate type and calendar month | (currency_code, rate_type, valid_at WITHOUT OVERLAPS) |
| core.fact_us_cpi_monthly | fact | One US CPI value per month | (series_id, period_start) |
| core.fact_audit_fee | fact | One accepted audit fee per issuer per fiscal year | (ticker, fy) |
| core.fact_panel_exclusion | fact | One core issuer-year with no accepted fee, and why | (ticker, fy) |
| core.fact_agm_notice | fact | One AGM notice document | notice_file |
| core.fact_audit_market_event | fact | One rule, network exit or auditor switch | (event_date, event_type, firm_from, client), NULLS NOT DISTINCT |
| audit.load_log | audit | One load run per table | load_id |

**Mart views** (read-only role `bi_reader`):
- `v_audit_fee_usd`: one row per accepted issuer-year, with the fee in its reported currency and in USD three ways:
  - by the brief's rule;
  - at the fiscal-year average rate;
  - at the closing rate.

  It also gives the fee in 2025 USD (US CPI), size and results in USD, and labels (`is_big4`, `opinion_modified`).
- `v_panel_coverage`: every core issuer for FY2021-FY2025 (245 cells) with its status.
- `v_fx_daily`: one rate per day, currency and rate type. It is for BI tools that cannot join on date ranges. Every day of a month carries the IMF monthly value.
- `v_fx_monthly`, `v_us_cpi_monthly`, `v_issuer`, `v_agm_notice` and `v_audit_market_event`.

No model variables (logs, ratios, switch indicators) are calculated in the database; that is Agent 4's work.

**Conversion rules in `v_audit_fee_usd`** (brief Section 9):

| Item | Rate |
|---|---|
| Fee reported in USD | 1 |
| Inflation-adjusted-only fee (ZWL) | Closing rate: the IMF month-end rate of the year-end month |
| Historical-cost or as-reported local fee | Fiscal-year average: the mean of the IMF monthly averages over the 12 months to year-end, in the fee's currency |
| Total assets, total liabilities | Closing rate |
| Revenue, net income | Fiscal-year average |
| Deflator to 2025 USD | Mean US CPI of 2025 (11 months; October 2025 is missing in FRED) divided by the mean CPI of the fiscal-year months |

- ZWG years that start before April 2024 average the ZWG months only.
- Of the 189 rows: 69 are in USD, 109 are converted at the fiscal-year average and 11 at the closing rate.

**Design choices**
- **Separate database.** The audit-fee build is its own database (`umfdop_audit`) because the ZiG database already uses source ids D1-D7 for other files.
- **One temporal table.** Only the exchange rate is temporal. Since the PostgreSQL 18 temporal key rejects overlaps, a month cannot be loaded twice.
- **CHECK constraints encode Agent 2's rules:**
  - ZWG fees only for years ending on or after 2024-04-01; ZWL fees only before.
  - ZWL rates only to March 2024; ZWG rates only from April 2024.
  - A hand-read fee (`fee_mode = manual`) must be listed in `override_fields`.
  - "Fee not disclosed" needs a hand-check record.
  - The audit lag must equal report date minus year-end.
  - `total_assets_status = 'not_found'` if and only if total assets is empty.
- **Load safety.** Every load uses `HEADER MATCH`, so a change in Agent 2's column names or order stops the load. There is no `ON DELETE CASCADE`, every fact has `is_deleted`, and every foreign key and filter column is indexed.
- **Lineage for missing years.** Issuer-years with no report get `source_id = D1`, because the row exists only through the D1 issuer x FY grid.

## 2. ER diagram
```mermaid
erDiagram
    dim_issuer ||--o{ fact_audit_fee : ticker
    dim_issuer ||--o{ fact_panel_exclusion : ticker
    dim_issuer ||--o{ fact_agm_notice : ticker
    dim_audit_firm ||--o{ fact_audit_fee : auditor_firm
    dim_audit_firm ||--o{ fact_panel_exclusion : auditor_firm
    dim_audit_firm ||--o{ fact_agm_notice : auditor_named
    dim_audit_firm ||--o{ fact_audit_market_event : "firm_from, firm_to"
    dim_currency ||--o{ fact_audit_fee : "audit_fee_ccy, total_assets_ccy, ..."
    dim_currency ||--o{ fx_rate : currency_code
    dim_currency ||--o{ fact_agm_notice : fee_stated_ccy
    dim_date ||--o{ fact_audit_fee : "fy_end, audit_report_date"
    dim_date ||--o{ fact_panel_exclusion : fy_end
    dim_date ||--o{ fact_agm_notice : notice_date
    dim_date ||--o{ fact_audit_market_event : event_date
    dim_date ||--o{ fact_us_cpi_monthly : period_start
    dim_source ||--o{ fact_audit_fee : source_id
    dim_source ||--o{ fx_rate : source_id
    dim_source ||--o{ fact_us_cpi_monthly : source_id
    fact_audit_fee {
        bigint fact_id PK
        text ticker FK "UNIQUE (ticker, fy)"
        smallint fy
        date fy_end FK
        numeric audit_fee
        char audit_fee_ccy FK
        text fee_basis
        text fee_mode
        numeric total_assets
        char total_assets_ccy FK
        text auditor_firm FK
        text opinion_type
        date audit_report_date FK
        integer audit_lag_days
    }
    fx_rate {
        char currency_code PK
        text rate_type PK
        daterange valid_at PK "WITHOUT OVERLAPS"
        numeric units_per_usd
    }
    fact_panel_exclusion {
        bigint fact_id PK
        text ticker FK "UNIQUE (ticker, fy)"
        smallint fy
        text reject_reason
    }
```

## 3-4. DDL and load scripts
See `umfdop/sql/audit_fees/01_ddl.sql` and `02_load_<table>.sql`. Each load:
1. truncates staging and copies the clean CSV in with `HEADER MATCH`;
2. adds any new audit-firm names;
3. promotes the rows and writes the `audit.load_log` row in one transaction.

A failure leaves nothing half-loaded. `run_db.sh` runs everything in order: DDL, dimensions and rates, facts, validation and negative tests.

## 5-6. Validation and test results (tested in sandbox, PostgreSQL 18.7)
**29 of 29 validation checks pass. 11 of 11 negative tests pass.**

| Check | Expected = actual |
|---|---|
| V01-V02 staged = Agent 2 rows out; promoted = staged (x2 for FX) | 7 of 7 files |
| V03-V05 fee and total-assets totals by currency, staging = core; lossless integer casts | 0 differences |
| V06-V09 coverage: 49 core issuers; 245 = 189 accepted + 56 excluded; no empty or double cells; exclusion reasons = run log | PASS |
| V10-V17 currency regime; no missing FX; 12-month windows; SQL USD = Python USD for 189 of 189 rows; USD rows unchanged; CPI deflator for every row; FX months ZWL 51, ZWG 30, no gaps; `v_fx_daily` no duplicates | PASS |
| V18-V23 Agent 2 rules: R12 flags, R15 manual fees (33), report dates plausible, exchange matches issuer, AGM dates in range | PASS |
| V24-V27 tie-outs to source documents | DLTA FY2025 US$580,000 (brief F14); CBZ FY2021 ZWL 80,041,000; ZBFH FY2025 ZWG 27,443,346; TNCI FY2025 period end 2025-12-31 |
| V28-V29 one mart row per fee row (189); `bi_reader` reads `mart`, not `core` or `stg` | PASS |

Negative tests, each rejected with the expected SQLSTATE:

| Test | Bad row | SQLSTATE |
|---|---|---|
| N1 | Duplicate issuer-year | 23505 |
| N2 | Unknown currency | 23503 |
| N3 | ZWG fee before April 2024 | 23514 |
| N4 | Zero fee | 23514 |
| N5 | Unknown issuer | 23503 |
| N6 | "Manual" fee with no override record | 23514 |
| N7 | Overlapping FX month | 23P01 |
| N8 | ZWL rate after March 2024 | 23514 |
| N9 | Unknown exclusion reason | 23514 |
| N10 | Audit lag inconsistent with its dates | 23514 |
| N11 | "Not disclosed" with no hand-check record | 23514 |

**Issues found during testing (none waved through)**
1. **Upstream data problems.** The constraints and checks caught 7. All were fixed in Agent 2 and re-run, with no constraint relaxed:
   - RIOZ FY2023 had a ZWG fee for a 2023 year; it is now ZWL 212,598,000, read by hand.
   - ZBFH FY2025 had no year-end.
   - D5 started at 2020-12, so 18 FY2021 rows averaged too few months. D5 is now extended to 2020-01. FY2021 March year-ends moved by +23% in USD.
   - The USD check was stale after the cross-year fix.
   - Audit report dates were taken from the wrong text: 30 changed or filled, and ZIMP FY2025 had a future date.
   - TNCI FY2025 is a 10-month period.
   - AGM notice dates were wrong.

   The details are in Agent 2 pack Section 5c.
2. **N6 first ran without error.** A NULL `override_fields` made the CHECK evaluate to NULL, which PostgreSQL treats as passing. Both override CHECKs now use `coalesce`, and N11 was added for the exclusion table.
3. **N1, N2 and N5 first hit the wrong constraint.** The test row tripped the total-assets CHECK before the one under test. The test row was corrected; no constraint was changed.

Key values from the mart:

| FY | Rows | USD / ZWL / ZWG | Median fee, USD | Median fee, 2025 USD |
|---|---|---|---|---|
| 2021 | 41 | 3 / 38 / 0 | 211,483 | 253,432 |
| 2022 | 32 | 4 / 28 / 0 | 341,811 | 398,351 |
| 2023 | 38 | 10 / 28 / 0 | 244,204 | 260,116 |
| 2024 | 36 | 21 / 6 / 9 | 224,581 | 231,831 |
| 2025 | 42 | 31 / 0 / 11 | 162,675 | 162,675 |

- Total assets in USD: 166 rows, of which 140 pass the size check.
- Labels: Big 4 auditor 95 rows; modified opinion 97; audit lag 151.

## Notes for Agent 4
- **The conversion choice matters in the ZWL years.** For the same companies, ZWL-era fees converted at the official fiscal-year average run well above their USD-era fees. Delta: US$1.64m in FY2023 at the fiscal-year average and US$0.98m at the closing rate, against US$0.55m in FY2024 (USD). The mart carries `audit_fee_usd_fy_avg` and `audit_fee_usd_closing` for robustness runs. A USD/ZWG-only sample (FY2023-FY2025) is a natural check.
- **Size.** Use `total_assets_status = 'ok'` rows for size models; the 44 size checks in the review queue are still open. Revenue, liabilities and net income carry no status flag, and some are clearly wrong (5 negative revenues), so treat them with care.
- **Fee definitions.**
  - 27 rows carry `fee_label_includes_other_costs`.
  - TANG FY2024-25 and DZL FY2025 are financial-statement audit fees only.
  - TNCI FY2025 is a 10-month period (`short_period_10m`).
- **AGM notices.** `fee_stated` in the notices is a pattern match and not reliable; for example, ZIMR's "fees" are directors' fees. Do not use it as a fee source.

## 7. What to run locally
1. Create the database (UTF8):
   ```sql
   CREATE DATABASE umfdop_audit ENCODING 'UTF8' TEMPLATE template0;
   ```
2. Restore the dump: `pg_restore -d umfdop_audit umfdop_audit_2026-11-19.dump`.
3. Or rebuild from the run folder (it holds `clean/`, `rejects/` and `sql/`): `DB=umfdop_audit bash sql/run_db.sh`. This needs PostgreSQL 18.
4. Power BI and Tableau connect as a login role granted `bi_reader`, and read the `mart` views only.

Paste back: the output of `psql -d umfdop_audit -f sql/03_validate.sql` (expected: 29 of 29 checks pass). Nelson approved Step 3 in advance; the sandbox output above is the evidence if you do not rebuild locally.

Pipeline: Step 3 of 5 - Agent 3 - Waiting for: approval to start Agent 4 (or your local validation output, all PASS)
