-- UMFDOP Agent 3 - audit fees - 02_load_panel_exclusion.sql - rejects/audit_fee_panel_rejects.csv -> core.fact_panel_exclusion
-- Run: psql -d umfdop_audit -v ON_ERROR_STOP=1 -v expected_rows=56 -f sql/02_load_panel_exclusion.sql   Tested in sandbox (PostgreSQL 18.7).
-- Lineage for issuer-years with no report: the row exists because of the D1 issuer x FY grid, so source_id = D1,
-- source_file = D1_listed_universe.csv and loaded_at = the Agent 2 run time of the file.
TRUNCATE stg.audit_fee_panel_rejects;
\copy stg.audit_fee_panel_rejects FROM 'rejects/audit_fee_panel_rejects.csv' WITH (FORMAT csv, HEADER MATCH)
BEGIN;
INSERT INTO core.dim_audit_firm (firm_name)
SELECT DISTINCT auditor_firm FROM stg.audit_fee_panel_rejects WHERE auditor_firm IS NOT NULL
ON CONFLICT DO NOTHING;
WITH ins AS (
    INSERT INTO core.fact_panel_exclusion (ticker, exchange, fy, reject_reason, detail, fy_end, primary_file, report_url,
                                           auditor_firm, opinion_type, presentation_ccy, total_assets, total_assets_ccy,
                                           override_fields, source_id, source_file, loaded_at)
    SELECT ticker, exchange, fy, reject_reason, detail, fy_end, primary_file, source_url,
           auditor_firm, opinion_type, presentation_ccy, total_assets, total_assets_ccy,
           override_fields, COALESCE(source_id, 'D1'), COALESCE(source_file, 'D1_listed_universe.csv'),
           COALESCE(loaded_at, (SELECT max(loaded_at) FROM stg.audit_fee_panel_rejects))
    FROM stg.audit_fee_panel_rejects
    RETURNING 1
)
INSERT INTO audit.load_log (target_table, file_name, rows_agent2, rows_staged, rows_promoted)
SELECT 'core.fact_panel_exclusion', 'audit_fee_panel_rejects.csv', :expected_rows,
       (SELECT count(*) FROM stg.audit_fee_panel_rejects), (SELECT count(*) FROM ins);
COMMIT;
