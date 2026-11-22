-- UMFDOP Agent 3 - audit fees - 01_ddl.sql
-- Database: umfdop_audit (kept apart from the ZiG database `umfdop`, which uses the same D1-D7 source ids for other files).
-- Run: psql -d umfdop_audit -v ON_ERROR_STOP=1 -f sql/01_ddl.sql      PostgreSQL 18. Tested in sandbox (PostgreSQL 18.7).
-- Rebuilds everything: drops and recreates the four schemas.

DROP SCHEMA IF EXISTS mart CASCADE;
DROP SCHEMA IF EXISTS core CASCADE;
DROP SCHEMA IF EXISTS stg CASCADE;
DROP SCHEMA IF EXISTS audit CASCADE;
CREATE EXTENSION IF NOT EXISTS btree_gist;
CREATE SCHEMA stg;
CREATE SCHEMA core;
CREATE SCHEMA mart;
CREATE SCHEMA audit;

-- ===================================================================== 01 conformed dimensions
CREATE TABLE core.dim_currency (
    currency_code char(3) PRIMARY KEY CHECK (currency_code ~ '^[A-Z]{3}$'),
    currency_name text NOT NULL
);
INSERT INTO core.dim_currency VALUES
    ('USD', 'US dollar'),
    ('ZWG', 'Zimbabwe Gold (ZiG), from April 2024'),
    ('ZWL', 'Zimbabwe dollar, before April 2024');

CREATE TABLE core.dim_source (
    source_id   varchar(10) PRIMARY KEY,
    publisher   text NOT NULL,
    title       text NOT NULL,
    url         text,
    as_of       date,
    reliability text NOT NULL CHECK (reliability IN ('primary', 'secondary'))
);
-- Reference rows from the Agent 1 brief of 2026-11-18 (Sections 6 and 11). D3 is the panel built by Agent 2 from D2.
INSERT INTO core.dim_source VALUES
    ('D1', 'Zimbabwe Stock Exchange', 'Listed equity issuers, ZSE and VFEX (issuers API)',
           'https://ds88jcmqc11je.cloudfront.net/api/issuers?exchange=ZSE&market=equity', '2026-11-18', 'primary'),
    ('D2', 'Listed issuers', 'Full annual reports FY2021-FY2025 (IR sites, ZSE uploads, AfricanFinancials copies)',
           NULL, '2026-11-19', 'primary'),
    ('D4', 'Zimbabwe Stock Exchange', 'AGM notices (issuer-documents API)',
           'https://ds88jcmqc11je.cloudfront.net/api/issuer-documents', '2026-11-18', 'primary'),
    ('D5', 'International Monetary Fund', 'Exchange rates ZWE.USD_XDC, monthly average (PA_RT) and end of period (EOP_RT)',
           'https://api.imf.org/external/sdmx/2.1/data/IMF.STA,ER/ZWE.USD_XDC.PA_RT.M', '2026-11-18', 'primary'),
    ('D6', 'Federal Reserve Bank of St. Louis (FRED)', 'US CPI-U, all items, seasonally adjusted (CPIAUCSL)',
           'https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCSL', '2026-11-18', 'secondary'),
    ('D7', 'UMFDOP Agent 1', 'Audit-market events (rules, network exits, auditor switches)',
           NULL, '2026-11-18', 'secondary');

CREATE TABLE core.dim_date (
    date_key     date PRIMARY KEY,
    year         smallint NOT NULL,
    quarter      smallint NOT NULL,
    month        smallint NOT NULL,
    month_name   text NOT NULL,
    is_month_end boolean NOT NULL
);
INSERT INTO core.dim_date
SELECT d::date, extract(year FROM d), extract(quarter FROM d), extract(month FROM d), to_char(d, 'Mon'),
       (d + interval '1 day')::date = date_trunc('month', d + interval '1 day')::date
FROM generate_series('2015-01-01'::date, '2030-12-31'::date, interval '1 day') AS d;

-- ===================================================================== 02 business dimensions
CREATE TABLE core.dim_issuer (
    ticker          text PRIMARY KEY CHECK (ticker ~ '^[A-Z0-9]+\.(ZW|VX)$'),
    company         text NOT NULL,
    exchange        text NOT NULL CHECK (exchange IN ('ZSE', 'VFEX')),
    zse_issuer_id   integer NOT NULL,
    status          text NOT NULL,
    listing_type    text NOT NULL,
    in_core_sample  boolean NOT NULL,
    website_url     text,
    source_url      text,
    as_of           date NOT NULL REFERENCES core.dim_date,
    panel_status    text NOT NULL,
    first_listed_fy smallint CHECK (first_listed_fy BETWEEN 2021 AND 2026),
    source_id       varchar(10) NOT NULL REFERENCES core.dim_source,
    source_file     text NOT NULL,
    loaded_at       timestamptz NOT NULL,
    CHECK ((exchange = 'ZSE' AND ticker LIKE '%.ZW') OR (exchange = 'VFEX' AND ticker LIKE '%.VX')),
    CHECK (in_core_sample = (listing_type = 'domestic primary'))
);
CREATE INDEX ix_dim_issuer_source ON core.dim_issuer (source_id);
CREATE INDEX ix_dim_issuer_as_of ON core.dim_issuer (as_of);

-- Audit firms as named in the auditor's reports, AGM notices and events (filled by the load scripts).
CREATE TABLE core.dim_audit_firm (
    firm_name text PRIMARY KEY CHECK (firm_name <> '')
);

-- ===================================================================== 03 temporal reference: exchange rates
-- One IMF monthly rate holds for its calendar month. Two rate types per month: the monthly average and the month end.
CREATE TABLE core.fx_rate (
    currency_code char(3)       NOT NULL REFERENCES core.dim_currency,
    rate_type     text          NOT NULL CHECK (rate_type IN ('IMF monthly average', 'IMF month end')),
    valid_at      daterange     NOT NULL,
    units_per_usd numeric(18,6) NOT NULL CHECK (units_per_usd > 0),
    rate_source   text          NOT NULL,
    source_id     varchar(10)   NOT NULL REFERENCES core.dim_source,
    source_file   text          NOT NULL,
    loaded_at     timestamptz   NOT NULL,
    PRIMARY KEY (currency_code, rate_type, valid_at WITHOUT OVERLAPS),
    CHECK (currency_code <> 'USD'),
    -- ZWL is quoted to March 2024, ZWG from April 2024 (Agent 2 rule R16)
    CHECK ((currency_code = 'ZWL' AND upper(valid_at) <= '2024-04-01') OR (currency_code = 'ZWG' AND lower(valid_at) >= '2024-04-01')),
    -- whole calendar months only
    CHECK (lower(valid_at) = date_trunc('month', lower(valid_at))::date
           AND upper(valid_at) = (date_trunc('month', lower(valid_at)) + interval '1 month')::date)
);
CREATE INDEX ix_fx_rate_source ON core.fx_rate (source_id);

-- ===================================================================== 04 facts
-- Grain: one US CPI index value per calendar month.
CREATE TABLE core.fact_us_cpi_monthly (
    fact_id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    period_start date          NOT NULL REFERENCES core.dim_date CHECK (period_start = date_trunc('month', period_start)::date),
    series_id    text          NOT NULL CHECK (series_id = 'CPIAUCSL'),
    cpi_index    numeric(10,3) NOT NULL CHECK (cpi_index > 0),
    index_base   text          NOT NULL,
    source_id    varchar(10)   NOT NULL REFERENCES core.dim_source,
    source_file  text          NOT NULL,
    loaded_at    timestamptz   NOT NULL,
    is_deleted   boolean       NOT NULL DEFAULT false,
    UNIQUE (series_id, period_start)
);
CREATE INDEX ix_cpi_period ON core.fact_us_cpi_monthly (period_start);
CREATE INDEX ix_cpi_source ON core.fact_us_cpi_monthly (source_id);

-- Grain: one accepted external audit fee per issuer per fiscal year (fiscal year = calendar year of the period end).
CREATE TABLE core.fact_audit_fee (
    fact_id                     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker                      text          NOT NULL REFERENCES core.dim_issuer,
    exchange                    text          NOT NULL CHECK (exchange IN ('ZSE', 'VFEX')),
    fy                          smallint      NOT NULL CHECK (fy BETWEEN 2021 AND 2025),
    fy_end                      date          NOT NULL REFERENCES core.dim_date,
    -- fee
    audit_fee                   numeric(18,2) NOT NULL CHECK (audit_fee > 0),
    audit_fee_ccy               char(3)       NOT NULL REFERENCES core.dim_currency,
    audit_fee_scale             integer       NOT NULL CHECK (audit_fee_scale IN (1, 1000, 1000000)),
    fee_basis                   text          NOT NULL CHECK (fee_basis IN ('historical', 'as_reported', 'inflation_adjusted_or_single')),
    fee_scope                   text          NOT NULL CHECK (fee_scope IN ('group', 'as_reported')),
    audit_fee_alt               numeric(18,2) CHECK (audit_fee_alt >= 0),
    audit_fee_prior_col         numeric(18,2) CHECK (audit_fee_prior_col >= 0),
    fee_mode                    text          NOT NULL CHECK (fee_mode IN ('same_line', 'lookahead', 'manual', 'cross_year_selected', 'next_report_comparative')),
    fee_page                    integer       CHECK (fee_page > 0),
    fee_line                    text,
    fee_next_report_comparative numeric(18,2),
    next_report_prior_match     boolean,
    -- size and results from the statements (each carries its own currency)
    total_assets                numeric(18,2) CHECK (total_assets > 0),
    total_assets_ccy            char(3)       REFERENCES core.dim_currency,
    total_assets_scale          integer       CHECK (total_assets_scale IN (1, 1000, 1000000)),
    total_assets_page           integer,
    total_assets_status         text          NOT NULL CHECK (total_assets_status IN ('ok', 'review', 'not_found', 'not_comparable')),
    total_liabilities           numeric(18,2),
    total_liabilities_ccy       char(3)       REFERENCES core.dim_currency,
    total_liabilities_scale     integer       CHECK (total_liabilities_scale IN (1, 1000, 1000000)),
    total_liabilities_page      integer,
    revenue                     numeric(18,2),
    revenue_ccy                 char(3)       REFERENCES core.dim_currency,
    revenue_scale               integer       CHECK (revenue_scale IN (1, 1000, 1000000)),
    revenue_page                integer,
    net_income                  numeric(18,2),
    net_income_ccy              char(3)       REFERENCES core.dim_currency,
    net_income_scale            integer       CHECK (net_income_scale IN (1, 1000, 1000000)),
    net_income_page             integer,
    presentation_ccy            char(3)       REFERENCES core.dim_currency,
    ias29_applied               boolean       NOT NULL,
    loss_flag                   boolean       NOT NULL,
    -- auditor
    auditor_firm                text          REFERENCES core.dim_audit_firm,
    auditor_network             text          CHECK (auditor_network IN ('Big4', 'other')),
    opinion_type                text          CHECK (opinion_type IN ('unmodified', 'qualified', 'adverse', 'disclaimer')),
    audit_report_date           date          REFERENCES core.dim_date,
    audit_report_date_method    text          CHECK (audit_report_date_method IN ('signature_block', 'first_date_after_anchor', 'manual')),
    audit_lag_days              integer       CHECK (audit_lag_days BETWEEN 1 AND 450),
    audit_partner               text,
    audit_partner_paab_no       text,
    auditor_report_page         integer,
    -- validation and lineage
    fee_to_assets_ratio         numeric(24,12),
    audit_fee_usd_check         numeric(18,2),
    usd_check_rate_source       text,
    flags                       text,
    extraction_confidence       text          NOT NULL CHECK (extraction_confidence IN ('high', 'medium')),
    text_source                 text          NOT NULL CHECK (text_source IN ('pdf_text', 'ocr')),
    n_candidate_lines           integer       NOT NULL CHECK (n_candidate_lines >= 0),
    override_fields             text,
    primary_file                text          NOT NULL,
    source_url                  text,
    source_id                   varchar(10)   NOT NULL REFERENCES core.dim_source,
    source_file                 text          NOT NULL,
    loaded_at                   timestamptz   NOT NULL,
    is_deleted                  boolean       NOT NULL DEFAULT false,
    UNIQUE (ticker, fy),
    CHECK (extract(year FROM fy_end) = fy),
    -- currency regime (Agent 2 rules R16 and I04): ZWL before April 2024, ZWG from April 2024
    CHECK (audit_fee_ccy <> 'ZWG' OR fy_end >= '2024-04-01'),
    CHECK (audit_fee_ccy <> 'ZWL' OR fy_end < '2024-04-01'),
    -- the historical-cost rule (R04) applies to local-currency fees only
    CHECK (fee_basis <> 'historical' OR audit_fee_ccy <> 'USD'),
    -- a hand-read fee must be listed in override_fields (R15)
    CHECK (fee_mode <> 'manual' OR coalesce(override_fields, '') ~ '(^|;)audit_fee(;|$)'),   -- coalesce: a NULL would pass the CHECK
    -- audit lag is derived from the two dates
    CHECK (audit_report_date IS NULL OR audit_report_date > fy_end),
    CHECK ((audit_lag_days IS NULL AND audit_report_date IS NULL) OR audit_lag_days = audit_report_date - fy_end),
    CHECK ((audit_report_date IS NULL) = (audit_report_date_method IS NULL)),
    CHECK ((auditor_firm IS NULL) = (auditor_network IS NULL)),
    CHECK ((total_assets IS NULL) = (total_assets_status = 'not_found'))
);
CREATE INDEX ix_fee_ticker        ON core.fact_audit_fee (ticker);
CREATE INDEX ix_fee_fy_end        ON core.fact_audit_fee (fy_end);
CREATE INDEX ix_fee_ccy           ON core.fact_audit_fee (audit_fee_ccy);
CREATE INDEX ix_fee_ta_ccy        ON core.fact_audit_fee (total_assets_ccy);
CREATE INDEX ix_fee_tl_ccy        ON core.fact_audit_fee (total_liabilities_ccy);
CREATE INDEX ix_fee_rev_ccy       ON core.fact_audit_fee (revenue_ccy);
CREATE INDEX ix_fee_ni_ccy        ON core.fact_audit_fee (net_income_ccy);
CREATE INDEX ix_fee_pres_ccy      ON core.fact_audit_fee (presentation_ccy);
CREATE INDEX ix_fee_firm          ON core.fact_audit_fee (auditor_firm);
CREATE INDEX ix_fee_report_date   ON core.fact_audit_fee (audit_report_date);
CREATE INDEX ix_fee_source        ON core.fact_audit_fee (source_id);

-- Grain: one core issuer-year without an accepted fee (the coverage record: why the year is missing).
CREATE TABLE core.fact_panel_exclusion (
    fact_id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker           text          NOT NULL REFERENCES core.dim_issuer,
    exchange         text          NOT NULL CHECK (exchange IN ('ZSE', 'VFEX')),
    fy               smallint      NOT NULL CHECK (fy BETWEEN 2021 AND 2025),
    reject_reason    text          NOT NULL CHECK (reject_reason IN ('no_report_found', 'fee_not_disclosed', 'no_report_published',
                                                                     'excluded_issuer', 'pre_listing_year')),
    detail           text,
    fy_end           date          REFERENCES core.dim_date,
    primary_file     text,
    report_url       text,
    auditor_firm     text          REFERENCES core.dim_audit_firm,
    opinion_type     text          CHECK (opinion_type IN ('unmodified', 'qualified', 'adverse', 'disclaimer')),
    presentation_ccy char(3)       REFERENCES core.dim_currency,
    total_assets     numeric(18,2) CHECK (total_assets > 0),
    total_assets_ccy char(3)       REFERENCES core.dim_currency,
    override_fields  text,
    source_id        varchar(10)   NOT NULL REFERENCES core.dim_source,
    source_file      text          NOT NULL,
    loaded_at        timestamptz   NOT NULL,
    is_deleted       boolean       NOT NULL DEFAULT false,
    UNIQUE (ticker, fy),
    -- "not disclosed" is a hand-checked finding on a report we hold (R15)
    CHECK (reject_reason <> 'fee_not_disclosed' OR (primary_file IS NOT NULL AND coalesce(override_fields, '') ~ '(^|;)status(;|$)')),
    CHECK (fy_end IS NULL OR extract(year FROM fy_end) = fy)
);
CREATE INDEX ix_excl_ticker ON core.fact_panel_exclusion (ticker);
CREATE INDEX ix_excl_fy_end ON core.fact_panel_exclusion (fy_end);
CREATE INDEX ix_excl_firm   ON core.fact_panel_exclusion (auditor_firm);
CREATE INDEX ix_excl_pccy   ON core.fact_panel_exclusion (presentation_ccy);
CREATE INDEX ix_excl_taccy  ON core.fact_panel_exclusion (total_assets_ccy);
CREATE INDEX ix_excl_source ON core.fact_panel_exclusion (source_id);

-- Grain: one AGM notice document.
CREATE TABLE core.fact_agm_notice (
    fact_id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker             text          NOT NULL REFERENCES core.dim_issuer,
    notice_file        text          NOT NULL UNIQUE,
    doc_name           text          NOT NULL,
    notice_date        date          REFERENCES core.dim_date,
    notice_date_source text          CHECK (notice_date_source IN ('doc_name', 'text')),
    auditor_named      text          REFERENCES core.dim_audit_firm,
    fee_stated         numeric(18,2) CHECK (fee_stated > 0),
    fee_stated_ccy     char(3)       REFERENCES core.dim_currency,
    tenure_phrase      text,
    source_id          varchar(10)   NOT NULL REFERENCES core.dim_source,
    source_file        text          NOT NULL,
    loaded_at          timestamptz   NOT NULL,
    is_deleted         boolean       NOT NULL DEFAULT false,
    CHECK ((fee_stated IS NULL) = (fee_stated_ccy IS NULL)),
    CHECK ((notice_date IS NULL) = (notice_date_source IS NULL))
);
CREATE INDEX ix_agm_ticker ON core.fact_agm_notice (ticker);
CREATE INDEX ix_agm_date   ON core.fact_agm_notice (notice_date);
CREATE INDEX ix_agm_firm   ON core.fact_agm_notice (auditor_named);
CREATE INDEX ix_agm_ccy    ON core.fact_agm_notice (fee_stated_ccy);
CREATE INDEX ix_agm_source ON core.fact_agm_notice (source_id);

-- Grain: one audit-market event (rule, network exit or auditor switch).
CREATE TABLE core.fact_audit_market_event (
    fact_id     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_date  date        NOT NULL REFERENCES core.dim_date,
    event_type  text        NOT NULL CHECK (event_type IN ('reporting_rule', 'listing_rule', 'network_exit', 'auditor_switch')),
    firm_from   text        REFERENCES core.dim_audit_firm,
    firm_to     text        REFERENCES core.dim_audit_firm,
    client      text,
    detail      text        NOT NULL,
    source_url  text        NOT NULL,
    status      text        NOT NULL CHECK (status IN ('verified', 'single_source')),
    source_id   varchar(10) NOT NULL REFERENCES core.dim_source,
    source_file text        NOT NULL,
    loaded_at   timestamptz NOT NULL,
    is_deleted  boolean     NOT NULL DEFAULT false,
    UNIQUE NULLS NOT DISTINCT (event_date, event_type, firm_from, client),
    CHECK (event_type <> 'auditor_switch' OR (firm_from IS NOT NULL AND client IS NOT NULL))
);
CREATE INDEX ix_event_date   ON core.fact_audit_market_event (event_date);
CREATE INDEX ix_event_from   ON core.fact_audit_market_event (firm_from);
CREATE INDEX ix_event_to     ON core.fact_audit_market_event (firm_to);
CREATE INDEX ix_event_source ON core.fact_audit_market_event (source_id);

-- ===================================================================== 05 staging (mirrors Agent 2's clean files, same column order)
CREATE TABLE stg.issuer (
    ticker text, company text, exchange text, zse_issuer_id numeric,
    status text, listing_type text, in_core_sample boolean, website_url text,
    source_url text, as_of date, panel_status text, first_listed_fy numeric,
    source_id text, source_file text, loaded_at timestamptz
);
CREATE TABLE stg.fx_monthly (
    period_start date, period_end date, currency text, avg_lcu_per_usd numeric,
    eop_lcu_per_usd numeric, rate_source text, source_id text, source_file text,
    loaded_at timestamptz
);
CREATE TABLE stg.us_cpi_monthly (
    period_start date, cpi_index numeric, index_base text, series_id text,
    source_id text, source_file text, loaded_at timestamptz
);
CREATE TABLE stg.audit_market_event (
    event_date date, event_type text, firm_from text, firm_to text,
    client text, detail text, source_url text, status text,
    source_id text, source_file text, loaded_at timestamptz
);
CREATE TABLE stg.agm_notice (
    ticker text, notice_file text, doc_name text, meeting_or_notice_date date,
    notice_date_source text, auditor_named text, fee_stated_ccy text, fee_stated numeric,
    tenure_phrase text, source_id text, source_file text, loaded_at timestamptz
);
CREATE TABLE stg.audit_fee_panel (
    ticker text, exchange text, fy integer, text_source text,
    fy_end date, primary_file text, source_url text, n_candidate_lines numeric,
    audit_fee numeric, audit_fee_ccy text, audit_fee_scale numeric, fee_basis text,
    fee_scope text, audit_fee_alt numeric, fee_page numeric, fee_line text,
    fee_mode text, audit_fee_prior_col numeric, total_assets numeric, total_assets_scale numeric,
    total_assets_ccy text, total_assets_page numeric, revenue numeric, revenue_scale numeric,
    revenue_ccy text, revenue_page numeric, net_income numeric, net_income_scale numeric,
    net_income_ccy text, net_income_page numeric, presentation_ccy text, ias29_applied boolean,
    auditor_firm text, opinion_type text, audit_report_date date, audit_report_date_method text,
    audit_partner text, audit_partner_paab_no text, auditor_report_page numeric, auditor_network text,
    loss_flag boolean, override_fields text, total_assets_status text, fee_to_assets numeric,
    audit_fee_usd_check numeric, usd_check_rate_source text, flags text, extraction_confidence text,
    source_id text, source_file text, loaded_at timestamptz, audit_lag_days numeric,
    fee_next_report_comparative numeric, next_report_prior_match boolean, total_liabilities numeric, total_liabilities_scale numeric,
    total_liabilities_ccy text, total_liabilities_page numeric
);
CREATE TABLE stg.audit_fee_panel_rejects (
    ticker text, exchange text, fy integer, reject_reason text,
    detail text, text_source text, fy_end date, primary_file text,
    source_url text, n_candidate_lines numeric, total_assets numeric, total_assets_scale numeric,
    total_assets_ccy text, total_assets_page numeric, total_liabilities numeric, total_liabilities_scale numeric,
    total_liabilities_ccy text, total_liabilities_page numeric, revenue numeric, revenue_scale numeric,
    revenue_ccy text, revenue_page numeric, net_income numeric, net_income_scale numeric,
    net_income_ccy text, net_income_page numeric, presentation_ccy text, ias29_applied boolean,
    auditor_firm text, opinion_type text, audit_report_date date, audit_report_date_method text,
    audit_partner text, audit_partner_paab_no text, auditor_report_page numeric, auditor_network text,
    loss_flag boolean, override_fields text, audit_lag_days numeric, total_assets_status text,
    flags text, extraction_confidence text, source_id text, source_file text,
    loaded_at timestamptz, audit_fee numeric, audit_fee_ccy text, audit_fee_scale numeric,
    fee_basis text, fee_scope text, audit_fee_alt numeric, fee_page numeric,
    fee_line text, fee_mode text, audit_fee_prior_col numeric, fee_to_assets numeric,
    audit_fee_usd_check numeric, usd_check_rate_source text
);

-- ===================================================================== 06 audit
CREATE TABLE audit.load_log (
    load_id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    target_table        text        NOT NULL,
    file_name           text        NOT NULL,
    rows_agent2         integer     NOT NULL,
    rows_staged         integer     NOT NULL,
    rows_promoted       integer     NOT NULL,
    rows_per_staged_row smallint    NOT NULL DEFAULT 1,   -- fx: one staged month becomes two rate rows
    loaded_at           timestamptz NOT NULL DEFAULT now()
);

-- ===================================================================== 07 mart views (Agent 4, Power BI, Tableau)
-- Monthly rates side by side (one row per currency-month).
CREATE VIEW mart.v_fx_monthly AS
SELECT lower(a.valid_at)        AS period_start,
       upper(a.valid_at) - 1    AS period_end,
       a.currency_code,
       a.units_per_usd          AS avg_units_per_usd,
       e.units_per_usd          AS eop_units_per_usd,
       a.source_id
FROM core.fx_rate a
JOIN core.fx_rate e ON e.currency_code = a.currency_code AND e.valid_at = a.valid_at AND e.rate_type = 'IMF month end'
WHERE a.rate_type = 'IMF monthly average';

-- One row per day per currency per rate type, for BI tools that cannot join on date ranges.
-- The IMF publishes monthly rates only: every day of a month carries that month's value.
CREATE VIEW mart.v_fx_daily AS
SELECT d.date_key, r.currency_code, r.rate_type, r.units_per_usd, r.source_id
FROM core.fx_rate r
JOIN core.dim_date d ON r.valid_at @> d.date_key;

CREATE VIEW mart.v_us_cpi_monthly AS
SELECT period_start, series_id, cpi_index, index_base, source_id
FROM core.fact_us_cpi_monthly
WHERE NOT is_deleted;

CREATE VIEW mart.v_issuer AS
SELECT ticker, company, exchange, listing_type, in_core_sample, panel_status, first_listed_fy, status, as_of
FROM core.dim_issuer;

-- Main analysis view: one row per accepted issuer-year, money converted to USD and deflated to 2025 USD.
-- Conversion rules (brief Section 9; Agent 2 pack Section 8):
--   fee: USD -> 1; inflation-adjusted-only fee -> closing rate (month end of the fiscal year-end month);
--        historical-cost and as-reported local fees -> fiscal-year average (mean of the monthly averages of the months
--        in (fy_end - 12 months, fy_end] quoted in the fee's currency; ZWG years that start before April 2024 use the ZWG months only).
--   balance-sheet stocks (total assets, total liabilities) -> closing rate; flows (revenue, net income) -> fiscal-year average.
--   real 2025 USD = USD x (mean CPI of calendar 2025) / (mean CPI of the fiscal-year months).
CREATE VIEW mart.v_audit_fee_usd AS
WITH fy AS (
    SELECT f.*,
           (f.fy_end - interval '12 months')::date AS window_start_excl
    FROM core.fact_audit_fee f
    WHERE NOT f.is_deleted
),
cpi_2025 AS (
    SELECT avg(cpi_index) AS cpi_2025_avg, count(*) AS cpi_2025_months
    FROM core.fact_us_cpi_monthly
    WHERE NOT is_deleted AND period_start >= '2025-01-01' AND period_start < '2026-01-01'
)
SELECT
    f.ticker, i.company, f.exchange, f.fy, f.fy_end,
    -- auditor and risk labels
    f.auditor_firm, f.auditor_network, (f.auditor_network = 'Big4') AS is_big4,
    f.opinion_type, (f.opinion_type IN ('qualified', 'adverse', 'disclaimer')) AS opinion_modified,
    f.audit_report_date, f.audit_lag_days, f.ias29_applied, f.loss_flag, f.presentation_ccy,
    -- fee in the reported currency
    f.audit_fee, f.audit_fee_ccy, f.fee_basis, f.fee_scope, f.fee_mode,
    CASE WHEN f.audit_fee_ccy = 'USD' THEN 'USD'
         WHEN f.fee_basis = 'inflation_adjusted_or_single' THEN 'closing rate'
         ELSE 'fiscal-year average' END                                                AS fee_conversion_rule,
    fa.fy_avg_units_per_usd, fa.fy_avg_months, fc.closing_units_per_usd,
    -- fee in USD: the rule above, plus both alternatives for robustness checks
    round(CASE WHEN f.audit_fee_ccy = 'USD' THEN f.audit_fee
               WHEN f.fee_basis = 'inflation_adjusted_or_single' THEN f.audit_fee / fc.closing_units_per_usd
               ELSE f.audit_fee / fa.fy_avg_units_per_usd END, 2)                      AS audit_fee_usd,
    round(CASE WHEN f.audit_fee_ccy = 'USD' THEN f.audit_fee ELSE f.audit_fee / fa.fy_avg_units_per_usd END, 2) AS audit_fee_usd_fy_avg,
    round(CASE WHEN f.audit_fee_ccy = 'USD' THEN f.audit_fee ELSE f.audit_fee / fc.closing_units_per_usd END, 2) AS audit_fee_usd_closing,
    -- deflator to 2025 USD
    cp.cpi_fy_avg, cp.cpi_months, c25.cpi_2025_avg,
    round(c25.cpi_2025_avg / cp.cpi_fy_avg, 6)                                         AS cpi_factor_to_2025,
    round(CASE WHEN f.audit_fee_ccy = 'USD' THEN f.audit_fee
               WHEN f.fee_basis = 'inflation_adjusted_or_single' THEN f.audit_fee / fc.closing_units_per_usd
               ELSE f.audit_fee / fa.fy_avg_units_per_usd END * c25.cpi_2025_avg / cp.cpi_fy_avg, 2) AS audit_fee_usd_real_2025,
    -- size and results in USD (each converted from its own currency)
    f.total_assets, f.total_assets_ccy, f.total_assets_status,
    round(CASE WHEN f.total_assets_ccy = 'USD' THEN f.total_assets ELSE f.total_assets / ta.closing_units_per_usd END, 2)       AS total_assets_usd,
    round(CASE WHEN f.total_liabilities_ccy = 'USD' THEN f.total_liabilities ELSE f.total_liabilities / tl.closing_units_per_usd END, 2) AS total_liabilities_usd,
    round(CASE WHEN f.revenue_ccy = 'USD' THEN f.revenue ELSE f.revenue / rv.fy_avg_units_per_usd END, 2)                       AS revenue_usd,
    round(CASE WHEN f.net_income_ccy = 'USD' THEN f.net_income ELSE f.net_income / ni.fy_avg_units_per_usd END, 2)              AS net_income_usd,
    -- quality
    (f.audit_fee_ccy <> 'USD' AND (fa.fy_avg_units_per_usd IS NULL OR fc.closing_units_per_usd IS NULL)) AS missing_rate,
    f.extraction_confidence, f.flags, f.text_source, f.override_fields,
    f.fee_page, f.fee_line, f.primary_file, f.source_url, f.source_id
FROM fy f
JOIN core.dim_issuer i ON i.ticker = f.ticker
CROSS JOIN cpi_2025 c25
LEFT JOIN LATERAL (
    SELECT avg(r.units_per_usd) AS fy_avg_units_per_usd, count(*) AS fy_avg_months
    FROM core.fx_rate r
    WHERE r.currency_code = f.audit_fee_ccy AND r.rate_type = 'IMF monthly average'
      AND lower(r.valid_at) > f.window_start_excl AND lower(r.valid_at) <= f.fy_end
) fa ON true
LEFT JOIN LATERAL (
    SELECT r.units_per_usd AS closing_units_per_usd
    FROM core.fx_rate r
    WHERE r.currency_code = f.audit_fee_ccy AND r.rate_type = 'IMF month end' AND r.valid_at @> f.fy_end
) fc ON true
LEFT JOIN LATERAL (
    SELECT avg(c.cpi_index) AS cpi_fy_avg, count(*) AS cpi_months
    FROM core.fact_us_cpi_monthly c
    WHERE NOT c.is_deleted AND c.period_start > f.window_start_excl AND c.period_start <= f.fy_end
) cp ON true
LEFT JOIN LATERAL (
    SELECT r.units_per_usd AS closing_units_per_usd FROM core.fx_rate r
    WHERE r.currency_code = f.total_assets_ccy AND r.rate_type = 'IMF month end' AND r.valid_at @> f.fy_end
) ta ON true
LEFT JOIN LATERAL (
    SELECT r.units_per_usd AS closing_units_per_usd FROM core.fx_rate r
    WHERE r.currency_code = f.total_liabilities_ccy AND r.rate_type = 'IMF month end' AND r.valid_at @> f.fy_end
) tl ON true
LEFT JOIN LATERAL (
    SELECT avg(r.units_per_usd) AS fy_avg_units_per_usd FROM core.fx_rate r
    WHERE r.currency_code = f.revenue_ccy AND r.rate_type = 'IMF monthly average'
      AND lower(r.valid_at) > f.window_start_excl AND lower(r.valid_at) <= f.fy_end
) rv ON true
LEFT JOIN LATERAL (
    SELECT avg(r.units_per_usd) AS fy_avg_units_per_usd FROM core.fx_rate r
    WHERE r.currency_code = f.net_income_ccy AND r.rate_type = 'IMF monthly average'
      AND lower(r.valid_at) > f.window_start_excl AND lower(r.valid_at) <= f.fy_end
) ni ON true;

-- Coverage: every core issuer x FY2021-FY2025, with the reason when no fee was accepted.
CREATE VIEW mart.v_panel_coverage AS
SELECT i.ticker, i.company, i.exchange, y.fy,
       CASE WHEN f.ticker IS NOT NULL THEN 'fee_accepted' ELSE x.reject_reason END AS panel_status,
       COALESCE(f.fy_end, x.fy_end)              AS fy_end,
       COALESCE(f.auditor_firm, x.auditor_firm)  AS auditor_firm,
       f.extraction_confidence,
       x.detail                                  AS exclusion_detail
FROM core.dim_issuer i
CROSS JOIN generate_series(2021, 2025) AS y(fy)
LEFT JOIN core.fact_audit_fee f       ON f.ticker = i.ticker AND f.fy = y.fy AND NOT f.is_deleted
LEFT JOIN core.fact_panel_exclusion x ON x.ticker = i.ticker AND x.fy = y.fy AND NOT x.is_deleted
WHERE i.in_core_sample;

CREATE VIEW mart.v_agm_notice AS
SELECT n.ticker, i.company, n.notice_file, n.doc_name, n.notice_date, n.notice_date_source,
       n.auditor_named, n.fee_stated, n.fee_stated_ccy, n.tenure_phrase, n.source_id
FROM core.fact_agm_notice n
JOIN core.dim_issuer i ON i.ticker = n.ticker
WHERE NOT n.is_deleted;

CREATE VIEW mart.v_audit_market_event AS
SELECT event_date, event_type, firm_from, firm_to, client, detail, source_url, status, source_id
FROM core.fact_audit_market_event
WHERE NOT is_deleted;

-- ===================================================================== 08 read-only role for Power BI and Tableau
DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'bi_reader') THEN CREATE ROLE bi_reader NOLOGIN; END IF;
END $$;
REVOKE ALL ON SCHEMA core, stg, audit FROM bi_reader;
GRANT USAGE ON SCHEMA mart TO bi_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA mart TO bi_reader;
