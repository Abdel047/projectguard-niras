# Power Query (M) – ProjectGuard

Genereret fra TMDL-filerne i `ProjectGuard.SemanticModel/definition` (14. december 2026). Forespørgslerne er ordnet i grupperne Parameters, Dimensions, Facts og External Data. Der står ingen adgangskoder i koden; databaselogin gemmes i Power BI Desktops datakildeindstillinger.

## Parameters

```
/// PostgreSQL-server (host:port). Lokalt: localhost:5432.
expression Server = "localhost:5432" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]
	lineageTag: 5e78c057-0a47-41de-a856-7dbb71b0a087
	queryGroup: Parameters

	annotation PBI_ResultType = Text

/// Databasenavn.
expression Database = "projectguard" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]
	lineageTag: fd8fd087-5c25-403e-9b65-3be29d87fa8e
	queryGroup: Parameters

	annotation PBI_ResultType = Text
```

## DimProject (gruppe: Dimensions)

```m
let
    Source = PostgreSQL.Database(Server, Database),
    Navigation = Source{[Schema="analytics", Item="v_dim_project"]}[Data],
    #"Changed Type" = Table.TransformColumnTypes(Navigation, {
        {"project_id", type text},
        {"project_number", type text},
        {"name", type text},
        {"project_type", type text},
        {"project_manager", type text},
        {"start_date", type date},
        {"planned_end_date", type date},
        {"status", type text},
        {"currency", type text},
        {"working_budget", type number},
        {"planned_hours", type number},
        {"contract_value", type number},
        {"planned_duration_days", Int64.Type}
    })
in
    #"Changed Type"
```

## DimDate (gruppe: Dimensions)

```m
let
    StartDate = #date(2024, 1, 1),
    DayCount = Duration.Days(#date(2027, 12, 31) - StartDate) + 1,
    Source = Table.FromList(List.Dates(StartDate, DayCount, #duration(1, 0, 0, 0)), Splitter.SplitByNothing(), {"Date"}),
    #"Changed Type" = Table.TransformColumnTypes(Source, {{"Date", type date}}),
    #"Added DateKey" = Table.AddColumn(#"Changed Type", "DateKey", each Date.Year([Date]) * 10000 + Date.Month([Date]) * 100 + Date.Day([Date]), Int64.Type),
    #"Added Year" = Table.AddColumn(#"Added DateKey", "År", each Date.Year([Date]), Int64.Type),
    #"Added Month" = Table.AddColumn(#"Added Year", "Måned", each Date.ToText([Date], "yyyy-MM"), type text),
    #"Added Quarter" = Table.AddColumn(#"Added Month", "Kvartal", each Text.From(Date.Year([Date])) & "K" & Text.From(Date.QuarterOfYear([Date])), type text)
in
    #"Added Quarter"
```

## FactSnapshot (gruppe: Facts)

```m
let
    Source = PostgreSQL.Database(Server, Database),
    Navigation = Source{[Schema="analytics", Item="v_fact_financial_snapshot"]}[Data],
    #"Changed Type" = Table.TransformColumnTypes(Navigation, {
        {"snapshot_id", type text},
        {"project_id", type text},
        {"period_end", type date},
        {"date_key", Int64.Type},
        {"actual_cost", type number},
        {"estimate_to_complete", type number},
        {"estimate_at_completion", type number},
        {"budget_variance", type number},
        {"percent_complete", type number},
        {"actual_hours", type number},
        {"cost_performance_index", type number},
        {"earned_value", type number},
        {"is_latest", type logical}
    })
in
    #"Changed Type"
```

## FactAssessment (gruppe: Facts)

```m
let
    Source = PostgreSQL.Database(Server, Database),
    Navigation = Source{[Schema="analytics", Item="v_fact_risk_assessment"]}[Data],
    #"Changed Type" = Table.TransformColumnTypes(Navigation, {
        {"assessment_id", type text},
        {"project_id", type text},
        {"snapshot_id", type text},
        {"period_end", type date},
        {"date_key", Int64.Type},
        {"risk_type", type text},
        {"probability", type number},
        {"risk_level", type text},
        {"model_version", type text},
        {"baseline_flag", type logical},
        {"ml_flag", type logical},
        {"assessed_at", type datetime}
    })
in
    #"Changed Type"
```

## FactAlert (gruppe: Facts)

```m
let
    Source = PostgreSQL.Database(Server, Database),
    Navigation = Source{[Schema="analytics", Item="v_fact_risk_alert"]}[Data],
    #"Changed Type" = Table.TransformColumnTypes(Navigation, {
        {"alert_id", type text},
        {"project_id", type text},
        {"risk_type", type text},
        {"priority", type text},
        {"status", type text},
        {"owner", type text},
        {"created_at", type datetime},
        {"closed_at", type datetime},
        {"date_key", Int64.Type},
        {"days_open", type number},
        {"action_count", Int64.Type}
    })
in
    #"Changed Type"
```

## FactRiskFactor (gruppe: Facts)

```m
let
    Source = PostgreSQL.Database(Server, Database),
    Navigation = Source{[Schema="analytics", Item="v_fact_risk_factor"]}[Data],
    #"Changed Type" = Table.TransformColumnTypes(Navigation, {
        {"assessment_id", type text},
        {"project_id", type text},
        {"factor_rank", Int64.Type},
        {"feature", type text},
        {"factor_name", type text},
        {"contribution_pp", type number}
    })
in
    #"Changed Type"
```

## ProjectCurrent (gruppe: Facts)

```m
let
    Source = PostgreSQL.Database(Server, Database),
    Navigation = Source{[Schema="analytics", Item="v_project_current"]}[Data],
    #"Changed Type" = Table.TransformColumnTypes(Navigation, {
        {"project_id", type text},
        {"project_number", type text},
        {"name", type text},
        {"project_type", type text},
        {"project_manager", type text},
        {"status", type text},
        {"working_budget", type number},
        {"period_end", type date},
        {"actual_cost", type number},
        {"estimate_at_completion", type number},
        {"budget_variance", type number},
        {"percent_complete", type number},
        {"cost_performance_index", type number},
        {"probability", type number},
        {"risk_level", type text},
        {"baseline_flag", type logical}
    })
in
    #"Changed Type"
```

## ExtByggeomkostningsindeks (gruppe: 'External Data')

```m
let
    Source = Csv.Document(Web.Contents("https://api.statbank.dk/v1/data/BYG43/CSV",
        [Query = [lang = "da", HINDEKS = "01", DINDEKS = "10000", ART = "1002,1004,1006", TAL = "100", Tid = "*"]]),
        [Delimiter = ";", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    #"Removed Other Columns" = Table.SelectColumns(#"Promoted Headers", {"ART", "TID", "INDHOLD"}),
    #"Renamed Columns" = Table.RenameColumns(#"Removed Other Columns", {{"ART", "Art"}, {"TID", "Kvartal"}, {"INDHOLD", "Indeks"}}),
    #"Changed Type" = Table.TransformColumns(#"Renamed Columns", {{"Indeks", each Number.FromText(_, "da-DK"), type number}}),
    #"Added Quarter Start" = Table.AddColumn(#"Changed Type", "Kvartalsstart", each #date(Number.FromText(Text.Start([Kvartal], 4)),
        (Number.FromText(Text.End([Kvartal], 1)) - 1) * 3 + 1, 1), type date),
    #"Filtered Rows" = Table.SelectRows(#"Added Quarter Start", each [Kvartalsstart] >= #date(2020, 1, 1))
in
    #"Filtered Rows"
```

## ExtLoenindeks (gruppe: 'External Data')

```m
let
    Source = Csv.Document(Web.Contents("https://api.statbank.dk/v1/data/SBLON10P/CSV",
        [Query = [lang = "da", BRANCHE1020 = "N,F,A-V", VARIA1 = "100", Tid = "*"]]),
        [Delimiter = ";", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    #"Removed Other Columns" = Table.SelectColumns(#"Promoted Headers", {"BRANCHE1020", "TID", "INDHOLD"}),
    #"Renamed Columns" = Table.RenameColumns(#"Removed Other Columns", {{"BRANCHE1020", "Branche"}, {"TID", "Kvartal"}, {"INDHOLD", "Indeks"}}),
    #"Removed Missing Values" = Table.SelectRows(#"Renamed Columns", each [Indeks] <> ".."),
    #"Changed Type" = Table.TransformColumns(#"Removed Missing Values", {{"Indeks", each Number.FromText(_, "da-DK"), type number}}),
    #"Added Quarter Start" = Table.AddColumn(#"Changed Type", "Kvartalsstart", each #date(Number.FromText(Text.Start([Kvartal], 4)),
        (Number.FromText(Text.End([Kvartal], 1)) - 1) * 3 + 1, 1), type date),
    #"Filtered Rows" = Table.SelectRows(#"Added Quarter Start", each [Kvartalsstart] >= #date(2020, 1, 1))
in
    #"Filtered Rows"
```
