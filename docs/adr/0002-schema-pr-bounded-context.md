# ADR-0002: Ét PostgreSQL-schema pr. bounded context, ingen cross-schema FK

**Status:** Accepteret · **Dato:** 2026-12-08

## Kontekst
Hver bounded context ejer sin model og sine data (Khononov 2022, kap. 3). En fælles tabelmodel ville koble kontekstenerne på databaseniveau og gøre ADR-0001's mulighed for udskillelse illusorisk.

## Beslutning
Schemas: `project_financials`, `risk_assessment`, `risk_actions`, `identity`, `integration` (event log) og `analytics` (read-only views). Fremmednøgler findes kun inden for et schema. Referencer på tværs (fx `risk_alerts.project_id`) er logiske id'er uden FK. Invarianter, der kan udtrykkes i databasen, sikres også dér som ekstra lag: CHECK-constraints, `UNIQUE(project_id, period_end)`, `UNIQUE(snapshot_id, model_version, risk_type)`, det partielle unikke indeks `uq_one_active_alert_per_project_type` og append-only triggers på historiktabeller.

## Alternativer
- **Én database pr. context:** fravalgt for MVP'en (mere drift, ingen gevinst ved én server); schemas giver samme logiske adskillelse.
- **Cross-schema FK:** fravalgt, fordi det binder kontekstenernes livscyklus sammen.

## Konsekvenser
+ Klar ejerskab; migrationer kan opdeles pr. context.
+ Databasen er sidste forsvarslinje for de vigtigste regler (defense in depth).
− Referentiel integritet på tværs sikres af applikationen (ACL) og ikke af databasen.
− Analytics-views samler data på tværs og er bevidst en undtagelse (læsemodel, ADR-0007).
