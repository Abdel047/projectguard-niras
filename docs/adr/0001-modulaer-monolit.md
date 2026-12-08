# ADR-0001: Modulær monolit frem for microservices

**Status:** Accepteret · **Dato:** 2026-12-08

## Kontekst
Domæneanalysen gav tre bounded contexts (PFM, PRA, RAM) plus en generisk Identity-kontekst. Teamet er fire studerende, MVP'en skal kunne køres af en testkunde, og der er ingen krav om uafhængig skalering af de enkelte dele. Khononov (2022, kap. 14) advarer mod at gøre hver bounded context til en microservice uden et klart behov, fordi distribuerede systemer øger kompleksiteten (netværk, konsistens, drift).

## Beslutning
Én deploybar backend (FastAPI) med ét Python-modul pr. bounded context (`app/project_financials`, `app/risk_assessment`, `app/risk_actions`, `app/identity`). Grænserne håndhæves af (1) separate schemas (ADR-0002), (2) kommunikation via domain events og ACL (ADR-0003) og (3) at et modul ikke importerer et andet moduls domæne- eller infrastrukturklasser, bortset fra events (published language) og eksplicitte ACL'er.

## Alternativer
- **Microservices pr. context:** fravalgt. Det giver mere drift (tre services, broker, distribueret tracing) uden dokumenteret behov og gør eventual consistency til et problem fra dag ét.
- **Traditionel lagdelt monolit uden kontekstgrænser:** fravalgt, fordi den udvisker kernedomænet og gør en senere udskillelse dyr.

## Konsekvenser
+ Én pipeline, ét image, simpel lokal kørsel (`docker compose up`).
+ PRA kan senere udskilles som service, fordi den kun kommunikerer via events og en ACL.
− Kontekstgrænserne er en disciplin i koden og ikke en fysisk adskillelse; de kontrolleres ved review. (Refaktorering 8/12: RAM fik sin egen ACL `ProjectDirectory` i stedet for at genbruge PRA's.)
− Alle moduler skaleres sammen.
