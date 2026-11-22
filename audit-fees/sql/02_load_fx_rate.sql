-- UMFDOP Agent 3 - audit fees - 02_load_fx_rate.sql - clean/fx_monthly.csv -> core.fx_rate (temporal; 2 rate types per month)
-- Run: psql -d umfdop_audit -v ON_ERROR_STOP=1 -v expected_rows=81 -f sql/02_load_fx_rate.sql      Tested in sandbox (PostgreSQL 18.7).
-- Rates come from the sourced IMF file (D5); none is typed in. valid_at = [first day of month, first day of next month).
TRUNCATE stg.fx_monthly;
\copy stg.fx_monthly FROM 'clean/fx_monthly.csv' WITH (FORMAT csv, HEADER MATCH)
BEGIN;
WITH ins AS (
    INSERT INTO core.fx_rate (currency_code, rate_type, valid_at, units_per_usd, rate_source, source_id, source_file, loaded_at)
    SELECT currency, t.rate_type, daterange(period_start, period_end + 1, '[)'),
           CASE t.rate_type WHEN 'IMF monthly average' THEN avg_lcu_per_usd ELSE eop_lcu_per_usd END,
           rate_source, source_id, source_file, loaded_at
    FROM stg.fx_monthly
    CROSS JOIN (VALUES ('IMF monthly average'), ('IMF month end')) AS t(rate_type)
    RETURNING 1
)
INSERT INTO audit.load_log (target_table, file_name, rows_agent2, rows_staged, rows_promoted, rows_per_staged_row)
SELECT 'core.fx_rate', 'fx_monthly.csv', :expected_rows, (SELECT count(*) FROM stg.fx_monthly), (SELECT count(*) FROM ins), 2;
COMMIT;
