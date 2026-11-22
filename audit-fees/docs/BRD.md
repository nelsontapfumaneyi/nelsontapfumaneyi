# BRD - What drives audit fees on the ZSE and VFEX?

2026-11-19 · Nelson Mwerenga

## Executive summary

Size is the main measurable driver of audit fees for ZSE and VFEX issuers in FY2021–FY2025. Fees rise less than proportionally with size: the elasticity is 0.647 (95% CI 0.50 to 0.79), so a company with twice the assets pays about 57% more. That makes the median fee per US$1m of assets falling from US$2,936 in FY2021 to US$1,844 in FY2025 notable.

1. **BQ1 Size.** Elasticity 0.647 on 140 issuer-years from 42 issuers. Size alone explains 43.7% of the variance in the fee, below the 50% hypothesis. Robustness runs give 0.63 to 0.68. *Source: result_findings rows 0–5.*
2. **BQ2 Group complexity.** Not tested. The panel has no subsidiary, segment or foreign-operation counts. *Source: result_findings row 16.*
3. **BQ3 Reporting burden and risk.** Once size, year and auditor type are held constant, there is no measurable premium. The point estimates are IAS 29 +28.4%, modified opinion −5.0% and loss year +15.1%, but every 95% CI includes zero. *Source: result_findings rows 6–9.*
4. **BQ4 Auditor network.** Big 4 clients pay about 50.8% more, but the result is borderline (p = 0.064). Clients forced off Deloitte and PwC saw their fees grow 41.1% less than other clients from FY2023 to FY2025. That result is suggestive only: permutation p = 0.08, 8 treated issuers vs 27 controls, and only −24% at closing rates. *Source: result_findings rows 10–11.*
5. **Market size.** Disclosed audit fees in the panel totalled US$11.8m (real 2025 USD) across 42 issuers in FY2025, against US$17.0m across 41 issuers in FY2021. For the same 36 issuers, the median real fee changed by −10.8% from FY2024 to FY2025, with a 95% CI of −22% to +14%. *Source: result_fee_summary FY2021 and FY2025; result_findings rows 14–15.*

Amounts are in USD; a figure is real only where it is labelled "real 2025 USD". The fee per US$1m of assets is a ratio of nominal USD values. ZWL- and ZWG-era amounts were converted at IMF official rates (rules in Section 8).

## Business problem

Boards and regulators have no public benchmark for what a listed company's audit should cost, yet Zimbabwean audits changed sharply in FY2021–FY2025.

- **Harder audits.** Every one of these added work to audits:
  - IAS 29 hyperinflation restatement, for periods ended on or after 1 July 2019 (AUD-002);
  - mandatory ZWG presentation from 31 December 2024, which also applies to USD reporters (AUD-003);
  - frequent modified opinions (brief F16).
- **Supply shock.** Deloitte Zimbabwe left its network and became Axcentium by 31 October 2024 (AUD-004). PwC left before the end of 2024 (AUD-005). Their listed clients had to switch auditor.
- **Price concern.** The PAAB chair said auditors are underbidding to win contracts (brief F10). The Auditor-General flagged a wide spread in tendered public-sector fees (brief F11).
- **Rotation pressure.** ZSE Practice Note 3 requires a new audit partner every 5 years and a new audit firm every 10 years (AUD-001). Fee approvals at each AGM therefore need a reference point.

**Opportunity.** A fee model built only from public annual reports gives audit committees a size-adjusted benchmark. It also gives PAAB and the exchanges a screen for fees that look too low to support audit quality.

**Who is affected:**

- audit committees and CFOs of the 56 active ZSE and VFEX equity issuers (AUD-008);
- the 59 PAAB-registered auditing firms (AUD-006);
- PAAB, SECZ, ZSE and VFEX;
- investors.

## Stakeholders

The audit committee is the primary user: it approves the fee every year and must benchmark it.

| Stakeholder | Decision they make | Information they need | Dashboard page |
| --- | --- | --- | --- |
| Audit committee chair (issuer) | Approve or challenge the proposed audit fee; run the tender at rotation | Benchmark fee for the company's size; how its fee sits against the model | Size benchmark; Issuer explorer |
| CFO (issuer) | Budget the audit; negotiate scope | Fee per US$1m of assets by year; peer fees | Market overview; Issuer explorer |
| Audit firm partner | Price proposals; judge whether a fee is sustainable | Size elasticity; Big 4 premium; switcher outcomes | Size benchmark; Auditor market |
| PAAB inspection team | Target low-balling reviews | Issuer-years well below the model; forced-switch fee change | Auditor market; Issuer explorer |
| ZSE, VFEX and SECZ | Decide on fee disclosure rules for annual reports and AGM notices | Disclosure coverage: how many issuer-years show a fee | Data coverage |
| Investor or analyst | Vote on auditor remuneration at the AGM | Fee level and trend; opinion type | Market overview |
| Nelson (analyst and portfolio owner) | Publish the case study; extend to Phase 2 | All of the above; open data gaps | All pages |

The roles above come from the Agent 1 brief (Section 3). No stakeholder interviews were held: the information needs are assumed and are listed as open question OQ1.

## Scope

The analysis covers equity issuers on the ZSE and VFEX, FY2021–FY2025, using public annual reports only.

|  | In scope | Out of scope |
| --- | --- | --- |
| Entities | 49 core issuers: the 56 equity issuers active on 2026-11-18 (ZSE 38, VFEX 18; AUD-008), less 7 foreign-primary or DR lines. That gives 245 issuer-years, of which 189 have a fee | Unlisted companies and SOEs (BQ5, Phase 2); ETFs, REITs, bonds and DRs; foreign-primary lines; delisted issuers |
| Period | Fiscal years ending 2021–2025 | FY2026 and later |
| Measures | External audit fee as disclosed; total assets; auditor; opinion; IAS 29 flag; loss flag; audit lag | Non-audit fees; group complexity (no data); revenue and liabilities (extraction unreliable) |
| Outputs | BRD, Power BI report, Tableau Public story, browser dashboard, case study | Live data refresh; fee advice to any named issuer |

**Assumptions**

- A fee is converted to USD in this order:
  1. a fee disclosed in USD is used as it is;
  2. a ZWL or ZWG fee that is shown only inflation-adjusted is converted at the closing rate;
  3. every other ZWL or ZWG fee is converted at the fiscal-year average IMF official rate.
- Fees are deflated to real 2025 USD with US CPI (CPIAUCSL). The 2025 average uses 11 months.
- Total assets are a stock, so they are converted at the closing rate.
- Deloitte counts as Big 4 only while it was in the network (to 31 October 2024, AUD-004). Axcentium is local.

**Constraints**

- Fees exist only in full annual reports, so they were hand-collected and machine-read with 344 manual overrides.
- 56 of the 245 issuer-years have no fee:
  - 17 have no report found;
  - 16 have a report that does not disclose the fee;
  - 14 have no report published;
  - 5 belong to excluded issuers;
  - 4 are before listing.
- Tableau Public publishes data openly. All inputs are public documents, and the BI files leave out partner names.

## Business questions and answers

One hypothesis holds in full (BQ1 elasticity below 1). Two hold in direction only (BQ4). One is not supported by the data (BQ3), and one could not be tested (BQ2).

| ID | Question | Answer | Hypothesis | Confidence | Limits | Source |
| --- | --- | --- | --- | --- | --- | --- |
| BQ1 | How strongly do fees scale with size? | Elasticity 0.647: 10% more assets brings about 6.4% more fee. Size explains 43.7% of the variance (51.8% with year effects) | Elasticity below 1: **holds**. Size explains 50% or more: **not met** | 95% CI 0.50 to 0.79, issuer-clustered; n = 140 from 42 issuers. Beats the mean baseline out of sample (CV RMSE 0.861 vs 1.141) | No industry control; ZWL-era values at official rates | findings rows 0–1; metrics (M1, M2) |
| BQ1 | Did real fees rise after dollarisation? | Median change, same 36 issuers, FY2024 to FY2025: −10.8%. 20 fell and 16 rose | No sign of fee inflation | 95% CI −22% to +14%: no clear change | Descriptive only | findings row 15 |
| BQ2 | Does group complexity add to fees? | Not tested | Open | — | No subsidiary, segment or foreign-operation counts in the mart | findings row 16 |
| BQ3 | Did IAS 29, modified opinions, losses or audit lag raise fees? | IAS 29 +28.4%; modified opinion −5.0%; loss year +15.1%; audit lag elasticity 0.189 | **Not supported** | Every 95% CI includes zero (IAS 29 p = 0.229; opinion p = 0.816) | Little variation: most FY2021–23 issuers applied IAS 29. Association, not cause | findings rows 6–9 |
| BQ4 | Is there a Big 4 premium? | +50.8% | Direction holds; borderline | 95% CI −2% to +133%; p = 0.064 | Clients choose auditors (selection) | findings row 10 |
| BQ4 | What happened to fees of clients forced off Deloitte and PwC? | Fee growth FY2023 to FY2025 was 41.1% lower than for other clients (ZWL-start pairs: −46.2%) | Direction holds (flat or lower fees) | Bootstrap 95% CI −62% to −6%; permutation p = 0.08; 8 treated vs 27 controls. At closing rates: −24%, p = 0.34 | Very small treated group; result depends on the conversion rate | findings rows 11–12 |
| BQ4 | Do Axcentium clients pay below the model? | −12.5% vs the size + year model | Inconclusive | Bootstrap 95% CI −48% to +47%; n = 6 | Six rows | findings row 13 |

"findings" means `result_findings.csv` (row index from 0), and "metrics" means `result_metrics.csv`. Both come from Agent 4's run on 2026-11-19.

## Requirements

There are 16 requirements: 10 Must, 4 Should and 2 Could. Every requirement traces to a business question or to a control.

| ID | Requirement | Priority | Traces to |
| --- | --- | --- | --- |
| FR-01 | Show the headline answers as cards: size elasticity, R² (size only), Big 4 premium, forced-switch DiD, FY2025 fee per US$1m of assets. Each card shows its 95% CI or p-value | Must | BQ1, BQ4 |
| FR-02 | Plot each issuer-year's fee (real 2025 USD) against total assets (USD) on log scales, coloured by auditor group, with the fitted size + year line for the selected year | Must | BQ1 |
| FR-03 | Show the median fee per US$1m of assets and the total disclosed fees for each fiscal year, with the number of issuers in each year | Must | BQ1 |
| FR-04 | Show the BQ3 and BQ4 coefficients as % premiums with 95% CI bars, marking those whose CI includes zero | Must | BQ3, BQ4 |
| FR-05 | Show the forced-switch comparison: change in ln fee FY2023 to FY2025 for treated vs control issuers | Must | BQ4 |
| FR-06 | Let the user pick the conversion basis (rule-based or closing rate) and nominal or real 2025 USD; every title and axis states which | Must | BQ1, BQ4; control C3 |
| FR-07 | Provide an issuer explorer: fee, currency, conversion rule, auditor, opinion, IAS 29 and loss flags, extraction confidence | Must | All |
| FR-08 | Show data coverage: 245 issuer-years by status, by fiscal year | Must | Control C1 |
| FR-09 | Give every page a footer with its source file or view and "data as of 2026-11-19" | Must | Design standard |
| FR-10 | Leave out partner names and any non-public data from Tableau Public | Must | Compliance |
| FR-11 | Filter by exchange (ZSE or VFEX), fiscal year and auditor group | Should | All |
| FR-12 | Show each issuer's fee against its model prediction | Should | BQ1, PAAB use |
| FR-13 | Show the BQ1 robustness elasticities (R1–R4) beside the main estimate | Should | BQ1 |
| FR-14 | Show the FX rate and US CPI used for each conversion | Should | Control C3 |
| FR-15 | Show the fee in ZWG at the RBZ official rate | Could | Currency standard |
| FR-16 | Add a complexity page once subsidiary and segment counts exist | Could | BQ2 (Phase 2) |

**Non-functional requirements**

| ID | Requirement |
| --- | --- |
| NFR-01 | Power BI reads the `mart` views as the `bi_reader` role (read-only), or the `bi_data` CSVs |
| NFR-02 | Tableau Public uses only extracts of the `bi_data` CSVs |
| NFR-03 | Number formats match across the BRD, Power BI and Tableau. Money is US$ with thousands separators; premiums are % to 1 decimal; elasticities have 3 decimals |
| NFR-04 | Colour is never the only carrier of meaning. Every visual has alt text |

## KPI definitions

Ten KPIs appear on the dashboards. Model KPIs are read from Agent 4's tables, and fee KPIs are aggregated from the panel. The panel and model KPIs refresh once a year after the reporting season; the coverage KPI refreshes whenever reports are added.

| KPI | Formula | Unit and currency | Source | Owner |
| --- | --- | --- | --- | --- |
| Size elasticity | Coefficient on ln(total assets, USD) in M2: ln(fee, real 2025 USD) on ln assets plus year effects | Elasticity; no currency | findings row 0; drivers row 3 | Agent 4 |
| R², size only | R² of M1: ln fee on ln assets | Share, 0 to 1 | findings row 1; metrics row 3 | Agent 4 |
| Benchmark median fee | e^(0.7096 + 0.6472 × ln assets + year effect); FY2025 effect −0.5821 | US$, real 2025 | drivers rows 2–7 | Agent 4 |
| Big 4 premium | (e^coefficient − 1) × 100 for the Big 4 dummy in M3 | % fee premium | findings row 10 | Agent 4 |
| Forced-switch DiD | (e^(mean Δln fee of treated − mean Δln fee of controls) − 1) × 100, FY2023 to FY2025 | % difference in fee growth | findings row 11; switchers | Agent 4 |
| Total disclosed fees | SUM(audit_fee_usd_real_2025) by fiscal year | US$, real 2025 | `mart.v_audit_fee_usd`; fee_summary | Agent 3 view |
| Median fee | MEDIAN(audit_fee_usd_real_2025) by fiscal year | US$, real 2025 | `mart.v_audit_fee_usd`; fee_summary | Agent 3 view |
| Fee per US$1m of assets | MEDIAN(audit_fee_usd ÷ (total_assets_usd ÷ 1,000,000)), rows with total_assets_status = ok | US$ per US$1m, nominal | fee_summary; findings row 14 | Agent 4 |
| Issuers with a fee | DISTINCTCOUNT(ticker) where a fee exists, by fiscal year | Count | `mart.v_audit_fee_usd` | Agent 3 view |
| Disclosure coverage | Issuer-years with a fee ÷ issuer-years in scope (189 ÷ 245) | % | `mart.v_panel_coverage` | Agent 3 view |

The fee in USD follows the conversion rule in Scope: rule-based is the default, and the closing-rate version is an alternative view. Real 2025 USD = nominal USD × cpi_factor_to_2025 (US CPIAUCSL). The fee per US$1m of assets uses nominal values for both fee and assets, so no deflator is needed. Nelson owns every KPI as the dashboard owner; the agent named is the producer.

## Data sources, lineage and model

Every number on the dashboards comes from public documents through four checked hand-offs. Each hand-off has its own row counts and validation evidence.

Lineage: public annual reports, AGM notices, IMF exchange rates and US CPI → Agent 2 clean files → PostgreSQL 18 (`core` tables, `mart` views) → Agent 4 result tables → BI data CSVs → Power BI and Tableau.

Only the clean files and the result tables are passed between steps. The BI tools never read the PDFs or the staging tables.

**Data model (Agent 3, schema ****`core`****; BI reads it through ****`mart`****)**

| Table | Grain | Key | Rows | Feeds |
| --- | --- | --- | --- | --- |
| fact_audit_fee | Issuer × fiscal year with a fee | fact_id; unique (ticker, fy) | 189 | v_audit_fee_usd |
| fact_panel_exclusion | Issuer × fiscal year without a fee, with the reason | fact_id | 56 | v_panel_coverage |
| fx_rate | Currency × rate type × validity period | (currency_code, rate_type, valid_at WITHOUT OVERLAPS) | IMF monthly average and month-end | v_fx_daily, v_fx_monthly, v_audit_fee_usd |
| fact_us_cpi_monthly | Month | fact_id; unique (series_id, period_start) | 81 | v_us_cpi_monthly, v_audit_fee_usd |
| fact_agm_notice | AGM notice | fact_id | 121 | v_agm_notice |
| fact_audit_market_event | Event | fact_id | 7 | v_audit_market_event |
| dim_issuer | Issuer | ticker | 56 | all views |
| dim_date, dim_currency, dim_source, dim_audit_firm | Day, currency, source, audit firm | natural keys | — | all facts |

All relationships are one-to-many from a dimension to a fact. Power BI uses the `bi_data` star described in the Agent 5 pack: fee_panel and coverage are the facts, and dim_year and dim_issuer are the dimensions. The result tables are disconnected.

## Risks and controls

The largest risk is the currency conversion of ZWL-era fees. It moves the forced-switch result from −41% to −24%, so the dashboards show both conversions side by side.

| ID | Risk | Type | Likelihood × impact | Control | Evidence |
| --- | --- | --- | --- | --- | --- |
| C1 | Coverage bias: 56 of 245 issuer-years have no fee, and the missing ones may differ from those that disclose | Data quality | High × Medium | Coverage page shows every status by year. Findings are stated for the panel, not the market | `mart.v_panel_coverage` |
| C2 | Extraction errors in machine-read fees (four-column tables, scale words) | Data quality | Medium × High | 344 manual override entries; within-issuer outlier flag (R19); 44-item review queue; confidence field (high 107, medium 82) | Agent 2 pack Sections 5b–5c; R3 robustness elasticity 0.634 on high-confidence rows only (findings row 4) |
| C3 | Conversion choice changes ZWL-era USD values (Delta FY2023: US$1.64m at the fiscal-year average vs US$0.98m at the closing rate) | Data and model | High × High | Both conversions kept in the mart; robustness R1 (elasticity 0.650); DiD shown at both rates | findings rows 2, 11; Agent 3 checks V12–V13 |
| C4 | Total assets are not usable on 49 of 189 rows: 22 are under review, 20 were not found and 7 are not comparable. The 44-item review queue covers these size checks | Data quality | Medium × Medium | Size models use only rows with total_assets_status = ok (140 of 189) | metrics row 0 |
| C5 | Small treated group in the DiD (8 issuers) | Model | High × High | Permutation test and bootstrap CI; result labelled "suggestive" on every visual | findings rows 11–12 |
| C6 | Selection: clients choose auditors, so the Big 4 premium mixes price and client type | Model | High × Medium | Labelled as an association, not a cause | findings row 10 |
| C7 | Omitted variables: no industry or complexity controls | Model | High × Medium | BQ2 left open; Phase 2 extraction requested | findings row 16 |
| C8 | A dashboard number differs from Agent 4's result | BI | Medium × High | Tie-out table signed before release (Acceptance criteria) | Agent 5 pack Section 4 |
| C9 | Personal or non-public data published on Tableau Public | Compliance | Low × High | Partner names removed from `bi_data`; only public annual-report data used | `prepare_bi_data_audit_fees.py` |
| C10 | A reader treats the benchmark as a fee recommendation | Use | Medium × Medium | Every benchmark visual states "median prediction; R² 0.52; not advice for a named issuer" | metrics row 10 |

Likelihood × impact ratings are the analyst's judgement, not measured.

## Recommendations

Audit committees should benchmark the proposed fee against the size model before approving it, and ask questions when it falls well below the benchmark. The recommendations below are the analyst's opinion, each built on a stated finding.

| # | Action | Owner | Timing | Expected effect | Based on |
| --- | --- | --- | --- | --- | --- |
| R1 | Compare the proposed fee with the FY2025 size benchmark: about US$38,500 at US$10m of assets, US$171,000 at US$100m and US$759,000 at US$1bn (median, real 2025 USD). Ask for the audit-hours plan when the fee is far below the benchmark | Audit committee chair | Before the FY2026 fee approval at the 2026/27 AGM | Earlier challenge of fees that may be too low to support audit quality | BQ1: findings row 0; Agent 4 pack Section 3 |
| R2 | Review audit quality first at issuers whose fees fell after a forced switch from Deloitte or PwC | PAAB inspection team | Next inspection cycle | Inspection time goes where underbidding (brief F10) is most likely | BQ4: findings rows 11–12 (suggestive) |
| R3 | Require the audit fee to be stated in the AGM notice for the auditor-remuneration resolution | ZSE, VFEX and SECZ | Next Listing Rules review | Disclosure covers more than 189 of 245 issuer-years, and shareholders vote on a known amount | Coverage; brief F15 |
| R4 | Ask for a fee bridge from the auditor when the fee changes by more than the year effect | CFO | Each engagement letter | Fee changes are tied to scope rather than currency moves | BQ1 year effects: drivers rows 4–7 |
| R5 | Extract subsidiary, foreign-subsidiary and segment counts, then re-run BQ2 | Nelson (Agents 2–4) | Phase 2 | Answers the open complexity question and adds a control to BQ3 and BQ4 | findings row 16 |
| R6 | Repeat the DiD with FY2026 fees to test whether the forced-switch effect lasts | Nelson (Agent 4) | After FY2026 reports, about mid-2027 | A second post year in USD tightens the estimate | findings row 11 |

The benchmark has R² 0.52 (metrics row 10): the typical issuer sits well off the line. Treat it as a screening reference, not a fee quote.

## Acceptance criteria

Sign-off needs the tie-out below to match to rounding in both Power BI and Tableau, plus the checks in the list.

| KPI | Expected | Source | Power BI shows | Tableau shows | Difference |
| --- | --- | --- | --- | --- | --- |
| Size elasticity | 0.647 | findings row 0 |  |  |  |
| R², size only | 0.437 | findings row 1 |  |  |  |
| Big 4 premium | +50.8% | findings row 10 |  |  |  |
| Forced-switch DiD (rule-based) | −41.1% | findings row 11 |  |  |  |
| Median change, same issuers FY2024 to FY2025 | −10.8% | findings row 15 |  |  |  |
| Fee per US$1m of assets, FY2025 | US$1,844 | findings row 14; fee_summary FY2025 |  |  |  |
| Total disclosed fees FY2025, real 2025 USD | US$11,844,389 | fee_summary FY2025 |  |  |  |
| Median fee FY2025, real 2025 USD | US$162,675 | fee_summary FY2025 |  |  |  |
| Issuers with a fee, FY2025 | 42 | fee_summary FY2025 |  |  |  |
| Benchmark median fee at US$100m of assets, FY2025 | about US$171,000 | Agent 4 pack Section 3 |  |  |  |
| Panel rows with a fee / issuer-years in scope | 189 / 245 | fee_panel; coverage |  |  |  |
| Delta (DLTA) FY2025 fee | US$580,000 | fee_panel; brief F14 |  |  |  |

- [ ] Every row of the tie-out matches, or each difference is explained and accepted
- [ ] Every page title states the finding, and every page footer shows its source and "data as of 2026-11-19"
- [ ] Every amount names its currency, and every fee says nominal or real 2025 USD
- [ ] Results labelled suggestive or not significant (DiD, BQ3 premiums, Axcentium gap) carry that label on the visual
- [ ] The conversion toggle changes the DiD from −41.1% to −24% (findings row 11)
- [ ] The Tableau Public workbook contains no partner names and no non-public data
- [ ] Alt text is set on every visual
- [ ] Nelson approves the BRD

## Open questions

| ID | Question | Owner | Effect if unresolved |
| --- | --- | --- | --- |
| OQ1 | Do the assumed stakeholder needs match what audit committees and PAAB actually use? No interviews have been held | Nelson | Pages may not match real decisions |
| OQ2 | Subsidiary, foreign-subsidiary and segment counts are missing, so BQ2 cannot be tested | Agent 2, then Agents 3–4 | BQ2 stays open; models lack a complexity control |
| OQ3 | The mart has no sector field, so there is no industry control | Agent 1 (D1), Agent 3 | Size results may carry sector effects |
| OQ4 | 44 total-asset checks remain in the review queue | Agent 2 | Size models use 140 of 189 rows |
| OQ5 | Revenue, liabilities and the AGM-notice fee field are unreliable | Agent 2 | No revenue-based size check or leverage control |
| OQ6 | Delisted issuers from FY2021–FY2025 (for example Econet, National Foods) are not in the panel | Agent 1 | Survivorship bias |
| OQ7 | Daily RBZ ZWL rates for 2021–2023 were not obtained; IMF monthly averages and month-end rates are used instead | Agent 1 | Fiscal-year averages are monthly, not daily |
| OQ8 | PwC's successor firms by client, and the outcome of Nampak's EGM, are not confirmed | Agent 1 | Treated group membership rests on the FY2023 auditor only |
| OQ9 | The Statutory Instrument number for the ZWG presentation rule was not found (AUD-003 rests on secondary sources) | Agent 1 | The register fact stays secondary |
| OQ10 | Unlisted comparison (BQ5) | Nelson | Phase 2 |

## Sources

All fact_ids are in `umfdop/reference_register.csv`, as of 2026-11-18.

- AUD-001 [ZSE Practice Note 3, Tenure of Auditors](https://www.zse.co.zw/wp-content/uploads/2020/01/PN-3-Tenure-of-Auditors.pdf)
- AUD-002 [PAAB Pronouncement 01/2019 on IAS 29](https://www.irba.co.za/upload/report_files/62-PAAB-Pronouncement-on-the-application-of-IAS-29.pdf)
- AUD-003 [The Herald: ZiG becomes mandatory reporting currency](https://www.heraldonline.co.zw/zig-becomes-mandatory-reporting-currency/)
- AUD-004 [Business Report: Deloitte exits Zimbabwe](https://businessreport.co.za/economy/2024-02-16-audit-tax-advisory-firm-deloitte-exits-zimbabwe)
- AUD-005 [Business Times: PwC exit from Zimbabwe](https://businesstimes.co.zw/pwc-exit-zimbabwe/)
- AUD-006 [PAAB Public Notice 10/2024, registered firms](https://paab.org.zw/wp-content/uploads/2024/11/Public-Notice-10-List-of-Registered-Firms-as-at-7-October-2024.pdf)
- AUD-007 [ZSE Holdings 2025 Highlights](https://www.zse.co.zw/wp-content/uploads/2026/01/ZSE-Holdings-2025-Highlights-1.pdf)
- AUD-008 [ZSE issuers API](https://ds88jcmqc11je.cloudfront.net/api/issuers?exchange=ZSE&market=equity)
- Brief F10 [NewsDay: auditors underbidding, PAAB](https://newsday.co.zw/business/article/200040569/auditors-deliberately-underbidding-services-to-win-contracts-paab)
- Brief F14 [Delta Corporation Annual Report 2025](https://delta.co.zw/wp-content/uploads/2025/07/Delta-Corporation-Annual-Report-2025.pdf)
- FX: IMF Exchange Rates dataset (ER), Zimbabwe, monthly average and end of period, via `api.imf.org`
- Deflator: [FRED CPIAUCSL](https://fred.stlouisfed.org/series/CPIAUCSL)
- Results: Agent 4 result tables in `umfdop/data/audit_fees/results/`, run 2026-11-19
