# Architecture Decision Records (ADR)

Format: Kontekst → Beslutning → Alternativer (fravalgt og hvorfor) → Konsekvenser. Status: *Accepteret* = implementeret i MVP; *Foreslået* = designet, ikke implementeret.

| ADR | Titel | Status |
|---|---|---|
| [0001](0001-modulaer-monolit.md) | Modulær monolit frem for microservices | Accepteret |
| [0002](0002-schema-pr-bounded-context.md) | Ét PostgreSQL-schema pr. bounded context, ingen cross-schema FK | Accepteret |
| [0003](0003-domain-events-og-event-log.md) | In-process MessageBus med transaktionel event log | Accepteret |
| [0004](0004-ml-som-domain-service.md) | ML-model som domain service bag en RiskModel-port | Accepteret |
| [0005](0005-modelvalg-random-forest.md) | Random forest med EAC-regel som baseline | Accepteret |
| [0006](0006-sikkerhed-jwt-rbac.md) | JWT, RBAC, rate limiting og audit log (defense in depth) | Accepteret |
| [0007](0007-analytics-views-til-power-bi.md) | Power BI læser analytics-views via read-only rolle | Accepteret |
| [0008](0008-deployment-containere-azure.md) | Containere, GHCR og Azure Container Apps som cloud-mål | Accepteret (lokalt) / Foreslået (Azure) |
| [0009](0009-integration-via-fabric.md) | Integration med NIRAS via Microsoft Fabric frem for direkte ERP-kobling | Foreslået |

ADR'erne er udarbejdet af gruppen med AI-assistance (Claude) og gennemgået mod koden. Henvisninger: Khononov (2022), Goniwada (2022), Kuehn (2023).
