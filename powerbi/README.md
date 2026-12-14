# Power BI – ProjectGuard

Power BI-rapporten findes i to former:

- `ProjectGuard.pbip` i denne mappe: Power BI-projekt (PBIR-rapport og TMDL-model) til versionsstyring i git.
- `ProjectGuard – Power BI.pbix`: almindelig Power BI-fil gemt fra Power BI Desktop. Den ligger i projektmappen
  `11 - Power BI` og ikke i git (`*.pbix` er udeladt i `.gitignore`).

Begge bruger **Import-tilstand**. Filen indeholder de senest indlæste demo-data og kan derfor åbnes uden database eller Docker.

| Side | Indhold | Beslutning |
|---|---|---|
| Porteføljeoverblik | Aktive projekter, projekter og andel med høj risiko, åbne risikoalarmer, budgetafvigelse, dato for seneste data, risikofordeling pr. projekttype og projekter sorteret efter risikoscore | Hvilke projekter skal gennemgås nu? |
| Projektøkonomi og risiko | Budget, faktiske omkostninger, EAC, budgetafvigelse og risikoscore pr. valgt måned; økonomisk udvikling, risikoudvikling, beløb pr. projekttype og risikofaktorer i seneste vurdering | Bliver økonomien og risikobilledet bedre eller værre, og hvorfor? |
| Eksterne markedsforhold | Byggeomkostningsindeks for boliger (BYG43, 2021 = 100) og standardberegnet lønindeks (SBLON10P, 2016 = 100) fra Danmarks Statistik | Hvilket omkostningspres ligger uden for projekterne? (Indgår ikke i ML-modellen) |

**Datakilder:** (1) schemaet `analytics` i ProjectGuard (read-only views, ADR-0007) og (2) Danmarks Statistiks åbne API (BYG43 og SBLON10P).

**Power Query:** forespørgslerne er ordnet i grupperne *Parameters* (Server, Database), *Dimensions*, *Facts* og *External Data*. Trinene har standardnavne (Source, Navigation, Changed Type osv.). PostgreSQL-forespørgslerne folder til databasen, fordi de kun læser views og ændrer datatyper. Der står ingen adgangskoder i M-koden. Hele M-koden står i [M-KODE.md](M-KODE.md).

**Model:** stjernemodel med DimProject og DimDate som dimensioner og FactSnapshot, FactAssessment, FactAlert og FactRiskFactor som fakta (1:* og filtrering i én retning). DimDate er markeret som datotabel, og automatisk dato/klokkeslæt er slået fra. ProjectCurrent er en læsemodel med én række pr. projekt (seneste snapshot og seneste vurdering), koblet 1:1 til DimProject. FactRiskFactor kommer fra viewet `analytics.v_fact_risk_factor` (migration 0003) og indeholder bidragene i den seneste vurdering pr. projekt. Tekniske kolonner er skjult. Risikogrænser: Høj ≥ 0,70 og Middel ≥ 0,40.

**DAX:** målene ligger i visningsmapperne Portefølje, Økonomi, Risiko, Alarmer og Eksterne data. Beløb og risikoscore tager hvert projekts seneste registrering til og med den valgte periode, så snapshots og vurderinger ikke lægges sammen på tværs af måneder. Uden datofilter svarer tallene til webappen (fx budgetafvigelse −3,6 mio. kr. og 7 projekter med høj risiko). Alle mål med formel, format og mappe står i [DAX-MAAL.md](DAX-MAAL.md).

**Tema:** `NIRAS-PowerBI-Theme.json` (også registreret i rapporten). Farverne er aflæst på niras.dk 14/12-2026: spirit #004C64/#2D657D, blue #58C5C7, flade #E3F3F1, tekst #333132/#58595B, kanter #D1D3D4. Statusfarver: høj #BA1223 (logoets rød), middel #F68B1F, lav #36706B. Skrifttypen er Segoe UI. NIRAS-logoet lægges kun lokalt (`StaticResources/RegisteredResources/niras_logo.png`, udeladt i git). Rapporten er et eksamensprojekt og ikke et officielt NIRAS-produkt.

**Opdatering fra databasen:**
1. Start stacken: `docker compose up -d`.
2. Opret lokalt en read-only bruger i rollen `powerbi_reader`. Adgangskoden står i `.env` og aldrig i git:
   `CREATE ROLE pbi_user LOGIN PASSWORD '<fra .env>' IN ROLE powerbi_reader;`
3. Åbn filen, vælg *Opdater*, og log ind med `pbi_user` (databasegodkendelse). Danmarks Statistik bruger anonym adgang.
   Server og database ændres under *Transformér data > Rediger parametre* (standard: `localhost:5432` og `projectguard`).

**Ændringer:** Rapportsiderne genereres af `build_powerbi.py` (`python powerbi/build_powerbi.py`). Modellen redigeres i Power BI Desktop eller direkte i TMDL-filerne.

Alle projektdata er **syntetiske**.
