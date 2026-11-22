-- UMFDOP Agent 3 - audit fees - 02_load_agm_notice.sql - clean/agm_notice.csv -> core.fact_agm_notice
-- Run: psql -d umfdop_audit -v ON_ERROR_STOP=1 -v expected_rows=121 -f sql/02_load_agm_notice.sql   Tested in sandbox (PostgreSQL 18.7).
TRUNCATE stg.agm_notice;
\copy stg.agm_notice FROM 'clean/agm_notice.csv' WITH (FORMAT csv, HEADER MATCH)
BEGIN;
INSERT INTO core.dim_audit_firm (firm_name)
SELECT DISTINCT auditor_named FROM stg.agm_notice WHERE auditor_named IS NOT NULL
ON CONFLICT DO NOTHING;
WITH ins AS (
    INSERT INTO core.fact_agm_notice (ticker, notice_file, doc_name, notice_date, notice_date_source, auditor_named,
                                      fee_stated, fee_stated_ccy, tenure_phrase, source_id, source_file, loaded_at)
    SELECT ticker, notice_file, doc_name, meeting_or_notice_date, notice_date_source, auditor_named,
           fee_stated, fee_stated_ccy, tenure_phrase, source_id, source_file, loaded_at
    FROM stg.agm_notice
    RETURNING 1
)
INSERT INTO audit.load_log (target_table, file_name, rows_agent2, rows_staged, rows_promoted)
SELECT 'core.fact_agm_notice', 'agm_notice.csv', :expected_rows, (SELECT count(*) FROM stg.agm_notice), (SELECT count(*) FROM ins);
COMMIT;
