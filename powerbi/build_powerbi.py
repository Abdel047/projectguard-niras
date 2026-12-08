"""Genererer Power BI-projektet (PBIP) for ProjectGuard: semantisk model (model.bim) og rapport (PBIR).

Kør:  python powerbi/build_powerbi.py      (fra repo-roden; kun standardbiblioteket)
Åbn derefter powerbi/ProjectGuard.pbip i Power BI Desktop og tryk Opdater.

Datakilder:
- PostgreSQL-schemaet `analytics` (read-only views, ADR-0007) via parametrene Server og Database.
  Log ind med en bruger i rollen powerbi_reader (se docs/DEPLOYMENT.md) – aldrig med app-brugeren.
- Danmarks Statistik via Statistikbankens åbne API: BYG43 (byggeomkostningsindeks for boliger) og
  SBLON10P (standardberegnet lønindeks, virksomheder og organisationer, DB25).
Farver og tema følger docs/DESIGN_SYSTEM.md (NIRAS-inspireret, uden logo). Temaet gemmes også som
powerbi/ProjectGuard_NIRAS_theme.json, så det kan genbruges i andre rapporter.
Alle projektdata er SYNTETISKE demo-data fra MVP'en.
"""
import json
import shutil
import uuid
from pathlib import Path

BASE = Path(__file__).resolve().parent
NAME = "ProjectGuard"
REPORT = BASE / f"{NAME}.Report"
MODEL_DIR = BASE / f"{NAME}.SemanticModel"
DEFINITION = REPORT / "definition"
PAGES = DEFINITION / "pages"
THEME_FILE = "ProjectGuard.json"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
VISUAL_SCHEMA = f"{SCHEMA}/visualContainer/2.1.0/schema.json"
PAGE_SCHEMA = f"{SCHEMA}/page/1.0.0/schema.json"
PAGES_SCHEMA = f"{SCHEMA}/pagesMetadata/1.0.0/schema.json"
REPORT_SCHEMA = f"{SCHEMA}/report/1.0.0/schema.json"

# Farver fra docs/DESIGN_SYSTEM.md (aflæst i niras.dk's CSS 8/12-2026; [afl] = afledt tone)
NAVY = "#333132"        # rock-166: topbånd og overskrifter
INK = "#333132"         # rock-166: tekst
MUTED = "#58595B"       # rock-155: sekundær tekst
HEADER_SUB = "#D1D3D4"  # rock-122: undertekst i topbånd
PAGE_BG = "#F5F5F5"     # [afl] sidebaggrund
CARD_BORDER = "#D1D3D4" # rock-122
SPIRIT = "#004C64"      # spirit-366: primær dataserie
ACCENT = "#58C5C7"      # blue: accent
HIGH = "#BA1223"        # lava: høj risiko / kritisk
MEDIUM = "#F68B1F"      # orange: middel risiko
LOW = "#36706B"         # life-255: lav risiko

THEME = {
    "name": "ProjectGuard",
    # Neutrale serier først; rød/orange/grøn bruges kun til risiko via faste serie-farver
    "dataColors": [SPIRIT, ACCENT, MUTED, "#7195A6", "#9CC6CA", "#B1B3B6", "#2D657D", "#7CA37F"],
    "background": "#FFFFFF", "foreground": INK, "tableAccent": SPIRIT,
    "good": LOW, "neutral": MEDIUM, "bad": HIGH,
    "textClasses": {
        "callout": {"fontFace": "Segoe UI Bold", "fontSize": 22, "color": INK},
        "title": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": INK},
        "header": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": INK},
        "label": {"fontFace": "Segoe UI", "fontSize": 10, "color": MUTED},
    },
    "visualStyles": {
        "*": {"*": {
            "background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
            "border": [{"show": True, "color": {"solid": {"color": CARD_BORDER}}, "radius": 0}],
            "dropShadow": [{"show": False}],
            "padding": [{"top": 8, "bottom": 8, "left": 12, "right": 12}],
            "title": [{"show": True, "fontColor": {"solid": {"color": INK}}, "fontSize": 12}],
        }},
        "page": {"*": {
            "background": [{"color": {"solid": {"color": PAGE_BG}}, "transparency": 0}],
            "outspace": [{"color": {"solid": {"color": PAGE_BG}}, "transparency": 0}],
        }},
        "card": {"*": {"labels": [{"color": {"solid": {"color": INK}}, "fontSize": 22}],
                       "categoryLabels": [{"show": False}]}},
        "tableEx": {"*": {
            "grid": [{"gridHorizontal": True, "gridHorizontalColor": {"solid": {"color": "#D1D3D4"}}, "rowPadding": 4}],
            "columnHeaders": [{"fontColor": {"solid": {"color": INK}}, "backColor": {"solid": {"color": "#ECECEC"}}, "bold": True}],
        }},
    },
}


# ---------------------------------------------------------------- semantisk model
def pg_partition(view, types):
    type_list = ",\n".join(f'        {{"{c}", {t}}}' for c, t in types)
    return ["let",
            "    Source = PostgreSQL.Database(Server, Database),",
            f'    Data = Source{{[Schema="analytics", Item="{view}"]}}[Data],',
            "    Typed = Table.TransformColumnTypes(Data, {",
            type_list,
            "    })",
            "in",
            "    Typed"]


M_TYPE = {"string": "type text", "double": "type number", "int64": "Int64.Type", "dateTime": "type datetime",
          "date": "type date", "boolean": "type logical"}


def table(name, view, cols, measures=(), description=""):
    """cols = [(kolonne, datatype, formatString|None)]. 'date' gemmes som dateTime med datoformat."""
    columns, types = [], []
    for c, dt, fmt in cols:
        col = {"name": c, "dataType": "dateTime" if dt == "date" else dt, "sourceColumn": c,
               "summarizeBy": "none" if dt in ("string", "boolean", "date", "dateTime") or c.endswith("_key") else "sum"}
        if dt == "date":
            col["formatString"] = "dd-mm-yyyy"
        if fmt:
            col["formatString"] = fmt
        if c.endswith("_id") or c == "date_key":
            col["isHidden"] = True
        columns.append(col)
        types.append((c, M_TYPE[dt]))
    t = {"name": name, "columns": columns,
         "partitions": [{"name": name, "mode": "import", "source": {"type": "m", "expression": pg_partition(view, types)}}]}
    if measures:
        t["measures"] = [{"name": n, "expression": e, "formatString": f, "displayFolder": "Mål"} for n, e, f in measures]
    if description:
        t["description"] = description
    return t


KR = "#,0 \"kr.\";-#,0 \"kr.\";#,0 \"kr.\""
PCT = "0.0 %;-0.0 %;0.0 %"
MIO = "#,0.0,,;-#,0.0,,;0.0"

dim_project = table("DimProject", "v_dim_project", [
    ("project_id", "string", None), ("project_number", "string", None), ("name", "string", None),
    ("project_type", "string", None), ("project_manager", "string", None), ("start_date", "date", None),
    ("planned_end_date", "date", None), ("status", "string", None), ("currency", "string", None),
    ("working_budget", "double", KR), ("planned_hours", "double", "#,0"), ("contract_value", "double", KR),
    ("planned_duration_days", "int64", "#,0")],
    [("Antal projekter", "COUNTROWS(DimProject)", "#,0"),
     ("Samlet working budget", "SUM(DimProject[working_budget])", KR),
     ("Samlet working budget (mio. kr.)", "DIVIDE([Samlet working budget], 1000000)", "0.0")],
    "Projekter (Project Financial Management). Syntetiske demo-data.")

fact_snapshot = table("FactSnapshot", "v_fact_financial_snapshot", [
    ("snapshot_id", "string", None), ("project_id", "string", None), ("period_end", "date", None),
    ("date_key", "int64", None), ("actual_cost", "double", KR), ("estimate_to_complete", "double", KR),
    ("estimate_at_completion", "double", KR), ("budget_variance", "double", KR), ("percent_complete", "double", "0.0"),
    ("actual_hours", "double", "#,0"), ("cost_performance_index", "double", "0.00"), ("earned_value", "double", KR),
    ("is_latest", "boolean", None)],
    [("Seneste EAC", "CALCULATE(SUM(FactSnapshot[estimate_at_completion]), FactSnapshot[is_latest] = TRUE())", KR),
     ("Forventet budgetafvigelse", "CALCULATE(SUM(FactSnapshot[budget_variance]), FactSnapshot[is_latest] = TRUE())", KR),
     ("Forventet budgetafvigelse (mio. kr.)", "DIVIDE([Forventet budgetafvigelse], 1000000)", "0.0"),
     ("Gns. CPI (seneste)", "CALCULATE(AVERAGE(FactSnapshot[cost_performance_index]), FactSnapshot[is_latest] = TRUE())", "0.00"),
     ("Projekter med EAC over budget",
      "CALCULATE(DISTINCTCOUNT(FactSnapshot[project_id]), FactSnapshot[is_latest] = TRUE(), FactSnapshot[budget_variance] < 0)", "#,0"),
     ("Faktisk omkostning", "SUM(FactSnapshot[actual_cost])", KR),
     ("Actual Cost (seneste)", "CALCULATE(SUM(FactSnapshot[actual_cost]), FactSnapshot[is_latest] = TRUE())", KR),
     ("Actual Cost (mio. kr.)", "DIVIDE([Actual Cost (seneste)], 1000000)", "0.0"),
     ("ETC (seneste)", "CALCULATE(SUM(FactSnapshot[estimate_to_complete]), FactSnapshot[is_latest] = TRUE())", KR),
     ("ETC (mio. kr.)", "DIVIDE([ETC (seneste)], 1000000)", "0.0"),
     ("EAC (mio. kr.)", "DIVIDE([Seneste EAC], 1000000)", "0.0"),
     ("Forventet overskridelse",
      "CALCULATE(-SUM(FactSnapshot[budget_variance]), FactSnapshot[is_latest] = TRUE(), FactSnapshot[budget_variance] < 0)", KR),
     ("Forventet overskridelse (mio. kr.)", "DIVIDE([Forventet overskridelse], 1000000)", "0.0"),
     ("Kontraktværdi (projekter med EAC)",
      "SUMX(DimProject, VAR e = CALCULATE(SUM(FactSnapshot[estimate_at_completion]), FactSnapshot[is_latest] = TRUE()) RETURN IF(NOT ISBLANK(e) && DimProject[contract_value] > 0, DimProject[contract_value]))", KR),
     ("Forventet bruttoavance",
      "SUMX(DimProject, VAR e = CALCULATE(SUM(FactSnapshot[estimate_at_completion]), FactSnapshot[is_latest] = TRUE()) RETURN IF(NOT ISBLANK(e) && DimProject[contract_value] > 0, DimProject[contract_value] - e))", KR),
     ("Forventet bruttoavance %", "DIVIDE([Forventet bruttoavance], [Kontraktværdi (projekter med EAC)])", PCT)],
    "Økonomiske øjebliksbilleder. Budget hentes fra DimProject, så det ikke dobbelttælles.")

fact_assessment = table("FactAssessment", "v_fact_risk_assessment", [
    ("assessment_id", "string", None), ("project_id", "string", None), ("snapshot_id", "string", None),
    ("period_end", "date", None), ("date_key", "int64", None), ("risk_type", "string", None),
    ("probability", "double", "0.00"), ("risk_level", "string", None), ("model_version", "string", None),
    ("baseline_flag", "boolean", None), ("ml_flag", "boolean", None), ("assessed_at", "dateTime", None)],
    [("Antal vurderinger", "COUNTROWS(FactAssessment)", "#,0"),
     ("Gns. risikosandsynlighed", "AVERAGE(FactAssessment[probability])", PCT),
     ("Vurderinger med høj risiko", "CALCULATE(COUNTROWS(FactAssessment), FactAssessment[risk_level] = \"HIGH\")", "#,0"),
     ("ML og EAC-regel uenige",
      "CALCULATE(COUNTROWS(FactAssessment), FILTER(FactAssessment, FactAssessment[ml_flag] <> FactAssessment[baseline_flag]))", "#,0")],
    "Risikovurderinger (Project Risk Assessment, core). ML-model på syntetiske data.")

fact_alert = table("FactAlert", "v_fact_risk_alert", [
    ("alert_id", "string", None), ("project_id", "string", None), ("risk_type", "string", None),
    ("priority", "string", None), ("status", "string", None), ("owner", "string", None),
    ("created_at", "dateTime", None), ("closed_at", "dateTime", None), ("date_key", "int64", None),
    ("days_open", "double", "0.0"), ("action_count", "int64", "#,0")],
    [("Antal alarmer", "COUNTROWS(FactAlert)", "#,0"),
     ("Åbne alarmer", "CALCULATE(COUNTROWS(FactAlert), FactAlert[status] <> \"CLOSED\")", "#,0"),
     ("Kritiske åbne alarmer",
      "CALCULATE(COUNTROWS(FactAlert), FactAlert[status] <> \"CLOSED\", FactAlert[priority] = \"CRITICAL\")", "#,0"),
     ("Alarmer uden handling", "CALCULATE(COUNTROWS(FactAlert), FactAlert[status] <> \"CLOSED\", FactAlert[action_count] = 0)", "#,0"),
     ("Gns. dage åben", "AVERAGE(FactAlert[days_open])", "0.0"),
     ("Handlinger pr. alarm", "DIVIDE(SUM(FactAlert[action_count]), COUNTROWS(FactAlert))", "0.0")],
    "Risikoalarmer (Risk Action Management).")

project_current = table("ProjectCurrent", "v_project_current", [
    ("project_id", "string", None), ("project_number", "string", None), ("name", "string", None),
    ("project_type", "string", None), ("project_manager", "string", None), ("status", "string", None),
    ("working_budget", "double", KR), ("period_end", "date", None), ("actual_cost", "double", KR),
    ("estimate_at_completion", "double", KR), ("budget_variance", "double", KR), ("percent_complete", "double", "0.0"),
    ("cost_performance_index", "double", "0.00"), ("probability", "double", "0.00"), ("risk_level", "string", None),
    ("baseline_flag", "boolean", None)],
    [("Projekter med høj risiko", "CALCULATE(COUNTROWS(ProjectCurrent), ProjectCurrent[risk_level] = \"HIGH\")", "#,0"),
     ("Andel med høj risiko", "DIVIDE([Projekter med høj risiko], COUNTROWS(ProjectCurrent))", PCT),
     ("Antal projekter (aktuel)", "COUNTROWS(ProjectCurrent)", "#,0")],
    "Læsemodel: seneste snapshot og seneste vurdering pr. projekt.")
# summering må ikke ske på aktuel-tabellens beløb på tværs af perioder; den har én række pr. projekt, så sum er korrekt.

dim_date = {
    "name": "DimDate", "description": "Datodimension genereret i Power Query.",
    "columns": [
        {"name": "Date", "dataType": "dateTime", "sourceColumn": "Date", "formatString": "dd-mm-yyyy", "summarizeBy": "none"},
        {"name": "DateKey", "dataType": "int64", "sourceColumn": "DateKey", "summarizeBy": "none", "isHidden": True},
        {"name": "År", "dataType": "int64", "sourceColumn": "År", "summarizeBy": "none", "formatString": "0"},
        {"name": "Måned", "dataType": "string", "sourceColumn": "Måned", "summarizeBy": "none"},
        {"name": "Kvartal", "dataType": "string", "sourceColumn": "Kvartal", "summarizeBy": "none"},
    ],
    "partitions": [{"name": "DimDate", "mode": "import", "source": {"type": "m", "expression": [
        "let",
        "    Start = #date(2024, 1, 1),",
        "    Days = Duration.Days(#date(2027, 12, 31) - Start) + 1,",
        "    Dates = Table.FromList(List.Dates(Start, Days, #duration(1, 0, 0, 0)), Splitter.SplitByNothing(), {\"Date\"}),",
        "    Typed = Table.TransformColumnTypes(Dates, {{\"Date\", type date}}),",
        "    Key = Table.AddColumn(Typed, \"DateKey\", each Date.Year([Date]) * 10000 + Date.Month([Date]) * 100 + Date.Day([Date]), Int64.Type),",
        "    Year = Table.AddColumn(Key, \"År\", each Date.Year([Date]), Int64.Type),",
        "    Month = Table.AddColumn(Year, \"Måned\", each Date.ToText([Date], \"yyyy-MM\"), type text),",
        "    Quarter = Table.AddColumn(Month, \"Kvartal\", each Text.From(Date.Year([Date])) & \"K\" & Text.From(Date.QuarterOfYear([Date])), type text)",
        "in",
        "    Quarter"]}}],
}

ext_cost = {
    "name": "ExtByggeomkostningsindeks",
    "description": "Danmarks Statistik, BYG43: Byggeomkostningsindeks for boliger, i alt (2021=100), fra 2020K1. Ekstern kontekst.",
    "columns": [
        {"name": "Art", "dataType": "string", "sourceColumn": "Art", "summarizeBy": "none"},
        {"name": "Kvartal", "dataType": "string", "sourceColumn": "Kvartal", "summarizeBy": "none"},
        {"name": "Indeks", "dataType": "double", "sourceColumn": "Indeks", "summarizeBy": "average", "formatString": "0.0"},
        {"name": "Kvartalsstart", "dataType": "dateTime", "sourceColumn": "Kvartalsstart", "summarizeBy": "none",
         "formatString": "yyyy-mm"},
    ],
    "measures": [{"name": "Byggeomkostningsindeks", "expression": "AVERAGE(ExtByggeomkostningsindeks[Indeks])",
                  "formatString": "0.0", "displayFolder": "Mål"}],
    "partitions": [{"name": "ExtByggeomkostningsindeks", "mode": "import", "source": {"type": "m", "expression": [
        "let",
        "    Raw = Csv.Document(Web.Contents(\"https://api.statbank.dk/v1/data/BYG43/CSV\",",
        "        [Query = [lang = \"da\", HINDEKS = \"01\", DINDEKS = \"10000\", ART = \"1002,1004,1006\", TAL = \"100\", Tid = \"*\"]]),",
        "        [Delimiter = \";\", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),",
        "    Headers = Table.PromoteHeaders(Raw, [PromoteAllScalars = true]),",
        "    Selected = Table.SelectColumns(Headers, {\"ART\", \"TID\", \"INDHOLD\"}),",
        "    Renamed = Table.RenameColumns(Selected, {{\"ART\", \"Art\"}, {\"TID\", \"Kvartal\"}, {\"INDHOLD\", \"Indeks\"}}),",
        "    Numbers = Table.TransformColumns(Renamed, {{\"Indeks\", each Number.FromText(_, \"da-DK\"), type number}}),",
        "    WithStart = Table.AddColumn(Numbers, \"Kvartalsstart\", each #date(Number.FromText(Text.Start([Kvartal], 4)),",
        "        (Number.FromText(Text.End([Kvartal], 1)) - 1) * 3 + 1, 1), type date),",
        "    Recent = Table.SelectRows(WithStart, each [Kvartalsstart] >= #date(2020, 1, 1))",
        "in",
        "    Recent"]}}],
}


ext_wage = {
    "name": "ExtLoenindeks",
    "description": ("Danmarks Statistik, SBLON10P: Standardberegnet lønindeks for virksomheder og organisationer "
                    "(DB25-brancher N, F og A-V), fra 2020K1. Ekstern kontekst – ikke NIRAS' lønudvikling."),
    "columns": [
        {"name": "Branche", "dataType": "string", "sourceColumn": "Branche", "summarizeBy": "none"},
        {"name": "Kvartal", "dataType": "string", "sourceColumn": "Kvartal", "summarizeBy": "none"},
        {"name": "Indeks", "dataType": "double", "sourceColumn": "Indeks", "summarizeBy": "average", "formatString": "0.0"},
        {"name": "Kvartalsstart", "dataType": "dateTime", "sourceColumn": "Kvartalsstart", "summarizeBy": "none",
         "formatString": "yyyy-mm"},
    ],
    "measures": [{"name": "Lønindeks", "expression": "AVERAGE(ExtLoenindeks[Indeks])",
                  "formatString": "0.0", "displayFolder": "Mål"}],
    "partitions": [{"name": "ExtLoenindeks", "mode": "import", "source": {"type": "m", "expression": [
        "let",
        "    Raw = Csv.Document(Web.Contents(\"https://api.statbank.dk/v1/data/SBLON10P/CSV\",",
        "        [Query = [lang = \"da\", BRANCHE1020 = \"N,F,A-V\", VARIA1 = \"100\", Tid = \"*\"]]),",
        "        [Delimiter = \";\", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),",
        "    Headers = Table.PromoteHeaders(Raw, [PromoteAllScalars = true]),",
        "    Selected = Table.SelectColumns(Headers, {\"BRANCHE1020\", \"TID\", \"INDHOLD\"}),",
        "    Renamed = Table.RenameColumns(Selected, {{\"BRANCHE1020\", \"Branche\"}, {\"TID\", \"Kvartal\"}, {\"INDHOLD\", \"Indeks\"}}),",
        "    Valid = Table.SelectRows(Renamed, each [Indeks] <> \"..\"),",
        "    Numbers = Table.TransformColumns(Valid, {{\"Indeks\", each Number.FromText(_, \"da-DK\"), type number}}),",
        "    WithStart = Table.AddColumn(Numbers, \"Kvartalsstart\", each #date(Number.FromText(Text.Start([Kvartal], 4)),",
        "        (Number.FromText(Text.End([Kvartal], 1)) - 1) * 3 + 1, 1), type date),",
        "    Recent = Table.SelectRows(WithStart, each [Kvartalsstart] >= #date(2020, 1, 1))",
        "in",
        "    Recent"]}}],
}


def rel(from_table, from_col, to_table, to_col):
    return {"name": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{from_table}.{from_col}->{to_table}.{to_col}")),
            "fromTable": from_table, "fromColumn": from_col, "fromCardinality": "many",
            "toTable": to_table, "toColumn": to_col, "toCardinality": "one",
            "crossFilteringBehavior": "oneDirection", "isActive": True}


MODEL = {
    "name": NAME, "compatibilityLevel": 1600,
    "model": {
        "culture": "da-DK", "defaultPowerBIDataSourceVersion": "powerBI_V3",
        "tables": [dim_project, dim_date, fact_snapshot, fact_assessment, fact_alert, project_current, ext_cost, ext_wage],
        "relationships": [
            rel("FactSnapshot", "project_id", "DimProject", "project_id"),
            rel("FactAssessment", "project_id", "DimProject", "project_id"),
            rel("FactAlert", "project_id", "DimProject", "project_id"),
            rel("ProjectCurrent", "project_id", "DimProject", "project_id"),
            rel("FactSnapshot", "date_key", "DimDate", "DateKey"),
            rel("FactAssessment", "date_key", "DimDate", "DateKey"),
            rel("FactAlert", "date_key", "DimDate", "DateKey"),
        ],
        "expressions": [
            {"name": "Server", "kind": "m",
             "expression": '"localhost:5432" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
             "description": "PostgreSQL-server (host:port). Lokalt: localhost:5432."},
            {"name": "Database", "kind": "m",
             "expression": '"projectguard" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
             "description": "Databasenavn."},
        ],
        "annotations": [{"name": "PBI_TimeIntelligenceEnabled", "value": "0"}],
    },
}


# ---------------------------------------------------------------- rapport (PBIR)
def lit(value):
    return {"expr": {"Literal": {"Value": value}}}


def text(value):
    return lit("'" + value.replace("'", "''") + "'")


def solid(color):
    return {"solid": {"color": text(color)}}


def col(entity, prop, display=None):
    ref = {"field": {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}},
           "queryRef": f"{entity}.{prop}", "nativeQueryRef": prop}
    if display:
        ref["displayName"] = display
    return ref


def measure(entity, prop, display=None):
    ref = {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}},
           "queryRef": f"{entity}.{prop}", "nativeQueryRef": prop}
    if display:
        ref["displayName"] = display
    return ref


def sort_by(ref, direction="Descending"):
    return {"sort": [{"field": ref["field"], "direction": direction}], "isDefaultSort": False}


def title(value):
    return {"title": [{"properties": {"show": lit("true"), "text": text(value), "fontSize": lit("12D"),
                                      "fontColor": solid(INK)}}]}


def paragraphs(*rows):
    out = []
    for value, size, color, bold in rows:
        style = {"fontSize": f"{size}pt", "color": color}
        if bold:
            style["fontWeight"] = "bold"
        out.append({"textRuns": [{"value": value, "textStyle": style}]})
    return out


class Page:
    def __init__(self, name, display):
        self.name, self.display, self.visuals, self.z = name, display, [], 0

    def add(self, visual_type, x, y, w, h, roles=None, caption=None, objects=None, sort=None, sync=None, container=None):
        self.z += 1
        visual = {"visualType": visual_type}
        if roles:
            visual["query"] = {"queryState": {role: {"projections": refs} for role, refs in roles.items()}}
            if sort:
                visual["query"]["sortDefinition"] = sort
        if objects:
            visual["objects"] = objects
        vco = dict(title(caption)) if caption else {}
        if container:
            vco.update(container)
        if vco:
            visual["visualContainerObjects"] = vco
        if sync:
            visual["syncGroup"] = {"groupName": sync, "fieldChanges": True, "filterChanges": True}
        self.visuals.append({"$schema": VISUAL_SCHEMA, "name": f"{self.name}_{self.z:02d}",
                             "position": {"x": x, "y": y, "z": self.z * 1000, "width": w, "height": h,
                                          "tabOrder": self.z * 1000},
                             "visual": visual})

    def header(self, heading, note):
        runs = paragraphs((heading, 17, "#FFFFFF", True), (note, 9.5, HEADER_SUB, False))
        band = {"background": [{"properties": {"show": lit("true"), "color": solid(NAVY), "transparency": lit("0D")}}],
                "border": [{"properties": {"show": lit("false")}}],
                "padding": [{"properties": {"top": lit("10D"), "left": lit("20D"), "right": lit("20D"), "bottom": lit("6D")}}]}
        self.add("textbox", 0, 0, 1280, 68, objects={"general": [{"properties": {"paragraphs": runs}}]}, container=band)

    def slicers(self):
        dropdown = {"data": [{"properties": {"mode": text("Dropdown")}}], "header": [{"properties": {"show": lit("false")}}]}
        tight = {"padding": [{"properties": {"top": lit("4D"), "left": lit("12D"), "right": lit("12D"), "bottom": lit("4D")}}]}
        self.add("slicer", 16, 76, 400, 72, {"Values": [col("DimProject", "project_type")]}, "Projekttype",
                 dropdown, sync="SyncType", container=tight)
        self.add("slicer", 428, 76, 400, 72, {"Values": [col("DimProject", "project_manager")]}, "Projektleder",
                 dropdown, sync="SyncPM", container=tight)
        self.add("slicer", 840, 76, 424, 72, {"Values": [col("DimProject", "status")]}, "Projektstatus",
                 dropdown, sync="SyncStatus", container=tight)

    def cards(self, items, y=156):
        gap, count = 12, len(items)
        width = (1248 - gap * (count - 1)) // count
        for i, (entity, name, caption) in enumerate(items):
            # Ingen automatiske visningsenheder: formatet i målet bestemmer (fx mio. kr. står i titlen)
            self.add("card", 16 + i * (width + gap), y, width, 92, {"Values": [measure(entity, name)]}, caption,
                     objects={"labels": [{"properties": {"labelDisplayUnits": lit("1D")}}]})


LABELS_ON = {"labels": [{"properties": {"show": lit("true"), "color": solid(INK)}}]}
RISK_COLORS = {"HIGH": HIGH, "MEDIUM": MEDIUM, "LOW": LOW}


def series_colors(entity, prop, mapping, extra=None):
    """Faste farver pr. serieværdi (fx HIGH altid rød), uafhængigt af temaets rækkefølge."""
    points = []
    for value, color in mapping.items():
        points.append({"properties": {"fill": solid(color)}, "selector": {"data": [{"scopeId": {"Comparison": {
            "ComparisonKind": 0,
            "Left": {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}},
            "Right": {"Literal": {"Value": "'" + value + "'"}}}}}]}})
    out = {"dataPoint": points}
    if extra:
        out.update(extra)
    return out
NOTE = ("SYNTETISKE demo-data fra ProjectGuard-MVP'en – ikke NIRAS-data  ·  risiko = modellens sandsynlighed for "
        "omkostning > working budget × 1,05  ·  HIGH ≥ 0,70, MEDIUM ≥ 0,40")


def portfolio():
    p = Page("portfolio", "Portefølje")
    p.header("ProjectGuard – Portfolio Risk Analytics  ·  Porteføljeoverblik", NOTE)
    p.slicers()
    p.cards([("ProjectCurrent", "Antal projekter (aktuel)", "Projekter"),
             ("ProjectCurrent", "Projekter med høj risiko", "Høj risiko (seneste vurdering)"),
             ("ProjectCurrent", "Andel med høj risiko", "Andel med høj risiko"),
             ("FactAlert", "Åbne alarmer", "Åbne alarmer"),
             ("FactSnapshot", "Forventet budgetafvigelse (mio. kr.)", "Budget − EAC, mio. kr. (negativ = overskridelse)")])
    count = measure("ProjectCurrent", "Antal projekter (aktuel)", "Projekter")
    p.add("clusteredBarChart", 16, 260, 440, 444,
          {"Category": [col("ProjectCurrent", "project_type", "Projekttype")], "Y": [count],
           "Series": [col("ProjectCurrent", "risk_level", "Risikoniveau")]},
          "Projekter pr. type og aktuelt risikoniveau",
          objects=series_colors("ProjectCurrent", "risk_level", RISK_COLORS, LABELS_ON))
    prob = col("ProjectCurrent", "probability", "Sandsynlighed")
    p.add("tableEx", 468, 260, 796, 444,
          {"Values": [col("ProjectCurrent", "project_number", "Projekt"), col("ProjectCurrent", "name", "Navn"),
                      col("ProjectCurrent", "project_manager", "Projektleder"),
                      col("ProjectCurrent", "percent_complete", "Fremdrift %"),
                      col("ProjectCurrent", "cost_performance_index", "CPI"),
                      col("ProjectCurrent", "budget_variance", "Budget − EAC"), prob,
                      col("ProjectCurrent", "risk_level", "Niveau"),
                      col("ProjectCurrent", "baseline_flag", "EAC-regel")]},
          "Projekter efter risiko · højeste først (seneste snapshot og vurdering)", sort=sort_by(prob))
    return p


def finance():
    p = Page("finance", "Økonomi")
    p.header("Projektøkonomi  ·  budget, prognose og forventet bruttoavance",
             "Beløb i mio. kr. fra seneste snapshot pr. projekt  ·  EAC = Actual Cost + ETC  ·  "
             "bruttoavance = kontraktværdi − EAC  ·  SYNTETISKE demo-data")
    p.slicers()
    p.cards([("DimProject", "Samlet working budget (mio. kr.)", "Working Budget, mio. kr."),
             ("FactSnapshot", "Actual Cost (mio. kr.)", "Actual Cost, mio. kr."),
             ("FactSnapshot", "ETC (mio. kr.)", "ETC, mio. kr."),
             ("FactSnapshot", "EAC (mio. kr.)", "EAC, mio. kr.")])
    p.cards([("FactSnapshot", "Forventet budgetafvigelse (mio. kr.)", "Budget − EAC, mio. kr."),
             ("FactSnapshot", "Forventet overskridelse (mio. kr.)", "Sum af forventede overskridelser, mio. kr."),
             ("FactSnapshot", "Projekter med EAC over budget", "Projekter med EAC over budget"),
             ("FactSnapshot", "Forventet bruttoavance %", "Forventet bruttoavance %")], y=256)
    p.add("clusteredBarChart", 16, 360, 440, 344,
          {"Category": [col("DimProject", "project_type", "Projekttype")],
           "Y": [measure("FactSnapshot", "Forventet overskridelse (mio. kr.)", "Forventet overskridelse, mio. kr.")]},
          "Hvor ligger de forventede overskridelser? (mio. kr. pr. projekttype)", objects=LABELS_ON)
    var = measure("FactSnapshot", "Forventet budgetafvigelse", "Budget − EAC")
    p.add("tableEx", 468, 360, 796, 344,
          {"Values": [col("DimProject", "project_number", "Projekt"), col("DimProject", "project_type", "Type"),
                      measure("DimProject", "Samlet working budget", "Budget"),
                      measure("FactSnapshot", "Actual Cost (seneste)", "Actual Cost"),
                      measure("FactSnapshot", "ETC (seneste)", "ETC"),
                      measure("FactSnapshot", "Seneste EAC", "EAC"), var,
                      measure("FactSnapshot", "Forventet bruttoavance %", "Bruttoavance %")]},
          "Projekter efter budgetafvigelse · største forventede overskridelse først", sort=sort_by(var, "Ascending"))
    return p


def trend():
    p = Page("trend", "Risikoudvikling")
    p.header("Risikoudvikling over tid", NOTE + "  ·  periode = snapshot-periodens slutdato")
    p.slicers()
    p.add("lineChart", 16, 156, 616, 270,
          {"Category": [col("DimDate", "Måned", "Måned")],
           "Y": [measure("FactAssessment", "Gns. risikosandsynlighed", "Gns. sandsynlighed")]},
          "Gennemsnitlig risikosandsynlighed pr. måned")
    p.add("columnChart", 648, 156, 616, 270,
          {"Category": [col("DimDate", "Måned", "Måned")], "Y": [measure("FactAssessment", "Antal vurderinger", "Vurderinger")],
           "Series": [col("FactAssessment", "risk_level", "Niveau")]},
          "Vurderinger pr. måned fordelt på risikoniveau",
          objects=series_colors("FactAssessment", "risk_level", RISK_COLORS))
    p.add("clusteredColumnChart", 16, 438, 616, 266,
          {"Category": [col("FactAssessment", "baseline_flag", "EAC-regel advarer (Sand/Falsk)")],
           "Y": [measure("FactAssessment", "Antal vurderinger", "Vurderinger")],
           "Series": [col("FactAssessment", "risk_level", "ML-niveau")]},
          "ML-modellens niveau sammenlignet med simpel EAC-regel",
          objects=series_colors("FactAssessment", "risk_level", RISK_COLORS, LABELS_ON))
    p.add("lineChart", 648, 438, 616, 266,
          {"Category": [col("DimDate", "Måned", "Måned")], "Y": [measure("FactSnapshot", "Faktisk omkostning", "Faktisk omkostning")]},
          "Faktisk omkostning pr. måned (alle projekter)")
    return p


def alerts():
    p = Page("alerts", "Alarmer og handlinger")
    p.header("Alarmer og afværgende handlinger",
             "Alarm oprettes automatisk ved HIGH  ·  højst én aktiv alarm pr. projekt og risikotype  ·  "
             "CRITICAL ved sandsynlighed ≥ 0,85  ·  lukning kræver mindst én handling")
    p.slicers()
    p.cards([("FactAlert", "Antal alarmer", "Alarmer i alt"), ("FactAlert", "Åbne alarmer", "Åbne"),
             ("FactAlert", "Kritiske åbne alarmer", "Kritiske åbne"), ("FactAlert", "Alarmer uden handling", "Åbne uden handling"),
             ("FactAlert", "Gns. dage åben", "Gns. dage åben")])
    n = measure("FactAlert", "Antal alarmer", "Alarmer")
    p.add("clusteredBarChart", 16, 260, 400, 444,
          {"Category": [col("FactAlert", "status", "Status")], "Y": [n], "Series": [col("FactAlert", "priority", "Prioritet")]},
          "Alarmer pr. status og prioritet",
          objects=series_colors("FactAlert", "priority", {"CRITICAL": HIGH, "HIGH": MEDIUM}, LABELS_ON))
    created = col("FactAlert", "created_at", "Oprettet")
    p.add("tableEx", 428, 260, 836, 444,
          {"Values": [col("DimProject", "project_number", "Projekt"), col("DimProject", "name", "Navn"),
                      col("FactAlert", "owner", "Ansvarlig"), col("FactAlert", "priority", "Prioritet"),
                      col("FactAlert", "status", "Status"), created, col("FactAlert", "days_open", "Dage åben"),
                      col("FactAlert", "action_count", "Handlinger")]},
          "Alarmliste · nyeste først", sort=sort_by(created))
    return p


def external():
    p = Page("external", "Ekstern kontekst")
    p.header("Ekstern kontekst  ·  byggeomkostninger og løn (Danmarks Statistik)",
             "Kilder: Statistikbanken BYG43 (byggeomkostningsindeks for boliger, 2021 = 100) og SBLON10P "
             "(standardberegnet lønindeks, virksomheder og organisationer, DB25)  ·  hentes live via Statistikbankens API")
    p.add("lineChart", 16, 80, 840, 306,
          {"Category": [col("ExtByggeomkostningsindeks", "Kvartalsstart", "Kvartal")],
           "Y": [measure("ExtByggeomkostningsindeks", "Byggeomkostningsindeks", "Indeks")],
           "Series": [col("ExtByggeomkostningsindeks", "Art", "Art")]},
          "Byggeomkostningsindeks for boliger, 2020K1 → seneste kvartal (BYG43, 2021 = 100)",
          objects=series_colors("ExtByggeomkostningsindeks", "Art",
                                {"I alt": INK, "Materialer": SPIRIT, "Arbejdsomkostninger": ACCENT}))
    p.add("lineChart", 16, 398, 840, 306,
          {"Category": [col("ExtLoenindeks", "Kvartalsstart", "Kvartal")],
           "Y": [measure("ExtLoenindeks", "Lønindeks", "Indeks")],
           "Series": [col("ExtLoenindeks", "Branche", "Branche")]},
          "Standardberegnet lønindeks, private virksomheder, 2020K1 → seneste kvartal (SBLON10P)",
          objects=series_colors("ExtLoenindeks", "Branche",
                                {"N Rådgivning, forskning og udvikling": SPIRIT, "F Byggeri og anlæg": ACCENT,
                                 "A-V Brancher i alt": MUTED}))
    p.add("textbox", 872, 80, 392, 624, objects={"general": [{"properties": {"paragraphs": paragraphs(
        ("Hvorfor ekstern data?", 14, NAVY, True),
        ("Byggeri er NIRAS' største sektor (22,5 % af omsætningen, AR 2025 s. 5). Stigende material- og "
         "arbejdsomkostninger presser især fastprisprojekter, som NIRAS selv nævner som nøglerisiko "
         "(AR 2024 s. 31). Løn er rådgivningsprojekternes største omkostning, så lønindekset for "
         "branchen \"Rådgivning, forskning og udvikling\" viser presset på timeprisen.", 11, INK, False),
        ("Brug i beslutninger", 14, NAVY, True),
        ("Controllere og sektorledelse kan se, om porteføljens risikobillede falder sammen med perioder med "
         "stærk omkostnings- eller lønstigning, og bruge det ved prissætning af fastprisopgaver og "
         "genforhandling af rammeaftaler.", 11, INK, False),
        ("Begrænsning", 14, NAVY, True),
        ("Indeksene er brancheniveau, ikke NIRAS' egne omkostninger eller løn. De indgår ikke som features i "
         "ML-modellen, fordi de syntetiske projektdata ikke er knyttet til faktiske kalenderperioder. En "
         "sammenhæng med projektrisiko er en hypotese til en pilot med historiske data.", 11, INK, False))}}]},
        container={"padding": [{"properties": {"top": lit("14D"), "left": lit("18D"), "right": lit("18D"), "bottom": lit("10D")}}]})
    return p


def guide():
    p = Page("guide", "Om rapporten")
    p.header("Om rapporten  ·  brugere, beslutninger og definitioner",
             "ProjectGuard · eksamensprojekt PBA Økonomi og IT, EK 2026 · data fra MVP'ens analytics-views")
    blocks = [
        (16, 80, 616, 300, [
            ("Hvem bruger rapporten – og til hvad?", 15, NAVY, True),
            ("Sektorledelse/direktion: Hvor i porteføljen er risikoen størst, og hvordan udvikler den sig? (side 1 og 3)", 12, INK, False),
            ("Økonomifunktion: Budget, Actual Cost, ETC, EAC og forventet bruttoavance pr. projekt (side 2)", 12, INK, False),
            ("Controller: Hvilke projekter skal gennemgås ved næste projektreview? (side 1)", 12, INK, False),
            ("Risk Steering Committee: Bliver alarmer fulgt op med handlinger og lukket? (side 4)", 12, INK, False),
            ("Alle: ekstern omkostnings- og lønudvikling som kontekst (side 5).", 12, INK, False),
        ]),
        (648, 80, 616, 300, [
            ("Definitioner", 15, NAVY, True),
            ("EAC = faktisk omkostning + estimat til færdiggørelse (ETC).", 12, INK, False),
            ("Budget − EAC < 0 betyder forventet overskridelse.", 12, INK, False),
            ("CPI = earned value / faktisk omkostning (< 1 = dyrere end planlagt).", 12, INK, False),
            ("Sandsynlighed = ML-modellens bud på, at slutomkostningen overstiger working budget med mere end 5 %.", 12, INK, False),
            ("EAC-regel = simpel baseline: rapporteret EAC over budget × 1,05.", 12, INK, False),
            ("Forventet bruttoavance % = (kontraktværdi − EAC) / kontraktværdi.", 12, INK, False),
        ]),
        (16, 392, 1248, 312, [
            ("Datagrundlag og begrænsninger", 15, NAVY, True),
            ("Kilde: PostgreSQL-schemaet analytics (views) i ProjectGuard, læst med en read-only rolle (powerbi_reader).", 12, INK, False),
            ("Alle projekter, snapshots, vurderinger og alarmer er syntetiske demo-data. Tallene siger intet om NIRAS' faktiske projekter.", 12, INK, False),
            ("ML-modellen (random forest, budget-overrun-1.0.0) er trænet på syntetiske data og skal gentrænes på historiske data, før den bruges.", 12, INK, False),
            ("Opdatering: Start ProjectGuard (docker compose up), tryk Opdater. Server/database ændres under Transformér data > Rediger parametre.", 12, INK, False),
        ]),
    ]
    for x, y, w, h, rows in blocks:
        p.add("textbox", x, y, w, h, objects={"general": [{"properties": {"paragraphs": paragraphs(*rows)}}]},
              container={"padding": [{"properties": {"top": lit("14D"), "left": lit("18D"), "right": lit("18D"), "bottom": lit("10D")}}]})
    return p


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def build():
    write_json(BASE / f"{NAME}.pbip", {"version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
                                       "settings": {"enableAutoRecovery": True}})
    write_json(REPORT / "definition.pbir", {"version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    write_json(DEFINITION / "version.json", {"version": "2.0.0",
               "$schema": f"{SCHEMA}/versionMetadata/1.0.0/schema.json"})
    write_json(REPORT / "StaticResources" / "RegisteredResources" / THEME_FILE, THEME)
    write_json(BASE / "ProjectGuard_NIRAS_theme.json", THEME)  # genbrugeligt tema (Vis > Temaer > Gennemse)
    write_json(DEFINITION / "report.json", {
        "$schema": REPORT_SCHEMA, "layoutOptimization": "None",
        "themeCollection": {
            "baseTheme": {"name": "CY24SU10", "reportVersionAtImport": "5.59", "type": "SharedResources"},
            "customTheme": {"name": THEME_FILE, "reportVersionAtImport": "5.59", "type": "RegisteredResources"}},
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources",
             "items": [{"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources",
             "items": [{"name": THEME_FILE, "path": THEME_FILE, "type": "CustomTheme"}]}]})
    shutil.rmtree(PAGES, ignore_errors=True)
    pages = [portfolio(), finance(), trend(), alerts(), external(), guide()]
    for page in pages:
        write_json(PAGES / page.name / "page.json", {"$schema": PAGE_SCHEMA, "name": page.name, "displayName": page.display,
                                                     "displayOption": "FitToPage", "height": 720, "width": 1280})
        for v in page.visuals:
            write_json(PAGES / page.name / "visuals" / v["name"] / "visual.json", v)
    write_json(PAGES / "pages.json", {"$schema": PAGES_SCHEMA, "pageOrder": [p.name for p in pages], "activePageName": "portfolio"})
    write_json(MODEL_DIR / "definition.pbism", {"version": "1.0", "settings": {"qnaEnabled": False}})
    write_json(MODEL_DIR / "model.bim", MODEL)
    print("sider:", len(pages), "visualiseringer:", sum(len(p.visuals) for p in pages),
          "tabeller:", len(MODEL["model"]["tables"]),
          "measures:", sum(len(t.get("measures", [])) for t in MODEL["model"]["tables"]))


if __name__ == "__main__":
    build()
