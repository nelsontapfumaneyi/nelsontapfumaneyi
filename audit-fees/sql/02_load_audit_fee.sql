-- UMFDOP Agent 3 - audit fees - 02_load_audit_fee.sql - clean/audit_fee_panel.csv -> core.fact_audit_fee
-- Run: psql -d umfdop_audit -v ON_ERROR_STOP=1 -v expected_rows=189 -f sql/02_load_audit_fee.sql   Tested in sandbox (PostgreSQL 18.7).
-- Page numbers, scales and day counts arrive as numbers with ".0"; V12 checks they are whole before the cast.
TRUNCATE stg.audit_fee_panel;
\copy stg.audit_fee_panel FROM 'clean/audit_fee_panel.csv' WITH (FORMAT csv, HEADER MATCH)
BEGIN;
INSERT INTO core.dim_audit_firm (firm_name)
SELECT DISTINCT auditor_firm FROM stg.audit_fee_panel WHERE auditor_firm IS NOT NULL
ON CONFLICT DO NOTHING;
WITH ins AS (
    INSERT INTO core.fact_audit_fee (
        ticker, exchange, fy, fy_end, audit_fee, audit_fee_ccy, audit_fee_scale, fee_basis, fee_scope, audit_fee_alt,
        audit_fee_prior_col, fee_mode, fee_page, fee_line, fee_next_report_comparative, next_report_prior_match,
        total_assets, total_assets_ccy, total_assets_scale, total_assets_page, total_assets_status,
        total_liabilities, total_liabilities_ccy, total_liabilities_scale, total_liabilities_page,
        revenue, revenue_ccy, revenue_scale, revenue_page, net_income, net_income_ccy, net_income_scale, net_income_page,
        presentation_ccy, ias29_applied, loss_flag, auditor_firm, auditor_network, opinion_type, audit_report_date,
        audit_report_date_method, audit_lag_days, audit_partner, audit_partner_paab_no, auditor_report_page,
        fee_to_assets_ratio, audit_fee_usd_check, usd_check_rate_source, flags, extraction_confidence, text_source,
        n_candidate_lines, override_fields, primary_file, source_url, source_id, source_file, loaded_at)
    SELECT ticker, exchange, fy, fy_end, audit_fee, audit_fee_ccy, audit_fee_scale::integer, fee_basis, fee_scope, audit_fee_alt,
           audit_fee_prior_col, fee_mode, fee_page::integer, fee_line, fee_next_report_comparative, next_report_prior_match,
           total_assets, total_assets_ccy, total_assets_scale::integer, total_assets_page::integer, total_assets_status,
           total_liabilities, total_liabilities_ccy, total_liabilities_scale::integer, total_liabilities_page::integer,
           revenue, revenue_ccy, revenue_scale::integer, revenue_page::integer, net_income, net_income_ccy, net_income_scale::integer, net_income_page::integer,
           presentation_ccy, ias29_applied, loss_flag, auditor_firm, auditor_network, opinion_type, audit_report_date,
           audit_report_date_method, audit_lag_days::integer, audit_partner, audit_partner_paab_no, auditor_report_page::integer,
           fee_to_assets, audit_fee_usd_check, usd_check_rate_source, flags, extraction_confidence, text_source,
           n_candidate_lines::integer, override_fields, primary_file, source_url, source_id, source_file, loaded_at
    FROM stg.audit_fee_panel
    RETURNING 1
)
INSERT INTO audit.load_log (target_table, file_name, rows_agent2, rows_staged, rows_promoted)
SELECT 'core.fact_audit_fee', 'audit_fee_panel.csv', :expected_rows, (SELECT count(*) FROM stg.audit_fee_panel), (SELECT count(*) FROM ins);
COMMIT;
