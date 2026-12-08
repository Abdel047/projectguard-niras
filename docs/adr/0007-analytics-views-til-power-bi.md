# ADR-0007: Power BI læser analytics-views via read-only rolle

**Status:** Accepteret · **Dato:** 2026-12-08

## Kontekst
Ledelse og controllere skal se portefølje, risikoudvikling og alarmhåndtering. Power BI er NIRAS' eksisterende BI-værktøj (praktikrapport P1). Dashboards skal være en uafhængig analytics-løsning og må ikke koble sig til de operationelle tabeller.

## Beslutning
Schemaet `analytics` udstiller en stjernemodel som views: `v_dim_project`, `v_fact_financial_snapshot`, `v_fact_risk_assessment`, `v_fact_risk_alert` samt læsemodellerne `v_project_current` og `v_assessment_by_period`. Rollen `powerbi_reader` har kun `USAGE` på `analytics` og `SELECT` på views. Datodimensionen og eksterne data (Danmarks Statistik) lægges i Power BI.

## Alternativer
- **Power BI direkte på operationelle tabeller:** fravalgt (kobling, risiko for fejlfortolkning, bredere rettigheder).
- **Separat data warehouse:** relevant hos NIRAS (Fabric, ADR-0009), overdimensioneret i MVP'en.

## Konsekvenser
+ Views er en stabil kontrakt; de operationelle tabeller kan ændres bag dem.
− Views beregnes ved forespørgsel; ved store datamængder skal der bruges import/inkrementel opdatering eller Fabric.
