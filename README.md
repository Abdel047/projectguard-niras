# ProjectGuard – økonomisk risiko i projekter

ProjectGuard er en prototype, der hjælper projektledere og controllere med at opdage økonomisk risiko i projekter tidligere. Når månedens økonomi registreres, beregner en ML-domænetjeneste sandsynligheden for, at projektet ender mere end 5 % over budget. Ved høj risiko oprettes en alarm, og projektlederen registrerer korrigerende handlinger med fuld historik. Power BI giver ledelsen overblikket på tværs af porteføljen.

> **Akademisk prototype** udviklet til eksamen på 6. semester, PBA Økonomi & IT, EK (fag 6.2 *Design, konstruktion og implementering af digitale løsninger*). Casen er NIRAS, men ProjectGuard er **ikke et NIRAS-produkt**, bruger **ingen NIRAS-data** og er ikke forbundet til NIRAS' systemer. Alle data er syntetiske.

## Problemformulering

> Hvordan kan NIRAS med afsæt i sin forretningsstrategi styrke sin capability inden for projektøkonomi og risikostyring ved at opbygge en DDD-baseret løsning med en prædiktiv ML-domænetjeneste, der muliggør tidlig identifikation af økonomiske risici og øget projektrentabilitet?

## Det centrale forløb (implementeret og testet)

```mermaid
flowchart LR
  A[Opret projekt] --> B[Registrér snapshot]
  B -- ProjectFinancialsUpdated --> C[RiskPredictionService<br/>ML-domænetjeneste]
  C -- RiskAssessmentCompleted --> D{Høj risiko?}
  D -- HighRiskDetected --> E[Opret / eskalér RiskAlert]
  E --> F[Projektleder registrerer<br/>MitigationAction]
  F --> G[Alarm afsluttes]
  B & C & E --> H[(PostgreSQL)]
  H --> I[analytics-views] --> J[Power BI]
```

## Webapplikationen

| Menupunkt | Indhold |
|---|---|
| Overblik | Fire nøgletal (aktive projekter, projekter med høj risiko, åbne risikoalarmer, forventet budgetafvigelse) og de projekter, der kræver opmærksomhed |
| Projekter | Søgning og filtre, oprettelse af projekter og projektsiden med budget, faktiske omkostninger, EAC, afvigelse, risikoscore, risikofaktorer, udvikling over tid og registrering af månedens økonomi |
| Risikoalarmer | Hvorfor alarmen er oprettet, alvor, ansvarlig, korrigerende handlinger, afslutning med begrundelse og statushistorik |
| Indstillinger | Risikogrænser, rollematrix, ML-modellens testresultater, alle risikovurderinger samt brugere og audit log (kun administrator) |

Webappen bruges til den daglige opfølgning; analyser på tværs af porteføljen og over tid ligger i Power BI.

Designet er inspireret af NIRAS' offentlige hjemmeside uden brug af logoet. Se [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md).

## Mappestruktur

| Mappe | Indhold |
|---|---|
| `backend/` | FastAPI-API, domænemodel pr. bounded context, migrationer og tests |
| `frontend/` | React-webapp og nginx-konfiguration |
| `ml/` | Datagenerator, træning og evalueringsrapport |
| `data/synthetic/` | Syntetiske projekter og snapshots (seed 42) |
| `powerbi/` | Power BI-projekt (PBIP, tre sider) og tema; den gemte `.pbix` ligger uden for repositoriet i afleveringsmappen |
| `docs/` | Arkitekturbeslutninger (ADR), sikkerhed, deployment og designsystem |
| `infra/` | Azure-infrastruktur som kode (Bicep, kun designet) |
| `.github/workflows/` | CI- og deploy-pipeline |

## Arkitektur

**Modulær monolit** med tre bounded contexts (Domain-Driven Design) og ét PostgreSQL-schema pr. kontekst:

| Bounded context (kodepakke) | Subdomæne | Aggregate root | Ansvar |
|---|---|---|---|
| Project Financials | Supporting | `Project` (+ `FinancialSnapshot`) | Projekter, budgetgrundlag, økonomiske snapshots |
| Risk Assessment | **Core** | `RiskAssessment` | Prædiktiv vurdering, risikoscore og klassifikation |
| Risk Actions | Supporting | `RiskAlert` (+ `MitigationAction`) | Alarmer, handlinger, status og historik |
| Identity & Audit | Generic | – | Login, roller (RBAC) og audit log |

- Subdomænerne hedder Project Financial Management, Project Financial Risk Assessment og Risk Action Management (Subdomain Map). De tilsvarende bounded contexts hedder Project Financials, Risk Assessment og Risk Actions, svarende til kodepakkerne `project_financials`, `risk_assessment` og `risk_actions`. API-dokumentationen grupperer endpoints efter subdomænenavnene.
- Kontekster kommunikerer via **domain events** på en in-process message bus. Events gemmes i `integration.domain_event_log` i samme transaktion som aggregatet.
- Risk Assessment læser projektøkonomi gennem et **Anti-Corruption Layer** (`ProjectFinancialsTranslator`) og kender ikke `Project`-aggregatet.
- Forretningsregler ligger i domæneklasserne (`backend/app/*/domain`), ikke i API'et.

| DDD-begreb | Hvor i koden |
|---|---|
| Aggregates og invarianter | `backend/app/project_financials/domain/model.py`, `risk_assessment/domain/model.py`, `risk_actions/domain/model.py` |
| Value objects | `Money`, `Budget`, `SnapshotFigures`, `RiskScore`, `RiskThresholds`, `RiskFactor` |
| Domain services | `RiskPredictionService` (`risk_assessment/domain/services.py`), `AlertRaisingPolicy` |
| Domain events | `ProjectFinancialsUpdated`, `RiskAssessmentCompleted`, `HighRiskDetected`, `RiskAlertCreated`, `MitigationActionRegistered`, `RiskAlertClosed` |
| Policies | `RiskAssessmentService.on_financials_updated`, `RiskActionService.on_high_risk` (koblet i `app/main.py`) |
| Repositories | `*/infrastructure/repository.py` |
| Persistens | `*/infrastructure/orm.py` og `backend/migrations/versions/` |

## Teknologi

| Lag | Valg |
|---|---|
| Frontend | React 19, TypeScript, Tailwind CSS 4, Recharts (Vite) |
| Backend | Python 3.13, FastAPI, SQLAlchemy 2, Alembic, Pydantic |
| Database | PostgreSQL 17 |
| ML | pandas, NumPy, scikit-learn (Random Forest, sammenlignet med Logistic Regression og regelbaseline) |
| BI | Power BI på `analytics`-views i PostgreSQL |
| Demo-database | Separat MySQL 8.4-læsekopi til MySQL Workbench (uden for repositoriet; PostgreSQL er den eneste operationelle database) |
| DevSecOps | Git, GitHub Actions, Docker, Docker Compose, pytest, ruff, pip-audit, npm audit, gitleaks, Trivy |

## Kom i gang (lokalt med Docker)

Krav: Docker Desktop.

```bash
cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env
docker compose up --build
```

| Tjeneste | Adresse |
|---|---|
| Webapplikation | http://localhost:8080 |
| API og Swagger-dokumentation | http://localhost:8010/docs |
| PostgreSQL (kun localhost) | localhost:5432, database `projectguard` |

Første opstart kører migrationerne og indlæser 40 syntetiske aktive projekter gennem det rigtige forløb (snapshots → vurderinger → alarmer). Demobrugerne `admin`, `projektleder`, `controller` og `viewer` har adgangskoden fra `PG_DEMO_PASSWORD` i `.env` (standard i development: se `.env.example`). Data ligger i Docker-volumen `pgdata` og overlever genstart.

### Udvikling uden Docker for API og frontend

```bash
docker compose up -d db
cd backend
python -m venv .venv && .venv\Scripts\activate      # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8010
# ny terminal
cd frontend && npm install && npm run dev            # http://localhost:5173
```

> **Windows-bemærkning:** Smart App Control kan blokere SQLAlchemys kompilerede udvidelse (`_row_cy`). Installér i så fald SQLAlchemy uden C-udvidelser: `set DISABLE_SQLALCHEMY_CEXT=1` og `pip install --force-reinstall --no-binary sqlalchemy SQLAlchemy==2.1.10`.

## Sådan demonstreres løsningen

1. Log ind som `controller` og se Overblik: hvilke projekter kræver opmærksomhed?
2. Åbn et projekt med høj risiko og vis risikoscore, risikofaktorer og udvikling over tid.
3. Registrér månedens økonomi på et aktivt projekt. Risikovurderingen beregnes med det samme.
4. Log ind som `projektleder`, åbn alarmen under Risikoalarmer, registrér en handling og afslut alarmen.
5. Vis API'et på http://localhost:8010/docs og Power BI-rapporten (porteføljeoverblik, projektøkonomi og risiko, eksterne markedsforhold).

## Test

```bash
cd backend
pytest -v          # kræver PostgreSQL (docker compose up -d db); opretter selv projectguard_test
```

Seneste lokale kørsel (14/12-2026): 33 testcases (32 testfunktioner, én kørt med to inputværdier), alle bestået; ruff uden fejl. Samme dag blev løsningen installeret fra en frisk kopi af repositoriet i et isoleret Docker-miljø, og forløbet snapshot → ML-vurdering → alarm → handling → lukning blev gennemført og kontrolleret i database og brugerflade.

| Niveau | Fil | Indhold |
|---|---|---|
| Unit (domæne) | `tests/unit/test_domain_invariants.py` | Value objects, invarianter, aggregaters livscyklus, alarmpolitik |
| Unit (ML) | `tests/unit/test_ml_service.py` | Gyldige sandsynligheder, rangordning, forklaringer, ukendt projekttype |
| Integration/API | `tests/integration/test_vertical_flow.py` | Hele forløbet mod rigtig PostgreSQL, idempotens, constraints, persistens efter genstart |
| Sikkerhed/drift | `tests/integration/test_security_and_operations.py` | 401/403/RBAC, SQL injection, password-hashing, rate limiting, health checks |

## Machine learning

```bash
python ml/generate_synthetic_data.py    # reproducerbare data, seed 42
python ml/train.py                      # træner, evaluerer og gemmer model + ml/reports/evaluation.json
```

Modellen estimerer sandsynligheden for, at endelig omkostning overstiger Working Budget med mere end 5 %. Features beregnes af **samme funktion** i træning og drift (`risk_assessment/domain/features.py`), og train/test-split er grupperet på projekt for at undgå data leakage. Resultater: se `ml/reports/evaluation.json`.

**Begrænsning:** Modellen er trænet på syntetiske data. Resultaterne viser, at metoden virker teknisk, men siger intet om præcision på rigtige NIRAS-projekter.

## CI/CD

`.github/workflows/ci.yml`: lint → unit-, integrations- og API-tests mod PostgreSQL-service → dependency scanning → secret scanning → build af images → container scanning → smoke test af hele stacken → publicering til GitHub Container Registry som `projectguard-niras-api` og `projectguard-niras-web` (kun `main`). Images tagges med commit-SHA, så rollback er en redeploy af forrige SHA.

**Status (14/12-2026):** Hele CI-pipelinen er grøn, inklusive publicering af images til GitHub Container Registry. `deploy.yml` (manuel deploy til Azure med Bicep) er ikke kørt, da der ikke er oprettet et Azure-abonnement.

## Sikkerhed (kort)

JWT-autentificering, rollebaseret adgangskontrol (least privilege), bcrypt-hashede adgangskoder, rate limiting, inputvalidering, parametriserede forespørgsler, audit log, append-only-historik, non-root-containere, secrets via miljøvariabler og security headers. Se `docs/SECURITY.md`.

## Hvad er implementeret, og hvad er kun designet

| Implementeret i MVP'en | Kun designet / videreudvikling |
|---|---|
| Hele det vertikale forløb, tre bounded contexts, ML-domænetjeneste, alarmer og handlinger, RBAC, audit log, Docker, CI | Deploy til Azure Container Apps (afventer godkendelse), outbox-worker med genforsøg, SSO (Entra ID), integration til ERP-system, modelgenoptræning i drift |

## Brug af AI i koden

Koden er udviklet med **agentic coding** i Claude Code (Anthropic, model Claude Opus 5.5) styret af Abdel fra projektgruppen. Claude har på baggrund af krav og prompts skrevet størstedelen af koden, testene og konfigurationen. Gruppen har fastlagt problemformulering, case og krav, og resultatet er gennemgået og afprøvet lokalt. Commits, som Claude har skrevet, er markeret med `Co-Authored-By: Claude`. Al kode er kørt og testet lokalt, og testresultaterne er gemt. Se AI-deklarationen i eksamensrapporten for detaljer.

ML-modellen i løsningen er en del af den faglige besvarelse og ikke et AI-værktøj.

## Begrænsninger

- Alle data er syntetiske, og ML-modellen er ikke valideret på rigtige projekter.
- Azure-deploymentet er kun beskrevet i Bicep og er ikke oprettet.
- Ingen SSO, ERP-integration, belastningstest eller penetrationstest.
- Prototypen er ikke produktionsklar.

## Licens og ansvar

Udviklet til undervisningsbrug. Ingen garanti. Må ikke bruges til reelle økonomiske beslutninger.
