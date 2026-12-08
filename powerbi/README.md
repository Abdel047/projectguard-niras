# Power BI – ProjectGuard

`ProjectGuard.pbip` er et Power BI-projekt (PBIP: semantisk model i `model.bim`, rapport i PBIR-format), som genereres af `build_powerbi.py` og åbnes i Power BI Desktop.

| Side | Bruger | Beslutning |
|---|---|---|
| Portefølje | Controller, sektorledelse | Hvilke projekter skal gennemgås nu? |
| Risikoudvikling | Ledelse, Risk Steering Committee | Bliver risikobilledet bedre eller værre; hvad tilføjer ML i forhold til EAC-reglen? |
| Alarmer og handlinger | Risk Steering Committee | Følges alarmer op med handlinger? |
| Ekstern kontekst | Controller | Omkostningspres i byggeriet (Danmarks Statistik, BYG43) |
| Om rapporten | Alle | Definitioner, datagrundlag, begrænsninger |

**Datakilder:** (1) schemaet `analytics` i ProjectGuard (views, ADR-0007), (2) Danmarks Statistik, tabel BYG43 (Byggeomkostningsindeks for boliger, 2021 = 100), hentet via Statistikbankens åbne API. BYG42 er udgået (sidst opdateret 2024) og bruges ikke.

**Stjernemodel:** DimProject og DimDate (dimensioner); FactSnapshot, FactAssessment og FactAlert (fakta) med DateKey og project_id; ProjectCurrent (læsemodel, én række pr. projekt); ExtByggeomkostningsindeks (ekstern, uden relation, da den er på kvartalsniveau).

**Opsætning:**
1. Start stacken: `docker compose up -d`.
2. Opret en read-only login-bruger i rollen `powerbi_reader` (kun lokalt; adgangskoden ligger i `.env`, aldrig i git):
   `CREATE ROLE pbi_user LOGIN PASSWORD '<fra .env>' IN ROLE powerbi_reader;`
3. Åbn `ProjectGuard.pbip`, tryk *Opdater*, og log ind med `pbi_user` (Database-godkendelse). Danmarks Statistik: anonym adgang.
4. Ændringer laves i `build_powerbi.py` → kør `python powerbi/build_powerbi.py` → *Anvend eksterne ændringer* i Power BI Desktop.

Verificeret 8/12-2026 i Power BI Desktop 2.160: alle fem sider indlæses med data (40 syntetiske projekter, 11 alarmer); `pbi_user` kan læse `analytics`, men nægtes adgang til `project_financials` (least privilege kontrolleret). Skærmbilleder ligger i projektmappen `11 - Power BI/screenshots`.

Alle projektdata er **syntetiske**.
