# ADR-0009: Integration med NIRAS via Microsoft Fabric frem for direkte ERP-kobling

**Status:** Foreslået (ikke implementeret) · **Dato:** 2026-12-08

## Kontekst
Ifølge praktikerfaring (P1, s. 6–7, 10) samles data fra Maconomy, Oracle, CatalystOne, Active Directory, SharePoint og SQL i Microsoft Fabric (pipelines, lakehouse/warehouse) og vises i Power BI. Flowet er deskriptivt; der er ingen observeret prædiktiv risikovurdering eller alarmflow.

## Beslutning
ProjectGuard skal supplere, ikke erstatte: PFM-konteksten læser månedlige projektøkonomiske data fra Fabric-lakehouset (batch) gennem en ACL, der oversætter til `FinancialSnapshot`. Vurderinger og alarmer publiceres tilbage som data til OneLake, så Power BI kan kombinere dem med eksisterende økonomidata. Identitet via Entra ID (OIDC), notifikationer via Teams.

## Alternativer
- **Direkte API mod Maconomy:** fravalgt som førstevalg; skaber en ny punkt-til-punkt-afhængighed til ERP og omgår den eksisterende datagovernance. Kan blive relevant ved behov for daglig opdatering.
- **Bygge alt i Power BI/Power Apps:** fravalgt for kernedomænet; aggregater, invarianter, idempotens og en versioneret ML-domain service er svære at udtrykke og teste i low-code.

## Konsekvenser
+ Genbruger NIRAS' platform og kompetencer; lavere implementeringsrisiko.
− Afhænger af, at de nødvendige felter (ETC/EAC, fremdrift) findes i Maconomy og i lakehouset (A3). Skal valideres med NIRAS' IT.
