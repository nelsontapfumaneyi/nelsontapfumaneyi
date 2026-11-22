-- UMFDOP Agent 3 - audit fees - 02_load_audit_market_event.sql - clean/audit_market_event.csv -> core.fact_audit_market_event
-- Run: psql -d umfdop_audit -v ON_ERROR_STOP=1 -v expected_rows=7 -f sql/02_load_audit_market_event.sql   Tested in sandbox (PostgreSQL 18.7).
TRUNCATE stg.audit_market_event;
\copy stg.audit_market_event FROM 'clean/audit_market_event.csv' WITH (FORMAT csv, HEADER MATCH)
BEGIN;
INSERT INTO core.dim_audit_firm (firm_name)
SELECT firm FROM stg.audit_market_event, LATERAL (VALUES (firm_from), (firm_to)) v(firm)
WHERE firm IS NOT NULL
ON CONFLICT DO NOTHING;
WITH ins AS (
    INSERT INTO core.fact_audit_market_event (event_date, event_type, firm_from, firm_to, client, detail, source_url, status,
                                              source_id, source_file, loaded_at)
    SELECT event_date, event_type, firm_from, firm_to, client, detail, source_url, status, source_id, source_file, loaded_at
    FROM stg.audit_market_event
    RETURNING 1
)
INSERT INTO audit.load_log (target_table, file_name, rows_agent2, rows_staged, rows_promoted)
SELECT 'core.fact_audit_market_event', 'audit_market_event.csv', :expected_rows, (SELECT count(*) FROM stg.audit_market_event), (SELECT count(*) FROM ins);
COMMIT;
