-- UMFDOP Agent 3 - audit fees - 02_load_issuer.sql - clean/issuer.csv -> core.dim_issuer
-- Run from the run folder (it holds clean/): psql -d umfdop_audit -v ON_ERROR_STOP=1 -v expected_rows=56 -f sql/02_load_issuer.sql
-- HEADER MATCH makes the load fail if Agent 2's column names or order change. Tested in sandbox (PostgreSQL 18.7).
TRUNCATE stg.issuer;
\copy stg.issuer FROM 'clean/issuer.csv' WITH (FORMAT csv, HEADER MATCH)
BEGIN;
WITH ins AS (
    INSERT INTO core.dim_issuer (ticker, company, exchange, zse_issuer_id, status, listing_type, in_core_sample, website_url,
                                 source_url, as_of, panel_status, first_listed_fy, source_id, source_file, loaded_at)
    SELECT ticker, company, exchange, zse_issuer_id::integer, status, listing_type, in_core_sample, website_url,
           source_url, as_of, panel_status, first_listed_fy::smallint, source_id, source_file, loaded_at
    FROM stg.issuer
    RETURNING 1
)
INSERT INTO audit.load_log (target_table, file_name, rows_agent2, rows_staged, rows_promoted)
SELECT 'core.dim_issuer', 'issuer.csv', :expected_rows, (SELECT count(*) FROM stg.issuer), (SELECT count(*) FROM ins);
COMMIT;
