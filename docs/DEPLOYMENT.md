# Deployment og drift

## Deploymentstrategi (begrundelse)
1. **Testkunde/demo (verificeret):** `docker compose up --build` på en maskine med Docker. Alle porte bindes til 127.0.0.1. Det er den strategi, MVP'en faktisk er afprøvet med.
2. **Cloud (designet, ikke oprettet):** Azure Container Apps + Azure Database for PostgreSQL Flexible Server + Key Vault + Log Analytics, defineret i `infra/main.bicep`. Valgt fordi NIRAS' platform er Microsoft-baseret (Fabric, Power BI, Microsoft 365), og fordi Container Apps kører de samme images som CI bygger (ADR-0008).

Pipeline: push/PR → `ci.yml` (lint, test mod PostgreSQL, pip-audit, npm audit, gitleaks, build, Trivy, smoke test) → image til GHCR med commit-SHA (kun main) → `deploy.yml` (manuel, kræver godkendelse i environment `test`) → Bicep-deploy → smoke test. Rollback = kør `deploy.yml` med forrige SHA.

## Lokal kørsel
```bash
cp .env.example .env          # sæt PG_JWT_SECRET og POSTGRES_PASSWORD
docker compose up --build -d
# Web: http://localhost:8080 · API-docs: http://localhost:8010/docs · DB: 127.0.0.1:5432
```
Demo-brugere oprettes af seed-data, når `PG_SEED_DEMO=true` (kun til demo; se `backend/app/seed.py`).

## Cloud-deploy (når gruppen har godkendt abonnement og omkostninger)
1. Opret resource group, fx `rg-projectguard-test` (West Europe).
2. Opret en app-registrering med federated credential til GitHub-repoet (OIDC) og giv den rollen *Contributor* på resource group'en.
3. GitHub: environment `test` med påkrævet reviewer; secrets `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `PG_ADMIN_PASSWORD`, `PG_JWT_SECRET`; variabel `AZURE_RESOURCE_GROUP`.
4. GHCR-pakkerne skal være læsbare for Container Apps (offentlige eller med registry-credentials).
5. Kør *Deploy (Azure, manuel)* med den ønskede commit-SHA.

Omkostninger: Container Apps skalerer til 0 (betales efter forbrug); PostgreSQL B1ms, Key Vault og Log Analytics koster et mindre månedligt beløb. Priser kontrolleres i Azure Pricing Calculator før oprettelse; der er ikke oprettet ressourcer.

## Drift og observability
- **Platform (SRE):** `/health/live` og `/health/ready` (bruges af compose-healthcheck og Container Apps-probes), struktureret JSON-logning med request-id, logs i Log Analytics i cloud.
- **Produkt (forretning):** risikoniveau pr. projekt, åbne alarmer og gennemløbstid i appen og i Power BI.
- **Backup:** PostgreSQL Flexible Server med 7 dages backup (cloud); `pgdata`-volume lokalt.
- **Hemmeligheder:** `.env` lokalt (aldrig i git, kontrolleret af gitleaks); Key Vault + managed identity i cloud.
