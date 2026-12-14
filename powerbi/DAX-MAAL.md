# DAX-mål – ProjectGuard

Genereret fra TMDL-filerne (14. december 2026). Målene er grupperet i visningsmapper. Beløb og risikoscore tager hvert projekts seneste registrering til og med den valgte måned, så snapshots og vurderinger ikke lægges sammen på tværs af måneder.

### Antal projekter
Tabel: DimProject · Mappe: Økonomi · Format: #,0

```dax
COUNTROWS(DimProject)
```

### Budget
Tabel: DimProject · Mappe: Økonomi · Format: #,0 "kr.";-#,0 "kr.";#,0 "kr."

```dax
SUM(DimProject[working_budget])
```

### Budget (mio. kr.)
Tabel: DimProject · Mappe: Økonomi · Format: #,0.0;-#,0.0;0.0

```dax
DIVIDE([Budget], 1000000)
```

### Faktiske omkostninger
Tabel: FactSnapshot · Mappe: Økonomi · Format: #,0 "kr.";-#,0 "kr.";#,0 "kr."

```dax
VAR Slutdato = MAX(DimDate[Date])
VAR SidsteData = CALCULATE(MAX(FactSnapshot[period_end]), REMOVEFILTERS(DimDate))
VAR Resultat =
    SUMX(
        VALUES(DimProject[project_id]),
        VAR SenestePeriode =
            CALCULATE(MAX(FactSnapshot[period_end]), REMOVEFILTERS(DimDate), FactSnapshot[period_end] <= Slutdato)
        RETURN
            CALCULATE(SUM(FactSnapshot[actual_cost]), REMOVEFILTERS(DimDate), FactSnapshot[period_end] = SenestePeriode)
    )
RETURN
    IF(MIN(DimDate[Date]) > SidsteData, BLANK(), Resultat)
```

### Forventet slutomkostning (EAC)
Tabel: FactSnapshot · Mappe: Økonomi · Format: #,0 "kr.";-#,0 "kr.";#,0 "kr."

```dax
VAR Slutdato = MAX(DimDate[Date])
VAR SidsteData = CALCULATE(MAX(FactSnapshot[period_end]), REMOVEFILTERS(DimDate))
VAR Resultat =
    SUMX(
        VALUES(DimProject[project_id]),
        VAR SenestePeriode =
            CALCULATE(MAX(FactSnapshot[period_end]), REMOVEFILTERS(DimDate), FactSnapshot[period_end] <= Slutdato)
        RETURN
            CALCULATE(SUM(FactSnapshot[estimate_at_completion]), REMOVEFILTERS(DimDate), FactSnapshot[period_end] = SenestePeriode)
    )
RETURN
    IF(MIN(DimDate[Date]) > SidsteData, BLANK(), Resultat)
```

### Budgetafvigelse
Tabel: FactSnapshot · Mappe: Økonomi · Format: #,0 "kr.";-#,0 "kr.";#,0 "kr."

```dax
VAR Slutdato = MAX(DimDate[Date])
VAR SidsteData = CALCULATE(MAX(FactSnapshot[period_end]), REMOVEFILTERS(DimDate))
VAR Resultat =
    SUMX(
        VALUES(DimProject[project_id]),
        VAR SenestePeriode =
            CALCULATE(MAX(FactSnapshot[period_end]), REMOVEFILTERS(DimDate), FactSnapshot[period_end] <= Slutdato)
        RETURN
            CALCULATE(SUM(FactSnapshot[budget_variance]), REMOVEFILTERS(DimDate), FactSnapshot[period_end] = SenestePeriode)
    )
RETURN
    IF(MIN(DimDate[Date]) > SidsteData, BLANK(), Resultat)
```

### Faktiske omkostninger (mio. kr.)
Tabel: FactSnapshot · Mappe: Økonomi\Mio. kr. · Format: #,0.0;-#,0.0;0.0

```dax
DIVIDE([Faktiske omkostninger], 1000000)
```

### Forventet slutomkostning (mio. kr.)
Tabel: FactSnapshot · Mappe: Økonomi\Mio. kr. · Format: #,0.0;-#,0.0;0.0

```dax
DIVIDE([Forventet slutomkostning (EAC)], 1000000)
```

### Budgetafvigelse (mio. kr.)
Tabel: FactSnapshot · Mappe: Økonomi\Mio. kr. · Format: #,0.0;-#,0.0;0.0

```dax
DIVIDE([Budgetafvigelse], 1000000)
```

### Antal vurderinger
Tabel: FactAssessment · Mappe: Risiko · Format: #,0

```dax
COUNTROWS(FactAssessment)
```

### Vurderinger med høj risiko
Tabel: FactAssessment · Mappe: Risiko · Format: #,0

```dax
CALCULATE(COUNTROWS(FactAssessment), FactAssessment[risk_level] = "HIGH")
```

### Risikoscore
Tabel: FactAssessment · Mappe: Risiko · Format: 0 %;-0 %;0 %

```dax
VAR Slutdato = MAX(DimDate[Date])
VAR SidsteData = CALCULATE(MAX(FactAssessment[period_end]), REMOVEFILTERS(DimDate))
VAR Resultat =
    AVERAGEX(
        VALUES(DimProject[project_id]),
        VAR SenestePeriode =
            CALCULATE(MAX(FactAssessment[period_end]), REMOVEFILTERS(DimDate), FactAssessment[period_end] <= Slutdato)
        RETURN
            CALCULATE(AVERAGE(FactAssessment[probability]), REMOVEFILTERS(DimDate), FactAssessment[period_end] = SenestePeriode)
    )
RETURN
    IF(MIN(DimDate[Date]) > SidsteData, BLANK(), Resultat)
```

### Antal alarmer
Tabel: FactAlert · Mappe: Alarmer · Format: #,0

```dax
COUNTROWS(FactAlert)
```

### Åbne risikoalarmer
Tabel: FactAlert · Mappe: Alarmer · Format: #,0

```dax
CALCULATE(COUNTROWS(FactAlert), FactAlert[status] <> "CLOSED")
```

### Kritiske åbne alarmer
Tabel: FactAlert · Mappe: Alarmer · Format: #,0

```dax
CALCULATE(COUNTROWS(FactAlert), FactAlert[status] <> "CLOSED", FactAlert[priority] = "CRITICAL")
```

### Alarmer uden handling
Tabel: FactAlert · Mappe: Alarmer · Format: #,0

```dax
CALCULATE(COUNTROWS(FactAlert), FactAlert[status] <> "CLOSED", FactAlert[action_count] = 0)
```

### Gns. dage åben
Tabel: FactAlert · Mappe: Alarmer · Format: 0.0

```dax
AVERAGE(FactAlert[days_open])
```

### Handlinger pr. alarm
Tabel: FactAlert · Mappe: Alarmer · Format: 0.0

```dax
DIVIDE(SUM(FactAlert[action_count]), COUNTROWS(FactAlert))
```

### Bidrag til risikoscore (pp)
Tabel: FactRiskFactor · Mappe: Risiko · Format: +0.0;-0.0;0.0

```dax
AVERAGE(FactRiskFactor[contribution_pp])
```

### Projekter med høj risiko
Tabel: ProjectCurrent · Mappe: Portefølje · Format: #,0

```dax
CALCULATE(COUNTROWS(ProjectCurrent), ProjectCurrent[risk_level] = "HIGH", ProjectCurrent[status] = "ACTIVE")
```

### Andel med høj risiko
Tabel: ProjectCurrent · Mappe: Portefølje · Format: 0.0 %;-0.0 %;0.0 %

```dax
DIVIDE([Projekter med høj risiko], [Aktive projekter])
```

### Aktive projekter
Tabel: ProjectCurrent · Mappe: Portefølje · Format: #,0

```dax
CALCULATE(COUNTROWS(ProjectCurrent), ProjectCurrent[status] = "ACTIVE")
```

### Data til og med
Tabel: ProjectCurrent · Mappe: Portefølje · Format: dd-mm-yyyy

```dax
MAX(ProjectCurrent[period_end])
```

### Byggeomkostningsindeks
Tabel: ExtByggeomkostningsindeks · Mappe: Eksterne data · Format: 0.0

```dax
AVERAGE(ExtByggeomkostningsindeks[Indeks])
```

### Lønindeks
Tabel: ExtLoenindeks · Mappe: Eksterne data · Format: 0.0

```dax
AVERAGE(ExtLoenindeks[Indeks])
```
