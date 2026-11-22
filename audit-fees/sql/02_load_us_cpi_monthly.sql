-- UMFDOP Agent 3 - audit fees - 02_load_us_cpi_monthly.sql - clean/us_cpi_monthly.csv -> core.fact_us_cpi_monthly
-- Run: psql -d umfdop_audit -v ON_ERROR_STOP=1 -v expected_rows=81 -f sql/02_load_us_cpi_monthly.sql   Tested in sandbox (PostgreSQL 18.7).
TRUNCATE stg.us_cpi_monthly;
\copy stg.us_cpi_monthly FROM 'clean/us_cpi_monthly.csv' WITH (FORMAT csv, HEADER MATCH)
BEGIN;
WITH ins AS (
    INSERT INTO core.fact_us_cpi_monthly (period_start, series_id, cpi_index, index_base, source_id, source_file, loaded_at)
    SELECT period_start, series_id, cpi_index, index_base, source_id, source_file, loaded_at
    FROM stg.us_cpi_monthly
    RETURNING 1
)
INSERT INTO audit.load_log (target_table, file_name, rows_agent2, rows_staged, rows_promoted)
SELECT 'core.fact_us_cpi_monthly', 'us_cpi_monthly.csv', :expected_rows, (SELECT count(*) FROM stg.us_cpi_monthly), (SELECT count(*) FROM ins);
COMMIT;
