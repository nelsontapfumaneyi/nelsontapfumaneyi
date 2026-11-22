-- UMFDOP Agent 3 - audit fees - 03_validate.sql - every row should show status = PASS
-- Run: psql -d umfdop_audit -f sql/03_validate.sql      Tested in sandbox (PostgreSQL 18.7).
\pset footer off
CREATE TEMP VIEW validation AS
WITH last_load AS (
    SELECT DISTINCT ON (target_table) * FROM audit.load_log ORDER BY target_table, load_id DESC
),
fee AS (SELECT * FROM core.fact_audit_fee WHERE NOT is_deleted),
excl AS (SELECT * FROM core.fact_panel_exclusion WHERE NOT is_deleted),
v AS (SELECT * FROM mart.v_audit_fee_usd),
checks(check_id, check_name, expected, actual) AS (
    -- ---------------------------------------------------------------- load completeness
    SELECT 'V01', 'staged rows = Agent 2 rows out, all 7 files', '7 of 7',
           count(*) FILTER (WHERE rows_agent2 = rows_staged)::text || ' of ' || count(*) FROM last_load
    UNION ALL
    SELECT 'V02', 'promoted rows = staged rows x rows per staged row, all 7 files', '7 of 7',
           count(*) FILTER (WHERE rows_promoted = rows_staged * rows_per_staged_row)::text || ' of ' || count(*) FROM last_load
    UNION ALL
    SELECT 'V03', 'fee totals by currency: staging = core', '0', count(*)::text
    FROM ((SELECT audit_fee_ccy, sum(audit_fee) FROM stg.audit_fee_panel GROUP BY 1
           EXCEPT SELECT audit_fee_ccy::text, sum(audit_fee) FROM fee GROUP BY 1)
          UNION ALL
          (SELECT audit_fee_ccy::text, sum(audit_fee) FROM fee GROUP BY 1
           EXCEPT SELECT audit_fee_ccy, sum(audit_fee) FROM stg.audit_fee_panel GROUP BY 1)) d
    UNION ALL
    SELECT 'V04', 'total-assets totals by currency: staging = core', '0', count(*)::text
    FROM ((SELECT total_assets_ccy, sum(total_assets) FROM stg.audit_fee_panel GROUP BY 1
           EXCEPT SELECT total_assets_ccy::text, sum(total_assets) FROM fee GROUP BY 1)
          UNION ALL
          (SELECT total_assets_ccy::text, sum(total_assets) FROM fee GROUP BY 1
           EXCEPT SELECT total_assets_ccy, sum(total_assets) FROM stg.audit_fee_panel GROUP BY 1)) d
    UNION ALL
    SELECT 'V05', 'whole-number pages, scales and day counts before the integer cast', '0', count(*)::text
    FROM stg.audit_fee_panel
    WHERE fee_page <> trunc(fee_page) OR audit_fee_scale <> trunc(audit_fee_scale) OR total_assets_page <> trunc(total_assets_page)
       OR auditor_report_page <> trunc(auditor_report_page) OR audit_lag_days <> trunc(audit_lag_days)
       OR n_candidate_lines <> trunc(n_candidate_lines)
    -- ---------------------------------------------------------------- panel coverage
    UNION ALL
    SELECT 'V06', 'core issuers (domestic primary listings)', '49', count(*)::text FROM core.dim_issuer WHERE in_core_sample
    UNION ALL
    SELECT 'V07', 'issuer-years in the grid = accepted + excluded (49 x 5)', '245 = 189 + 56',
           (SELECT count(*) FROM mart.v_panel_coverage)::text || ' = ' || (SELECT count(*) FROM fee)::text || ' + ' || (SELECT count(*) FROM excl)::text
    UNION ALL
    SELECT 'V08', 'grid cells with no fee and no exclusion reason, or with both', '0',
           ((SELECT count(*) FROM mart.v_panel_coverage WHERE panel_status IS NULL)
            + (SELECT count(*) FROM fee JOIN excl USING (ticker, fy)))::text
    UNION ALL
    SELECT 'V09', 'exclusion reasons match the Agent 2 run log',
           'excluded_issuer 5, fee_not_disclosed 16, no_report_found 17, no_report_published 14, pre_listing_year 4',
           string_agg(reject_reason || ' ' || n, ', ' ORDER BY reject_reason)
    FROM (SELECT reject_reason, count(*) n FROM excl GROUP BY 1) r
    -- ---------------------------------------------------------------- currency and conversion
    UNION ALL
    SELECT 'V10', 'currency regime: no ZWG fee before 2024-04-01, no ZWL fee after', '0', count(*)::text
    FROM fee WHERE (audit_fee_ccy = 'ZWG' AND fy_end < '2024-04-01') OR (audit_fee_ccy = 'ZWL' AND fy_end >= '2024-04-01')
    UNION ALL
    SELECT 'V11', 'non-USD fees without an FX rate (fiscal-year average or closing)', '0', count(*)::text FROM v WHERE missing_rate
    UNION ALL
    SELECT 'V12', 'fiscal-year averages with < 12 months only for ZWG years ending before 2025-04-01', '0', count(*)::text
    FROM v WHERE audit_fee_ccy <> 'USD' AND fy_avg_months < 12 AND NOT (audit_fee_ccy = 'ZWG' AND fy_end < '2025-04-01')
    UNION ALL
    SELECT 'V13', 'SQL fiscal-year-average USD = Agent 2 Python USD check (within USD 0.01)', '0 of ' || count(*),
           count(*) FILTER (WHERE abs(audit_fee_usd_fy_avg - f.audit_fee_usd_check) > 0.01)::text || ' of ' || count(*)
    FROM v JOIN fee f USING (ticker, fy) WHERE f.audit_fee_usd_check IS NOT NULL
    UNION ALL
    SELECT 'V14', 'USD fees: USD value = reported value', '0', count(*)::text
    FROM v WHERE audit_fee_ccy = 'USD' AND (audit_fee_usd <> audit_fee OR audit_fee_usd_closing <> audit_fee)
    UNION ALL
    SELECT 'V15', 'fees without a CPI deflator (fewer than 11 CPI months in the fiscal year)', '0', count(*)::text
    FROM v WHERE cpi_months IS NULL OR cpi_months < 11 OR cpi_factor_to_2025 IS NULL
    UNION ALL
    SELECT 'V16', 'FX months: ZWL 2020-01 to 2024-03 and ZWG 2024-04 to 2026-09, no gaps', 'ZWL 51, ZWG 30, gaps 0',
           'ZWL ' || count(*) FILTER (WHERE currency_code = 'ZWL') || ', ZWG ' || count(*) FILTER (WHERE currency_code = 'ZWG')
           || ', gaps ' || ((SELECT count(*) FROM generate_series('2020-01-01'::date, '2026-09-01', interval '1 month') g(m)
                             WHERE NOT EXISTS (SELECT 1 FROM mart.v_fx_monthly x WHERE x.period_start = g.m::date)))
    FROM mart.v_fx_monthly
    UNION ALL
    SELECT 'V17', 'v_fx_daily: one row per day, currency and rate type', '0 duplicates; days = 2 x 2465',
           (count(*) - count(DISTINCT (date_key, currency_code, rate_type)))::text || ' duplicates; days = 2 x '
           || (count(*) / 2)::text
    FROM mart.v_fx_daily
    -- ---------------------------------------------------------------- business rules from the Agent 2 contract
    UNION ALL
    SELECT 'V18', 'R12: USD/ZWG fees that disagree with the next report carry cross_year_mismatch', '0', count(*)::text
    FROM fee WHERE audit_fee_ccy IN ('USD', 'ZWG') AND next_report_prior_match = false AND coalesce(flags, '') !~ 'cross_year_mismatch'
    UNION ALL
    SELECT 'V19', 'R15: every hand-overridden fee has fee_mode = manual', '0', count(*)::text
    FROM fee WHERE override_fields ~ '(^|;)audit_fee(;|$)' AND fee_mode <> 'manual'
    UNION ALL
    SELECT 'V20', 'hand-read fees (fee_mode = manual)', '33', count(*)::text FROM fee WHERE fee_mode = 'manual'
    UNION ALL
    SELECT 'V21', 'audit report dates after the run date or more than 450 days after year-end', '0', count(*)::text
    FROM fee WHERE audit_report_date > '2026-11-19' OR audit_lag_days > 450
    UNION ALL
    SELECT 'V22', 'exchange on the fee row = exchange of the issuer', '0', count(*)::text
    FROM fee f JOIN core.dim_issuer i USING (ticker) WHERE f.exchange <> i.exchange
    UNION ALL
    SELECT 'V23', 'AGM notice dates between 2020-07-01 and 2027-02-17', '0', count(*)::text
    FROM core.fact_agm_notice WHERE notice_date NOT BETWEEN '2020-07-01' AND '2027-02-17'
    -- ---------------------------------------------------------------- tie-outs to source documents
    UNION ALL
    SELECT 'V24', 'tie-out DLTA FY2025 fee (brief F14: total US$580k)', '580000.00 USD',
           (SELECT audit_fee::text || ' ' || audit_fee_ccy FROM fee WHERE ticker = 'DLTA.ZW' AND fy = 2025)
    UNION ALL
    SELECT 'V25', 'tie-out CBZ FY2021 group fee (report p111, ZWL$000 80 041)', '80041000.00 ZWL',
           (SELECT audit_fee::text || ' ' || audit_fee_ccy FROM fee WHERE ticker = 'CBZ.ZW' AND fy = 2021)
    UNION ALL
    SELECT 'V26', 'tie-out ZBFH FY2025 fee (report p255)', '27443346.00 ZWG',
           (SELECT audit_fee::text || ' ' || audit_fee_ccy FROM fee WHERE ticker = 'ZBFH.ZW' AND fy = 2025)
    UNION ALL
    SELECT 'V27', 'tie-out TNCI FY2025 period end (10 months to 31 Dec 2025)', '2025-12-31',
           (SELECT fy_end::text FROM fee WHERE ticker = 'TNCI.ZW' AND fy = 2025)
    -- ---------------------------------------------------------------- mart integrity and security
    UNION ALL
    SELECT 'V28', 'mart.v_audit_fee_usd: one row per fee row, no duplicates', '189 rows, 189 issuer-years',
           count(*)::text || ' rows, ' || count(DISTINCT (ticker, fy))::text || ' issuer-years' FROM v
    UNION ALL
    SELECT 'V29', 'bi_reader reads mart and cannot read core or stg', 'mart yes; core no; stg no',
           'mart ' || CASE WHEN has_table_privilege('bi_reader', 'mart.v_audit_fee_usd', 'SELECT') THEN 'yes' ELSE 'no' END
           || '; core ' || CASE WHEN has_schema_privilege('bi_reader', 'core', 'USAGE') OR has_table_privilege('bi_reader', 'core.fact_audit_fee', 'SELECT') THEN 'yes' ELSE 'no' END
           || '; stg ' || CASE WHEN has_schema_privilege('bi_reader', 'stg', 'USAGE') THEN 'yes' ELSE 'no' END
)
SELECT check_id, check_name, expected, actual, CASE WHEN expected = actual THEN 'PASS' ELSE 'FAIL' END AS status
FROM checks;

SELECT * FROM validation ORDER BY check_id;
SELECT count(*) FILTER (WHERE status = 'PASS') || ' of ' || count(*) || ' checks pass' AS summary FROM validation;
