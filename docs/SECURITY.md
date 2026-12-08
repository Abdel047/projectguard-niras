# Sikkerhed – ProjectGuard

Version 0.1 (8. december 2026). Gælder prototypen. ProjectGuard er **ikke produktionsklar** og er ikke vurderet for GDPR-compliance i en rigtig drift. Dokumentet beskriver, hvilke kontroller der er implementeret, og hvad der mangler før drift.

## 1. Dataklassifikation

| Data | Eksempel | Klassifikation i en rigtig drift [A] | I prototypen |
|---|---|---|---|
| Projektøkonomi | Budget, Actual Cost, ETC | Fortroligt (forretningskritisk) | Syntetisk |
| Risikovurderinger og alarmer | Sandsynlighed, handlinger | Fortroligt | Syntetisk |
| Personoplysninger | Projektleder-navn, brugernavn | Persondata (GDPR, almindelige) | Fiktive navne |
| Adgangsdata | Password-hash, JWT-nøgle | Hemmeligt | Hash i DB, nøgle i miljøvariabel |
| Audit log | Hvem gjorde hvad | Fortroligt, persondata | Fiktive brugere |

Der behandles ingen følsomme personoplysninger. Persondata er minimeret til navn og rolle (dataminimering, GDPR art. 5).

## 2. Trust boundaries

1. **Browser ↔ web (nginx)**: utroværdig klient. HTTPS forudsættes termineret foran (gateway/ingress).
2. **Web ↔ API**: alle kald kræver JWT; input valideres med Pydantic.
3. **API ↔ PostgreSQL**: kun API'et har skriveadgang; databasen er kun bundet til localhost/internt netværk.
4. **PostgreSQL ↔ Power BI**: read-only rolle `powerbi_reader` med adgang til schema `analytics` alene.
5. **CI/CD ↔ registry**: GitHub Actions med mindst mulige `permissions`; `packages: write` kun i image-jobbet.

## 3. Threat model (STRIDE, udvalgte trusler)

| Trussel | Eksempel | Kontrol i prototypen | Rest-risiko |
|---|---|---|---|
| Spoofing | Gætte adgangskoder | bcrypt (cost 12), rate limit på login (10/min), ens fejlbesked for ukendt bruger og forkert kode | Ingen MFA |
| Tampering | Ændre historiske tal for at skjule overskridelse | Append-only-triggere på snapshots, vurderinger, alarmhistorik og audit log; optimistic locking | DB-administrator kan slå triggere fra |
| Repudiation | "Det var ikke mig, der lukkede alarmen" | Audit log i samme transaktion som ændringen | Ingen ekstern logarkivering |
| Information disclosure | Uautoriseret læsning | JWT + RBAC, CORS-whitelist, ingen stacktraces til klient, DB kun på localhost | Ingen rækkeniveau-adgang pr. projekt |
| Denial of service | Mange requests | Rate limit 120/min pr. IP, health checks og restart-politik | Ingen WAF |
| Elevation of privilege | Viewer ændrer grænser | Rolle tjekkes i API'et pr. endpoint (testet) | Roller i token gælder til udløb (60 min) |
| SQL injection | Søgefelt | ORM med parametriserede forespørgsler (testet) | – |
| Supply chain | Sårbar pakke | Fastlåste versioner, pip-audit, npm audit, Trivy i CI | Afhænger af kendte CVE'er |
| Secret leakage | Nøgle i git | `.env` i `.gitignore`, gitleaks i CI, påkrævet `PG_JWT_SECRET` i production | Dev-standardnøgle findes (kun dev/test) |

## 4. Defense in depth – lag og begrundelse

| Lag | Kontrol | Hvorfor |
|---|---|---|
| Netværk | Porte bundet til 127.0.0.1; reverse proxy; HTTPS foran | Mindre angrebsflade |
| Applikation | AuthN, RBAC, validering, rate limit, security headers, CSP | Stopper misbrug ved indgangen |
| Domæne | Invarianter i aggregater | Forkerte data afvises, uanset hvilken vej de kommer ind |
| Data | Constraints, partielt unikt indeks, append-only, read-only BI-rolle | Sidste forsvarslinje og sporbarhed |
| Platform | Non-root containere, slim images, ingen compilere i runtime | Begrænser skade ved kompromittering |
| Pipeline | Lint, test, SCA, secret- og containerscanning | Fejl og sårbarheder fanges før deploy |

## 5. Rettighedsmatrix

Se `backend/app/identity/security.py` og siden *Settings* i applikationen. Princip: least privilege. Kun ADMIN kan ændre risikogrænser og læse audit log.

## 6. Mangler før produktion

- SSO via Microsoft Entra ID og MFA i stedet for lokale brugere.
- Secrets i Azure Key Vault; rotation af JWT-nøgle.
- HTTPS end-to-end og privat netværk til databasen.
- Databehandleraftale, DPIA-vurdering og retention-politik for audit log.
- Central logning og alarmering (Azure Monitor / Log Analytics).
- Penetrationstest.

## 7. Rapportering af sårbarheder

Prototypen er et studieprojekt. Kontakt repository-ejeren via GitHub.
