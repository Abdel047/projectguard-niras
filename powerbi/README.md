# Power BI – ProjectGuard

Power BI-rapporten findes i to former:

- `ProjectGuard.pbip` i denne mappe: Power BI-projekt (PBIR-rapport og TMDL-model) til versionsstyring i git.
- `ProjectGuard – Power BI.pbix`: almindelig Power BI-fil gemt fra Power BI Desktop. Den ligger i projektmappen
  `11 - Power BI` og ikke i git (`*.pbix` er udeladt i `.gitignore`).

Begge bruger **Import-tilstand**. Filen indeholder de senest indlæste demo-data og kan derfor åbnes uden database eller Docker.

| Side | Indhold | Beslutning |
|---|---|---|
| Porteføljeoverblik | Antal projekter, projekter og andel med høj risiko, åbne alarmer, samlet budgetafvigelse, risikofordeling og prioriteret projektliste | Hvilke projekter skal gennemgås nu? |
| Projektøkonomi og risiko | Budget, faktisk omkostning og EAC pr. projekttype, gns. CPI, omkostningsudvikling, ML-risikovurderinger og risikoudvikling pr. måned | Bliver økonomien og risikobilledet bedre eller værre? |
| Eksterne markedsforhold | Byggeomkostningsindeks (BYG43) og lønindeks (SBLON10P) fra Danmarks Statistik, definitioner og datagrundlag | Hvilket omkostningspres ligger uden for projekterne? |

**Datakilder:** (1) schemaet `analytics` i ProjectGuard (read-only views, ADR-0007) og (2) Danmarks Statistiks åbne API (BYG43 og SBLON10P).

**Model:** stjernemodel med DimProject og DimDate som dimensioner og FactSnapshot, FactAssessment og FactAlert som fakta. ProjectCurrent er en læsemodel med én række pr. projekt (seneste snapshot og seneste vurdering). Den er koblet 1:1 til DimProject med filtrering i begge retninger, så alle nøgletal følger et klik i rapporten. Beregnede kolonner oversætter koder til dansk (fx HIGH → Høj, BUILDINGS → Byggeri). Risikogrænser: Høj ≥ 0,70 og Middel ≥ 0,40.

**Tema:** NIRAS-farver aflæst på niras.dk 14/12-2026 (spirit #004C64, blue #58C5C7, rock #333132/#58595B/#D1D3D4; risiko: #BA1223, #F68B1F, #36706B). Skrifttypen er Segoe UI. Temaet ligger i `ProjectGuard_NIRAS_theme.json`. NIRAS-logoet lægges kun lokalt (`StaticResources/RegisteredResources/niras_logo.png`, udeladt i git). Rapporten er et eksamensprojekt og ikke et officielt NIRAS-produkt.

**Opdatering fra databasen:**
1. Start stacken: `docker compose up -d`.
2. Opret lokalt en read-only bruger i rollen `powerbi_reader`. Adgangskoden står i `.env` og aldrig i git:
   `CREATE ROLE pbi_user LOGIN PASSWORD '<fra .env>' IN ROLE powerbi_reader;`
3. Åbn filen, vælg *Opdater*, og log ind med `pbi_user` (databasegodkendelse). Danmarks Statistik bruger anonym adgang.
   Server og database ændres under *Transformér data > Rediger parametre* (standard: `localhost:5432` og `projectguard`).

**Ændringer:** Rapportsiderne genereres af `build_powerbi.py` (`python powerbi/build_powerbi.py`). Modellen redigeres i Power BI Desktop eller direkte i TMDL-filerne.

Alle projektdata er **syntetiske**.
