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
THEME_FILE = "NIRAS-PowerBI-Theme.json"
LOGO_FILE = "niras_logo.png"  # lægges kun lokalt (ikke i git); mangler den, udelades logoet
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
VISUAL_SCHEMA = f"{SCHEMA}/visualContainer/2.1.0/schema.json"
PAGE_SCHEMA = f"{SCHEMA}/page/1.0.0/schema.json"
PAGES_SCHEMA = f"{SCHEMA}/pagesMetadata/1.0.0/schema.json"
REPORT_SCHEMA = f"{SCHEMA}/report/3.4.0/schema.json"

# NIRAS-farver, kontrolleret 14/12-2026 på niras.dk (CSS-variabler) og brandfetch.com/niras.dk (logorød #BA1223).
# Brandfetchs #A15C27 findes ikke på niras.dk og bruges derfor ikke.
SPIRIT = "#004C64"      # --color-spirit-366: primær (overskrifter, første dataserie)
SPIRIT_2 = "#2D657D"    # --color-spirit-355
SPIRIT_3 = "#7195A6"    # --color-spirit-344
SPIRIT_4 = "#9CC6CA"    # --color-spirit-333
SURFACE = "#E3F3F1"     # --color-spirit-311: lys flade
BLUE = "#58C5C7"        # --color-blue: accent (knapfarve på niras.dk)
INK = "#333132"         # --color-rock-166: brødtekst på niras.dk
MUTED = "#58595B"       # --color-rock-155: sekundær tekst
GREY = "#B1B3B6"        # --color-rock-133
LINE = "#D1D3D4"        # --color-rock-122: kanter og gitterlinjer
WHITE = "#FFFFFF"
# Funktionelle statusfarver (også fra niras.dk): bruges kun til risikoniveau og prioritet
HIGH = "#BA1223"        # --color-red (logoets rød): høj risiko
MEDIUM = "#F68B1F"      # --color-orange uden gennemsigtighed: middel risiko
LOW = "#36706B"         # --color-life-255: lav risiko
FONT = "Segoe UI"       # niras.dk bruger den licenserede Soho Gothic Pro; Segoe UI er standard i Power BI

THEME = {
    "name": "NIRAS ProjectGuard",
    "dataColors": [SPIRIT, BLUE, MUTED, SPIRIT_3, SPIRIT_4, GREY, SPIRIT_2, "#7CA37F"],
    "background": WHITE, "foreground": INK, "tableAccent": SPIRIT,
    "good": LOW, "neutral": MEDIUM, "bad": HIGH, "maximum": SPIRIT, "center": SPIRIT_4, "minimum": SURFACE,
    "textClasses": {
        "callout": {"fontFace": f"{FONT} Semibold", "fontSize": 22, "color": SPIRIT},
        "title": {"fontFace": f"{FONT} Semibold", "fontSize": 11, "color": INK},
        "header": {"fontFace": f"{FONT} Semibold", "fontSize": 10, "color": INK},
        "label": {"fontFace": FONT, "fontSize": 9, "color": MUTED},
        "largeTitle": {"fontFace": f"{FONT} Semibold", "fontSize": 16, "color": SPIRIT},
    },
    "visualStyles": {
        "*": {"*": {
            "background": [{"show": True, "color": {"solid": {"color": WHITE}}, "transparency": 0}],
            "border": [{"show": True, "color": {"solid": {"color": LINE}}, "radius": 0}],
            "dropShadow": [{"show": False}],
            "padding": [{"top": 8, "bottom": 8, "left": 12, "right": 12}],
            "title": [{"show": True, "fontColor": {"solid": {"color": INK}}, "fontSize": 11, "fontFamily": f"{FONT} Semibold"}],
            "visualHeader": [{"show": True, "background": {"solid": {"color": WHITE}}, "foreground": {"solid": {"color": MUTED}},
                              "transparency": 0, "showVisualWarningButton": False, "showVisualInformationButton": False,
                              "showDrillRoleSelector": False, "showDrillUpButton": False, "showDrillToggleButton": False,
                              "showDrillDownLevelButton": False, "showDrillDownExpandButton": False,
                              "showPinButton": False, "showCopyVisualImageButton": False}],
            "visualTooltip": [{"titleFontColor": {"solid": {"color": MUTED}}, "valueFontColor": {"solid": {"color": INK}},
                               "background": {"solid": {"color": WHITE}}, "fontSize": 9}],
            "categoryAxis": [{"gridlineShow": False, "labelColor": {"solid": {"color": MUTED}}, "fontSize": 9}],
            "valueAxis": [{"gridlineShow": True, "gridlineColor": {"solid": {"color": LINE}}, "gridlineStyle": "dotted",
                           "labelColor": {"solid": {"color": MUTED}}, "fontSize": 9}],
            "legend": [{"labelColor": {"solid": {"color": MUTED}}, "fontSize": 9}],
            "labels": [{"color": {"solid": {"color": INK}}, "fontSize": 9}],
            "outspacePane": [{"backgroundColor": {"solid": {"color": WHITE}}, "foregroundColor": {"solid": {"color": INK}},
                              "titleSize": 12, "headerSize": 10, "fontFamily": FONT, "border": True,
                              "borderColor": {"solid": {"color": LINE}}}],
            "filterCard": [{"$id": "Applied", "backgroundColor": {"solid": {"color": SURFACE}}, "foregroundColor": {"solid": {"color": INK}},
                            "border": True, "borderColor": {"solid": {"color": LINE}}, "textSize": 10},
                           {"$id": "Available", "backgroundColor": {"solid": {"color": WHITE}}, "foregroundColor": {"solid": {"color": INK}},
                            "border": True, "borderColor": {"solid": {"color": LINE}}, "textSize": 10}],
        }},
        "page": {"*": {
            "background": [{"color": {"solid": {"color": WHITE}}, "transparency": 0}],
            "outspace": [{"color": {"solid": {"color": WHITE}}, "transparency": 0}],
        }},
        "card": {"*": {"labels": [{"color": {"solid": {"color": SPIRIT}}, "fontSize": 22}],
                       "categoryLabels": [{"show": False}], "visualHeader": [{"show": False}]}},
        "slicer": {"*": {"items": [{"fontColor": {"solid": {"color": INK}}, "textSize": 10}],
                         "header": [{"show": False}], "visualHeader": [{"show": False}]}},
        "textbox": {"*": {"visualHeader": [{"show": False}]}},
        "image": {"*": {"visualHeader": [{"show": False}]}},
        "tableEx": {"*": {
            "grid": [{"gridHorizontal": True, "gridHorizontalColor": {"solid": {"color": LINE}},
                      "gridVertical": False, "rowPadding": 3, "textSize": 9}],
            "columnHeaders": [{"fontColor": {"solid": {"color": WHITE}}, "backColor": {"solid": {"color": SPIRIT}},
                               "bold": True, "wordWrap": True, "fontSize": 9}],
            "values": [{"wordWrap": False, "fontColorPrimary": {"solid": {"color": INK}},
                        "backColorSecondary": {"solid": {"color": SURFACE}}}],
        }},
        "pivotTable": {"*": {
            "columnHeaders": [{"fontColor": {"solid": {"color": WHITE}}, "backColor": {"solid": {"color": SPIRIT}}, "bold": True}],
            "rowHeaders": [{"fontColor": {"solid": {"color": INK}}}],
            "grid": [{"gridHorizontalColor": {"solid": {"color": LINE}}, "gridVertical": False, "textSize": 9}],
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
GAP = 16  # fast afstand mellem visualiseringer, så hover-ikoner ikke lægger sig over naboen


class Page:
    def __init__(self, name, display):
        self.name, self.display, self.visuals, self.z, self.interactions = name, display, [], 0, []

    def add(self, visual_type, x, y, w, h, roles=None, caption=None, objects=None, sort=None, sync=None,
            container=None, header=False):
        """Tilføjer en visualisering. header=True bevarer Power BI's visual header (fokus, filtre, mere)."""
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
        vco = {} if header else dict(NO_HEADER)
        if caption:
            vco["title"] = [{"properties": {"show": lit("true"), "text": text(caption), "fontSize": lit("11D"),
                                            "fontColor": solid(INK)}}]
        if container:
            vco.update(container)
        visual["visualContainerObjects"] = vco
        if sync:
            visual["syncGroup"] = {"groupName": sync, "fieldChanges": True, "filterChanges": True}
        name = f"{self.name}_{self.z:02d}"
        self.visuals.append({"$schema": VISUAL_SCHEMA, "name": name,
                             "position": {"x": x, "y": y, "z": self.z * 1000, "width": w, "height": h,
                                          "tabOrder": self.z * 1000},
                             "visual": visual})
        return name

    def header(self, heading, note):
        """Hvidt topbånd med sidetitel, kort note om datagrundlaget og et diskret logo til højre."""
        runs = paragraphs((heading, 16, SPIRIT, True), (note, 9, MUTED, False))
        flat = {"border": [{"properties": {"show": lit("false")}}],
                "padding": [{"properties": {"top": lit("8D"), "left": lit("16D"), "right": lit("16D"), "bottom": lit("4D")}}]}
        self.add("textbox", 0, 0, 1110, 64, objects={"general": [{"properties": {"paragraphs": runs}}]}, container=flat)
        if (RESOURCES / LOGO_FILE).exists():
            logo = {"general": [{"properties": {"imageUrl": {"expr": {"ResourcePackageItem": {
                "PackageName": "RegisteredResources", "PackageType": 1, "ItemName": LOGO_FILE}}}}}],
                "imageScaling": [{"properties": {"imageScalingType": text("Fit")}}]}
            self.add("image", 1130, 0, 150, 64, objects=logo,
                     container={"border": [{"properties": {"show": lit("false")}}],
                                "padding": [{"properties": {"top": lit("14D"), "left": lit("10D"), "right": lit("20D"),
                                                            "bottom": lit("14D")}}]})

    def slicers(self, fields, y=76, h=56):
        """Dropdown-slicers i én række; fields = [(ref, titel, sync, enkeltvalg)]."""
        width = (1248 - GAP * (len(fields) - 1)) // len(fields)
        names = []
        for i, (ref, caption, sync, single) in enumerate(fields):
            objects = {"data": [{"properties": {"mode": text("Dropdown")}}],
                       "header": [{"properties": {"show": lit("false")}}],
                       "selection": [{"properties": {"singleSelect": lit("true" if single else "false"),
                                                     "selectAllCheckboxEnabled": lit("false" if single else "true")}}]}
            tight = {"padding": [{"properties": {"top": lit("2D"), "left": lit("10D"), "right": lit("10D"), "bottom": lit("2D")}}]}
            names.append(self.add("slicer", 16 + i * (width + GAP), y, width, h, {"Values": [ref]}, caption,
                                  objects, sync=sync, container=tight))
        return names

    def cards(self, items, y=148, h=84):
        count = len(items)
        width = (1248 - GAP * (count - 1)) // count
        for i, (entity, name, caption) in enumerate(items):
            # Ingen automatiske visningsenheder: målets format bestemmer (mio. kr. står i titlen)
            self.add("card", 16 + i * (width + GAP), y, width, h, {"Values": [measure(entity, name)]}, caption,
                     objects={"labels": [{"properties": {"labelDisplayUnits": lit("1D")}}]})

    def no_filter(self, source, targets):
        for t in targets:
            self.interactions.append({"source": source, "target": t, "type": "NoFilter"})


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


def column_widths(widths):
    """Faste kolonnebredder i tabeller, så der ikke opstår vandret scrollbar."""
    return {"columnWidth": [{"properties": {"value": lit(f"{w}D")}, "selector": {"metadata": ref}} for ref, w in widths.items()]}


LEGEND_TOP = {"legend": [{"properties": {"show": lit("true"), "position": text("Top")}}]}
# Aksetitler skjules: diagramtitlen siger allerede, hvad akserne viser
NO_AXIS_TITLES = {"categoryAxis": [{"properties": {"showAxisTitle": lit("false"), "maxMarginFactor": lit("40L")}}],
                  "valueAxis": [{"properties": {"showAxisTitle": lit("false")}}]}
WHITE_LABELS = {"labels": [{"properties": {"show": lit("true"), "color": solid(WHITE)}}]}


def merged(*dicts):
    out = {}
    for d in dicts:
        out.update(d)
    return out


NOTE = ("SYNTETISKE data, ikke et NIRAS-produkt  ·  Risikoscore = sandsynlighed for, at slutomkostningen overstiger "
        "budgettet med mere end 5 %  ·  Høj ≥ 70 %, Middel ≥ 40 %")


def project_slicers():
    return [(col("DimProject", "Projekttype"), "Projekttype", "SyncType", False),
            (col("DimProject", "project_manager", "Projektleder"), "Projektleder", "SyncPM", False)]


# ---------------------------------------------------------------- sider
def portfolio():
    p = Page("portfolio", "Porteføljeoverblik")
    p.header("ProjectGuard  ·  Porteføljeoverblik", NOTE)
    p.slicers(project_slicers() + [(col("DimProject", "Projektstatus"), "Projektstatus", "SyncStatus", False)], h=56)
    p.cards([("ProjectCurrent", "Aktive projekter", "Aktive projekter"),
             ("ProjectCurrent", "Projekter med høj risiko", "Projekter med høj risiko"),
             ("ProjectCurrent", "Andel med høj risiko", "Andel med høj risiko"),
             ("FactAlert", "Åbne risikoalarmer", "Åbne risikoalarmer"),
             ("FactSnapshot", "Budgetafvigelse (mio. kr.)", "Budgetafvigelse, mio. kr."),
             ("ProjectCurrent", "Data til og med", "Data til og med")])
    count = measure("ProjectCurrent", "Aktive projekter", "Projekter")
    p.add("barChart", 16, 248, 392, 456,
          {"Category": [col("ProjectCurrent", "Projekttype")], "Y": [count],
           "Series": [col("ProjectCurrent", "Risikoniveau")],
           "Tooltips": [measure("DimProject", "Budget (mio. kr.)", "Budget, mio. kr."),
                        measure("FactSnapshot", "Budgetafvigelse (mio. kr.)", "Budgetafvigelse, mio. kr.")]},
          "Risikofordeling pr. projekttype (antal projekter)",
          objects=series_colors("ProjectCurrent", "Risikoniveau", RISK_COLORS, merged(WHITE_LABELS, LEGEND_TOP)),
          header=True)
    prob = col("ProjectCurrent", "probability", "Risikoscore")
    widths = {"ProjectCurrent.project_number": 78, "ProjectCurrent.name": 170, "ProjectCurrent.project_manager": 100,
              "ProjectCurrent.percent_complete": 72, "ProjectCurrent.estimate_at_completion": 112,
              "ProjectCurrent.budget_variance": 112, "ProjectCurrent.probability": 78, "ProjectCurrent.Risikoniveau": 82}
    p.add("tableEx", 424, 248, 840, 456,
          {"Values": [col("ProjectCurrent", "project_number", "Projekt"), col("ProjectCurrent", "name", "Navn"),
                      col("ProjectCurrent", "project_manager", "Projektleder"),
                      col("ProjectCurrent", "percent_complete", "Fremdrift"),
                      col("ProjectCurrent", "estimate_at_completion", "EAC"),
                      col("ProjectCurrent", "budget_variance", "Budget − EAC"), prob,
                      col("ProjectCurrent", "Risikoniveau", "Risikoniveau")]},
          "Projekter sorteret efter risikoscore (højeste først)", sort=sort_by(prob),
          objects=column_widths(widths), header=True)
    return p


def economy():
    p = Page("economy", "Projektøkonomi og risiko")
    p.header("ProjectGuard  ·  Projektøkonomi og risiko",
             "Tallene viser hvert projekts seneste registrering til og med den valgte måned  ·  "
             "EAC = faktiske omkostninger + restomkostninger  ·  SYNTETISKE data")
    names = p.slicers(project_slicers() + [
        (col("DimProject", "project_number", "Projekt"), "Projekt", "SyncProject", False),
        (col("DimDate", "Måned", "Måned"), "Status pr. måned", None, True)], h=56)
    month_slicer = names[-1]
    p.cards([("DimProject", "Budget (mio. kr.)", "Budget, mio. kr."),
             ("FactSnapshot", "Faktiske omkostninger (mio. kr.)", "Faktiske omkostninger, mio. kr."),
             ("FactSnapshot", "Forventet slutomkostning (mio. kr.)", "EAC, mio. kr."),
             ("FactSnapshot", "Budgetafvigelse (mio. kr.)", "Budgetafvigelse, mio. kr."),
             ("FactAssessment", "Risikoscore", "Risikoscore (gns.)")])
    econ = p.add("lineChart", 16, 248, 616, 220,
                 {"Category": [col("DimDate", "Måned")],
                  "Y": [measure("FactSnapshot", "Faktiske omkostninger (mio. kr.)", "Faktiske omkostninger"),
                        measure("FactSnapshot", "Forventet slutomkostning (mio. kr.)", "EAC")]},
                 "Økonomisk udvikling (mio. kr.)", objects=LEGEND_TOP, header=True)
    risk = p.add("lineChart", 648, 248, 616, 220,
                 {"Category": [col("DimDate", "Måned")],
                  "Y": [measure("FactAssessment", "Risikoscore", "Risikoscore")]},
                 "Udvikling i risikoscore (gennemsnit for de valgte projekter)",
                 objects={"valueAxis": [{"properties": {"showAxisTitle": lit("false"), "start": lit("0D"), "end": lit("1D")}}],
                          "dataPoint": [{"properties": {"fill": solid(HIGH)}}]}, header=True)
    p.add("clusteredColumnChart", 16, 484, 616, 220,
          {"Category": [col("DimProject", "Projekttype")],
           "Y": [measure("DimProject", "Budget (mio. kr.)", "Budget"),
                 measure("FactSnapshot", "Faktiske omkostninger (mio. kr.)", "Faktiske omkostninger"),
                 measure("FactSnapshot", "Forventet slutomkostning (mio. kr.)", "EAC")]},
          "Budget, faktiske omkostninger og EAC pr. projekttype (mio. kr.)", objects=LEGEND_TOP, header=True)
    factor = measure("FactRiskFactor", "Bidrag til risikoscore (pp)", "Bidrag, procentpoint")
    p.add("barChart", 648, 484, 616, 220,
          {"Category": [col("FactRiskFactor", "factor_name", "Risikofaktor")], "Y": [factor]},
          "Risikofaktorer i seneste vurdering (procentpoint)",
          sort=sort_by(factor), objects=merged(LABELS_ON, {"dataPoint": [{"properties": {"fill": solid(SPIRIT)}}]}),
          header=True)
    # Månedsslicer styrer kort og risikofaktorer, men ikke tidsserierne
    p.no_filter(month_slicer, [econ, risk])
    return p


LABELS_ON = {"labels": [{"properties": {"show": lit("true"), "color": solid(INK)}}]}


def external():
    p = Page("external", "Eksterne markedsforhold")
    p.header("ProjectGuard  ·  Eksterne markedsforhold",
             "Kilde: Danmarks Statistik, Statistikbanken (BYG43 og SBLON10P, åbent API, seneste kvartal 2026K3)  ·  "
             "branchetal, ikke NIRAS' egne omkostninger")
    p.add("lineChart", 16, 80, 840, 304,
          {"Category": [col("ExtByggeomkostningsindeks", "Kvartalsstart", "Kvartal")],
           "Y": [measure("ExtByggeomkostningsindeks", "Byggeomkostningsindeks", "Indeks")],
           "Series": [col("ExtByggeomkostningsindeks", "Art", "Art")]},
          "Byggeomkostningsindeks for boliger, BYG43 (indeks, 2021 = 100)",
          objects=series_colors("ExtByggeomkostningsindeks", "Art",
                                {"I alt": INK, "Materialer": SPIRIT, "Arbejdsomkostninger": BLUE}, LEGEND_TOP),
          header=True)
    p.add("lineChart", 16, 400, 840, 304,
          {"Category": [col("ExtLoenindeks", "Kvartalsstart", "Kvartal")],
           "Y": [measure("ExtLoenindeks", "Lønindeks", "Indeks")],
           "Series": [col("ExtLoenindeks", "Branche", "Branche")]},
          "Standardberegnet lønindeks, virksomheder og organisationer, SBLON10P (indeks, 2016 = 100)",
          objects=series_colors("ExtLoenindeks", "Branche",
                                {"N Rådgivning, forskning og udvikling": SPIRIT, "F Byggeri og anlæg": BLUE,
                                 "A-V Brancher i alt": MUTED}, LEGEND_TOP),
          header=True)
    p.add("textbox", 872, 80, 392, 624, objects={"general": [{"properties": {"paragraphs": paragraphs(
        ("Hvad viser siden?", 12, SPIRIT, True),
        ("Udviklingen i byggeomkostninger og lønninger uden for projekterne. Byggeri er NIRAS' største sektor "
         "(22,5 % af omsætningen, NIRAS 2026, s. 5), og løn er rådgivningsprojekternes største omkostning.", 10, INK, False),
        ("Sådan kan tallene bruges", 12, SPIRIT, True),
        ("Ved budgettering og prisfastsættelse af fastprisprojekter: stiger indeksene hurtigere end forudsat i "
         "budgettet, er der større risiko for, at projektets slutomkostning overstiger budgettet.", 10, INK, False),
        ("Begrænsning", 12, SPIRIT, True),
        ("Indeksene er branchetal og indgår ikke i ML-modellen. De syntetiske projektdata er ikke knyttet til "
         "faktiske kalenderperioder, så en sammenhæng med projektrisiko er en hypotese til en pilot.", 10, INK, False),
        ("Definitioner", 12, SPIRIT, True),
        ("BYG43: hovedindeks for boliger, delindeks i alt, opdelt på materialer og arbejdsomkostninger. "
         "SBLON10P: standardberegnet lønindeks for branche N, F og alle brancher.", 10, INK, False))}}]},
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
    write_json(BASE / THEME_FILE, THEME)  # genbrugeligt tema (Vis > Temaer > Gennemse efter temaer)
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
        meta = {"$schema": PAGE_SCHEMA, "name": page.name, "displayName": page.display,
                "displayOption": "FitToPage", "height": 720, "width": 1280}
        if page.interactions:
            meta["visualInteractions"] = page.interactions
        write_json(PAGES / page.name / "page.json", meta)
        for v in page.visuals:
            write_json(PAGES / page.name / "visuals" / v["name"] / "visual.json", v)
    write_json(PAGES / "pages.json", {"$schema": PAGES_SCHEMA, "pageOrder": [p.name for p in pages], "activePageName": "portfolio"})
    print("sider:", len(pages), "visualiseringer:", sum(len(p.visuals) for p in pages))


if __name__ == "__main__":
    build()
