-- UMFDOP Agent 3 - audit fees - 04_negative_tests.sql - each bad row must be rejected with the expected SQLSTATE
-- Run: psql -d umfdop_audit -f sql/04_negative_tests.sql      Tested in sandbox (PostgreSQL 18.7).
-- Everything runs in one transaction that is rolled back, so the database is unchanged.
-- Test rows use issuer-years with no fee row (NPKZ FY2022), so the unique key does not fire before the constraint under test.
\pset footer off
BEGIN;
CREATE TEMP TABLE neg (test_id text, test text, expected text, actual text) ON COMMIT DROP;

CREATE TEMP TABLE good ON COMMIT DROP AS
SELECT ticker, exchange, fy, fy_end, audit_fee, audit_fee_ccy, audit_fee_scale, fee_basis, fee_scope, fee_mode,
       total_assets_status, ias29_applied, loss_flag, extraction_confidence, text_source, n_candidate_lines,
       primary_file, source_id, source_file, loaded_at
FROM core.fact_audit_fee WHERE ticker = 'DLTA.ZW' AND fy = 2025;
-- the copy carries no total assets, so its status must say so (otherwise a CHECK fires before the constraint under test)
UPDATE good SET total_assets_status = 'not_found';

DO $$
DECLARE
  t record;
BEGIN
  FOR t IN SELECT * FROM (VALUES
    ('N1', 'duplicate issuer-year (DLTA FY2025 loaded twice)', '23505',
     $q$INSERT INTO core.fact_audit_fee (ticker, exchange, fy, fy_end, audit_fee, audit_fee_ccy, audit_fee_scale, fee_basis, fee_scope, fee_mode,
            total_assets_status, ias29_applied, loss_flag, extraction_confidence, text_source, n_candidate_lines, primary_file, source_id, source_file, loaded_at)
        SELECT * FROM good$q$),
    ('N2', 'unknown currency XYZ', '23503',
     $q$INSERT INTO core.fact_audit_fee (ticker, exchange, fy, fy_end, audit_fee, audit_fee_ccy, audit_fee_scale, fee_basis, fee_scope, fee_mode,
            total_assets_status, ias29_applied, loss_flag, extraction_confidence, text_source, n_candidate_lines, primary_file, source_id, source_file, loaded_at)
        SELECT 'NPKZ.ZW', 'ZSE', 2022, '2022-09-30', audit_fee, 'XYZ', audit_fee_scale, fee_basis, fee_scope, fee_mode,
               total_assets_status, ias29_applied, loss_flag, extraction_confidence, text_source, n_candidate_lines, primary_file, source_id, source_file, loaded_at FROM good$q$),
    ('N3', 'ZWG fee for a year that ended before April 2024', '23514',
     $q$INSERT INTO core.fact_audit_fee (ticker, exchange, fy, fy_end, audit_fee, audit_fee_ccy, audit_fee_scale, fee_basis, fee_scope, fee_mode,
            total_assets_status, ias29_applied, loss_flag, extraction_confidence, text_source, n_candidate_lines, primary_file, source_id, source_file, loaded_at)
        SELECT ticker, exchange, 2023, '2023-03-31', audit_fee, 'ZWG', audit_fee_scale, fee_basis, fee_scope, fee_mode,
               total_assets_status, ias29_applied, loss_flag, extraction_confidence, text_source, n_candidate_lines, primary_file, source_id, source_file, loaded_at FROM good$q$),
    ('N4', 'zero audit fee', '23514',
     $q$INSERT INTO core.fact_audit_fee (ticker, exchange, fy, fy_end, audit_fee, audit_fee_ccy, audit_fee_scale, fee_basis, fee_scope, fee_mode,
            total_assets_status, ias29_applied, loss_flag, extraction_confidence, text_source, n_candidate_lines, primary_file, source_id, source_file, loaded_at)
        SELECT ticker, exchange, 2021, '2021-03-31', 0, 'USD', audit_fee_scale, fee_basis, fee_scope, fee_mode,
               total_assets_status, ias29_applied, loss_flag, extraction_confidence, text_source, n_candidate_lines, primary_file, source_id, source_file, loaded_at FROM good$q$),
    ('N5', 'issuer not in dim_issuer', '23503',
     $q$INSERT INTO core.fact_audit_fee (ticker, exchange, fy, fy_end, audit_fee, audit_fee_ccy, audit_fee_scale, fee_basis, fee_scope, fee_mode,
            total_assets_status, ias29_applied, loss_flag, extraction_confidence, text_source, n_candidate_lines, primary_file, source_id, source_file, loaded_at)
        SELECT 'XXXX.ZW', exchange, 2021, '2021-03-31', audit_fee, audit_fee_ccy, audit_fee_scale, fee_basis, fee_scope, fee_mode,
               total_assets_status, ias29_applied, loss_flag, extraction_confidence, text_source, n_candidate_lines, primary_file, source_id, source_file, loaded_at FROM good$q$),
    ('N6', 'hand-read fee (fee_mode = manual) without an override record', '23514',
     $q$INSERT INTO core.fact_audit_fee (ticker, exchange, fy, fy_end, audit_fee, audit_fee_ccy, audit_fee_scale, fee_basis, fee_scope, fee_mode,
            total_assets_status, ias29_applied, loss_flag, extraction_confidence, text_source, n_candidate_lines, primary_file, source_id, source_file, loaded_at)
        SELECT 'NPKZ.ZW', 'ZSE', 2022, '2022-09-30', audit_fee, audit_fee_ccy, audit_fee_scale, fee_basis, fee_scope, 'manual',
               total_assets_status, ias29_applied, loss_flag, extraction_confidence, text_source, n_candidate_lines, primary_file, source_id, source_file, loaded_at FROM good$q$),
    ('N7', 'exchange-rate month overlapping an existing month', '23P01',
     $q$INSERT INTO core.fx_rate (currency_code, rate_type, valid_at, units_per_usd, rate_source, source_id, source_file, loaded_at)
        VALUES ('ZWG', 'IMF monthly average', daterange('2025-06-01', '2025-07-01'), 27, 'test', 'D5', 'test', now())$q$),
    ('N8', 'ZWL rate quoted after March 2024', '23514',
     $q$INSERT INTO core.fx_rate (currency_code, rate_type, valid_at, units_per_usd, rate_source, source_id, source_file, loaded_at)
        VALUES ('ZWL', 'IMF monthly average', daterange('2026-10-01', '2026-11-01'), 30000, 'test', 'D5', 'test', now())$q$),
    ('N9', 'exclusion with an unknown reason', '23514',
     $q$INSERT INTO core.fact_panel_exclusion (ticker, exchange, fy, reject_reason, source_id, source_file, loaded_at)
        VALUES ('NPKZ.ZW', 'ZSE', 2022, 'lost_in_post', 'D1', 'test', now())$q$),
    ('N11', 'fee not disclosed without a hand-check record', '23514',
     $q$INSERT INTO core.fact_panel_exclusion (ticker, exchange, fy, reject_reason, primary_file, source_id, source_file, loaded_at)
        VALUES ('NPKZ.ZW', 'ZSE', 2022, 'fee_not_disclosed', 'x.pdf', 'D2', 'test', now())$q$),
    ('N10', 'audit lag that does not match the two dates', '23514',
     $q$UPDATE core.fact_audit_fee SET audit_lag_days = audit_lag_days + 1 WHERE ticker = 'DLTA.ZW' AND fy = 2025$q$)
  ) AS v(test_id, test, expected, sql) LOOP
    BEGIN
      EXECUTE t.sql;
      INSERT INTO neg VALUES (t.test_id, t.test, t.expected, 'no error');
    EXCEPTION WHEN OTHERS THEN
      INSERT INTO neg VALUES (t.test_id, t.test, t.expected, SQLSTATE);
    END;
  END LOOP;
END $$;

SELECT test_id, test, expected, actual, CASE WHEN expected = actual THEN 'PASS' ELSE 'FAIL' END AS status
FROM neg ORDER BY length(test_id), test_id;
SELECT count(*) FILTER (WHERE expected = actual) || ' of ' || count(*) || ' negative tests pass' AS summary FROM neg;
ROLLBACK;
