#!/usr/bin/env bash
# UMFDOP Agent 3 - audit fees - full database build, load and validation.
# Run from the run folder (the one holding clean/, rejects/ and sql/):  DB=umfdop_audit bash sql/run_db.sh
# Add PGHOST/PGPORT/PGUSER to the environment as needed. Create the database first (UTF8):
#   CREATE DATABASE umfdop_audit ENCODING 'UTF8' TEMPLATE template0;
set -euo pipefail
DB=${DB:-umfdop_audit}
P="psql -d $DB -v ON_ERROR_STOP=1 -q"
$P -f sql/01_ddl.sql
# Dimensions and reference rates first, then facts. expected_rows = Agent 2 rows out (run log 2026-11-19).
$P -v expected_rows=56  -f sql/02_load_issuer.sql
$P -v expected_rows=81  -f sql/02_load_fx_rate.sql
$P -v expected_rows=81  -f sql/02_load_us_cpi_monthly.sql
$P -v expected_rows=7   -f sql/02_load_audit_market_event.sql
$P -v expected_rows=121 -f sql/02_load_agm_notice.sql
$P -v expected_rows=189 -f sql/02_load_audit_fee.sql
$P -v expected_rows=56  -f sql/02_load_panel_exclusion.sql
psql -d "$DB" -f sql/03_validate.sql
psql -d "$DB" -f sql/04_negative_tests.sql
