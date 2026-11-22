"""Generate the UMFDOP audit-fees Tableau workbook (.twb) and its Hyper extracts over the bi_data CSVs.

Run: python3 twb_gen_audit_fees.py <out.twb> <device_csv_dir> <device_tableau_dir> <local_csv_dir> <local_hyper_out_dir>
     (device paths with forward slashes, e.g. C:/path/to/audit-fees/data)
Needs: pip install tableauhyperapi
Tableau Public 2026.3 refuses live text connections ("Workbooks saved to Tableau Public must use extracts",
error 3C242D89), so every datasource keeps its text connection (for refresh) and carries an <extract> that points
to <device_tableau_dir>/<datasource>.hyper, built here with the Hyper API (schema Extract, table Extract).
Adapted from twb_gen.py (ZiG returns). Worksheets S1-S8, tie-out sheets T1-T5, the dashboard and the 6-point story (Agent 5 pack, Section 3).
"""
import csv
import datetime as _dt
import os
import sys
from xml.sax.saxutils import escape, quoteattr

OUT, DIR, TDIR, LOCAL_CSV, LOCAL_HYPER = sys.argv[1:6]

TYPES = {"s": ("string", "dimension", "nominal"), "d": ("real", "measure", "quantitative"),
         "i": ("integer", "measure", "quantitative"), "y": ("integer", "dimension", "ordinal"),
         "t": ("date", "dimension", "ordinal"), "b": ("boolean", "dimension", "nominal")}
DS = {
    "findings": [("row_id", "y"), ("question_id", "s"), ("finding", "s"), ("number", "d"), ("unit", "s"), ("confidence", "s"), ("limits", "s")],
    "fee_panel": [("ticker", "s"), ("company", "s"), ("exchange", "s"), ("fy", "y"), ("fy_end", "t"), ("auditor_label", "s"),
                  ("auditor_group", "s"), ("auditor_network", "s"), ("is_big4", "b"), ("opinion_label", "s"), ("opinion_modified", "b"),
                  ("ias29_applied", "b"), ("loss_flag", "b"), ("audit_lag_days", "d"), ("audit_fee", "d"), ("audit_fee_ccy", "s"),
                  ("fee_basis", "s"), ("fee_conversion_rule", "s"), ("audit_fee_usd", "d"), ("audit_fee_usd_fy_avg", "d"),
                  ("audit_fee_usd_closing", "d"), ("audit_fee_usd_real_2025", "d"), ("audit_fee_usd_closing_real_2025", "d"),
                  ("total_assets_usd", "d"), ("total_assets_status", "s"), ("extraction_confidence", "s")],
    "fee_summary": [("question_id", "s"), ("fy", "y"), ("n_fees", "i"), ("total_fee_usd", "d"), ("total_fee_usd_real_2025", "d"),
                    ("median_fee_usd_real_2025", "d"), ("median_fee_per_usd1m_assets", "d")],
    "drivers": [("row_id", "y"), ("question_id", "s"), ("model", "s"), ("feature", "s"), ("coef", "d"), ("ci_low", "d"), ("ci_high", "d"),
                ("p_value", "d"), ("ci_low_cluster", "d"), ("ci_high_cluster", "d"), ("p_value_cluster", "d"), ("vif", "d"), ("n", "i"),
                ("feature_label", "s")],
    "switchers": [("ticker", "s"), ("auditor_fy2023", "s"), ("auditor_fy2025", "s"), ("fee_ccy_fy2023", "s"), ("fee_ccy_fy2025", "s"),
                  ("d_ln_fee", "d"), ("d_ln_fee_closing", "d"), ("treated", "y"), ("group", "s")],
    "coverage": [("ticker", "s"), ("company", "s"), ("exchange", "s"), ("fy", "y"), ("panel_status", "s"), ("fy_end", "t"),
                 ("auditor_firm", "s"), ("extraction_confidence", "s"), ("status_label", "s")],
}
CALCS = {  # datasource -> [(internal name, caption, datatype, role, type, formula)]
    "drivers": [("Calculation_premium_pct", "Premium %", "real", "measure", "quantitative", "(EXP([coef]) - 1) * 100"),
                ("Calculation_ci_low_pct", "CI low % (clustered)", "real", "measure", "quantitative", "(EXP([ci_low_cluster]) - 1) * 100"),
                ("Calculation_ci_high_pct", "CI high % (clustered)", "real", "measure", "quantitative", "(EXP([ci_high_cluster]) - 1) * 100")],
    "switchers": [("Calculation_change_rule", "Mean fee change % (by rule)", "real", "measure", "quantitative", "(EXP(AVG([d_ln_fee])) - 1) * 100"),
                  ("Calculation_change_closing", "Mean fee change % (closing rate)", "real", "measure", "quantitative",
                   "(EXP(AVG([d_ln_fee_closing])) - 1) * 100")],
    "fee_panel": [("Calculation_fee_per_1m", "Fee per US$1m assets (nominal)", "real", "measure", "quantitative",
                   'IF [total_assets_status] = "ok" THEN [audit_fee_usd] / ([total_assets_usd] / 1000000) END')],
}


N0, N1, N3 = "n#,##0;-#,##0", "n#,##0.0;-#,##0.0", "n#,##0.000;-#,##0.000"
COL_META = {  # (datasource, column) -> (caption or None, default-format or None)
    ("fee_panel", "total_assets_usd"): ("Total assets (US$)", N0),
    ("fee_panel", "audit_fee_usd_real_2025"): ("Audit fee (real 2025 US$)", N0),
    ("fee_panel", "audit_fee_usd"): ("Audit fee (US$)", N0),
    ("fee_panel", "auditor_group"): ("Auditor", None),
    ("fee_panel", "fy"): ("Financial year", None),
    ("fee_panel", "ticker"): ("Ticker", None),
    ("drivers", "coef"): ("Coefficient", N3),
    ("drivers", "model"): ("Model", None),
    ("drivers", "feature_label"): ("Feature", None),
    ("drivers", "Calculation_premium_pct"): (None, N1),
    ("drivers", "Calculation_ci_low_pct"): (None, N1),
    ("drivers", "Calculation_ci_high_pct"): (None, N1),
    ("fee_summary", "fy"): ("Financial year", None),
    ("fee_summary", "median_fee_per_usd1m_assets"): ("Median fee per US$1m of assets (US$)", N0),
    ("fee_summary", "total_fee_usd_real_2025"): ("Total disclosed fees (real 2025 US$)", N0),
    ("fee_summary", "median_fee_usd_real_2025"): ("Median fee (real 2025 US$)", N0),
    ("switchers", "group"): ("Group", None),
    ("switchers", "Calculation_change_rule"): (None, N1),
    ("switchers", "Calculation_change_closing"): (None, N1),
    ("coverage", "fy"): ("Financial year", None),
    ("coverage", "status_label"): ("Status", None),
    ("coverage", "ticker"): ("Ticker", None),
    ("findings", "number"): ("Value", N3),
    ("findings", "finding"): ("Finding", None),
    ("findings", "question_id"): ("Question", None),
    ("findings", "row_id"): ("Row", None),
}
ACCENT, ACCENT2, GREY, GREY_L, GREY_XL = "#1f6fb2", "#d9822b", "#8c8c8c", "#c9c9c9", "#e3e3e3"
PALETTES = {  # datasource -> (dimension, [(value, colour)])  Big 4 / forced switch / fee in panel carry the accents
    "fee_panel": ("auditor_group", [("Big 4", ACCENT), ("Axcentium", ACCENT2), ("Other firm", GREY), ("Not identified", GREY_L)]),
    "drivers": ("feature_label", [("Big 4 auditor", ACCENT), ("Modified opinion", GREY), ("IAS 29 applied", GREY), ("Loss year", GREY)]),
    "switchers": ("group", [("Forced to switch (Deloitte/PwC in FY2023)", ACCENT2), ("Other auditors", ACCENT)]),
    "coverage": ("status_label", [("Fee in panel", ACCENT), ("Fee not disclosed", ACCENT2), ("Report not found", GREY),
                                  ("No report published", "#a6a6a6"), ("Excluded", GREY_L), ("Before listing", GREY_XL)]),
}


def col_attrs(ds, c):
    cap, fmt = COL_META.get((ds, c), (None, None))
    return (f"caption={quoteattr(cap)} " if cap else "") + (f"default-format={quoteattr(fmt)} " if fmt else "")


def palette_xml(ds):
    f, pairs = PALETTES[ds]
    return (["<style>", "<style-rule element='mark'>", f"<encoding attr='color' field='[none:{f}:nk]' type='palette'>"]
            + [f"<map to='{c}'><bucket>{escape(chr(34) + v + chr(34))}</bucket></map>" for v, c in pairs]
            + ["</encoding>", "</style-rule>", "</style>"])


def fed(ds):
    return f"federated.{ds}"


def calc_xml(name, cap, dt, role, typ, f, ds=None):
    fmt = COL_META.get((ds, name), (None, None))[1]
    return (f"<column caption={quoteattr(cap)} datatype='{dt}' " + (f"default-format={quoteattr(fmt)} " if fmt else "")
            + f"name='[{name}]' role='{role}' type='{typ}'>"
            f"<calculation class='tableau' formula={quoteattr(f)} /></column>")


REMOTE = {"string": (129, "Count"), "real": (5, "Sum"), "integer": (20, "Sum"), "date": (133, "Year"), "boolean": (11, "Count")}
ROWS = {}


def read_rows(ds, cols):
    """Typed rows from the local CSV; empty cells become NULL."""
    conv = {"s": str, "d": float, "i": lambda v: int(float(v)), "y": lambda v: int(float(v)),
            "t": _dt.date.fromisoformat, "b": lambda v: {"true": True, "false": False}[v.strip().lower()]}
    out = []
    with open(os.path.join(LOCAL_CSV, f"{ds}.csv"), encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        missing = [c for c, _ in cols if c not in rd.fieldnames]
        if missing:
            raise SystemExit(f"{ds}.csv lacks columns {missing}")
        for r in rd:
            out.append([None if r[c] in ("", None) else conv[t](r[c]) for c, t in cols])
    return out


def build_hyper(ds, cols, rows):
    from tableauhyperapi import (Connection, CreateMode, HyperProcess, Inserter, SchemaName, SqlType, TableDefinition,
                                 TableName, Telemetry)
    st = {"s": SqlType.text(), "d": SqlType.double(), "i": SqlType.big_int(), "y": SqlType.big_int(),
          "t": SqlType.date(), "b": SqlType.bool()}
    path = os.path.join(LOCAL_HYPER, f"{ds}.hyper")
    with HyperProcess(telemetry=Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as hp:
        with Connection(hp.endpoint, path, CreateMode.CREATE_AND_REPLACE) as cn:
            cn.catalog.create_schema(SchemaName("Extract"))
            td = TableDefinition(TableName("Extract", "Extract"), [TableDefinition.Column(c, st[t]) for c, t in cols])
            cn.catalog.create_table(td)
            with Inserter(cn, td) as ins:
                ins.add_rows(rows)
                ins.execute()
            n = cn.execute_scalar_query(f"SELECT COUNT(*) FROM {td.table_name}")
    if n != len(rows):
        raise SystemExit(f"{ds}.hyper has {n} rows, CSV has {len(rows)}")
    return path


def meta_xml(ds, cols, extract):
    parent = "[Extract]" if extract else f"[{ds}.csv]"
    x = ["<metadata-records>"]
    if not extract:
        x += ["<metadata-record class='capability'>", "<remote-name />", "<remote-type>0</remote-type>",
              f"<parent-name>{parent}</parent-name>", "<remote-alias />", "<aggregation>Count</aggregation>",
              "<contains-null>true</contains-null>", "<attributes>",
              "<attribute datatype='string' name='character-set'>&quot;UTF-8&quot;</attribute>",
              "<attribute datatype='string' name='collation'>&quot;en_US&quot;</attribute>",
              "<attribute datatype='string' name='field-delimiter'>&quot;,&quot;</attribute>",
              "<attribute datatype='string' name='header-row'>&quot;true&quot;</attribute>",
              "<attribute datatype='string' name='locale'>&quot;en_US&quot;</attribute>",
              "<attribute datatype='string' name='single-char'>&quot;&quot;</attribute>",
              "</attributes>", "</metadata-record>"]
    for i, (c, t) in enumerate(cols):
        dt = TYPES[t][0]
        rt, agg = REMOTE[dt]
        x += ["<metadata-record class='column'>", f"<remote-name>{escape(c)}</remote-name>", f"<remote-type>{rt}</remote-type>",
              f"<local-name>[{escape(c)}]</local-name>", f"<parent-name>{parent}</parent-name>",
              f"<remote-alias>{escape(c)}</remote-alias>", f"<ordinal>{i}</ordinal>"]
        if extract:
            x.append(f"<family>{ds}.csv</family>")
        x += [f"<local-type>{dt}</local-type>", f"<aggregation>{agg}</aggregation>"]
        if extract:
            x.append(f"<approx-count>{len(set(r[i] for r in ROWS[ds]))}</approx-count>")
        elif dt == "string":
            x += ["<scale>1</scale>", "<width>1073741823</width>"]
        x.append("<contains-null>true</contains-null>")
        if dt == "string":
            x.append("<collation flag='0' name='LEN_RUS' />")
        x.append("</metadata-record>")
    x.append("</metadata-records>")
    return x


def extract_xml(ds, cols):
    now = _dt.datetime.now()
    x = ["<extract count='-1' enabled='true' units='records'>",
         f"<connection access_mode='readonly' authentication='auth-none' author-locale='en_US' class='hyper' "
         f"dbname={quoteattr(TDIR.rstrip('/') + '/' + ds + '.hyper')} default-settings='yes' schema='Extract' sslmode='' "
         f"tablename='Extract' update-time='{now.strftime('%m/%d/%Y %I:%M:%S %p')}' username='tableau_internal_user'>",
         "<relation name='Extract' table='[Extract].[Extract]' type='table' />",
         "<refresh>", f"<refresh-event add-from-file-path='{ds}' increment-value='%null%' refresh-type='create' "
         f"rows-inserted='{len(ROWS[ds])}' timestamp-start='{now.strftime('%Y-%m-%d %H:%M:%S.000')}' />", "</refresh>"]
    x += meta_xml(ds, cols, True)
    x += ["</connection>", "</extract>"]
    return x


def datasource_xml(ds, cols):
    ROWS[ds] = read_rows(ds, cols)
    build_hyper(ds, cols, ROWS[ds])
    tcon = f"textscan.{ds}"
    x = [f"<datasource caption='{ds}' inline='true' name='{fed(ds)}' version='18.1'>",
         "<connection class='federated'>", "<named-connections>",
         f"<named-connection caption='{ds}' name='{tcon}'>",
         f"<connection class='textscan' directory={quoteattr(DIR)} filename='{ds}.csv' password='' server='' />",
         "</named-connection>", "</named-connections>",
         f"<relation connection='{tcon}' name='{ds}.csv' table='[{ds}#csv]' type='table'>",
         "<columns character-set='UTF-8' header='yes' locale='en_US' separator=','>"]
    for i, (c, t) in enumerate(cols):
        x.append(f"<column datatype='{TYPES[t][0]}' name={quoteattr(c)} ordinal='{i}' />")
    x += ["</columns>", "</relation>"]
    x += meta_xml(ds, cols, False)
    x += ["</connection>", "<aliases enabled='yes' />"]
    for c, t in cols:
        dt, role, typ = TYPES[t]
        x.append(f"<column {col_attrs(ds, c)}datatype='{dt}' name={quoteattr('[' + c + ']')} role='{role}' type='{typ}' />")
    x += [calc_xml(*c, ds=ds) for c in CALCS.get(ds, [])]
    if ds in PALETTES:
        x.append(ci_xml(inst(PALETTES[ds][0], "none", "nk")))
    x += extract_xml(ds, cols)
    if ds in PALETTES:
        x += palette_xml(ds)
    x.append("</datasource>")
    return "\n".join(x)


def coldef(ds, c):
    for n, t in DS[ds]:
        if n == c:
            dt, role, typ = TYPES[t]
            return f"<column {col_attrs(ds, c)}datatype='{dt}' name={quoteattr('[' + c + ']')} role='{role}' type='{typ}' />"
    for spec in CALCS.get(ds, []):
        if spec[0] == c:
            return calc_xml(*spec, ds=ds)
    raise KeyError(c)


DERIV = {"none": "None", "sum": "Sum", "avg": "Avg", "med": "Median", "cnt": "Count", "usr": "User"}


def inst(c, d, k):
    """column-instance tuple: (column, derivation prefix, key nk/ok/qk)"""
    return (c, d, k)


def iname(ci):
    c, d, k = ci
    return f"[{d}:{c}:{k}]"


def ref(ds, ci):
    return f"[{fed(ds)}].{iname(ci)}"


def ci_xml(ci):
    c, d, k = ci
    typ = {"nk": "nominal", "ok": "ordinal", "qk": "quantitative"}[k]
    return f"<column-instance column='[{c}]' derivation='{DERIV[d]}' name='{iname(ci)}' pivot='key' type='{typ}' />"


def member(v):
    if isinstance(v, str):
        return quoteattr('"' + v + '"')
    return quoteattr(str(v))


def worksheet(name, ds, rows, cols, mark, instances, filters=(), color=None, text=None, label=None, title=None, sort=None, detail=(),
              axes=(), pane_labels=(), pane_axis="y"):
    deps = sorted({c for c, d, k in instances})
    x = [f"<worksheet name={quoteattr(name)}>"]
    if title:
        x += ["<layout-options>", "<title>", "<formatted-text>", f"<run bold='true' fontsize='11'>{escape(title)}</run>",
              "</formatted-text>", "</title>", "</layout-options>"]
    x += ["<table>", "<view>", "<datasources>", f"<datasource caption='{ds}' name='{fed(ds)}' />", "</datasources>",
          f"<datasource-dependencies datasource='{fed(ds)}'>"]
    x += [coldef(ds, c) for c in deps]
    x += [ci_xml(ci) for ci in sorted(set(instances), key=iname)]
    x.append("</datasource-dependencies>")
    for ci, vals in filters:
        x.append(f"<filter class='categorical' column='{ref(ds, ci)}'>")
        x.append("<groupfilter function='union' user:ui-domain='database' user:ui-enumeration='inclusive' user:ui-marker='enumerate'>")
        for v in vals:
            x.append(f"<groupfilter function='member' level='{iname(ci)}' member={member(v)} />")
        x += ["</groupfilter>", "</filter>"]
    if sort:
        x.append(f"<sort class='computed' column='{ref(ds, sort[0])}' direction='{sort[2]}' using='{ref(ds, sort[1])}' />")
    if filters:
        x.append("<slices>")
        x += [f"<column>{ref(ds, ci)}</column>" for ci, _ in filters]
        x.append("</slices>")
    x += ["<aggregation value='true' />", "</view>"]
    if axes:  # (column instance, scope rows/cols, extra attributes) e.g. scale='log' or a fixed range
        x += ["<style>", "<style-rule element='axis'>"]
        x += [f"<encoding attr='space' class='0' field='{ref(ds, ci)}' field-type='quantitative' fold='true' {extra} scope='{sc}' type='space' />"
              for ci, sc, extra in axes]
        x += ["</style-rule>", "</style>"]
    else:
        x.append("<style />")
    x += ["<panes>",
          "<pane selection-relaxation-option='selection-relaxation-allow'>", "<view>", "<breakdown value='auto' />", "</view>",
          f"<mark class='{mark}' />"]
    enc = []
    if color:
        enc.append(f"<color column='{ref(ds, color)}' />")
    if text:
        enc.append(f"<text column='{ref(ds, text)}' />")
    if label:
        enc.append(f"<text column='{ref(ds, label)}' />")
    enc += [f"<lod column='{ref(ds, d)}' />" for d in detail]
    if enc:
        x += ["<encodings>"] + enc + ["</encodings>"]
    if label:
        x += ["<style>", "<style-rule element='mark'>", "<format attr='mark-labels-show' value='true' />",
              "<format attr='mark-labels-cull' value='true' />", "</style-rule>", "</style>"]
    x.append("</pane>")
    for i, (axis_ci, lab_ci) in enumerate(pane_labels, 1):  # one pane per measure, each labelled with its own value
        x += [f"<pane id='{i}' selection-relaxation-option='selection-relaxation-allow' {pane_axis}-axis-name='{ref(ds, axis_ci)}'>", "<view>",
              "<breakdown value='auto' />", "</view>", f"<mark class='{mark}' />", "<encodings>"]
        if color:
            x.append(f"<color column='{ref(ds, color)}' />")
        x += [f"<text column='{ref(ds, lab_ci)}' />", "</encodings>", "<style>", "<style-rule element='mark'>",
              "<format attr='mark-labels-show' value='true' />", "<format attr='mark-labels-cull' value='true' />", "</style-rule>",
              "</style>", "</pane>"]
    x += ["</panes>", f"<rows>{' / '.join(ref(ds, r) for r in rows) if rows else ''}</rows>",
          f"<cols>{' / '.join(ref(ds, c) for c in cols) if cols else ''}</cols>", "</table>",
          "</worksheet>"]
    return "\n".join(x)


sheets = []
# S1 Size: fee vs assets, one mark per issuer-year (log scales on both axes)
a1, f1, t1, y1, g1, s1 = (inst("total_assets_usd", "sum", "qk"), inst("audit_fee_usd_real_2025", "sum", "qk"), inst("ticker", "none", "nk"),
                          inst("fy", "none", "ok"), inst("auditor_group", "none", "nk"), inst("total_assets_status", "none", "nk"))
sheets.append(("S1 Size", worksheet("S1 Size", "fee_panel", [f1], [a1], "Circle", [a1, f1, t1, y1, g1, s1], filters=[(s1, ["ok"])],
                                    color=g1, detail=[t1, y1], axes=[(a1, "cols", "max='10000000000.0' min='1000000.0' range-type='fixed' scale='log'"),
                                                                    (f1, "rows", "max='10000000.0' min='1000.0' range-type='fixed' scale='log'")],
                                    title="Bigger companies pay more, but less per dollar of assets (log scales)")))
# S2 Robustness
m2, e2, c2 = inst("model", "none", "nk"), inst("feature", "none", "nk"), inst("coef", "sum", "qk")
SIZE_MODELS = ["M1 size only", "M2 size + year", "M2 R1 closing-rate fee", "M2 R2 USD/ZWG fees FY2023-25", "M2 R3 high confidence only",
               "M2 R4 audit-only fee labels", "M3 full"]
sheets.append(("S2 Elasticity by model", worksheet("S2 Elasticity by model", "drivers", [m2], [c2], "Circle", [m2, e2, c2],
                                                   filters=[(e2, ["ln_assets"]), (m2, SIZE_MODELS)], label=c2,
                                                   axes=[(c2, "cols", "max='1.0' min='0.0' range-type='fixed'")],
                                                   title="Size elasticity by model: all well below 1")))
# S3 Fee per US$1m of assets by year
y3, v3 = inst("fy", "none", "ok"), inst("median_fee_per_usd1m_assets", "sum", "qk")
sheets.append(("S3 Fee per US$1m", worksheet("S3 Fee per US$1m", "fee_summary", [v3], [y3], "Bar", [y3, v3], label=v3,
                                              title="Median fee per US$1m of assets fell from US$2,936 to US$1,844")))
# S4 Total fees by year
v4, n4 = inst("total_fee_usd_real_2025", "sum", "qk"), inst("n_fees", "sum", "qk")
sheets.append(("S4 Total fees", worksheet("S4 Total fees", "fee_summary", [v4], [y3], "Bar", [y3, v4, n4], label=v4,
                                          title="Total disclosed fees, real 2025 US$ (issuer set varies)")))
# S5 Premiums (full model)
l5, f5, m5, p5 = inst("feature_label", "none", "nk"), inst("feature", "none", "nk"), inst("model", "none", "nk"), inst("Calculation_premium_pct", "sum", "qk")
sheets.append(("S5 Premiums", worksheet("S5 Premiums", "drivers", [l5], [p5], "Bar", [l5, f5, m5, p5],
                                        filters=[(m5, ["M3 full"]), (f5, ["is_big4", "ias29_applied", "loss_flag", "opinion_modified"])],
                                        label=p5, sort=(l5, p5, "DESC"), color=l5,
                                        title="Fee premium % at equal size: only Big 4 is near significance")))
# S6 Forced switch
g6, r6, c6 = inst("group", "none", "nk"), inst("Calculation_change_rule", "usr", "qk"), inst("Calculation_change_closing", "usr", "qk")
sheets.append(("S6 Forced switch", worksheet("S6 Forced switch", "switchers", [g6], [r6, c6], "Bar", [g6, r6, c6], color=g6, pane_labels=[(r6, r6), (c6, c6)], pane_axis="x",
                                             title="Forced switchers' fees fell more, FY2023-25 (mean change %; 8 issuers, suggestive)")))
# S7 Coverage
y7, s7, k7 = inst("fy", "none", "ok"), inst("status_label", "none", "nk"), inst("ticker", "cnt", "qk")
sheets.append(("S7 Coverage", worksheet("S7 Coverage", "coverage", [k7], [y7], "Bar", [y7, s7, k7], color=s7,
                                        title="189 of 245 issuer-years have a usable audit fee")))
# S8 Findings
r8, q8, f8, n8 = inst("row_id", "none", "ok"), inst("question_id", "none", "nk"), inst("finding", "none", "nk"), inst("number", "sum", "qk")
sheets.append(("S8 Findings", worksheet("S8 Findings", "findings", [r8, q8, f8], [], "Text", [r8, q8, f8, n8], text=n8,
                                        title="Every number, with its source row (result_findings.csv)")))
# Tie-out sheets
sheets.append(("T1 KPI tie-out", worksheet("T1 KPI tie-out", "findings", [r8, f8], [], "Text", [r8, f8, n8], text=n8,
                                           filters=[(r8, [0, 1, 10, 11, 14, 15])], title="Tie-out: headline KPIs (result_findings rows)")))
sheets.append(("T2 Fees FY2025", worksheet("T2 Fees FY2025", "fee_summary", [y3], [], "Text", [y3, v4], text=v4, filters=[(y3, [2025])],
                                           title="Tie-out: total disclosed fees FY2025, real 2025 US$")))
m9 = inst("median_fee_usd_real_2025", "sum", "qk")
sheets.append(("T3 Median FY2025", worksheet("T3 Median FY2025", "fee_summary", [y3], [], "Text", [y3, m9], text=m9, filters=[(y3, [2025])],
                                             title="Tie-out: median fee FY2025, real 2025 US$")))
t10, y10, u10 = inst("ticker", "none", "nk"), inst("fy", "none", "ok"), inst("audit_fee_usd", "sum", "qk")
sheets.append(("T4 DLTA FY2025", worksheet("T4 DLTA FY2025", "fee_panel", [t10, y10], [], "Text", [t10, y10, u10], text=u10,
                                           filters=[(t10, ["DLTA.ZW"]), (y10, [2025])], title="Tie-out: Delta FY2025 audit fee, US$")))
k11 = inst("ticker", "cnt", "qk")
sheets.append(("T5 Panel rows", worksheet("T5 Panel rows", "fee_panel", [], [], "Text", [k11], text=k11, title="Tie-out: issuer-years with a fee")))

LEGENDS = {"S1 Size": "[federated.fee_panel].[none:auditor_group:nk]", "S6 Forced switch": "[federated.switchers].[none:group:nk]",
           "S7 Coverage": "[federated.coverage].[none:status_label:nk]"}
# Dashboard (1200 x 800) and story, zone coordinates in Tableau's 0-100000 units
DASH, STORY = "Audit fees, ZSE and VFEX", "What drives audit fees on the ZSE and VFEX"
FOOTER = ("Source: UMFDOP Agent 4 result tables and mart exports; data as of 2026-11-19. Amounts in US$; real = 2025 US$ (US CPI). "
          "Public annual reports, FY2021-FY2025.")
ZSTYLE = ("<zone-style><format attr='border-color' value='#444444' /><format attr='border-style' value='none' />"
          "<format attr='border-width' value='0' /><format attr='margin' value='4' /></zone-style>")
DASH_SHEETS = [  # (sheet, x, y, w, h)
    ("S1 Size", 800, 6000, 44000, 33000), ("S2 Elasticity by model", 55600, 6000, 43600, 33000),
    ("S3 Fee per US$1m", 800, 39500, 32600, 28000), ("S4 Total fees", 33600, 39500, 32600, 28000),
    ("S5 Premiums", 66400, 39500, 32800, 28000),
    ("S6 Forced switch", 800, 68000, 38000, 27000), ("S7 Coverage", 50200, 68000, 38000, 27000)]
DASH_LEGENDS = [("S1 Size", 44800, 6000, 10000, 20000), ("S6 Forced switch", 38800, 68000, 11200, 14000),
                ("S7 Coverage", 88400, 68000, 10800, 22000)]
STORY_POINTS = [  # captions kept under ~50 characters so the story navigator shows them whole
    ("S1 Size", "Elasticity 0.647: fees rise less than size"),
    ("S2 Elasticity by model", "Every model puts the elasticity at 0.59-0.68"),
    ("S3 Fee per US$1m", "Fee per US$1m of assets: US$2,936 to US$1,844"),
    ("S5 Premiums", "At equal size, only Big 4 (+50.8%) is borderline"),
    ("S6 Forced switch", "Forced switchers: fees grew 41% less (8 issuers)"),
    ("S7 Coverage", "189 of 245 issuer-years disclose a usable fee"),
]


def dashboard_xml():
    zid = iter(range(3, 100))
    x = [f"<dashboard name={quoteattr(DASH)}>", "<style />",
         "<size maxheight='800' maxwidth='1200' minheight='800' minwidth='1200' />", "<zones>",
         "<zone h='100000' id='2' type-v2='layout-basic' w='100000' x='0' y='0'>",
         f"<zone h='5000' id='{next(zid)}' type-v2='title' w='98400' x='800' y='800' />"]
    for n, zx, zy, w, h in DASH_SHEETS:
        x.append(f"<zone h='{h}' id='{next(zid)}' name={quoteattr(n)} w='{w}' x='{zx}' y='{zy}'>{ZSTYLE}</zone>")
    for n, zx, zy, w, h in DASH_LEGENDS:
        x.append(f"<zone h='{h}' id='{next(zid)}' name={quoteattr(n)} pane-specification-id='0' param={quoteattr(LEGENDS[n])} "
                 f"type-v2='color' w='{w}' x='{zx}' y='{zy}'>{ZSTYLE}</zone>")
    x.append(f"<zone h='3700' id='{next(zid)}' type-v2='text' w='98400' x='800' y='95500'><formatted-text>"
             f"<run fontcolor='#595959' fontsize='9'>{escape(FOOTER)}</run></formatted-text>{ZSTYLE}</zone>")
    x += ["<zone-style><format attr='border-color' value='#444444' /><format attr='border-style' value='none' />"
          "<format attr='border-width' value='0' /><format attr='margin' value='8' /></zone-style>", "</zone>", "</zones>", "</dashboard>"]
    return x


def story_xml():
    x = [f"<dashboard name={quoteattr(STORY)} type='storyboard'>", "<style />",
         "<size maxheight='900' maxwidth='1216' minheight='900' minwidth='1216' />", "<zones>",
         "<zone h='100000' id='2' type-v2='layout-basic' w='100000' x='0' y='0'>",
         "<zone h='98340' id='1' param='vert' removable='false' type-v2='layout-flow' w='98426' x='787' y='830'>",
         "<zone h='3423' id='3' type-v2='title' w='98426' x='787' y='830' />",
         "<zone h='14000' id='4' is-fixed='true' paired-zone-id='5' removable='false' type-v2='flipboard-nav' w='98426' x='787' y='4253' />",
         "<zone h='80917' id='5' paired-zone-id='4' removable='false' type-v2='flipboard' w='98426' x='787' y='18253'>",
         "<flipboard active-id='1' nav-type='caption' show-nav-arrows='true'>", "<story-points>"]
    x += [f"<story-point caption={quoteattr(c)} captured-sheet={quoteattr(n)} id='{i}' />" for i, (n, c) in enumerate(STORY_POINTS, 1)]
    x += ["</story-points>", "</flipboard>", "</zone>", "</zone>",
          "<zone-style><format attr='border-color' value='#444444' /><format attr='border-style' value='none' />"
          "<format attr='border-width' value='0' /><format attr='margin' value='8' /></zone-style>", "</zone>", "</zones>", "</dashboard>"]
    return x


windows = ["<windows source-height='30'>"]
for n, _ in sheets:
    right = (f"<edge name='right'><strip size='160'><card pane-specification-id='0' param='{LEGENDS[n]}' type='color' /></strip></edge>"
             if n in LEGENDS else "")
    windows.append(f"<window class='worksheet' name={quoteattr(n)}><cards><edge name='left'><strip size='160'><card type='pages' /><card type='filters' /><card type='marks' /></strip></edge><edge name='top'><strip size='2147483647'><card type='columns' /></strip><strip size='2147483647'><card type='rows' /></strip><strip size='31'><card type='title' /></strip></edge>{right}</cards></window>")
windows.append(f"<window class='dashboard' name={quoteattr(DASH)}><viewpoints>"
               + "".join(f"<viewpoint name={quoteattr(n)}><zoom type='entire-view' /></viewpoint>" for n, *_ in DASH_SHEETS)
               + "</viewpoints><active id='-1' /></window>")
windows.append(f"<window class='dashboard' maximized='true' name={quoteattr(STORY)}><viewpoints /><active id='1' /></window>")
windows.append("</windows>")

xml = ["<?xml version='1.0' encoding='utf-8' ?>", "",
       "<workbook original-version='18.1' source-build='2026.3.0' source-platform='win' version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>",
       "<preferences>", "<preference name='ui.encoding.shelf.height' value='24' />", "<preference name='ui.shelf.height' value='26' />", "</preferences>",
       "<datasources>"] + [datasource_xml(d, c) for d, c in DS.items()] + ["</datasources>", "<worksheets>"] + [s for _, s in sheets] + \
      ["</worksheets>", "<dashboards>"] + dashboard_xml() + story_xml() + ["</dashboards>"] + windows + ["</workbook>", ""]
open(OUT, "w", encoding="utf-8").write("\n".join(xml))
print("ok", OUT, len(sheets), "sheets;", ", ".join(f"{d}.hyper {len(r)} rows" for d, r in ROWS.items()))
