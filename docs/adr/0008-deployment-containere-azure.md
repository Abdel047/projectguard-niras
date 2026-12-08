# ADR-0008: Containere, GHCR og Azure Container Apps som cloud-mål

**Status:** Accepteret (containere, CI) · Foreslået (Azure) · **Dato:** 2026-12-08

## Kontekst
En MVP skal kunne testes af få kunder (underviserfeedback). NIRAS bruger Microsoft-platformen (Fabric, Power BI, Microsoft 365; P1), så Azure er det naturlige cloud-mål.

## Beslutning
API og web bygges som non-root Docker-images. CI (GitHub Actions) linter, tester mod rigtig PostgreSQL, scanner afhængigheder, hemmeligheder og images (Trivy), smoke-tester stacken og publicerer images til GHCR med commit-SHA som tag (kun main). Lokalt/testkunde: `docker compose up`. Cloud: Azure Container Apps (web + api) og Azure Database for PostgreSQL Flexible Server, hemmeligheder i Key Vault, defineret som IaC i `infra/main.bicep`. Deploy sker efter manuel godkendelse (environment protection), og rollback er redeploy af forrige SHA.

## Alternativer
- **Azure App Service:** muligt; Container Apps valgt pga. scale-to-zero og direkte brug af container-images.
- **Kubernetes (AKS):** fravalgt; for meget drift til MVP'en.
- **VM med Docker:** fravalgt; manuel patching.

## Konsekvenser
+ Samme image lokalt, i CI og i cloud.
− Azure-ressourcerne er **ikke oprettet**: de kræver et abonnement og koster penge, og gruppen skal godkende dette først. Indtil da er deploymentstrategien "installation hos testkunde med Docker Compose".
