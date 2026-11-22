"""Generate the UMFDOP audit-fees Power BI project (PBIP: TMDL semantic model + PBIR report).

Run: python3 pbip_gen_audit_fees.py <out_dir> <windows_data_folder>
  <out_dir>               folder that holds "Audit Fees.pbip" saved once from Power BI Desktop (File > Save as > .pbip).
                          The script overwrites "Audit Fees.SemanticModel/definition" and "Audit Fees.Report/definition".
  <windows_data_folder>   folder with the bi_data CSVs, ending in a backslash, e.g. C:\\UMFDOP\\audit-fees\\bi_data\\
Output follows the same formats as the ZiG-returns generator (pbip_gen.py): definition.pbir v4.0, page schema 2.1.0,
visualContainer 2.4.0, TMDL compatibilityLevel 1606, CRLF line endings, tabs in TMDL.
Tested in sandbox: the script runs and every JSON file parses. Executed in Power BI Desktop on 2026-11-21: the report opens
with data, and the Coverage and tie-out page shows 13 of 13 Match.
No new analytics: measures read Agent 4 result rows, or sum, count, take medians of, or convert Agent 3 values.
"""
import hashlib
import json
import os
import sys
import uuid

OUT = sys.argv[1]
DATA = sys.argv[2]
SM = os.path.join(OUT, "Audit Fees.SemanticModel", "definition")
RP = os.path.join(OUT, "Audit Fees.Report", "definition")


def lt(seed):
    return str(uuid.UUID(hashlib.md5(seed.encode()).hexdigest()))


def vid(seed):
    return hashlib.md5(seed.encode()).hexdigest()[:20]


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    text = text.replace("\r\n", "\n").replace("\n", "\r\n")
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def wjson(path, obj):
    write(path, json.dumps(obj, indent=2, ensure_ascii=False))


# ---------------------------------------------------------------- semantic model
S, D, I, B, T = "string", "double", "int64", "boolean", "dateTime"
MTYPE = {S: "type text", D: "type number", I: "Int64.Type", B: "type logical", T: "type date"}
TABLES = {  # every CSV written by prepare_bi_data_audit_fees.py
    "findings": [("row_id", I), ("question_id", S), ("finding", S), ("number", D), ("unit", S), ("confidence", S), ("limits", S)],
    "fee_panel": [("ticker", S), ("company", S), ("exchange", S), ("fy", I), ("fy_end", T), ("auditor_label", S), ("auditor_group", S),
                  ("auditor_network", S), ("is_big4", B), ("opinion_label", S), ("opinion_modified", B), ("ias29_applied", B),
                  ("loss_flag", B), ("audit_lag_days", D), ("audit_fee", D), ("audit_fee_ccy", S), ("fee_basis", S),
                  ("fee_conversion_rule", S), ("audit_fee_usd", D), ("audit_fee_usd_fy_avg", D), ("audit_fee_usd_closing", D),
                  ("audit_fee_usd_real_2025", D), ("audit_fee_usd_closing_real_2025", D), ("total_assets_usd", D),
                  ("total_assets_status", S), ("extraction_confidence", S)],
    "fee_summary": [("question_id", S), ("fy", I), ("n_fees", I), ("total_fee_usd", D), ("total_fee_usd_real_2025", D),
                    ("median_fee_usd_real_2025", D), ("median_fee_per_usd1m_assets", D)],
    "drivers": [("row_id", I), ("question_id", S), ("model", S), ("feature", S), ("coef", D), ("ci_low", D), ("ci_high", D),
                ("p_value", D), ("ci_low_cluster", D), ("ci_high_cluster", D), ("p_value_cluster", D), ("vif", D), ("n", I),
                ("feature_label", S)],
    "switchers": [("ticker", S), ("auditor_fy2023", S), ("auditor_fy2025", S), ("fee_ccy_fy2023", S), ("fee_ccy_fy2025", S),
                  ("d_ln_fee", D), ("d_ln_fee_closing", D), ("treated", I), ("group", S)],
    "metrics": [("row_id", I), ("question_id", S), ("model", S), ("metric", S), ("value", D), ("baseline_value", D), ("beats_baseline", S)],
    "coverage": [("ticker", S), ("company", S), ("exchange", S), ("fy", I), ("panel_status", S), ("fy_end", T), ("auditor_firm", S),
                 ("extraction_confidence", S), ("status_label", S)],
    "dim_year": [("fy", I), ("fy_label", S)],
    "dim_issuer": [("ticker", S), ("company", S), ("exchange", S), ("listing_type", S), ("in_core_sample", B), ("panel_status", S),
                   ("first_listed_fy", I), ("status", S), ("as_of", T)],
}
SORT_BY = {("dim_year", "fy_label"): "fy"}
FORMATS = {T: "yyyy-mm-dd", D: "#,0.00", I: "0"}
COL_FORMATS = {("findings", "number"): "#,0.###", ("fee_summary", "median_fee_per_usd1m_assets"): "#,0"}
for _c in ("audit_fee", "audit_fee_usd", "audit_fee_usd_fy_avg", "audit_fee_usd_closing", "audit_fee_usd_real_2025",
           "audit_fee_usd_closing_real_2025", "total_assets_usd"):
    COL_FORMATS[("fee_panel", _c)] = "#,0"
for _c in ("total_fee_usd", "total_fee_usd_real_2025", "median_fee_usd_real_2025"):
    COL_FORMATS[("fee_summary", _c)] = "#,0"
for _c in ("coef", "ci_low", "ci_high", "ci_low_cluster", "ci_high_cluster", "p_value", "p_value_cluster", "d_ln_fee", "d_ln_fee_closing"):
    COL_FORMATS[("drivers", _c)] = COL_FORMATS[("switchers", _c)] = "0.0000"
CALC_TABLES = {  # disconnected selector tables (DAX)
    "conversion_basis": ([("basis", S), ("order", I)], 'DATATABLE ( "basis", STRING, "order", INTEGER, { { "By rule", 1 }, { "Closing rate", 2 } } )'),
}
SORT_BY[("conversion_basis", "basis")] = "order"
CALC_TABLES["tieout"] = ([("ord", I), ("kpi", S), ("expected", D), ("tolerance", D), ("source", S)],
    'DATATABLE ( "ord", INTEGER, "kpi", STRING, "expected", DOUBLE, "tolerance", DOUBLE, "source", STRING, { { 1, "Size elasticity", 0.647, 0.0005, "result_findings row 0" }, { 2, "R-squared, size only", 0.437, 0.0005, "result_findings row 1" }, { 3, "Big 4 premium %", 50.8, 0.05, "result_findings row 10" }, { 4, "Forced-switch DiD % (finding)", -41.1, 0.05, "result_findings row 11" }, { 5, "Forced-switch DiD % (recomputed from switchers)", -41.1, 0.05, "result_findings row 11" }, { 6, "Median change, same issuers FY2024 to FY2025 %", -10.8, 0.05, "result_findings row 15" }, { 7, "Fee per US$1m of assets FY2025 (recomputed)", 1843.66, 0.5, "result_fee_summary FY2025; findings row 14 = 1,844" }, { 8, "Total disclosed fees FY2025, real 2025 US$", 11844389.29, 1, "result_fee_summary FY2025" }, { 9, "Median fee FY2025, real 2025 US$", 162675.20, 1, "result_fee_summary FY2025" }, { 10, "Issuer-years with a fee", 189, 0, "fee_panel rows" }, { 11, "Issuer-years in scope", 245, 0, "mart.v_panel_coverage rows" }, { 12, "Delta (DLTA.ZW) FY2025 fee, US$", 580000, 0, "fee_panel; brief F14" }, { 13, "Benchmark median fee at US$100m of assets, FY2025, real 2025 US$", 171000, 1000, "Agent 4 pack, Section 3 (about 171k)" } } )')
SORT_BY[("tieout", "kpi")] = "ord"
COL_FORMATS[("tieout", "expected")] = "#,0.###"
COL_FORMATS[("tieout", "tolerance")] = "#,0.####"


def q(name):
    return name if name.replace("_", "").isalnum() else "'" + name.replace("'", "''") + "'"


def column_lines(name, c, t, calc=False):
    out = [f"\tcolumn {q(c)}", f"\t\tdataType: {t}"]
    if (name, c) in COL_FORMATS:
        out.append(f"\t\tformatString: {COL_FORMATS[(name, c)]}")
    elif t in FORMATS:
        out.append(f"\t\tformatString: {FORMATS[t]}")
    out.append(f"\t\tlineageTag: {lt('c' + name + c)}")
    out.append("\t\tsummarizeBy: none")
    if calc:
        out += ["\t\tisNameInferred", f"\t\tsourceColumn: [{c}]"]
    else:
        out.append(f"\t\tsourceColumn: {c}")
    if (name, c) in SORT_BY:
        out.append(f"\t\tsortByColumn: {SORT_BY[(name, c)]}")
    out += ["", "\t\tannotation SummarizationSetBy = User", ""]
    return out


def table_tmdl(name, cols):
    out = [f"table {q(name)}", f"\tlineageTag: {lt('t' + name)}", ""]
    for c, t in cols:
        out += column_lines(name, c, t)
    types = ", ".join('{"%s", %s}' % (c, MTYPE[t]) for c, t in cols)
    out += [f"\tpartition {q(name)} = m", "\t\tmode: import", "\t\tsource =",
            "\t\t\t\tlet",
            f'\t\t\t\t    Source = Csv.Document(File.Contents(DataFolder & "{name}.csv"),[Delimiter=",", Columns={len(cols)}, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
            '\t\t\t\t    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),',
            f'\t\t\t\t    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers",{{{types}}}, "en-US")',
            "\t\t\t\tin",
            '\t\t\t\t    #"Changed Type"', "",
            "\tannotation PBI_ResultType = Table", ""]
    return "\n".join(out)


def calc_table_tmdl(name, cols, dax):
    out = [f"table {q(name)}", f"\tlineageTag: {lt('t' + name)}", ""]
    for c, t in cols:
        out += column_lines(name, c, t, calc=True)
    out += [f"\tpartition {q(name)} = calculated", "\t\tmode: import", f"\t\tsource = {dax}", "", ""]
    return "\n".join(out)


def f_row(i):
    return f"CALCULATE ( SUM ( findings[number] ), findings[row_id] = {i} )"


USD, PCT, EL, CNT = "#,0", "+0.0;-0.0;0.0", "0.000", "#,0"
M3_FEATURES = '{"is_big4", "ias29_applied", "loss_flag", "opinion_modified"}'
SIZE_MODELS = ('{"M1 size only", "M2 size + year", "M2 R1 closing-rate fee", "M2 R2 USD/ZWG fees FY2023-25", '
               '"M2 R3 high confidence only", "M2 R4 audit-only fee labels", "M3 full"}')
MEASURES = [  # (name, folder, format, DAX, description)
    ("Size Elasticity", "Headline", EL, f_row(0), "Elasticity of the real fee to total assets, size + year model (result_findings row 0)"),
    ("R2 Size Only", "Headline", EL, f_row(1), "R-squared of ln fee on ln assets alone (result_findings row 1)"),
    ("IAS 29 Premium %", "Headline", PCT, f_row(6), "Fee premium when IAS 29 is applied, full model (row 6)"),
    ("Modified Opinion Premium %", "Headline", PCT, f_row(7), "Fee premium for a modified opinion, full model (row 7)"),
    ("Loss Year Premium %", "Headline", PCT, f_row(8), "Fee premium in a loss year, full model (row 8)"),
    ("Audit Lag Elasticity", "Headline", EL, f_row(9), "Elasticity of the fee to audit lag in days (row 9)"),
    ("Big 4 Premium %", "Headline", PCT, f_row(10), "Big 4 network fee premium, full model (row 10)"),
    ("Forced Switch DiD %", "Headline", PCT, f_row(11), "Fee growth of forced Deloitte/PwC switchers minus others, FY2023 to FY2025, rule-based USD (row 11)"),
    ("Forced Switch DiD ZWL Pairs %", "Headline", PCT, f_row(12), "Same DiD, issuers whose FY2023 fee was in ZWL (row 12)"),
    ("Axcentium Gap %", "Headline", PCT, f_row(13), "Axcentium-audited issuer-years vs the size + year model (row 13)"),
    ("Fee Per USD1m Assets FY2025 (finding)", "Headline", USD, f_row(14), "Median nominal fee per US$1m of total assets, FY2025 (row 14)"),
    ("Median Change Same Issuers %", "Headline", PCT, f_row(15), "Median change in the real fee, same 36 issuers, FY2024 to FY2025 (row 15)"),
    ("Selected Basis", "Fees", None, 'SELECTEDVALUE ( conversion_basis[basis], "By rule" )', "Conversion basis picked in the slicer"),
    ("Fees Real 2025 USD", "Fees", USD, 'IF ( [Selected Basis] = "Closing rate", SUM ( fee_panel[audit_fee_usd_closing_real_2025] ), SUM ( fee_panel[audit_fee_usd_real_2025] ) )',
     "Sum of fees in real 2025 USD on the selected conversion basis"),
    ("Fees Real 2025 USD (by rule)", "Fees", USD, "SUM ( fee_panel[audit_fee_usd_real_2025] )", "Sum of fees in real 2025 USD, rule-based conversion"),
    ("Fees USD (nominal)", "Fees", USD, "SUM ( fee_panel[audit_fee_usd] )", "Sum of fees in nominal USD, rule-based conversion"),
    ("Median Fee Real 2025 USD", "Fees", USD, "MEDIAN ( fee_panel[audit_fee_usd_real_2025] )", "Median fee, real 2025 USD, rule-based conversion"),
    ("Assets USD (size-checked)", "Fees", USD, 'CALCULATE ( SUM ( fee_panel[total_assets_usd] ), fee_panel[total_assets_status] = "ok" )',
     "Total assets in nominal USD, only rows that passed the size check"),
    ("Issuers With Fee", "Fees", CNT, "DISTINCTCOUNT ( fee_panel[ticker] )", "Issuers with a fee in the panel"),
    ("Total Fees Real 2025 USD (summary)", "Fees", USD, "SUM ( fee_summary[total_fee_usd_real_2025] )", "Total fees by year from result_fee_summary"),
    ("Median Fee Real 2025 USD (summary)", "Fees", USD, "SUM ( fee_summary[median_fee_usd_real_2025] )", "Median fee by year from result_fee_summary"),
    ("Fee Per USD1m Assets (summary)", "Fees", USD, "SUM ( fee_summary[median_fee_per_usd1m_assets] )", "Median nominal fee per US$1m of assets by year (result_fee_summary)"),
    ("Issuers (summary)", "Fees", CNT, "SUM ( fee_summary[n_fees] )", "Issuers with a fee by year (result_fee_summary)"),
    ("Coefficient", "Drivers", "0.0000", "SUM ( drivers[coef] )", "Model coefficient in log points (result_drivers)"),
    ("Premium %", "Drivers", PCT, "VAR b = [Coefficient] RETURN IF ( ISBLANK ( b ), BLANK (), ( EXP ( b ) - 1 ) * 100 )", "Coefficient of a 0/1 factor as a % premium"),
    ("Premium CI Low %", "Drivers", PCT, "VAR b = SUM ( drivers[ci_low_cluster] ) RETURN IF ( ISBLANK ( b ), BLANK (), ( EXP ( b ) - 1 ) * 100 )", "Lower 95% issuer-clustered bound as %"),
    ("Premium CI High %", "Drivers", PCT, "VAR b = SUM ( drivers[ci_high_cluster] ) RETURN IF ( ISBLANK ( b ), BLANK (), ( EXP ( b ) - 1 ) * 100 )", "Upper 95% issuer-clustered bound as %"),
    ("p-value (clustered)", "Drivers", "0.000", "SUM ( drivers[p_value_cluster] )", "Issuer-clustered p-value"),
    ("CI Low % (M3)", "Drivers", PCT, f'CALCULATE ( [Premium CI Low %], drivers[model] = "M3 full", KEEPFILTERS ( drivers[feature] IN {M3_FEATURES} ) )', "Lower bound, full model"),
    ("CI High % (M3)", "Drivers", PCT, f'CALCULATE ( [Premium CI High %], drivers[model] = "M3 full", KEEPFILTERS ( drivers[feature] IN {M3_FEATURES} ) )', "Upper bound, full model"),
    ("p-value (M3)", "Drivers", "0.000", f'CALCULATE ( [p-value (clustered)], drivers[model] = "M3 full", KEEPFILTERS ( drivers[feature] IN {M3_FEATURES} ) )', "Clustered p-value, full model"),
    ("Benchmark Fee 100m FY2025", "Drivers", "#,0",
     'VAR a = CALCULATE ( SUM ( drivers[coef] ), drivers[model] = "M2 size + year", drivers[feature] = "const" ) '
     'VAR b = CALCULATE ( SUM ( drivers[coef] ), drivers[model] = "M2 size + year", drivers[feature] = "ln_assets" ) '
     'VAR e = CALCULATE ( SUM ( drivers[coef] ), drivers[model] = "M2 size + year", drivers[feature] = "fy2025" ) '
     'RETURN EXP ( a + b * LN ( 100000000 ) + e )', "Median fee (real 2025 US$) the size + year model gives at US$100m of assets in FY2025"),
    ("Premium % (M3 chart)", "Drivers", PCT, f'CALCULATE ( [Premium %], drivers[model] = "M3 full", KEEPFILTERS ( drivers[feature] IN {M3_FEATURES} ) )',
     "Premiums of the full model for the four 0/1 factors"),
    ("Size Elasticity by Model", "Drivers", EL, f'CALCULATE ( [Coefficient], drivers[feature] = "ln_assets", KEEPFILTERS ( drivers[model] IN {SIZE_MODELS} ) )',
     "Size coefficient in each model (robustness)"),
    ("Elasticity CI Low", "Drivers", EL, f'CALCULATE ( SUM ( drivers[ci_low_cluster] ), drivers[feature] = "ln_assets", KEEPFILTERS ( drivers[model] IN {SIZE_MODELS} ) )', "Lower clustered bound of the size coefficient"),
    ("Elasticity CI High", "Drivers", EL, f'CALCULATE ( SUM ( drivers[ci_high_cluster] ), drivers[feature] = "ln_assets", KEEPFILTERS ( drivers[model] IN {SIZE_MODELS} ) )', "Upper clustered bound of the size coefficient"),
    ("Mean Change ln Fee", "Switch", "0.0000", 'IF ( [Selected Basis] = "Closing rate", AVERAGE ( switchers[d_ln_fee_closing] ), AVERAGE ( switchers[d_ln_fee] ) )',
     "Average change in ln fee FY2023 to FY2025 on the selected basis"),
    ("Mean Fee Change %", "Switch", PCT, "( EXP ( [Mean Change ln Fee] ) - 1 ) * 100", "Average change as a %"),
    ("Switchers", "Switch", CNT, "COUNTROWS ( switchers )", "Issuers in the comparison"),
    ("Issuer-Years In Scope", "Coverage", CNT, "COUNTROWS ( coverage )", "All issuer-years of the 49 core issuers"),
    ("Issuer-Years With Fee", "Coverage", CNT, 'CALCULATE ( COUNTROWS ( coverage ), coverage[status_label] = "Fee in panel" )', "Issuer-years with a usable fee"),
    ("Disclosure Coverage %", "Coverage", "0.0%", "DIVIDE ( [Issuer-Years With Fee], [Issuer-Years In Scope] )", "Share of issuer-years with a usable fee"),
    ("Tie-out Total Fees FY2025", "Tie-out", USD, "CALCULATE ( [Fees Real 2025 USD (by rule)], dim_year[fy] = 2025 )", "Expected 11,844,389 (result_fee_summary FY2025)"),
    ("Tie-out Median Fee FY2025", "Tie-out", USD, "CALCULATE ( [Median Fee Real 2025 USD], dim_year[fy] = 2025 )", "Expected 162,675 (result_fee_summary FY2025)"),
    ("Tie-out Fee Per USD1m FY2025", "Tie-out", USD,
     'CALCULATE ( MEDIANX ( FILTER ( fee_panel, fee_panel[total_assets_status] = "ok" ), DIVIDE ( fee_panel[audit_fee_usd], fee_panel[total_assets_usd] / 1000000 ) ), dim_year[fy] = 2025 )',
     "Expected 1,844 (result_findings row 14)"),
    ("Tie-out Panel Rows", "Tie-out", CNT, "COUNTROWS ( fee_panel )", "Expected 189"),
    ("Tie-out DLTA FY2025 Fee USD", "Tie-out", USD, 'CALCULATE ( SUM ( fee_panel[audit_fee_usd] ), fee_panel[ticker] = "DLTA.ZW", fee_panel[fy] = 2025 )', "Expected 580,000 (brief F14)"),
    ("Tie-out DiD % (from switchers)", "Tie-out", PCT,
     "VAR t = CALCULATE ( AVERAGE ( switchers[d_ln_fee] ), switchers[treated] = 1 ) VAR c = CALCULATE ( AVERAGE ( switchers[d_ln_fee] ), switchers[treated] = 0 ) RETURN ( EXP ( t - c ) - 1 ) * 100",
     "Expected -41.1 (result_findings row 11)"),
    ("Tie-out Shown", "Tie-out", "#,0.###",
     'VAR k = SELECTEDVALUE ( tieout[ord] ) RETURN SWITCH ( k, 1, [Size Elasticity], 2, [R2 Size Only], 3, [Big 4 Premium %], 4, [Forced Switch DiD %], '
     '5, [Tie-out DiD % (from switchers)], 6, [Median Change Same Issuers %], 7, [Tie-out Fee Per USD1m FY2025], 8, [Tie-out Total Fees FY2025], '
     '9, [Tie-out Median Fee FY2025], 10, [Tie-out Panel Rows], 11, [Issuer-Years In Scope], 12, [Tie-out DLTA FY2025 Fee USD], 13, [Benchmark Fee 100m FY2025] )',
     "The value this report computes for each tie-out row"),
    ("Tie-out Expected", "Tie-out", "#,0.###", "SUM ( tieout[expected] )", "Expected value from Agent 4's result tables"),
    ("Tie-out Difference", "Tie-out", "#,0.####", "IF ( ISBLANK ( [Tie-out Shown] ), BLANK (), [Tie-out Shown] - [Tie-out Expected] )", "Shown minus expected"),
    ("Tie-out Result", "Tie-out", None,
     'IF ( ISBLANK ( [Tie-out Shown] ), BLANK (), IF ( ABS ( [Tie-out Difference] ) <= SUM ( tieout[tolerance] ), "Match", "Check" ) )',
     "Match when the difference is within rounding"),
    ("Tie-out Matches", "Tie-out", "0", 'COUNTROWS ( FILTER ( VALUES ( tieout[ord] ), [Tie-out Result] = "Match" ) )', "Rows that match"),
    ("Tie-out Checks", "Tie-out", "0", "COUNTROWS ( tieout )", "Rows in the tie-out"),
]


def measures_tmdl():
    out = ["table _Measures", f"\tlineageTag: {lt('t_Measures')}", ""]
    for n, folder, fmt, dax, desc in MEASURES:
        out.append(f"\t/// {desc}")
        out.append(f"\tmeasure {q(n)} = {dax}")
        if fmt:
            out.append(f"\t\tformatString: {fmt}")
        out.append(f"\t\tdisplayFolder: {folder}")
        out.append(f"\t\tlineageTag: {lt('m' + n)}")
        out.append("")
    out += ["\tcolumn Value", "\t\tdataType: int64", "\t\tisHidden", "\t\tformatString: 0", f"\t\tlineageTag: {lt('c_MeasuresValue')}",
            "\t\tsummarizeBy: none", "\t\tisNameInferred", "\t\tsourceColumn: [Value]", "",
            "\t\tannotation SummarizationSetBy = User", "",
            "\tpartition _Measures = calculated", "\t\tmode: import", "\t\tsource = ROW ( \"Value\", 0 )", "",
            "\tannotation PBI_Id = " + vid("measures"), ""]
    return "\n".join(out)


RELS = [("fee_panel", "fy", "dim_year", "fy"), ("fee_summary", "fy", "dim_year", "fy"), ("coverage", "fy", "dim_year", "fy"),
        ("fee_panel", "ticker", "dim_issuer", "ticker"), ("coverage", "ticker", "dim_issuer", "ticker"),
        ("switchers", "ticker", "dim_issuer", "ticker")]

write(os.path.join(SM, "database.tmdl"), "database\n\tcompatibilityLevel: 1606\n\n")
order = list(TABLES) + list(CALC_TABLES) + ["_Measures"]
write(os.path.join(SM, "model.tmdl"), "\n".join([
    "model Model", "\tculture: en-US", "\tdefaultPowerBIDataSourceVersion: powerBI_V3", "\tsourceQueryCulture: en-US",
    "\tvalueFilterBehavior: independent", "\tdataAccessOptions", "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "",
    "annotation __PBI_TimeIntelligenceEnabled = 0", "",
    "annotation PBI_ProTooling = [\"DevMode\"]", "",
    "annotation PBI_QueryOrder = " + json.dumps(["DataFolder"] + list(TABLES)), "",
    *[f"ref table {q(t)}" for t in order], "",
    "ref cultureInfo en-US", "", ""]))
write(os.path.join(SM, "cultures", "en-US.tmdl"), "cultureInfo en-US\n\n")
write(os.path.join(SM, "expressions.tmdl"), "\n".join([
    f'expression DataFolder = "{DATA}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
    f"\tlineageTag: {lt('eDataFolder')}", "", "\tannotation PBI_ResultType = Text", "", ""]))
for t, cols in TABLES.items():
    write(os.path.join(SM, "tables", f"{t}.tmdl"), table_tmdl(t, cols))
for t, (cols, dax) in CALC_TABLES.items():
    write(os.path.join(SM, "tables", f"{t}.tmdl"), calc_table_tmdl(t, cols, dax))
write(os.path.join(SM, "tables", "_Measures.tmdl"), measures_tmdl())
write(os.path.join(SM, "relationships.tmdl"), "\n".join(
    sum([[f"relationship {lt('r' + a + b + c + d)}", f"\tfromColumn: {a}.{b}", f"\ttoColumn: {c}.{d}", ""] for a, b, c, d in RELS], [])) + "\n")

# ---------------------------------------------------------------- report
VC = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.4.0/schema.json"


def col(t, c, active=False, name=None):
    p = {"field": {"Column": {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}}, "queryRef": f"{t}.{c}", "nativeQueryRef": c}
    if active:
        p["active"] = True
    if name:
        p["displayName"] = name
    return p


def mea(m, t="_Measures", name=None):
    p = {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": t}}, "Property": m}}, "queryRef": f"{t}.{m}", "nativeQueryRef": m}
    if name:
        p["displayName"] = name
    return p


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def title(text, show=True):
    return {"title": [{"properties": {"show": lit("true" if show else "false"), "text": lit("'" + text.replace("'", "''") + "'")}}],
            "subTitle": [{"properties": {"show": lit("false")}}]}


CARD_OBJ = {"categoryLabels": [{"properties": {"show": lit("false")}}], "labels": [{"properties": {"labelDisplayUnits": lit("1D")}}]}
DROPDOWN = {"data": [{"properties": {"mode": lit("'Dropdown'")}}], "header": [{"properties": {"show": lit("false")}}]}
LOG_AXES = {"categoryAxis": [{"properties": {"logAxisScale": lit("true")}}], "valueAxis": [{"properties": {"logAxisScale": lit("true")}}]}
ACCENT, ACCENT2, GREY, GREY_L = "#1F6FB2", "#D9822B", "#8C8C8C", "#C9C9C9"


def colors(entity, prop, mapping):
    """dataPoint fills, one per category or series value"""
    return {"dataPoint": [{"properties": {"fill": {"solid": {"color": lit("'" + c + "'")}}},
                           "selector": {"data": [{"scopeId": {"Comparison": {"ComparisonKind": 0,
                               "Left": {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}},
                               "Right": {"Literal": {"Value": "'" + v.replace("'", "''") + "'"}}}}}]}} for v, c in mapping.items()]}


def merge(*objs):
    out = {}
    for o in objs:
        for k, v in o.items():
            out.setdefault(k, []).extend(v)
    return out
LABELS = {"labels": [{"properties": {"show": lit("true")}}]}
NO_TOTALS = {"total": [{"properties": {"totals": lit("false")}}]}
SINGLE = {"selection": [{"properties": {"singleSelect": lit("true")}}]}


def visual(page, key, vtype, x, y, w, h, roles=None, ttl=None, sort=None, objects=None, z=0):
    v = {"visualType": vtype, "drillFilterOtherVisuals": True}
    if roles:
        v["query"] = {"queryState": {r: {"projections": p} for r, p in roles.items()}}
        if sort:
            v["query"]["sortDefinition"] = {"sort": [{"field": sort[0]["field"], "direction": sort[1]}], "isDefaultSort": True}
    if objects:
        v["objects"] = objects
    if ttl is not None:
        v["visualContainerObjects"] = title(ttl)
    name = vid(page + key)
    obj = {"$schema": VC, "name": name, "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z}, "visual": v}
    wjson(os.path.join(RP, "pages", page, "visuals", name, "visual.json"), obj)


def textbox(page, key, text, x, y, w, h, size="16pt", bold=True, z=0):
    style = {"fontSize": size}
    if bold:
        style["fontWeight"] = "bold"
    visual(page, key, "textbox", x, y, w, h, objects={"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": text, "textStyle": style}]}]}}]}, z=z)


PAGES = [(vid("af-p1"), "Summary"), (vid("af-p2"), "Size"), (vid("af-p3"), "Market"), (vid("af-p4"), "Burden and risk"),
         (vid("af-p5"), "Auditor switch"), (vid("af-p6"), "Issuer explorer"), (vid("af-p7"), "Coverage and tie-out")]
for pid, pname in PAGES:
    wjson(os.path.join(RP, "pages", pid, "page.json"), {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
        "name": pid, "displayName": pname, "displayOption": "FitToPage", "height": 720, "width": 1280})
wjson(os.path.join(RP, "pages", "pages.json"), {
    "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
    "pageOrder": [p for p, _ in PAGES], "activePageName": PAGES[0][0]})

FOOT = "Data as of 2026-11-19. Amounts in US$; real = 2025 US$ (US CPI)."


def foot(p, src):
    textbox(p, "f", f"Source: {src}. {FOOT}", 20, 686, 1240, 28, size="9pt", bold=False, z=30)


# Page 1 Summary
p = PAGES[0][0]
textbox(p, "t", "Size drives ZSE/VFEX audit fees (elasticity 0.647); burden and risk premiums are not measurable", 20, 10, 1240, 50)
cards = [("Size Elasticity", "Size elasticity (BQ1)"), ("R2 Size Only", "R-squared, size alone (BQ1)"),
         ("Big 4 Premium %", "Big 4 premium % (p = 0.064)"), ("Forced Switch DiD %", "Forced-switch DiD % (suggestive)"),
         ("Fee Per USD1m Assets FY2025 (finding)", "Fee per US$1m assets, FY2025"),
         ("Tie-out Total Fees FY2025", "Fees FY2025, real 2025 US$"),
         ("Median Change Same Issuers %", "Median change, same issuers %"),
         ("Disclosure Coverage %", "Issuer-years with a fee %")]
for i, (m, t) in enumerate(cards):
    visual(p, "c" + str(i), "card", 20 + (i % 4) * 312, 64 + (i // 4) * 138, 300, 130, {"Values": [mea(m)]}, ttl=t, objects=CARD_OBJ, z=i + 1)
visual(p, "tbl", "tableEx", 20, 346, 1240, 334, {"Values": [col("findings", "row_id", name="Row"), col("findings", "question_id", name="Question"),
       col("findings", "finding", name="Finding"), col("findings", "number", name="Value"), col("findings", "unit", name="Unit"),
       col("findings", "confidence", name="Confidence")]}, ttl="All findings (result_findings.csv)",
       sort=(col("findings", "row_id"), "Ascending"), objects=NO_TOTALS, z=20)
foot(p, "result_findings.csv, result_fee_summary.csv, mart.v_panel_coverage")

# Page 2 Size
p = PAGES[1][0]
GROUP_COLORS = {"Big 4": ACCENT, "Axcentium": ACCENT2, "Other firm": GREY, "Not identified": GREY_L}
textbox(p, "t", "Bigger companies pay more, but less per dollar of assets: twice the assets, about 57% more fee", 20, 10, 1240, 44)
visual(p, "sc", "scatterChart", 20, 60, 780, 620, {"Category": [col("fee_panel", "ticker"), col("fee_panel", "fy")], "Series": [col("fee_panel", "auditor_group", name="Auditor")],
       "X": [mea("Assets USD (size-checked)", name="Total assets, US$ (log)")], "Y": [mea("Fees Real 2025 USD (by rule)", name="Audit fee, real 2025 US$ (log)")]},
       ttl="Audit fee (real 2025 US$) vs total assets (US$), log scales; one dot per issuer-year",
       objects=merge(LOG_AXES, colors("fee_panel", "auditor_group", GROUP_COLORS)), z=1)
visual(p, "sy", "slicer", 820, 60, 200, 90, {"Values": [col("dim_year", "fy_label", name="Fiscal year")]}, ttl="Fiscal year", objects=DROPDOWN, z=2)
visual(p, "bm", "card", 1030, 60, 230, 90, {"Values": [mea("Benchmark Fee 100m FY2025")]}, ttl="Model fee at US$100m, FY2025",
       objects=CARD_OBJ, z=3)
visual(p, "rb", "clusteredBarChart", 820, 160, 440, 290, {"Category": [col("drivers", "model", True, name="Model")], "Y": [mea("Size Elasticity by Model", name="Size elasticity")]},
       ttl="Size elasticity in every model is well below 1 (axis ends at 1 = proportional)",
       objects=merge(LABELS, {"valueAxis": [{"properties": {"start": lit("0D"), "end": lit("1D")}}]},
                     colors("drivers", "model", {"M2 size + year": ACCENT, "M1 size only": GREY, "M2 R1 closing-rate fee": GREY,
                                                  "M2 R2 USD/ZWG fees FY2023-25": GREY, "M2 R3 high confidence only": GREY,
                                                  "M2 R4 audit-only fee labels": GREY, "M3 full": GREY})), z=4)
visual(p, "rt", "tableEx", 820, 460, 440, 220, {"Values": [col("drivers", "model", name="Model"), mea("Size Elasticity by Model", name="Elasticity"),
       mea("Elasticity CI Low", name="95% CI low"), mea("Elasticity CI High", name="95% CI high")]},
       ttl="Size elasticity with 95% issuer-clustered interval", objects=NO_TOTALS, z=5)
foot(p, "mart.v_audit_fee_usd (fee_panel), result_drivers.csv")

# Page 3 Market
p = PAGES[2][0]
FY_COLORS = {"FY2021": GREY_L, "FY2022": GREY_L, "FY2023": GREY_L, "FY2024": GREY_L, "FY2025": ACCENT}
LABELS_NONE = {"labels": [{"properties": {"show": lit("true"), "labelDisplayUnits": lit("1D")}}]}
textbox(p, "t", "The median fee per US$1m of assets fell from US$2,936 (FY2021) to US$1,844 (FY2025)", 20, 10, 1240, 44)
visual(p, "pm", "clusteredColumnChart", 20, 60, 610, 350, {"Category": [col("dim_year", "fy_label", True, name="Fiscal year")],
       "Y": [mea("Fee Per USD1m Assets (summary)", name="Median fee per US$1m of assets")]},
       ttl="Median fee per US$1m of total assets (nominal US$)", sort=(col("dim_year", "fy_label"), "Ascending"),
       objects=merge(LABELS_NONE, colors("dim_year", "fy_label", FY_COLORS)), z=1)
visual(p, "tf", "clusteredColumnChart", 650, 60, 610, 350, {"Category": [col("dim_year", "fy_label", True, name="Fiscal year")],
       "Y": [mea("Total Fees Real 2025 USD (summary)", name="Total disclosed fees, real 2025 US$")]},
       ttl="Total disclosed fees (real 2025 US$); the issuer set differs by year", sort=(col("dim_year", "fy_label"), "Ascending"),
       objects=merge(LABELS, colors("dim_year", "fy_label", FY_COLORS)), z=2)
visual(p, "ts", "tableEx", 20, 420, 1240, 260, {"Values": [col("dim_year", "fy_label", name="Fiscal year"), mea("Issuers (summary)", name="Issuers with a fee"),
       mea("Total Fees Real 2025 USD (summary)", name="Total fees, real 2025 US$"), mea("Median Fee Real 2025 USD (summary)", name="Median fee, real 2025 US$"),
       mea("Fee Per USD1m Assets (summary)", name="Median fee per US$1m assets (nominal)")]}, ttl="By fiscal year (result_fee_summary.csv)",
       sort=(col("dim_year", "fy_label"), "Ascending"), objects=NO_TOTALS, z=3)
foot(p, "result_fee_summary.csv. FY2021-FY2023 converted at official ZWL rates; not a like-for-like trend")

# Page 4 Burden and risk
p = PAGES[3][0]
textbox(p, "t", "Only the Big 4 premium comes close to significance; IAS 29, opinion and loss premiums cannot be measured", 20, 10, 1240, 44)
visual(p, "pr", "clusteredBarChart", 20, 60, 760, 380, {"Category": [col("drivers", "feature_label", True, name="Factor")], "Y": [mea("Premium % (M3 chart)", name="Fee premium %")]},
       ttl="Fee premium (%), holding size, year and the other factors constant; 95% intervals in the table", sort=(mea("Premium % (M3 chart)"), "Descending"),
       objects=merge(LABELS, colors("drivers", "feature_label", {"Big 4 auditor": ACCENT, "IAS 29 applied": GREY, "Loss year": GREY, "Modified opinion": GREY})), z=1)
visual(p, "pt", "tableEx", 20, 450, 760, 230, {"Values": [col("drivers", "feature_label", name="Factor"), mea("Premium % (M3 chart)", name="Premium %"),
       mea("CI Low % (M3)", name="95% CI low %"), mea("CI High % (M3)", name="95% CI high %"), mea("p-value (M3)", name="p-value")]},
       ttl="Full model (M3), 111 issuer-years, issuer-clustered 95% interval", sort=(mea("Premium % (M3 chart)"), "Descending"), objects=NO_TOTALS, z=2)
for i, (m, t) in enumerate([("Big 4 Premium %", "Big 4 premium (%; p = 0.064)"), ("IAS 29 Premium %", "IAS 29 applied (%; p = 0.23)"),
                            ("Audit Lag Elasticity", "Audit-lag elasticity (95% CI -0.11 to 0.49)")]):
    visual(p, "k" + str(i), "card", 800, 60 + i * 140, 460, 130, {"Values": [mea(m)]}, ttl=t, objects=CARD_OBJ, z=3 + i)
textbox(p, "n", "Every interval includes zero: once size, year and auditor type are held constant, no reporting-burden or risk premium can be measured. "
        "These are associations, not causes.", 800, 490, 460, 120, size="11pt", bold=False, z=6)
foot(p, "result_drivers.csv, result_findings.csv rows 6-10")

# Page 5 Auditor switch
p = PAGES[4][0]
textbox(p, "t", "Clients forced off Deloitte and PwC saw fees grow 41% less than others (suggestive: 8 issuers, p = 0.08)", 20, 10, 1240, 44)
visual(p, "sw", "clusteredColumnChart", 20, 60, 760, 400, {"Category": [col("switchers", "group", True, name="Group")], "Y": [mea("Mean Fee Change %", name="Average fee change %")]},
       ttl="Average fee change FY2023 to FY2025 (%), on the conversion basis picked at right",
       objects=merge(LABELS, colors("switchers", "group", {"Forced to switch (Deloitte/PwC in FY2023)": ACCENT, "Other auditors": GREY})), z=1)
visual(p, "sb", "slicer", 800, 60, 460, 80, {"Values": [col("conversion_basis", "basis", name="Conversion basis")]}, ttl="Conversion basis (blank = by rule)",
       objects=merge(SINGLE, DROPDOWN), z=2)
for i, (m, t) in enumerate([("Forced Switch DiD %", "DiD, rule-based USD (%; closing rate: -24%, p = 0.34)"), ("Forced Switch DiD ZWL Pairs %", "DiD, ZWL-start pairs (%)"),
                            ("Axcentium Gap %", "Axcentium years vs model (%; n = 6)")]):
    visual(p, "k" + str(i), "card", 800, 150 + i * 104, 460, 96, {"Values": [mea(m)]}, ttl=t, objects=CARD_OBJ, z=3 + i)
visual(p, "st", "tableEx", 20, 470, 1240, 210, {"Values": [col("switchers", "ticker", name="Ticker"), col("switchers", "group", name="Group"),
       col("switchers", "auditor_fy2023", name="Auditor FY2023"), col("switchers", "auditor_fy2025", name="Auditor FY2025"),
       col("switchers", "fee_ccy_fy2023", name="Fee currency FY2023"), col("switchers", "fee_ccy_fy2025", name="Fee currency FY2025"),
       col("switchers", "d_ln_fee", name="Change in ln fee (by rule)"), col("switchers", "d_ln_fee_closing", name="Change in ln fee (closing rate)")]},
       ttl="Issuers in the comparison (result_switchers.csv)", sort=(col("switchers", "group"), "Ascending"), objects=NO_TOTALS, z=6)
foot(p, "result_switchers.csv, result_drivers.csv, result_findings.csv rows 11-13")

# Page 6 Issuer explorer
p = PAGES[5][0]
textbox(p, "t", "Issuer explorer: each fee as disclosed, in US$ and in real 2025 US$", 20, 10, 1240, 44)
visual(p, "sy", "slicer", 20, 60, 300, 80, {"Values": [col("dim_year", "fy_label", name="Fiscal year")]}, ttl="Fiscal year", objects=DROPDOWN, z=1)
visual(p, "se", "slicer", 340, 60, 300, 80, {"Values": [col("dim_issuer", "exchange", name="Exchange")]}, ttl="Exchange", objects=DROPDOWN, z=2)
visual(p, "sg", "slicer", 660, 60, 300, 80, {"Values": [col("fee_panel", "auditor_group", name="Auditor group")]}, ttl="Auditor group", objects=DROPDOWN, z=3)
visual(p, "et", "tableEx", 20, 150, 1240, 530, {"Values": [col("fee_panel", "company", name="Company"), col("fee_panel", "fy", name="FY"),
       col("fee_panel", "exchange", name="Exchange"), col("fee_panel", "auditor_label", name="Auditor"), col("fee_panel", "opinion_label", name="Opinion"),
       col("fee_panel", "audit_fee", name="Fee as disclosed"), col("fee_panel", "audit_fee_ccy", name="Currency"),
       col("fee_panel", "fee_conversion_rule", name="Conversion"), col("fee_panel", "audit_fee_usd", name="Fee, US$"),
       col("fee_panel", "audit_fee_usd_real_2025", name="Fee, real 2025 US$"), col("fee_panel", "total_assets_usd", name="Total assets, US$"),
       col("fee_panel", "extraction_confidence", name="Confidence")]},
       ttl="Fees by issuer-year (mart.v_audit_fee_usd), largest real fee first", sort=(col("fee_panel", "audit_fee_usd_real_2025"), "Descending"),
       objects=NO_TOTALS, z=4)
foot(p, "mart.v_audit_fee_usd (fee_panel)")

# Page 7 Coverage and tie-out
p = PAGES[6][0]
COV_COLORS = {"Fee in panel": ACCENT, "Fee not disclosed": ACCENT2, "Report not found": GREY, "No report published": "#A9A9A9",
              "Excluded": GREY_L, "Before listing": "#E2E2E2"}
textbox(p, "t", "189 of 245 issuer-years have a usable fee; the report ties out to Agent 4 on every check", 20, 10, 1240, 44)
visual(p, "cv", "columnChart", 20, 60, 760, 300, {"Category": [col("dim_year", "fy_label", True, name="Fiscal year")], "Series": [col("coverage", "status_label", name="Status")],
       "Y": [mea("Issuer-Years In Scope", name="Issuer-years")]}, ttl="Issuer-years by fee status", sort=(col("dim_year", "fy_label"), "Ascending"),
       objects=colors("coverage", "status_label", COV_COLORS), z=1)
for i, (key, m, t) in enumerate([("k0", "Issuer-Years With Fee", "Issuer-years with a fee"), ("k1", "Issuer-Years In Scope", "Issuer-years in scope"),
                                 ("k2", "Disclosure Coverage %", "Coverage"), ("km", "Tie-out Matches", "Tie-out rows that match (of 13)")]):
    visual(p, key, "card", 800 + (i % 2) * 234, 60 + (i // 2) * 116, 226, 108, {"Values": [mea(m)]}, ttl=t, objects=CARD_OBJ, z=2 + i)
textbox(p, "kc", "Expected values come from Agent 4's result tables. A row reads Match when Power BI's value is within rounding of it.",
        800, 296, 460, 64, size="10pt", bold=False, z=6)
visual(p, "to", "tableEx", 20, 370, 1240, 310, {"Values": [col("tieout", "kpi", name="KPI"), mea("Tie-out Expected", name="Expected (Agent 4)"),
       mea("Tie-out Shown", name="Shown in Power BI"), mea("Tie-out Difference", name="Difference"), mea("Tie-out Result", name="Result"),
       col("tieout", "source", name="Source")]}, ttl="Tie-out against Agent 4's result tables", sort=(col("tieout", "kpi"), "Ascending"),
       objects=NO_TOTALS, z=7)
foot(p, "mart.v_panel_coverage (coverage), result tables")
print("ok", OUT)
