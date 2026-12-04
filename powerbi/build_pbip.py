"""Build the Power BI project (PBIP) for the retro client data intake control.

    python powerbi/build_pbip.py            # refresh powerbi/data from a baseline run, then write the project
    python powerbi/build_pbip.py --no-data  # rewrite the project only

Writes, all under powerbi/:
    data/*.csv                       the star schema the model imports (baseline scenario, seed 20261127)
    RetroIntake.SemanticModel/       TMDL: 15 tables, relationships, measures (with SVG KPI tiles)
    RetroIntake.Report/              PBIR: six pages, light theme, page navigation, drill-through
    RetroIntake.pbip                 open this in Power BI Desktop

Everything is generated from the specifications below, so the model and the report cannot drift apart: a field a
visual uses is a field the model defines. tests/test_powerbi.py checks that, the CSV headers, every DAX reference,
alt text on every visual and, when Microsoft's schemas are reachable, every report file against its JSON schema.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import uuid
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
NAME = "RetroIntake"
SM = HERE / f"{NAME}.SemanticModel"
RP = HERE / f"{NAME}.Report"
DATA = HERE / "data"
DEFAULT_DATA_PATH = r"C:\Users\kush2\Claude\portfolio-projects\retro-client-data-intake"

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric"
VC_SCHEMA = f"{SCHEMA}/item/report/definition/visualContainer/2.0.0/schema.json"

# Palette, shared with the Streamlit app
NAVY, NAVY2, MAG, SLATE, INK, MUTED, LINE, BG, CARD = ("#1B2540", "#3D4A7A", "#E0115F", "#8A94AD", "#1B2540",
                                                      "#5B6478", "#E3E7EF", "#F4F6FA", "#FFFFFF")
PINK, PALE = "#F3B6CB", "#DCE3F2"


def gid(*parts: str) -> str:
    """Stable GUID from a name, so regenerating the project produces no noise in git."""
    return str(uuid.UUID(hashlib.md5("|".join(parts).encode()).hexdigest()))


def short(*parts: str) -> str:
    return hashlib.md5("|".join(parts).encode()).hexdigest()[:20]


# =====================================================================================================================
# Data
# =====================================================================================================================
def refresh_data() -> None:
    sys.path.insert(0, str(ROOT / "src"))
    import tempfile

    from retro_intake import pipeline
    with tempfile.TemporaryDirectory() as tmp:
        res = pipeline.run(workdir=Path(tmp), regenerate=True, quiet=True)
        src = Path(res["out"]) / "powerbi"
        if DATA.exists():
            shutil.rmtree(DATA)
        DATA.mkdir(parents=True)
        for f in sorted(src.glob("*.csv")):
            shutil.copy(f, DATA / f.name)


# column -> (TMDL dataType, M type, formatString or None)
def col_types(table: str) -> dict:
    df = pd.read_csv(DATA / f"{table}.csv")
    out = {}
    for c, dt in df.dtypes.items():
        if c in DATE_COLS:
            out[c] = ("dateTime", "type date", "yyyy-mm-dd")
        elif c in DATETIME_COLS:
            out[c] = ("dateTime", "type datetime", "yyyy-mm-dd hh:nn")
        elif str(dt) == "bool" or c in BOOL_COLS:
            out[c] = ("boolean", "type logical", None)
        elif c in TEXT_COLS or str(dt) in ("object", "str", "string"):
            out[c] = ("string", "type text", None)
        elif str(dt).startswith("int") or c in INT_COLS:
            out[c] = ("int64", "Int64.Type", "#,0")
        else:
            out[c] = ("double", "type number", "#,0.00")
    return out


DATE_COLS = {"period_start", "due_date", "as_of"}
DATETIME_COLS = {"received_at"}
BOOL_COLS = {"controls_ok"}
TEXT_COLS = {"period", "cedant_id", "file_id", "rule_id", "record_key", "detail", "periods", "seed", "profile"}
INT_COLS = {"row_num"}

TABLES = {
    # name: (description, hidden columns, {column: sortByColumn})
    "dim_client": ("One row per ceding client (fictional): treaty, currency and file layout.", [], {}),
    "dim_period": ("Reporting months.", ["period_index", "period_start"], {"month_label": "period_index",
                                                                            "period": "period_index"}),
    "dim_file_type": ("Inforce, billing and claims.", ["sort_order"], {"file_type_label": "sort_order"}),
    "dim_rule": ("The 31 checks: 23 record-level SQL rules and 8 file-level checks.", [], {}),
    "dim_decision": ("Gate outcomes for a file.", ["sort_order"], {"decision_label": "sort_order"}),
    "fact_file": ("One row per expected file: arrival, controls, critical and warning rows, gate decision.",
                  ["cedant_id", "period", "file_type", "decision"], {}),
    "fact_exception": ("One row per exception raised by a check.", ["cedant_id", "period", "file_type", "rule_id",
                                                                    "exception_id"], {}),
    "fact_client_month": ("Quality scorecard per client and month.", ["cedant_id", "period"], {}),
    "fact_portfolio": ("What loaded to production, per client and month, in the treaty currency.",
                       ["cedant_id", "period"], {}),
    "fact_rollforward": ("Inforce roll-forward: opening, movements, closing.", ["cedant_id", "period"], {}),
    "fact_recurring": ("Checks failing for the same client in two or more months.", ["cedant_id", "rule_id"], {}),
    "fact_held_exposure": ("Amounts on files held for resend, in the treaty currency.",
                           ["cedant_id", "period", "file_type"], {}),
    "fact_rule_detection": ("Planted problems and how many each check caught (test data answer key).",
                            ["rule_id"], {}),
    "fact_run": ("One row describing the run.", [], {}),
}

RELATIONSHIPS = [
    ("fact_file", "cedant_id", "dim_client", "cedant_id"), ("fact_file", "period", "dim_period", "period"),
    ("fact_file", "file_type", "dim_file_type", "file_type"), ("fact_file", "decision", "dim_decision", "decision"),
    ("fact_exception", "cedant_id", "dim_client", "cedant_id"), ("fact_exception", "period", "dim_period", "period"),
    ("fact_exception", "file_type", "dim_file_type", "file_type"), ("fact_exception", "rule_id", "dim_rule", "rule_id"),
    ("fact_client_month", "cedant_id", "dim_client", "cedant_id"), ("fact_client_month", "period", "dim_period", "period"),
    ("fact_portfolio", "cedant_id", "dim_client", "cedant_id"), ("fact_portfolio", "period", "dim_period", "period"),
    ("fact_rollforward", "cedant_id", "dim_client", "cedant_id"), ("fact_rollforward", "period", "dim_period", "period"),
    ("fact_recurring", "cedant_id", "dim_client", "cedant_id"), ("fact_recurring", "rule_id", "dim_rule", "rule_id"),
    ("fact_held_exposure", "cedant_id", "dim_client", "cedant_id"),
    ("fact_held_exposure", "period", "dim_period", "period"),
    ("fact_held_exposure", "file_type", "dim_file_type", "file_type"),
    ("fact_rule_detection", "rule_id", "dim_rule", "rule_id"),
]


# =====================================================================================================================
# Measures
# =====================================================================================================================
def svg_tile(label: str, value_expr: str, caption_measure: str, accent: str = NAVY, accent_measure: str | None = None,
             bar_expr: str | None = None) -> str:
    """DAX for a KPI tile drawn as SVG: label, big value, optional progress bar, caption. Returns an image URL."""
    acc = f"COALESCE([{accent_measure}], \"{accent}\")" if accent_measure else f"\"{accent}\""
    bar = ""
    if bar_expr:
        bar = (f"\"<rect x='16' y='74' width='256' height='5' rx='2.5' fill='{LINE}'/>"
               "<rect x='16' y='74' width='\" & ROUND(256 * MAX(0, MIN(1, COALESCE(" + bar_expr + ", 0))), 0) & "
               "\"' height='5' rx='2.5' fill='\" & vAccent & \"'/>\" & ")
    return f"""
VAR vShown = {value_expr}
VAR vCaptionRaw = SUBSTITUTE(SUBSTITUTE(COALESCE([{caption_measure}], ""), "&", "&amp;"), "<", "&lt;")
VAR vCaption = IF(LEN(vCaptionRaw) > 46, LEFT(vCaptionRaw, 44) & "…", vCaptionRaw)
VAR vAccent = {acc}
VAR vSize = IF(LEN(vShown) > 14, 17, IF(LEN(vShown) > 10, 22, 28))
VAR vSvg =
    "<svg xmlns='http://www.w3.org/2000/svg' width='288' height='104' viewBox='0 0 288 104'>"
        & "<rect x='0.5' y='0.5' width='287' height='103' rx='10' fill='{CARD}' stroke='{LINE}'/>"
        & "<rect x='0' y='16' width='4' height='72' rx='2' fill='" & vAccent & "'/>"
        & "<text x='16' y='26' font-family='Segoe UI Semibold' font-size='12' fill='{MUTED}'>{label}</text>"
        & "<text x='16' y='62' font-family='Segoe UI Semibold' font-size='" & vSize & "' fill='{INK}'>" & vShown & "</text>"
        & {bar}"<text x='16' y='95' font-family='Segoe UI' font-size='11' fill='{MUTED}'>" & vCaption & "</text>"
        & "</svg>"
RETURN
    "data:image/svg+xml;utf8," & SUBSTITUTE(SUBSTITUTE(vSvg, "%", "%25"), "#", "%23")"""


def n0(m: str) -> str:
    return f'IF(ISBLANK([{m}]), "0", FORMAT([{m}], "#,0"))'


LATEST = "VAR vLatest = CALCULATE(MAX(dim_period[period_index]), ALLSELECTED(dim_period))"

MEASURES: list[tuple[str, str, str, str]] = [
    # (name, folder, format, DAX)
    # ---- Files
    ("Files Expected", "Files", "#,0", 'CALCULATE(COUNTROWS(fact_file), fact_file[decision] <> "REJECTED")'),
    ("Files Received", "Files", "#,0",
     'CALCULATE(COUNTROWS(fact_file), NOT fact_file[decision] IN {"REJECTED", "MISSING"})'),
    ("Files Loaded", "Files", "#,0", 'CALCULATE(COUNTROWS(fact_file), fact_file[decision] = "GO")'),
    ("Files Held", "Files", "#,0", 'CALCULATE(COUNTROWS(fact_file), fact_file[decision] = "HOLD")'),
    ("Files Missing", "Files", "#,0", 'CALCULATE(COUNTROWS(fact_file), fact_file[decision] = "MISSING")'),
    ("Duplicates Rejected", "Files", "#,0", 'CALCULATE(COUNTROWS(fact_file), fact_file[decision] = "REJECTED")'),
    ("Files Late", "Files", "#,0",
     'CALCULATE(COUNTROWS(fact_file), fact_file[days_late] > 0, NOT fact_file[decision] IN {"REJECTED", "MISSING"})'),
    ("On Time %", "Files", "0%", "DIVIDE([Files Received] - [Files Late], [Files Received])"),
    ("Loaded First Time %", "Files", "0%", "DIVIDE([Files Loaded], [Files Expected])"),
    ("Outcome Reason", "Files", "",
     'VAR d = SELECTEDVALUE(fact_file[decision])\nRETURN IF(NOT ISBLANK(d) && d <> "GO", '
     'SELECTEDVALUE(fact_file[decision_reason]))'),
    ("File Status", "Files", "",
     'VAR d = CALCULATE(SELECTEDVALUE(fact_file[decision]), fact_file[decision] <> "REJECTED")\n'
     'VAR dups = CALCULATE(COUNTROWS(fact_file), fact_file[decision] = "REJECTED")\n'
     'VAR c = CALCULATE(SUM(fact_file[critical_rows]), fact_file[decision] <> "REJECTED")\n'
     'VAR s = SWITCH(d,\n    "GO", IF(c > 0, FORMAT(c, "#,0") & " held back", "Loaded"),\n    "HOLD", "Held",\n'
     '    "MISSING", "Missing",\n    BLANK())\n'
     'RETURN IF(dups > 0, IF(ISBLANK(s), "Duplicate", s & " + dup"), s)'),
    # ---- Records
    ("Records Received", "Records", "#,0", "SUM(fact_file[row_count])"),
    ("Records Loaded", "Records", "#,0",
     'CALCULATE(SUM(fact_file[row_count]) - SUM(fact_file[critical_rows]), fact_file[decision] = "GO")'),
    ("Records Held Back", "Records", "#,0", "SUM(fact_file[critical_rows])"),
    ("Records Held Back From Loaded Files", "Records", "#,0",
     'CALCULATE(SUM(fact_file[critical_rows]), fact_file[decision] = "GO")'),
    ("Records In Held Files", "Records", "#,0", 'CALCULATE(SUM(fact_file[row_count]), fact_file[decision] = "HOLD")'),
    ("Record Pass Rate", "Records", "0.0%", "DIVIDE([Records Received] - [Records Held Back], [Records Received])"),
    ("Records With Warnings", "Records", "#,0", "SUM(fact_file[warning_rows])"),
    # ---- Exceptions
    ("Exceptions", "Exceptions", "#,0", "COUNTROWS(fact_exception)"),
    ("Critical Exceptions", "Exceptions", "#,0", 'CALCULATE([Exceptions], dim_rule[severity] = "CRITICAL")'),
    ("Warning Exceptions", "Exceptions", "#,0", 'CALCULATE([Exceptions], dim_rule[severity] = "WARNING")'),
    ("Clients Affected", "Exceptions", "#,0", "DISTINCTCOUNT(fact_exception[cedant_id])"),
    ("Recurring Issues", "Exceptions", "#,0", "COUNTROWS(fact_recurring)"),
    ("Share Of Exceptions", "Exceptions", "0.0%",
     "DIVIDE([Exceptions], CALCULATE([Exceptions], ALLSELECTED(dim_rule), ALLSELECTED(dim_client)))"),
    ("Exception Detail", "Exceptions", "", "SELECTEDVALUE(fact_exception[detail])"),
    # ---- Quality
    ("Quality Score", "Quality", "0.0", "AVERAGE(fact_client_month[quality_score])"),
    ("Quality Score Latest", "Quality", "0.0",
     f"{LATEST}\nRETURN CALCULATE([Quality Score], REMOVEFILTERS(dim_period), dim_period[period_index] = vLatest)"),
    ("Quality Score Prior", "Quality", "0.0",
     f"{LATEST}\nRETURN CALCULATE([Quality Score], REMOVEFILTERS(dim_period), dim_period[period_index] = vLatest - 1)"),
    ("Quality Score Change", "Quality", "+0.0;-0.0;0.0",
     "IF(NOT ISBLANK([Quality Score Prior]), [Quality Score Latest] - [Quality Score Prior])"),
    ("Latest Month Label", "Quality", "",
     f"{LATEST}\nRETURN CALCULATE(MAX(dim_period[month_label]), REMOVEFILTERS(dim_period), "
     "dim_period[period_index] = vLatest)"),
    # ---- Exposure kept out of production
    ("Ceded Held", "Exposure", "#,0", "SUM(fact_held_exposure[ceded_amount])"),
    ("Premium Held", "Exposure", "#,0", "SUM(fact_held_exposure[premium])"),
    ("Held Exposure Summary", "Exposure", "",
     'VAR t = ADDCOLUMNS(VALUES(dim_client[currency]), "@c", CALCULATE(SUM(fact_held_exposure[ceded_amount])))\n'
     'RETURN CONCATENATEX(FILTER(t, [@c] > 0), dim_client[currency] & " " & '
     'IF([@c] >= 1000000000, FORMAT([@c] / 1000000000, "0.00") & "bn", FORMAT([@c] / 1000000, "#,0") & "m"), '
     '" + ", [@c], DESC)'),
    # ---- Portfolio and roll-forward
    ("Policies Loaded", "Portfolio", "#,0", "SUM(fact_portfolio[policies_loaded])"),
    # Each client's own latest loaded month: a held file leaves that client on the month before.
    ("Policies Loaded Latest", "Portfolio", "#,0",
     "SUMX(VALUES(dim_client[cedant_id]),\n    VAR p = CALCULATE(MAX(fact_portfolio[period]))\n"
     "    RETURN CALCULATE(SUM(fact_portfolio[policies_loaded]), REMOVEFILTERS(dim_period), fact_portfolio[period] = p))"),
    ("Ceded Loaded", "Portfolio", "#,0", "SUM(fact_portfolio[ceded_amount])"),
    ("Premium Loaded", "Portfolio", "#,0", "SUM(fact_portfolio[premium_loaded])"),
    ("Claims Loaded", "Portfolio", "#,0", "SUM(fact_portfolio[claims_loaded])"),
    ("Opening Active", "Roll-forward", "#,0", "SUM(fact_rollforward[opening_active])"),
    ("Lapsed", "Roll-forward", "#,0", "SUM(fact_rollforward[lapsed])"),
    ("Claim Terminations", "Roll-forward", "#,0", "SUM(fact_rollforward[claims_terminations])"),
    ("New Business", "Roll-forward", "#,0", "SUM(fact_rollforward[new_business])"),
    ("Late Reported", "Roll-forward", "#,0", "SUM(fact_rollforward[late_reported])"),
    ("Disappeared", "Roll-forward", "#,0", "SUM(fact_rollforward[disappeared])"),
    ("Closing Active", "Roll-forward", "#,0", "SUM(fact_rollforward[closing_active])"),
    ("Unexplained Movement", "Roll-forward", "#,0",
     "[Opening Active] - [Lapsed] - [Claim Terminations] + [New Business] + [Late Reported] - [Disappeared]"
     " - [Closing Active]"),
    # ---- Controls and testing
    ("Checks", "Controls", "#,0", "SUM(fact_run[checks])"),
    ("Problems Planted", "Controls", "#,0", "SUM(fact_rule_detection[planted])"),
    ("Problems Caught", "Controls", "#,0", "SUM(fact_rule_detection[caught])"),
    ("Detection Rate", "Controls", "0.0%", "DIVIDE([Problems Caught], [Problems Planted])"),
    ("False Alarms", "Controls", "#,0", "SUM(fact_run[false_alarms])"),
    ("Critical In Production", "Controls", "#,0", "SUM(fact_run[critical_in_production])"),
    # ---- Labels, colours and text (Report UI)
    ("Selection Label", "Report UI", "",
     'VAR c = IF(ISFILTERED(dim_client[client]), CONCATENATEX(VALUES(dim_client[client]), dim_client[client], ", "), '
     '"All four clients")\nVAR p1 = CALCULATE(MIN(dim_period[period_start]))\n'
     'VAR p2 = CALCULATE(MAX(dim_period[period_start]))\n'
     'RETURN c & "   ·   " & FORMAT(p1, "mmm yyyy") & IF(p1 <> p2, " to " & FORMAT(p2, "mmm yyyy")) & '
     '"   ·   synthetic data, fictional clients"'),
    ("Files Caption", "Report UI", "",
     '[Files Held] + 0 & " held · " & [Files Missing] + 0 & " missing · " & [Duplicates Rejected] + 0 & " duplicate"'),
    ("Records Caption", "Report UI", "", '"in " & FORMAT([Files Received], "#,0") & " files from " & '
     'FORMAT(DISTINCTCOUNT(fact_file[cedant_id]), "0") & " clients"'),
    ("Held Back Caption", "Report UI", "",
     'FORMAT([Records Held Back From Loaded Files] + 0, "#,0") & " from files that loaded, " & '
     'FORMAT([Records Held Back] - [Records Held Back From Loaded Files], "#,0") & " in held files"'),
    ("Production Caption", "Report UI", "",
     'FORMAT([Problems Caught], "#,0") & " of " & FORMAT([Problems Planted], "#,0") & " planted problems caught"'),
    ("Quality Caption", "Report UI", "",
     'IF(ISBLANK([Quality Score Change]), [Latest Month Label], [Latest Month Label] & ", " & '
     'FORMAT([Quality Score Change], "+0.0;-0.0;0.0") & " vs month before")'),
    ("On Time Caption", "Report UI", "", 'FORMAT([Files Late] + 0, "0") & " late of " & FORMAT([Files Received], "0") & " received"'),
    ("Expected Caption", "Report UI", "", 'FORMAT([Files Loaded], "0") & " loaded first time"'),
    ("Late Caption", "Report UI", "", '"after the due date (10th of next month)"'),
    ("Missing Caption", "Report UI", "", '"expected but never arrived"'),
    ("Duplicate Caption", "Report UI", "", '"same SHA-256 as a file already loaded"'),
    ("Exceptions Caption", "Report UI", "",
     'VAR n = [Clients Affected] + 0\nVAR r = DISTINCTCOUNT(fact_exception[rule_id]) + 0\n'
     'RETURN FORMAT(n, "0") & IF(n = 1, " client, ", " clients, ") & FORMAT(r, "0") & IF(r = 1, " check", " checks")'),
    ("Critical Caption", "Report UI", "", '"hold the record back from production"'),
    ("Warning Caption", "Report UI", "", '"load, and are listed for the client to confirm"'),
    ("Recurring Caption", "Report UI", "", '"same check, same client, 2+ months"'),
    ("Pass Rate Caption", "Report UI", "", 'FORMAT([Records Held Back], "#,0") & " of " & '
     'FORMAT([Records Received], "#,0") & " held back"'),
    ("Policies Caption", "Report UI", "", '"each client\'s latest month in production"'),
    ("New Business Caption", "Report UI", "", '"new policies across the selection"'),
    ("Lapsed Caption", "Report UI", "", 'FORMAT([Claim Terminations], "#,0") & " more ended by a claim"'),
    ("Exposure Caption", "Report UI", "", '"ceded face amount waiting for a resend"'),
    ("Roll-forward Caption", "Report UI", "", '"opening − exits + entries − closing"'),
    ("Checks Caption", "Report UI", "", '"23 record rules + 8 file checks"'),
    ("Planted Caption", "Report UI", "", '"problems planted on purpose in the test files"'),
    ("Caught Caption", "Report UI", "", 'FORMAT([Detection Rate], "0.0%") & " detection"'),
    ("False Alarm Caption", "Report UI", "", '"clean records flagged by mistake"'),
    ("Decision Colour", "Report UI", "",
     f'SWITCH(SELECTEDVALUE(dim_decision[decision]), "GO", "{NAVY}", "HOLD", "{MAG}", "MISSING", "{PINK}", '
     f'"REJECTED", "{SLATE}", "{SLATE}")'),
    ("Severity Colour", "Report UI", "",
     f'IF(SELECTEDVALUE(dim_rule[severity]) = "CRITICAL", "{MAG}", "{NAVY2}")'),
    ("File Status Colour", "Report UI", "",
     f'VAR d = CALCULATE(SELECTEDVALUE(fact_file[decision]), fact_file[decision] <> "REJECTED")\n'
     f'VAR c = CALCULATE(SUM(fact_file[critical_rows]), fact_file[decision] <> "REJECTED")\nRETURN SWITCH(TRUE(),\n'
     f'    d = "HOLD", "{MAG}",\n    d = "MISSING", "{PINK}",\n    d = "REJECTED", "{SLATE}",\n'
     f'    d = "GO" && c > 0, "{PALE}",\n    d = "GO", "{NAVY}",\n'
     f'    CALCULATE(COUNTROWS(fact_file), fact_file[decision] = "REJECTED") > 0, "{SLATE}",\n    BLANK())'),
    ("File Status Font", "Report UI", "",
     'VAR d = CALCULATE(SELECTEDVALUE(fact_file[decision]), fact_file[decision] <> "REJECTED")\n'
     'VAR c = CALCULATE(SUM(fact_file[critical_rows]), fact_file[decision] <> "REJECTED")\n'
     f'RETURN IF(d = "GO" && c > 0 || d = "MISSING", "{INK}", "#FFFFFF")'),
    ("Quality Colour", "Report UI", "",
     f'VAR q = [Quality Score]\nRETURN SWITCH(TRUE(), ISBLANK(q), BLANK(), q >= 95, "{NAVY}", q >= 85, "{NAVY2}", '
     f'q >= 75, "{PINK}", "{MAG}")'),
    ("Exception Heat", "Report UI", "",
     f'VAR n = [Exceptions]\nRETURN SWITCH(TRUE(), ISBLANK(n), BLANK(), n >= 20, "{NAVY}", n >= 5, "{NAVY2}", '
     f'n >= 2, "{SLATE}", "{PALE}")'),
    ("Exception Heat Font", "Report UI", "", f'IF([Exceptions] >= 2, "#FFFFFF", "{INK}")'),
    ("Quality Font", "Report UI", "", f'IF([Quality Score] >= 85, "#FFFFFF", "{INK}")'),
    ("Movement Colour", "Report UI", "", f'IF([Unexplained Movement] = 0, "{NAVY}", "{MAG}")'),
    ("Production Colour", "Report UI", "", f'IF([Critical In Production] = 0, "{NAVY}", "{MAG}")'),
    ("Overview Insight", "Report UI", "", """
VAR vTop = TOPN(1, ADDCOLUMNS(SUMMARIZE(fact_exception, dim_client[client], dim_rule[rule_name]), "@n", [Exceptions]),
             [@n], DESC)
VAR vWho = MAXX(vTop, dim_client[client])
VAR vWhat = MAXX(vTop, dim_rule[rule_name])
VAR vShare = DIVIDE(MAXX(vTop, [@n]), [Exceptions])
RETURN
    FORMAT([Files Loaded], "0") & " of " & FORMAT([Files Expected], "0") & " expected files loaded and "
        & FORMAT([Records Loaded], "#,0") & " records reached production. "
        & FORMAT([Records Held Back], "#,0") & " records failed a critical check and wait for a correction; "
        & FORMAT([Critical In Production] + 0, "0") & " reached production. "
        & IF(NOT ISBLANK(vWho), "One pattern dominates: " & LOWER(vWhat) & " at " & vWho & ", "
             & FORMAT(vShare, "0%") & " of all exceptions. That is one conversation with one client. ", "")
        & IF([Recurring Issues] > 0, FORMAT([Recurring Issues], "0")
             & " issues repeat month after month and need a decision, not another manual fix.", "")"""),
    ("Root Cause Insight", "Report UI", "", """
VAR vTopDim = TOPN(1, ADDCOLUMNS(VALUES(dim_rule[dimension]), "@n", [Exceptions]), [@n], DESC)
VAR vTopClient = TOPN(1, ADDCOLUMNS(VALUES(dim_client[client]), "@n", [Exceptions]), [@n], DESC)
RETURN
    FORMAT([Exceptions], "#,0") & " exceptions from " & FORMAT(DISTINCTCOUNT(fact_exception[rule_id]), "0")
        & " checks. " & MAXX(vTopDim, dim_rule[dimension]) & " is the largest group ("
        & FORMAT(MAXX(vTopDim, [@n]), "#,0") & "). "
        & MAXX(vTopClient, dim_client[client]) & " raises the most (" & FORMAT(MAXX(vTopClient, [@n]), "#,0") & ")."
"""),
]

TILES = [
    # (measure name, label, value expression, caption measure, accent measure or None, bar expression or None)
    ("KPI Records Received", "Records received", n0("Records Received"), "Records Caption", None, None),
    ("KPI Files Loaded", "Files loaded", 'FORMAT([Files Loaded], "0") & " of " & FORMAT([Files Expected], "0")',
     "Files Caption", None, "[Loaded First Time %]"),
    ("KPI Records Held Back", "Records held back for correction", n0("Records Held Back"), "Held Back Caption", None,
     None),
    ("KPI Critical In Production", "Critical records in production", n0("Critical In Production"),
     "Production Caption", "Production Colour", None),
    ("KPI Quality Score", "Quality score, latest month", 'FORMAT([Quality Score Latest], "0.0")', "Quality Caption",
     "Quality Colour", "DIVIDE([Quality Score Latest], 100)"),
    ("KPI Files Expected", "Files expected", n0("Files Expected"), "Expected Caption", None, None),
    ("KPI On Time", "Received on time", 'FORMAT([On Time %], "0%")', "On Time Caption", None, "[On Time %]"),
    ("KPI Files Late", "Files late", n0("Files Late"), "Late Caption", None, None),
    ("KPI Files Missing", "Files missing", n0("Files Missing"), "Missing Caption", None, None),
    ("KPI Duplicates", "Duplicates rejected", n0("Duplicates Rejected"), "Duplicate Caption", None, None),
    ("KPI Exceptions", "Exceptions", n0("Exceptions"), "Exceptions Caption", None, None),
    ("KPI Critical", "Critical", n0("Critical Exceptions"), "Critical Caption", None, None),
    ("KPI Warnings", "Warnings", n0("Warning Exceptions"), "Warning Caption", None, None),
    ("KPI Recurring", "Recurring issues", n0("Recurring Issues"), "Recurring Caption", None, None),
    ("KPI Pass Rate", "Records passing critical checks", 'FORMAT([Record Pass Rate], "0.0%")', "Pass Rate Caption",
     None, "[Record Pass Rate]"),
    ("KPI Policies", "Active policies in production", n0("Policies Loaded Latest"), "Policies Caption", None, None),
    ("KPI New Business", "New business", n0("New Business"), "New Business Caption", None, None),
    ("KPI Lapsed", "Lapsed", n0("Lapsed"), "Lapsed Caption", None, None),
    ("KPI Held Exposure", "Kept out until resent", 'COALESCE([Held Exposure Summary], "none")', "Exposure Caption",
     None, None),
    ("KPI Unexplained", "Unexplained movement", n0("Unexplained Movement"), "Roll-forward Caption", "Movement Colour",
     None),
    ("KPI Checks", "Checks", n0("Checks"), "Checks Caption", None, None),
    ("KPI Planted", "Problems planted", n0("Problems Planted"), "Planted Caption", None, None),
    ("KPI Caught", "Problems caught", n0("Problems Caught"), "Caught Caption", None, "[Detection Rate]"),
    ("KPI False Alarms", "False alarms", n0("False Alarms"), "False Alarm Caption", None, None),
]
for name, label, value, cap, accm, bar in TILES:
    MEASURES.append((name, "Report UI", "", svg_tile(label, value, cap, accent_measure=accm, bar_expr=bar)))
IMAGE_MEASURES = {t[0] for t in TILES}


# =====================================================================================================================
# TMDL writers
# =====================================================================================================================
def tmdl_expr(dax: str, indent: str = "\t\t\t") -> str:
    lines = dax.strip("\n").split("\n")
    if len(lines) == 1 and len(lines[0]) < 110:
        return " " + lines[0]
    return "\n" + "\n".join(indent + ln for ln in lines)


def write_semantic_model() -> None:
    if SM.exists():
        shutil.rmtree(SM)
    d = SM / "definition"
    (d / "tables").mkdir(parents=True)
    w = lambda p, s: p.write_text(s, encoding="utf-8")  # noqa: E731
    w(SM / ".platform", json.dumps({
        "$schema": f"{SCHEMA}/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "SemanticModel", "displayName": NAME},
        "config": {"version": "2.0", "logicalId": gid("sm")}}, indent=2) + "\n")
    w(SM / "definition.pbism", json.dumps({
        "$schema": f"{SCHEMA}/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2", "settings": {}}, indent=2) + "\n")
    w(d / "database.tmdl", "database\n\tcompatibilityLevel: 1606\n\n")
    w(d / "expressions.tmdl",
      f'expression DataPath = "{DEFAULT_DATA_PATH}" meta [IsParameterQuery=true, Type="Text", '
      f'IsParameterQueryRequired=true]\n\tlineageTag: {gid("DataPath")}\n\n\tannotation PBI_ResultType = Text\n\n')
    order = list(TABLES) + ["_Measures", "DataPath"]
    w(d / "model.tmdl", "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
      "\tsourceQueryCulture: en-US\n\tdataAccessOptions\n\t\tlegacyRedirects\n\t\treturnErrorValuesAsNull\n\n"
      f"annotation PBI_QueryOrder = {json.dumps(order)}\n\nannotation __PBI_TimeIntelligenceEnabled = 0\n\n"
      'annotation PBI_ProTooling = ["DevMode"]\n\n' + "".join(f"ref table {t}\n" for t in list(TABLES) + ["_Measures"]))
    rels = []
    for ft, fc, tt, tc in RELATIONSHIPS:
        rels.append(f"relationship {gid('rel', ft, fc, tt)}\n\tfromColumn: {ft}.{fc}\n\ttoColumn: {tt}.{tc}\n")
    w(d / "relationships.tmdl", "\n".join(rels))
    for t, (desc, hidden, sort_by) in TABLES.items():
        types = col_types(t)
        parts = [f"/// {desc}\ntable {t}\n\tlineageTag: {gid('table', t)}\n\n"]
        for c, (dt, _m, fmt) in types.items():
            parts.append(f"\tcolumn {c}\n\t\tdataType: {dt}\n")
            if c in hidden:
                parts.append("\t\tisHidden\n")
            if fmt and dt != "string":
                parts.append(f"\t\tformatString: {fmt}\n")
            parts.append(f"\t\tlineageTag: {gid('col', t, c)}\n\t\tsummarizeBy: none\n\t\tsourceColumn: {c}\n")
            if c in sort_by:
                parts.append(f"\t\tsortByColumn: {sort_by[c]}\n")
            if dt == "dateTime" and c in DATE_COLS:
                parts.append("\n\t\tannotation UnderlyingDateTimeDataType = Date\n")
            parts.append("\n")
        typed = ", ".join(f'{{"{c}", {m}}}' for c, (_d, m, _f) in types.items())
        parts.append(f"""\tpartition {t} = m
\t\tmode: import
\t\tsource =
\t\t\t\tlet
\t\t\t\t    Source = Csv.Document(File.Contents(DataPath & "\\powerbi\\data\\{t}.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
\t\t\t\t    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
\t\t\t\t    Typed = Table.TransformColumnTypes(Promoted, {{{typed}}}, "en-US")
\t\t\t\tin
\t\t\t\t    Typed

\tannotation PBI_ResultType = Table

""")
        w(d / "tables" / f"{t}.tmdl", "".join(parts))
    mp = [f"/// Every measure the report uses, grouped by display folder.\ntable _Measures\n"
          f"\tlineageTag: {gid('table', '_Measures')}\n\n"]
    for name, folder, fmt, dax in MEASURES:
        q = f"'{name}'" if any(ch in name for ch in " %-") else name
        mp.append(f"\tmeasure {q} ={tmdl_expr(dax)}\n")
        if fmt:
            mp.append(f"\t\tformatString: {fmt}\n")
        mp.append(f"\t\tlineageTag: {gid('measure', name)}\n")
        if name in IMAGE_MEASURES:
            mp.append("\t\tdataCategory: ImageUrl\n")
        mp.append(f"\t\tdisplayFolder: {folder}\n\n")
    mp.append(f"""\tpartition _Measures = m
\t\tmode: import
\t\tsource =
\t\t\t\tlet
\t\t\t\t    Source = #table(type table [Measures = text], {{}})
\t\t\t\tin
\t\t\t\t    Source

\tcolumn Measures
\t\tdataType: string
\t\tisHidden
\t\tlineageTag: {gid('col', '_Measures', 'Measures')}
\t\tsummarizeBy: none
\t\tsourceColumn: Measures

""")
    w(d / "tables" / "_Measures.tmdl", "".join(mp))


# =====================================================================================================================
# PBIR building blocks
# =====================================================================================================================
def lit(v):
    if isinstance(v, bool):
        return {"expr": {"Literal": {"Value": "true" if v else "false"}}}
    if isinstance(v, (int, float)):
        return {"expr": {"Literal": {"Value": f"{v}D"}}}
    return {"expr": {"Literal": {"Value": "'" + str(v).replace("'", "''") + "'"}}}


def lit_l(v: int):
    return {"expr": {"Literal": {"Value": f"{v}L"}}}


def color(hexv: str):
    return {"solid": {"color": lit(hexv)}}


def mref(name: str):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": "_Measures"}}, "Property": name}}


def cref(table: str, col: str):
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": col}}


def mcolor(name: str):
    return {"solid": {"color": {"expr": mref(name)}}}


def proj(field: tuple, display: str | None = None, active: bool = False):
    kind, a, b = field
    f = cref(a, b) if kind == "c" else mref(a)
    ref = f"{a}.{b}" if kind == "c" else f"_Measures.{a}"
    p = {"field": f, "queryRef": ref, "nativeQueryRef": b if kind == "c" else a}
    if display:
        p["displayName"] = display
    if active:
        p["active"] = True
    return p


def C(table, col):  # column field
    return ("c", table, col)


def M(name):  # measure field
    return ("m", name, None)


def container_objects(title: str | None, alt: str, subtitle: str | None = None, show_bg: bool = True) -> dict:
    o = {"general": [{"properties": {"altText": lit(alt)}}]}
    if title:
        o["title"] = [{"properties": {"text": lit(title), "show": lit(True)}}]
        if subtitle:
            o["subTitle"] = [{"properties": {"text": lit(subtitle), "show": lit(True)}}]
    else:
        o["title"] = [{"properties": {"show": lit(False)}}]
    if not show_bg:
        o["background"] = [{"properties": {"show": lit(False)}}]
        o["border"] = [{"properties": {"show": lit(False)}}]
        o["dropShadow"] = [{"properties": {"show": lit(False)}}]
        o["padding"] = [{"properties": {k: lit(0) for k in ("top", "bottom", "left", "right")}}]
    return o


class Page:
    def __init__(self, name: str, display: str, title: str, question: str):
        self.name, self.display, self.title, self.question = name, display, title, question
        self.visuals: list[dict] = []
        self.binding = None
        self.filters = []
        self.z = 1000

    def add(self, vname: str, x, y, w, h, visual: dict, filters: list | None = None):
        self.z += 10
        v = {"$schema": VC_SCHEMA, "name": vname,
             "position": {"x": x, "y": y, "z": self.z, "height": h, "width": w, "tabOrder": self.z},
             "visual": visual}
        if filters:
            v["filterConfig"] = {"filters": filters}
        self.visuals.append(v)


def tile(page: Page, vname: str, x, y, measure: str, alt: str, w=240, h=96):
    page.add(vname, x, y, w, h, {
        "visualType": "image",
        "objects": {"image": [{"properties": {"sourceType": lit("imageUrl"), "sourceUrl": {"expr": mref(measure)},
                                              "fit": lit("Fit")}}]},
        "visualContainerObjects": container_objects(None, alt, show_bg=False)})


def textbox(page: Page, vname, x, y, w, h, runs: list[tuple[str, str, str, str]], alt: str, card: bool = False):
    """runs: (text, font, size, colour) - one paragraph per run. card=True draws it on a white rounded card."""
    paragraphs = [{"textRuns": [{"value": t, "textStyle": {"fontFamily": f, "fontSize": s, "color": c}}]}
                  for t, f, s, c in runs]
    vco = container_objects(None, alt, show_bg=False)
    if card:
        vco["background"] = [{"properties": {"show": lit(True), "color": color(CARD), "transparency": lit(0)}}]
        vco["border"] = [{"properties": {"show": lit(True), "color": color(LINE), "radius": lit(10)}}]
        vco["padding"] = [{"properties": {k: lit(14) for k in ("top", "bottom", "left", "right")}}]
    page.add(vname, x, y, w, h, {
        "visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": paragraphs}}]},
        "visualContainerObjects": vco})


def card_text(page: Page, vname, x, y, w, h, measure: str, title: str | None, alt: str, size=10, show_bg=True,
              colour=INK):
    page.add(vname, x, y, w, h, {
        "visualType": "card",
        "query": {"queryState": {"Values": {"projections": [proj(M(measure))]}}},
        "objects": {"labels": [{"properties": {"fontSize": lit(size), "fontFamily": lit("Segoe UI"),
                                               "color": color(colour)}}],
                    "wordWrap": [{"properties": {"show": lit(True)}}],
                    "categoryLabels": [{"properties": {"show": lit(False)}}]},
        "visualContainerObjects": container_objects(title, alt, show_bg=show_bg),
        "drillFilterOtherVisuals": True})


def slicer(page: Page, vname, x, y, w, h, field: tuple, title: str, alt: str):
    page.add(vname, x, y, w, h, {
        "visualType": "slicer",
        "query": {"queryState": {"Values": {"projections": [proj(field, display=title, active=True)]}}},
        "objects": {"data": [{"properties": {"mode": lit("Dropdown")}}],
                    "header": [{"properties": {"show": lit(True), "fontColor": color(MUTED), "textSize": lit(9)}}],
                    "selection": [{"properties": {"selectAllCheckboxEnabled": lit(True)}}]},
        "visualContainerObjects": {**container_objects(None, alt),
                                   "padding": [{"properties": {k: lit(6) for k in ("top", "bottom", "left", "right")}}]},
        "drillFilterOtherVisuals": True})


def nav_button(page: Page, vname, x, y, w, h, label: str, target: str, active: bool, alt: str):
    fill = MAG if active else CARD
    font = "#FFFFFF" if active else INK
    page.add(vname, x, y, w, h, {
        "visualType": "actionButton",
        "objects": {
            # Desktop reads each on/off toggle from an entry with no state selector; per-state entries style it.
            "icon": [{"properties": {"show": lit(False)}}],
            "text": [{"properties": {"show": lit(True)}},
                     {"properties": {"text": lit(label), "fontColor": color(font), "fontSize": lit(10),
                                     "bold": lit(active)}, "selector": {"id": "default"}}],
            "fill": [{"properties": {"show": lit(True)}},
                     {"properties": {"fillColor": color(fill), "transparency": lit(0)},
                      "selector": {"id": "default"}},
                     {"properties": {"fillColor": color(MAG if active else PALE),
                                     "transparency": lit(0)}, "selector": {"id": "hover"}}],
            "outline": [{"properties": {"show": lit(True)}},
                        {"properties": {"lineColor": color(MAG if active else LINE),
                                        "weight": lit(1)}, "selector": {"id": "default"}}],
            "shape": [{"properties": {"tileShape": lit("rectangleRounded"), "roundEdge": lit_l(8)}}]},
        "visualContainerObjects": {
            "visualLink": [{"properties": {"show": lit(True), "type": lit("PageNavigation"),
                                           "navigationSection": lit(target),
                                           "tooltip": lit(f"Go to {label}. Ctrl+click in Power BI Desktop, "
                                                          "click in the Power BI service")}}],
            **container_objects(None, alt, show_bg=False)}})


def back_button(page: Page, vname, x, y, w, h):
    page.add(vname, x, y, w, h, {
        "visualType": "actionButton",
        "objects": {
            "icon": [{"properties": {"show": lit(False)}}],
            "text": [{"properties": {"show": lit(True)}},
                     {"properties": {"text": lit("‹  Back"), "fontColor": color(INK), "fontSize": lit(10)},
                      "selector": {"id": "default"}}],
            "fill": [{"properties": {"show": lit(True)}},
                     {"properties": {"fillColor": color(CARD), "transparency": lit(0)}, "selector": {"id": "default"}}],
            "outline": [{"properties": {"show": lit(True)}},
                        {"properties": {"lineColor": color(LINE), "weight": lit(1)}, "selector": {"id": "default"}}],
            "shape": [{"properties": {"tileShape": lit("rectangleRounded"), "roundEdge": lit_l(8)}}]},
        "visualContainerObjects": {
            "visualLink": [{"properties": {"show": lit(True), "type": lit("Back"),
                                           "tooltip": lit("Back to the page you drilled from. Ctrl+click in Desktop")}}],
            **container_objects(None, "Button. Returns to the page you drilled through from.", show_bg=False)}})


def chart(page: Page, vname, x, y, w, h, vtype: str, category: tuple, values: list[tuple], title: str, alt: str,
          subtitle: str | None = None, series: tuple | None = None, colour_measure: str | None = None,
          series_colours: dict | None = None, labels: bool = True, sort_desc_by: tuple | None = None,
          legend: bool = False):
    qs = {"Category": {"projections": [proj(category, active=True)]},
          "Y": {"projections": [proj(v) for v in values]}}
    if series:
        qs["Series"] = {"projections": [proj(series)]}
    query = {"queryState": qs}
    if sort_desc_by:
        kind, a, b = sort_desc_by
        query["sortDefinition"] = {"sort": [{"field": cref(a, b) if kind == "c" else mref(a),
                                             "direction": "Descending"}], "isDefaultSort": True}
    cat_axis = {"showAxisTitle": lit(False)}
    if vtype == "clusteredBarChart":
        cat_axis["maxMarginFactor"] = lit_l(45)  # room for long category names on horizontal bars
    objects = {"labels": [{"properties": {"show": lit(labels)}}],
               "categoryAxis": [{"properties": cat_axis}],
               "valueAxis": [{"properties": {"showAxisTitle": lit(False)}}],
               "legend": [{"properties": {"show": lit(legend or bool(series) or len(values) > 1)}}]}
    if colour_measure:
        objects["dataPoint"] = [{"selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}]},
                                 "properties": {"fill": mcolor(colour_measure)}}]
    if series_colours:
        objects["dataPoint"] = [{"selector": {"metadata": f"_Measures.{m}"}, "properties": {"fill": color(c)}}
                                for m, c in series_colours.items()]
    page.add(vname, x, y, w, h, {
        "visualType": vtype, "query": query, "objects": objects,
        "visualContainerObjects": container_objects(title, alt, subtitle), "drillFilterOtherVisuals": True})


def matrix(page: Page, vname, x, y, w, h, rows: list[tuple], columns: list[tuple], values: list[tuple], title: str,
           alt: str, subtitle: str | None = None, back_measure: str | None = None, font_measure: str | None = None,
           totals: bool = False):
    label = {"client": "Client", "month_label": "Month", "file_type_label": "File", "dimension": "Dimension",
             "currency": "Currency"}
    qs = {"Rows": {"projections": [proj(r, display=label.get(r[2]), active=True) for r in rows]},
          "Values": {"projections": [proj(v) for v in values]}}
    if columns:
        qs["Columns"] = {"projections": [proj(c, display=label.get(c[2]), active=True) for c in columns]}
    objects = {"columnHeaders": [{"properties": {"autoSizeColumnWidth": lit(True), "alignment": lit("Center")}}],
               "subTotals": [{"properties": {"rowSubtotals": lit(totals), "columnSubtotals": lit(totals)}}],
               "values": []}
    vm = values[0]
    sel = {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"_Measures.{vm[1]}"}
    props = {}
    if back_measure:
        props["backColor"] = mcolor(back_measure)
    if font_measure:
        props["fontColor"] = mcolor(font_measure)
    if props:
        objects["values"].append({"properties": props, "selector": sel})
    objects["values"].append({"properties": {"fontSize": lit(9)}})
    page.add(vname, x, y, w, h, {
        "visualType": "pivotTable", "query": {"queryState": qs}, "objects": objects,
        "visualContainerObjects": container_objects(title, alt, subtitle), "drillFilterOtherVisuals": True})


def table(page: Page, vname, x, y, w, h, columns: list[tuple[tuple, str]], title: str, alt: str,
          subtitle: str | None = None, sort: tuple | None = None, descending: bool = True):
    query = {"queryState": {"Values": {"projections": [proj(f, d) for f, d in columns]}}}
    if sort:
        kind, a, b = sort
        query["sortDefinition"] = {"sort": [{"field": cref(a, b) if kind == "c" else mref(a),
                                             "direction": "Descending" if descending else "Ascending"}],
                                   "isDefaultSort": True}
    page.add(vname, x, y, w, h, {
        "visualType": "tableEx", "query": query,
        "objects": {"total": [{"properties": {"totals": lit(False)}}],
                    "values": [{"properties": {"fontSize": lit(9)}}],
                    "columnHeaders": [{"properties": {"autoSizeColumnWidth": lit(True)}}]},
        "visualContainerObjects": container_objects(title, alt, subtitle), "drillFilterOtherVisuals": True})


# =====================================================================================================================
# Report pages
# =====================================================================================================================
HELP = {
    "p_overview": "Read the five tiles first, then the quality grid (navy is good, magenta needs attention), what "
                  "was kept out of production, and the written summary. Pick a client or month at the top to filter "
                  "every visual.",
    "p_intake": "One cell per client, month and file. Navy loaded; pale loaded with some records held back; magenta "
                "held; pink missing. The table lists every file that did not load and why.",
    "p_exceptions": "Bars show exceptions by check, largest first (magenta critical, blue warning). Click a bar or "
                    "cell to filter the page. Right-click a check, Drill through, Exception detail, to see records.",
    "p_detail": "Every exception record. Reached by drill-through, it shows only the check or client you came from; "
                "opened directly, it shows all. Back returns to where you were.",
    "p_portfolio": "What reached production, by client in its treaty currency. The roll-forward must tie: opening "
                   "minus exits plus entries equals closing, so Unexplained should be 0.",
    "p_controls": "Proof the checks work: problems were planted on purpose, and each check is scored on finding "
                  "them. Equal bars mean every planted problem was caught; false alarms should be 0.",
}

LOOK = {
    "p_overview": "Look for: critical records in production at 0, and any magenta cell in the quality grid.",
    "p_intake": "Look for: magenta (held) and pink (missing) cells, and files more than a few days late.",
    "p_exceptions": "Look for: one check or one client dominating the bars, and anything that repeats every month.",
    "p_detail": "Look for: the same detail on many records, which usually points to one root cause.",
    "p_portfolio": "Look for: unexplained movement other than 0, and a client missing a month (its file was held).",
    "p_controls": "Look for: any gap between planted and caught bars, and false alarms above 0.",
}

PAGES = [
    ("p_overview", "Overview", "Retro client data intake: quarter overview",
     "Is this quarter's client data complete, checked and safe to use?"),
    ("p_intake", "File intake", "File intake and timeliness", "Did every file arrive, on time and intact?"),
    ("p_exceptions", "Exceptions", "Exceptions and root cause", "What failed, where, and is it the same problem again?"),
    ("p_detail", "Exception detail", "Exception detail", "Every record behind a check. Drill through here from any check."),
    ("p_portfolio", "Portfolio", "Portfolio and roll-forward", "What reached production, and does the inforce tie out?"),
    ("p_controls", "Controls", "Controls and testing", "Does the control itself work? Measured, not claimed."),
]


def help_button(page: Page, text: str) -> None:
    """Opens the guide page; its tooltip also says how to read the current page."""
    page.add(f"{page.name}_help", 1096, 96, 160, 28, {
        "visualType": "actionButton",
        "objects": {
            "icon": [{"properties": {"show": lit(False)}}],
            "text": [{"properties": {"show": lit(True)}},
                     {"properties": {"text": lit("ⓘ  How to read this page"), "fontColor": color(NAVY2),
                                     "fontSize": lit(9)}, "selector": {"id": "default"}}],
            "fill": [{"properties": {"show": lit(True)}},
                     {"properties": {"fillColor": color(PALE), "transparency": lit(0)}, "selector": {"id": "default"}}],
            "outline": [{"properties": {"show": lit(False)}}],
            "shape": [{"properties": {"tileShape": lit("rectangleRounded"), "roundEdge": lit_l(14)}}]},
        "visualContainerObjects": {
            "visualLink": [{"properties": {"show": lit(True), "type": lit("PageNavigation"),
                                           "navigationSection": lit(GUIDE_PAGE[0]),
                                           "tooltip": lit(text + "  Click for the guide to every page.")}}],
            **container_objects(None, "Button. Opens the guide to reading every page of this report.",
                                show_bg=False)}})


GUIDE_PAGE = ("p_guide", "Guide", "How to read this report",
              "Six pages, one question each. Start at the Overview; every page filters by Client and Month.")


def guide_page(page: Page) -> None:
    w, h, gap = 404, 236, 12
    for i, (pname, short_name, _title, question) in enumerate(PAGES):
        x, y = 24 + (i % 3) * (w + gap), 136 + (i // 3) * (h + gap)
        textbox(page, f"gd_card{i}", x, y, w, h, [
            (f"{i + 1}. {short_name}", "Segoe UI Semibold", "13pt", INK),
            (question, "Segoe UI Semibold", "10pt", MAG),
            (HELP[pname], "Segoe UI", "10pt", MUTED),
            (LOOK[pname], "Segoe UI", "10pt", INK)],
            f"Guide card for the {short_name} page: {question} {HELP[pname]} {LOOK[pname]}", card=True)
        nav_button(page, f"gd_open{i}", x + w - 112, y + h - 40, 98, 28, "Open  ›", pname, False,
                   f"Button. Go to the {short_name} page.")
    textbox(page, "gd_colours", 24, 632, 1232, 72, [
        ("Colours mean the same on every page: navy = loaded or good · magenta = held or needs attention · "
         "pink = missing · slate = duplicate.", "Segoe UI", "10pt", INK),
        ("Buttons: Ctrl+click in Power BI Desktop, a plain click in the Power BI service.", "Segoe UI", "10pt", MUTED)],
        "Text explaining the colours used on every page and how to use the buttons.", card=True)


def header(page: Page, idx: int) -> None:
    textbox(page, f"{page.name}_title", 24, 12, 760, 36,
            [(page.title, "Segoe UI Semibold", "20pt", INK)], f"Page title. {page.title}.")
    textbox(page, f"{page.name}_question", 24, 46, 760, 22,
            [(page.question, "Segoe UI", "11pt", MUTED)], f"Page question. {page.question}")
    card_text(page, f"{page.name}_selection", 16, 66, 440, 24, "Selection Label", None,
              "Shows which clients and months the page is filtered to.", size=9, show_bg=False, colour=SLATE)
    slicer(page, f"{page.name}_client", 856, 14, 196, 58, C("dim_client", "client"), "Client",
           "Slicer. Filters the page by client.")
    slicer(page, f"{page.name}_month", 1064, 14, 192, 58, C("dim_period", "month_label"), "Month",
           "Slicer. Filters the page by month.")
    x = 24
    for i, (pname, short_name, *_rest) in enumerate(PAGES):
        w = 128 if len(short_name) < 12 else 148
        nav_button(page, f"{page.name}_nav{i}", x, 96, w, 28, short_name, pname, i == idx,
                   f"Button. Go to the {short_name} page." + (" This is the current page." if i == idx else ""))
        x += w + 8
    help_button(page, HELP.get(page.name, "Guide to every page of this report."))


def build_pages() -> list[Page]:
    pages = [Page(*p) for p in PAGES]
    ov, intake, exc, det, port, ctl = pages
    for i, p in enumerate(pages):
        header(p, i)
    gd = Page(*GUIDE_PAGE)
    header(gd, -1)
    guide_page(gd)
    TY, TW, TG = 136, 240, 13  # tiles row: y, width, gap
    tx = [24 + i * (TW + TG) for i in range(5)]

    # ---------------- Overview
    for i, (m, alt) in enumerate([
            ("KPI Records Received", "KPI tile: records received this quarter and from how many files and clients."),
            ("KPI Files Loaded", "KPI tile: files loaded out of files expected, with held, missing and duplicates."),
            ("KPI Records Held Back", "KPI tile: records held back for correction, split by loaded and held files."),
            ("KPI Critical In Production", "KPI tile: records with a critical issue that reached production."),
            ("KPI Quality Score", "KPI tile: average quality score in the latest month and the change.")]):
        tile(ov, f"ov_kpi{i}", tx[i], TY, m, alt)
    matrix(ov, "ov_quality", 24, 246, 600, 222, [C("dim_client", "client")], [C("dim_period", "month_label")],
           [M("Quality Score")], "Quality score by client and month",
           "Matrix of the quality score for each client and month, coloured from navy (95 and above) to magenta.",
           subtitle="Equal parts: records passing critical checks, controls agreeing, on time, loaded",
           back_measure="Quality Colour", font_measure="Quality Font")
    chart(ov, "ov_exposure", 636, 246, 620, 222, "clusteredBarChart", C("dim_client", "client"), [M("Ceded Held")],
          "Kept out of production until the client resends",
          "Bar chart of ceded face amount on held files by client, in each treaty's own currency.",
          subtitle="Ceded face amount on held inforce files, in each treaty's currency",
          sort_desc_by=M("Ceded Held"))
    chart(ov, "ov_outcomes", 24, 480, 600, 224, "columnChart", C("dim_period", "month_label"),
          [M("Files Loaded"), M("Files Held"), M("Files Missing"), M("Duplicates Rejected")],
          "What happened to every expected file",
          "Stacked column chart of files loaded, held, missing and rejected as duplicates, by month.",
          series_colours={"Files Loaded": NAVY, "Files Held": MAG, "Files Missing": PINK,
                          "Duplicates Rejected": SLATE})
    card_text(ov, "ov_insight", 636, 480, 620, 224, "Overview Insight", "What this quarter is telling you",
              "Card with a written summary of the quarter, computed from the current filters.", size=11)

    # ---------------- File intake
    for i, (m, alt) in enumerate([
            ("KPI Files Expected", "KPI tile: files expected and loaded first time."),
            ("KPI On Time", "KPI tile: share of received files that arrived by the due date."),
            ("KPI Files Late", "KPI tile: files received after the due date."),
            ("KPI Files Missing", "KPI tile: expected files that never arrived."),
            ("KPI Duplicates", "KPI tile: files rejected because they were exact duplicates.")]):
        tile(intake, f"in_kpi{i}", tx[i], TY, m, alt)
    matrix(intake, "in_status", 24, 246, 1232, 250, [C("dim_client", "client")],
           [C("dim_period", "month_label"), C("dim_file_type", "file_type_label")], [M("File Status")],
           "Every expected file, every month",
           "Matrix with one cell per client, month and file type showing whether the file loaded, loaded with "
           "records held back, was held, missing or a duplicate.",
           subtitle="Navy loaded · pale loaded with records held back · magenta held · pink missing",
           back_measure="File Status Colour", font_measure="File Status Font")
    chart(intake, "in_late", 836, 508, 420, 196, "clusteredBarChart", C("dim_client", "client"),
          [M("Files Late"), M("Files Missing")], "Late and missing files by client",
          "Bar chart of late and missing files for each client.",
          series_colours={"Files Late": NAVY2, "Files Missing": PINK}, sort_desc_by=M("Files Late"))
    table(intake, "in_notloaded", 24, 508, 800, 196,
          [(C("fact_file", "file_name"), "File"), (C("dim_client", "client"), "Client"),
           (C("dim_period", "month_label"), "Month"), (C("dim_decision", "decision_label"), "Outcome"),
           (C("fact_file", "days_late"), "Days late"), (M("Outcome Reason"), "Reason")],
          "Files that did not load, and why",
          "Table of every file that was held, missing or rejected, with the reason.",
          subtitle="Each one has a specific request to the client in the follow-up email")

    # ---------------- Exceptions
    for i, (m, alt) in enumerate([
            ("KPI Exceptions", "KPI tile: exceptions raised, across how many clients and checks."),
            ("KPI Critical", "KPI tile: critical exceptions, which hold records back."),
            ("KPI Warnings", "KPI tile: warnings, which load and are listed for the client."),
            ("KPI Recurring", "KPI tile: checks failing for the same client in two or more months."),
            ("KPI Pass Rate", "KPI tile: share of records passing every critical check.")]):
        tile(exc, f"ex_kpi{i}", tx[i], TY, m, alt)
    chart(exc, "ex_bycheck", 24, 246, 520, 458, "clusteredBarChart", C("dim_rule", "rule_label"), [M("Exceptions")],
          "Exceptions by check",
          "Bar chart of exceptions for each check, magenta for critical and blue for warning, largest first.",
          subtitle="Magenta critical, blue warning. Right-click a bar, Drill through, Exception detail",
          colour_measure="Severity Colour", sort_desc_by=M("Exceptions"))
    matrix(exc, "ex_heat", 556, 246, 700, 290, [C("dim_rule", "dimension")], [C("dim_client", "client")],
           [M("Exceptions")], "Where the problems sit: data quality dimension by client",
           "Heat matrix of exceptions by data quality dimension and client.",
           back_measure="Exception Heat", font_measure="Exception Heat Font", totals=True)
    table(exc, "ex_recurring", 556, 548, 420, 156,
          [(C("dim_client", "client"), "Client"), (C("dim_rule", "rule_name"), "Check"),
           (C("fact_recurring", "months_seen"), "Months")],
          "Repeating every month: needs a decision", "Table of checks that failed for the same client in two or "
          "more months.", sort=C("fact_recurring", "months_seen"))
    card_text(exc, "ex_insight", 988, 548, 268, 156, "Root Cause Insight", "In short",
              "Card with a written summary of where the exceptions concentrate.", size=10)

    # ---------------- Exception detail (drill-through target)
    back_button(det, "dt_back", 1160, 136, 96, 30)
    card_text(det, "dt_count", 24, 132, 1120, 36, "Exceptions Caption", None,
              "Shows how many clients and checks the records below come from.", size=11, show_bg=False, colour=MUTED)
    table(det, "dt_table", 24, 176, 1232, 528,
          [(C("dim_client", "client"), "Client"), (C("dim_period", "month_label"), "Month"),
           (C("dim_file_type", "file_type_label"), "File"), (C("dim_rule", "rule_id"), "Check"),
           (C("dim_rule", "rule_name"), "What failed"), (C("dim_rule", "severity"), "Severity"),
           (C("fact_exception", "record_key"), "Record"), (M("Exception Detail"), "Detail")],
          "Every exception record", "Table of each exception: client, month, file, check, severity, record and detail.",
          subtitle="Filtered by the check or client you drilled through from; otherwise every exception",
          sort=C("dim_rule", "rule_id"), descending=False)
    filt_rule, filt_client = short("dt", "rule"), short("dt", "client")
    det.filters = [
        {"name": filt_rule, "field": cref("dim_rule", "rule_label"), "type": "Categorical", "howCreated": "Drillthrough"},
        {"name": filt_client, "field": cref("dim_client", "client"), "type": "Categorical",
         "howCreated": "Drillthrough"}]
    det.binding = {"name": gid("binding", "detail"), "type": "Drillthrough", "parameters": [
        {"name": gid("param", "rule"), "boundFilter": filt_rule, "fieldExpr": cref("dim_rule", "rule_label")},
        {"name": gid("param", "client"), "boundFilter": filt_client, "fieldExpr": cref("dim_client", "client")}]}

    # ---------------- Portfolio
    for i, (m, alt) in enumerate([
            ("KPI Policies", "KPI tile: active policies loaded in the latest month."),
            ("KPI New Business", "KPI tile: new policies across the selection."),
            ("KPI Lapsed", "KPI tile: lapsed policies, and how many more ended with a claim."),
            ("KPI Held Exposure", "KPI tile: ceded face amount on held files, by treaty currency."),
            ("KPI Unexplained", "KPI tile: unexplained inforce movement; zero means the roll-forward ties.")]):
        tile(port, f"pf_kpi{i}", tx[i], TY, m, alt)
    table(port, "pf_loaded", 24, 246, 760, 250,
          [(C("dim_client", "client"), "Client"), (C("dim_client", "currency"), "Currency"),
           (C("dim_period", "month_label"), "Month"), (M("Policies Loaded"), "Policies"),
           (M("Ceded Loaded"), "Ceded face amount"), (M("Premium Loaded"), "Premium"), (M("Claims Loaded"), "Claims")],
          "What reached production", "Table of policies, ceded face amount, premium and claims loaded to production "
          "by client and month, in each treaty's currency.",
          subtitle="In each treaty's currency; a month whose inforce file was held has no row until the client resends",
          sort=C("dim_client", "client"), descending=False)
    chart(port, "pf_trend", 796, 246, 460, 250, "lineChart", C("dim_period", "month_label"), [M("Closing Active")],
          "Closing active policies", "Line chart of closing active policies by month for each client.",
          series=C("dim_client", "client"), labels=False, legend=True)
    table(port, "pf_roll", 24, 508, 1232, 196,
          [(C("dim_client", "client"), "Client"), (C("dim_period", "month_label"), "Month"),
           (M("Opening Active"), "Opening"), (M("Lapsed"), "Lapsed"), (M("Claim Terminations"), "Claims"),
           (M("New Business"), "New"), (M("Late Reported"), "Late reported"), (M("Disappeared"), "Disappeared"),
           (M("Closing Active"), "Closing"), (M("Unexplained Movement"), "Unexplained")],
          "Inforce roll-forward", "Table of the monthly inforce roll-forward for each client, with the unexplained "
          "difference.", subtitle="Opening − lapsed − claims + new + late reported − disappeared = closing",
          sort=C("dim_period", "month_label"), descending=False)

    # ---------------- Controls
    for i, (m, alt) in enumerate([
            ("KPI Checks", "KPI tile: number of checks, record rules and file checks."),
            ("KPI Planted", "KPI tile: problems planted on purpose in the test files."),
            ("KPI Caught", "KPI tile: planted problems caught, and the detection rate."),
            ("KPI False Alarms", "KPI tile: clean records flagged by mistake."),
            ("KPI Critical In Production", "KPI tile: records with a critical issue that reached production.")]):
        tile(ctl, f"ct_kpi{i}", tx[i], TY, m, alt)
    chart(ctl, "ct_detect", 24, 246, 600, 458, "clusteredBarChart", C("dim_rule", "rule_label"),
          [M("Problems Planted"), M("Problems Caught")], "Planted and caught, by check",
          "Bar chart comparing problems planted and problems caught for every check.",
          subtitle="Equal bars mean every planted problem was found",
          series_colours={"Problems Planted": PALE, "Problems Caught": NAVY}, sort_desc_by=M("Problems Planted"))
    table(ctl, "ct_rules", 636, 246, 620, 330,
          [(C("dim_rule", "rule_id"), "Check"), (C("dim_rule", "rule_name"), "What it tests"),
           (C("dim_rule", "file_type"), "File"), (C("dim_rule", "severity"), "Severity"),
           (C("dim_rule", "dimension"), "Dimension"), (M("Exceptions"), "Raised")],
          "The rule catalogue", "Table of every check with its file type, severity, data quality dimension and "
          "exceptions raised.", sort=C("dim_rule", "rule_id"), descending=False)
    textbox(ctl, "ct_method", 636, 588, 620, 116, [
        ("How this is tested", "Segoe UI Semibold", "11pt", INK),
        ("The generator plants known problems in the synthetic client files and writes an answer key. Every run "
         "scores the checks against it: a problem counts as caught only when the right check flags the right record. "
         "The same run on a clean data set must raise nothing. The Python test suite repeats this on several "
         "random seeds in CI.", "Segoe UI", "10pt", MUTED)],
        "Text explaining how planted problems, the answer key and the tests measure the control.")
    return pages + [gd]


THEME = {
    "name": "RetroIntakeLight",
    "dataColors": [NAVY, MAG, SLATE, NAVY2, PINK, "#5B7DB1", "#B5426E", "#9AA5C4"],
    "good": NAVY, "neutral": SLATE, "bad": MAG, "maximum": NAVY, "center": PALE, "minimum": "#FFFFFF",
    "null": LINE, "background": CARD, "secondaryBackground": BG, "foreground": INK, "tableAccent": NAVY,
    "firstLevelElements": INK, "secondLevelElements": MUTED, "thirdLevelElements": LINE, "fourthLevelElements": SLATE,
    "textClasses": {
        "title": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": INK},
        "header": {"fontFace": "Segoe UI Semibold", "fontSize": 11, "color": INK},
        "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 28, "color": INK},
        "label": {"fontFace": "Segoe UI", "fontSize": 9, "color": MUTED},
        "largeTitle": {"fontFace": "Segoe UI Semibold", "fontSize": 18, "color": INK}},
    "visualStyles": {
        "page": {"*": {"background": [{"color": {"solid": {"color": BG}}, "transparency": 0}],
                       "outspace": [{"color": {"solid": {"color": "#E9ECF3"}}, "transparency": 0}]}},
        "*": {"*": {
            "background": [{"show": True, "color": {"solid": {"color": CARD}}, "transparency": 0}],
            "border": [{"show": True, "color": {"solid": {"color": LINE}}, "radius": 10}],
            "dropShadow": [{"show": False}],
            "visualHeader": [{"show": True}],
            "title": [{"show": True, "fontFamily": "Segoe UI Semibold", "fontSize": 12,
                       "fontColor": {"solid": {"color": INK}}, "alignment": "left"}],
            "subTitle": [{"fontFamily": "Segoe UI", "fontSize": 9, "fontColor": {"solid": {"color": MUTED}},
                          "alignment": "left"}],
            "padding": [{"top": 10, "bottom": 10, "left": 12, "right": 12}],
            "categoryAxis": [{"show": True, "showAxisTitle": False, "gridlineShow": False,
                              "labelColor": {"solid": {"color": MUTED}}, "fontSize": 9}],
            "valueAxis": [{"show": True, "showAxisTitle": False, "labelColor": {"solid": {"color": MUTED}},
                           "fontSize": 9, "gridlineShow": True, "gridlineColor": {"solid": {"color": LINE}},
                           "gridlineStyle": "dotted"}],
            "legend": [{"show": True, "position": "TopRight", "showTitle": False,
                        "labelColor": {"solid": {"color": MUTED}}, "fontSize": 9}],
            "labels": [{"color": {"solid": {"color": INK}}, "fontSize": 9}]}},
        "tableEx": {"*": {"grid": [{"gridVertical": False, "gridHorizontal": True,
                                    "gridHorizontalColor": {"solid": {"color": LINE}}, "rowPadding": 4}],
                          "columnHeaders": [{"fontColor": {"solid": {"color": MUTED}}, "fontFamily": "Segoe UI Semibold",
                                             "backColor": {"solid": {"color": BG}}}]}},
        "pivotTable": {"*": {"grid": [{"gridVertical": True, "gridVerticalColor": {"solid": {"color": CARD}},
                                       "gridHorizontal": True, "gridHorizontalColor": {"solid": {"color": CARD}},
                                       "rowPadding": 3}],
                             "columnHeaders": [{"fontColor": {"solid": {"color": MUTED}},
                                                "fontFamily": "Segoe UI Semibold"}],
                             "rowHeaders": [{"fontColor": {"solid": {"color": INK}}, "fontFamily": "Segoe UI"}]}},
        "slicer": {"*": {"background": [{"show": True, "color": {"solid": {"color": CARD}}, "transparency": 0}]}},
        "image": {"*": {"background": [{"show": False}], "border": [{"show": False}], "title": [{"show": False}],
                        "visualHeader": [{"show": False}]}},
        "textbox": {"*": {"background": [{"show": False}], "border": [{"show": False}],
                          "visualHeader": [{"show": False}]}},
        "actionButton": {"*": {"visualHeader": [{"show": False}]}},
    },
}


def write_report() -> None:
    if RP.exists():
        shutil.rmtree(RP)
    d = RP / "definition"
    (d / "pages").mkdir(parents=True)
    res = RP / "StaticResources" / "RegisteredResources"
    res.mkdir(parents=True)

    def w(p: Path, obj) -> None:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    w(RP / ".platform", {"$schema": f"{SCHEMA}/gitIntegration/platformProperties/2.0.0/schema.json",
                         "metadata": {"type": "Report", "displayName": NAME},
                         "config": {"version": "2.0", "logicalId": gid("report")}})
    w(RP / "definition.pbir", {"$schema": f"{SCHEMA}/item/report/definitionProperties/2.0.0/schema.json",
                               "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    w(res / "RetroIntakeLight.json", THEME)
    rv = {"visual": "1.8.97", "report": "2.0.97", "page": "1.3.97"}
    w(d / "report.json", {
        "$schema": f"{SCHEMA}/item/report/definition/report/3.3.0/schema.json",
        "themeCollection": {
            "baseTheme": {"name": "CY24SU10", "reportVersionAtImport": rv, "type": "SharedResources"},
            "customTheme": {"name": "RetroIntakeLight.json", "reportVersionAtImport": rv, "type": "RegisteredResources"}},
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources",
             "items": [{"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources",
             "items": [{"name": "RetroIntakeLight.json", "path": "RetroIntakeLight.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True,
                     "useEnhancedTooltips": True}})
    w(d / "version.json", {"$schema": f"{SCHEMA}/item/report/definition/versionMetadata/1.0.0/schema.json",
                           "version": "2.0.0"})
    pages = build_pages()
    w(d / "pages" / "pages.json", {"$schema": f"{SCHEMA}/item/report/definition/pagesMetadata/1.1.0/schema.json",
                                   "pageOrder": [p.name for p in pages], "activePageName": pages[0].name})
    for p in pages:
        pj = {"$schema": f"{SCHEMA}/item/report/definition/page/1.4.0/schema.json", "name": p.name,
              "displayName": p.display, "displayOption": "FitToPage", "height": 720, "width": 1280}
        if p.filters:
            pj["filterConfig"] = {"filters": p.filters}
        if p.binding:
            pj["pageBinding"] = p.binding
        w(d / "pages" / p.name / "page.json", pj)
        for v in p.visuals:
            w(d / "pages" / p.name / "visuals" / v["name"] / "visual.json", v)
    (HERE / f"{NAME}.pbip").write_text(json.dumps({
        "$schema": f"{SCHEMA}/pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
        "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}},
        indent=2) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-data", action="store_true", help="keep powerbi/data as it is")
    args = ap.parse_args()
    if not args.no_data:
        refresh_data()
    write_semantic_model()
    write_report()
    n_vis = sum(1 for _ in RP.rglob("visual.json"))
    print(f"Wrote {SM.name} ({len(TABLES) + 1} tables, {len(RELATIONSHIPS)} relationships, {len(MEASURES)} measures) "
          f"and {RP.name} ({len(PAGES)} pages and a guide page, {n_vis} visuals).")


if __name__ == "__main__":
    main()
