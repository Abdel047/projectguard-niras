# ADR-0004: ML-model som domain service bag en RiskModel-port

**Status:** Accepteret · **Dato:** 2026-12-08

## Kontekst
Risikovurderingen er kernedomænet. Logik, der ikke naturligt hører til ét aggregat, placeres i en domain service (Khononov 2022, kap. 6; underviserfeedback 2026: "en ML-model ... lægges i en domain service").

## Beslutning
`RiskPredictionService` (domæne) beregner features via `build_features()`, kalder en `RiskModel`-protokol (port) og klassificerer resultatet med `RiskThresholds`. `SklearnRiskModel` (infrastruktur) implementerer porten og loader et versioneret joblib-artefakt. Resultatet er aggregatet `RiskAssessment` med `RiskScore`, niveau, forklarende `RiskFactor`'er, modelversion og baseline-flag.

## Alternativer
- **Model i API-laget:** fravalgt; forretningslogik hører ikke i endpoints.
- **Ekstern ML-service (fx Azure ML endpoint):** fravalgt for MVP'en; en ekstra netværksafhængighed i kernen uden gevinst.

## Konsekvenser
+ Domænet kan testes med en falsk model; modellen kan udskiftes uden ændring i domænet.
+ Modelversion gemmes på hver vurdering (sporbarhed, reproducerbarhed).
− Modellen loades i API-processen; en stor model vil øge hukommelsesforbrug.
