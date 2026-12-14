"""Genererer rapportdelen (PBIR) af Power BI-projektet ProjectGuard: tre sider, tema og visualiseringer.

Kør:  python powerbi/build_powerbi.py      (fra repo-roden; kun standardbiblioteket)
Åbn derefter powerbi/ProjectGuard.pbip i Power BI Desktop.

Den semantiske model (tabeller, relationer, DAX, Power Query, parametre) vedligeholdes i TMDL-format i
ProjectGuard.SemanticModel/definition/ og ændres ikke af dette script.

Datakilder:
- PostgreSQL-schemaet `analytics` (read-only views, ADR-0007) via parametrene Server og Database.
  Log ind med en bruger i rollen powerbi_reader (se docs/DEPLOYMENT.md), aldrig med app-brugeren.
- Danmarks Statistik via Statistikbankens åbne API: BYG43 (byggeomkostningsindeks for boliger) og
  SBLON10P (standardberegnet lønindeks, virksomheder og organisationer, DB25).
Farverne er aflæst som CSS-variabler på niras.dk 14/12-2026 (se konstanterne nedenfor). Rapporten er et
eksamensprojekt og ikke et officielt NIRAS-produkt. Alle projektdata er SYNTETISKE demo-data fra MVP'en.
"""
import json
import shutil
from pathlib import Path

BASE = Path(__file__).resolve().parent
NAME = "ProjectGuard"
REPORT = BASE / f"{NAME}.Report"
DEFINITION = REPORT / "definition"
PAGES = DEFINITION / "pages"
RESOURCES = REPORT / "StaticResources" / "RegisteredResources"
THEME_FILE = "ProjectGuard.json"
LOGO_FILE = "niras_logo.png"  # lægges kun lokalt (ikke i git); mangler den, udelades logoet
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
VISUAL_SCHEMA = f"{SCHEMA}/visualContainer/2.1.0/schema.json"
PAGE_SCHEMA = f"{SCHEMA}/page/1.0.0/schema.json"
PAGES_SCHEMA = f"{SCHEMA}/pagesMetadata/1.0.0/schema.json"
REPORT_SCHEMA = f"{SCHEMA}/report/3.4.0/schema.json"

# NIRAS-farver (CSS-variabler på niras.dk, aflæst 14/12-2026). [afl] = afledt tone, ikke fra niras.dk.
SPIRIT = "#004C64"      # --color-spirit-366: primær farve, overskrifter, første dataserie
SPIRIT_2 = "#2D657D"    # --color-spirit-355
SPIRIT_3 = "#7195A6"    # --color-spirit-344
SPIRIT_4 = "#9CC6CA"    # --color-spirit-333
BLUE = "#58C5C7"        # --color-blue: accent
INK = "#333132"         # --color-rock-166: tekst
MUTED = "#58595B"       # --color-rock-155: sekundær tekst
GREY = "#B1B3B6"        # --color-rock-133
LINE = "#D1D3D4"        # --color-rock-122: kanter og gitterlinjer
PAGE_BG = "#F5F5F5"     # [afl] lys grå sidebaggrund
HIGH = "#BA1223"        # --color-red: høj risiko
MEDIUM = "#F68B1F"      # --color-orange (uden gennemsigtighed): middel risiko
LOW = "#36706B"         # --color-life-255: lav risiko
FONT = "Segoe UI"       # niras.dk bruger Soho Gothic Pro; Segoe UI er standard i Windows og Power BI

THEME = {
    "name": "ProjectGuard NIRAS",
    "dataColors": [SPIRIT, BLUE, MUTED, SPIRIT_3, SPIRIT_4, GREY, SPIRIT_2, "#7CA37F"],
    "background": "#FFFFFF", "foreground": INK, "tableAccent": SPIRIT,
    "good": LOW, "neutral": MEDIUM, "bad": HIGH,
    "textClasses": {
        "callout": {"fontFace": f"{FONT} Semibold", "fontSize": 20, "color": SPIRIT},
        "title": {"fontFace": f"{FONT} Semibold", "fontSize": 11, "color": INK},
        "header": {"fontFace": f"{FONT} Semibold", "fontSize": 11, "color": INK},
        "label": {"fontFace": FONT, "fontSize": 9, "color": MUTED},
    },
    "visualStyles": {
        "*": {"*": {
            "background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
            "border": [{"show": True, "color": {"solid": {"color": LINE}}, "radius": 4}],
            "dropShadow": [{"show": False}],
            "padding": [{"top": 6, "bottom": 6, "left": 10, "right": 10}],
            "title": [{"show": True, "fontColor": {"solid": {"color": INK}}, "fontSize": 11}],
            "visualHeader": [{"show": False}],
        }},
        "page": {"*": {
            "background": [{"color": {"solid": {"color": PAGE_BG}}, "transparency": 0}],
            "outspace": [{"color": {"solid": {"color": PAGE_BG}}, "transparency": 0}],
        }},
        "card": {"*": {"labels": [{"color": {"solid": {"color": SPIRIT}}, "fontSize": 20}],
                       "categoryLabels": [{"show": False}]}},
        "tableEx": {"*": {
            "grid": [{"gridHorizontal": True, "gridHorizontalColor": {"solid": {"color": LINE}},
                      "gridVertical": False, "rowPadding": 3, "textSize": 9}],
            "columnHeaders": [{"fontColor": {"solid": {"color": "#FFFFFF"}}, "backColor": {"solid": {"color": SPIRIT}},
                               "bold": True, "wordWrap": True}],
            "values": [{"wordWrap": False}],
        }},
    },
}


# ---------------------------------------------------------------- PBIR-hjælpere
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


def paragraphs(*rows):
    out = []
    for value, size, color, bold in rows:
        style = {"fontSize": f"{size}pt", "color": color, "fontFamily": FONT}
        if bold:
            style["fontWeight"] = "bold"
        out.append({"textRuns": [{"value": value, "textStyle": style}]})
    return out


NO_HEADER = {"visualHeader": [{"properties": {"show": lit("false")}}]}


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
        if visual_type in ("barChart", "columnChart", "clusteredColumnChart", "clusteredBarChart", "lineChart"):
            objects = merged(NO_AXIS_TITLES, objects or {})
        if objects:
            visual["objects"] = objects
        vco = dict(NO_HEADER)
        if caption:
            vco["title"] = [{"properties": {"show": lit("true"), "text": text(caption), "fontSize": lit("11D"),
                                            "fontColor": solid(INK)}}]
        if container:
            vco.update(container)
        visual["visualContainerObjects"] = vco
        if sync:
            visual["syncGroup"] = {"groupName": sync, "fieldChanges": True, "filterChanges": True}
        self.visuals.append({"$schema": VISUAL_SCHEMA, "name": f"{self.name}_{self.z:02d}",
                             "position": {"x": x, "y": y, "z": self.z * 1000, "width": w, "height": h,
                                          "tabOrder": self.z * 1000},
                             "visual": visual})

    def header(self, heading, note):
        """Hvidt topbånd med sidetitel, note om datagrundlag og et diskret logo til højre."""
        runs = paragraphs((heading, 16, SPIRIT, True), (note, 9, MUTED, False))
        flat = {"border": [{"properties": {"show": lit("false")}}],
                "padding": [{"properties": {"top": lit("8D"), "left": lit("16D"), "right": lit("16D"), "bottom": lit("4D")}}]}
        self.add("textbox", 0, 0, 1130, 64, objects={"general": [{"properties": {"paragraphs": runs}}]}, container=flat)
        if (RESOURCES / LOGO_FILE).exists():
            logo = {"general": [{"properties": {"imageUrl": {"expr": {"ResourcePackageItem": {
                "PackageName": "RegisteredResources", "PackageType": 1, "ItemName": LOGO_FILE}}}}}],
                "imageScaling": [{"properties": {"imageScalingType": text("Fit")}}]}
            self.add("image", 1130, 0, 150, 64, objects=logo,
                     container={"border": [{"properties": {"show": lit("false")}}],
                                "padding": [{"properties": {"top": lit("14D"), "left": lit("10D"), "right": lit("20D"),
                                                            "bottom": lit("14D")}}]})

    def slicers(self, y=76):
        dropdown = {"data": [{"properties": {"mode": text("Dropdown")}}], "header": [{"properties": {"show": lit("false")}}]}
        tight = {"padding": [{"properties": {"top": lit("2D"), "left": lit("10D"), "right": lit("10D"), "bottom": lit("2D")}}]}
        self.add("slicer", 16, y, 408, 56, {"Values": [col("DimProject", "Projekttype")]}, "Projekttype",
                 dropdown, sync="SyncType", container=tight)
        self.add("slicer", 436, y, 408, 56, {"Values": [col("DimProject", "project_manager", "Projektleder")]},
                 "Projektleder", dropdown, sync="SyncPM", container=tight)
        self.add("slicer", 856, y, 408, 56, {"Values": [col("DimProject", "Projektstatus")]}, "Projektstatus",
                 dropdown, sync="SyncStatus", container=tight)

    def cards(self, items, y=144, h=80):
        gap, count = 12, len(items)
        width = (1248 - gap * (count - 1)) // count
        for i, (entity, name, caption) in enumerate(items):
            # Ingen automatiske visningsenheder: målets format bestemmer (mio. kr. står i titlen)
            self.add("card", 16 + i * (width + gap), y, width, h, {"Values": [measure(entity, name)]}, caption,
                     objects={"labels": [{"properties": {"labelDisplayUnits": lit("1D")}}]})


LABELS_ON = {"labels": [{"properties": {"show": lit("true"), "color": solid(INK)}}]}
RISK_COLORS = {"Høj": HIGH, "Middel": MEDIUM, "Lav": LOW}


def series_colors(entity, prop, mapping, extra=None):
    """Faste farver pr. serieværdi (fx Høj altid rød), uafhængigt af temaets rækkefølge."""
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


LEGEND_TOP = {"legend": [{"properties": {"show": lit("true"), "position": text("Top")}}]}
# Akse-titler skjules: diagramtitlen siger allerede, hvad akserne viser, og lange titler blev afkortet
NO_AXIS_TITLES = {"categoryAxis": [{"properties": {"showAxisTitle": lit("false"), "maxMarginFactor": lit("40L")}}],
                  "valueAxis": [{"properties": {"showAxisTitle": lit("false")}}]}
WHITE_LABELS = {"labels": [{"properties": {"show": lit("true"), "color": solid("#FFFFFF")}}]}


def merged(*dicts):
    out = {}
    for d in dicts:
        out.update(d)
    return out


NOTE = ("Eksamensprojekt, ikke et officielt NIRAS-produkt  ·  SYNTETISKE demo-data, ikke NIRAS-data  ·  "
        "risiko = ML-modellens sandsynlighed for slutomkostning > budget × 1,05  ·  Høj ≥ 0,70, Middel ≥ 0,40")


# ---------------------------------------------------------------- sider
def portfolio():
    p = Page("portfolio", "Porteføljeoverblik")
    p.header("ProjectGuard  ·  Porteføljeoverblik", NOTE)
    p.slicers()
    p.cards([("ProjectCurrent", "Antal projekter (aktuel)", "Projekter"),
             ("ProjectCurrent", "Projekter med høj risiko", "Projekter med høj risiko"),
             ("ProjectCurrent", "Andel med høj risiko", "Andel med høj risiko"),
             ("FactAlert", "Åbne alarmer", "Åbne alarmer"),
             ("FactSnapshot", "Forventet budgetafvigelse (mio. kr.)", "Budget − EAC, mio. kr.")])
    count = measure("ProjectCurrent", "Antal projekter (aktuel)", "Projekter")
    p.add("barChart", 16, 236, 400, 468,
          {"Category": [col("ProjectCurrent", "Projekttype")], "Y": [count],
           "Series": [col("ProjectCurrent", "Risikoniveau")]},
          "Risikofordeling pr. projekttype (antal projekter)",
          objects=series_colors("ProjectCurrent", "Risikoniveau", RISK_COLORS, merged(WHITE_LABELS, LEGEND_TOP)))
    prob = col("ProjectCurrent", "probability", "Sandsynlighed")
    p.add("tableEx", 428, 236, 836, 468,
          {"Values": [col("ProjectCurrent", "project_number", "Projekt"), col("ProjectCurrent", "name", "Navn"),
                      col("ProjectCurrent", "project_manager", "Projektleder"),
                      col("ProjectCurrent", "percent_complete", "Fremdrift %"),
                      col("ProjectCurrent", "cost_performance_index", "CPI"),
                      col("ProjectCurrent", "budget_variance", "Budget − EAC"), prob,
                      col("ProjectCurrent", "Risikoniveau", "Risiko"),
                      col("ProjectCurrent", "EAC-regel advarer", "EAC-regel")]},
          "Prioriteret projektliste: højeste risikosandsynlighed først", sort=sort_by(prob))
    return p


def economy():
    p = Page("economy", "Projektøkonomi og risiko")
    p.header("Økonomi og risiko over tid",
             "Beløb fra seneste snapshot pr. projekt  ·  EAC = faktisk omkostning + ETC  ·  CPI = earned value / "
             "faktisk omkostning  ·  SYNTETISKE demo-data, ikke NIRAS-data")
    p.slicers()
    p.cards([("DimProject", "Samlet working budget (mio. kr.)", "Budget, mio. kr."),
             ("FactSnapshot", "Actual Cost (mio. kr.)", "Faktisk omkostning, mio. kr."),
             ("FactSnapshot", "EAC (mio. kr.)", "EAC, mio. kr."),
             ("FactSnapshot", "Gns. CPI (seneste)", "Gns. CPI"),
             ("FactSnapshot", "Projekter med EAC over budget", "Projekter med EAC over budget")])
    p.add("clusteredColumnChart", 16, 236, 616, 228,
          {"Category": [col("DimProject", "Projekttype")],
           "Y": [measure("DimProject", "Samlet working budget (mio. kr.)", "Budget"),
                 measure("FactSnapshot", "Actual Cost (mio. kr.)", "Faktisk omkostning"),
                 measure("FactSnapshot", "EAC (mio. kr.)", "EAC")]},
          "Budget, faktisk omkostning og EAC pr. projekttype (mio. kr.)", objects=LEGEND_TOP)
    p.add("lineChart", 648, 236, 616, 228,
          {"Category": [col("DimDate", "Måned")],
           "Y": [measure("FactSnapshot", "Faktisk omkostning (mio. kr.)", "Faktisk omkostning, mio. kr.")]},
          "Økonomisk udvikling: akkumuleret faktisk omkostning pr. måned (mio. kr.)")
    p.add("columnChart", 16, 476, 616, 228,
          {"Category": [col("DimDate", "Måned")], "Y": [measure("FactAssessment", "Antal vurderinger", "Vurderinger")],
           "Series": [col("FactAssessment", "Risikoniveau")]},
          "ML-risikovurderinger pr. måned fordelt på risikoniveau",
          objects=series_colors("FactAssessment", "Risikoniveau", RISK_COLORS, LEGEND_TOP))
    p.add("lineChart", 648, 476, 616, 228,
          {"Category": [col("DimDate", "Måned")],
           "Y": [measure("FactAssessment", "Gns. risikosandsynlighed", "Gns. sandsynlighed")]},
          "Risikoudvikling: gennemsnitlig ML-sandsynlighed pr. måned",
          objects={"valueAxis": [{"properties": {"showAxisTitle": lit("false"), "start": lit("0D")}}]})
    return p


def external():
    p = Page("external", "Eksterne markedsforhold")
    p.header("Ekstern kontekst  ·  byggeomkostninger og løn",
             "Kilde: Danmarks Statistik, Statistikbanken (BYG43 og SBLON10P, åbent API)  ·  branchetal, ikke NIRAS' egne "
             "omkostninger  ·  projektdata i rapporten er SYNTETISKE")
    p.add("lineChart", 16, 80, 840, 306,
          {"Category": [col("ExtByggeomkostningsindeks", "Kvartalsstart", "Kvartal")],
           "Y": [measure("ExtByggeomkostningsindeks", "Byggeomkostningsindeks", "Indeks")],
           "Series": [col("ExtByggeomkostningsindeks", "Art", "Art")]},
          "Byggeomkostningsindeks for boliger (BYG43, 2021 = 100)",
          objects=series_colors("ExtByggeomkostningsindeks", "Art",
                                {"I alt": INK, "Materialer": SPIRIT, "Arbejdsomkostninger": BLUE}, LEGEND_TOP))
    p.add("lineChart", 16, 398, 840, 306,
          {"Category": [col("ExtLoenindeks", "Kvartalsstart", "Kvartal")],
           "Y": [measure("ExtLoenindeks", "Lønindeks", "Indeks")],
           "Series": [col("ExtLoenindeks", "Branche", "Branche")]},
          "Lønudvikling: standardberegnet lønindeks, private virksomheder (SBLON10P)",
          objects=series_colors("ExtLoenindeks", "Branche",
                                {"N Rådgivning, forskning og udvikling": SPIRIT, "F Byggeri og anlæg": BLUE,
                                 "A-V Brancher i alt": MUTED}, LEGEND_TOP))
    p.add("textbox", 872, 80, 392, 624, objects={"general": [{"properties": {"paragraphs": paragraphs(
        ("Hvorfor ekstern data?", 12, SPIRIT, True),
        ("Byggeri er NIRAS' største sektor (22,5 % af omsætningen, AR 2025 s. 5). Stigende material- og "
         "arbejdsomkostninger presser især fastprisprojekter (AR 2024 s. 31). Løn er rådgivningsprojekternes "
         "største omkostning.", 10, INK, False),
        ("Begrænsning", 12, SPIRIT, True),
        ("Indeksene er brancheniveau. De indgår ikke i ML-modellen, fordi de syntetiske projektdata ikke er knyttet "
         "til faktiske kalenderperioder. En sammenhæng med projektrisiko er en hypotese til en pilot.", 10, INK, False),
        ("Definitioner", 12, SPIRIT, True),
        ("EAC = faktisk omkostning + estimat til færdiggørelse. Budget − EAC < 0 = forventet overskridelse. "
         "CPI < 1 = dyrere end planlagt. EAC-regel = simpel baseline (rapporteret EAC > budget × 1,05).", 10, INK, False),
        ("Datagrundlag", 12, SPIRIT, True),
        ("Projekter, snapshots, vurderinger og alarmer er syntetiske demo-data fra ProjectGuard (analytics-views, "
         "read-only rolle). ML-modellen er trænet på syntetiske data og er ikke valideret hos NIRAS.", 10, INK, False))}}]},
        container={"padding": [{"properties": {"top": lit("12D"), "left": lit("16D"), "right": lit("16D"), "bottom": lit("10D")}}]})
    return p


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def build():
    version = {"visual": "1.8.95", "report": "2.0.95", "page": "1.3.95"}
    write_json(BASE / f"{NAME}.pbip", {"version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
                                       "settings": {"enableAutoRecovery": True}})
    write_json(REPORT / "definition.pbir", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    write_json(RESOURCES / THEME_FILE, THEME)
    write_json(BASE / "ProjectGuard_NIRAS_theme.json", THEME)  # genbrugeligt tema (Vis > Temaer > Gennemse)
    items = [{"name": THEME_FILE, "path": THEME_FILE, "type": "CustomTheme"}]
    if (RESOURCES / LOGO_FILE).exists():
        items.append({"name": LOGO_FILE, "path": LOGO_FILE, "type": "Image"})
    write_json(DEFINITION / "report.json", {
        "$schema": REPORT_SCHEMA,
        "themeCollection": {
            "baseTheme": {"name": "CY24SU10", "reportVersionAtImport": version, "type": "SharedResources"},
            "customTheme": {"name": THEME_FILE, "reportVersionAtImport": version, "type": "RegisteredResources"}},
        "objects": {"outspacePane": [{"properties": {"expanded": lit("false")}}]},
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources",
             "items": [{"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources", "items": items}],
        "settings": {"useEnhancedTooltips": False},
        "linguisticSchemaSyncVersion": 2})
    shutil.rmtree(PAGES, ignore_errors=True)
    pages = [portfolio(), economy(), external()]
    for page in pages:
        write_json(PAGES / page.name / "page.json", {"$schema": PAGE_SCHEMA, "name": page.name, "displayName": page.display,
                                                     "displayOption": "FitToPage", "height": 720, "width": 1280})
        for v in page.visuals:
            write_json(PAGES / page.name / "visuals" / v["name"] / "visual.json", v)
    write_json(PAGES / "pages.json", {"$schema": PAGES_SCHEMA, "pageOrder": [p.name for p in pages], "activePageName": "portfolio"})
    print("sider:", len(pages), "visualiseringer:", sum(len(p.visuals) for p in pages))


if __name__ == "__main__":
    build()
