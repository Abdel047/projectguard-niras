# ADR-0006: JWT, RBAC, rate limiting og audit log (defense in depth)

**Status:** Accepteret · **Dato:** 2026-12-08

## Kontekst
Projektøkonomi er forretningsfortrolig. Goniwada (2022) beskriver security by design, defense in depth og zero trust; underviserfeedback efterlyste eksplicit adgangskontrol og rate limiting.

## Beslutning
Lag: (1) netværk: porte bundet til 127.0.0.1 lokalt; HTTPS via ingress i cloud. (2) Autentificering: JWT (HS256, udløb), bcrypt-hashede passwords. (3) Autorisation: RBAC med roller ADMIN, PROJECT_MANAGER, CONTROLLER, VIEWER pr. endpoint. (4) Misbrug: rate limiting (slowapi), skarpere på login. (5) Input: Pydantic-validering og domæneinvarianter. (6) Data: CHECK-constraints, append-only triggers, least privilege-rolle til Power BI. (7) Sporbarhed: audit log for alle ændrende handlinger. (8) Supply chain: pip-audit, npm audit, gitleaks, Trivy i CI. (9) Containere: non-root, slanke base images. Hemmeligheder kun via miljøvariabler/Key Vault.

## Alternativer
- **SSO med Entra ID (OIDC):** den rigtige løsning hos NIRAS (ADR-0009), fravalgt i MVP'en, fordi den kræver adgang til NIRAS' tenant.
- **Sessions-cookies:** fravalgt; JWT passer til en API, der også kan kaldes maskine-til-maskine.

## Konsekvenser
+ Flere uafhængige lag; et enkelt svigt giver ikke fuld adgang.
− Lokal brugerdatabase er en midlertidig løsning; ingen MFA. Løsningen er ikke penetrationstestet og påstås ikke at være produktionsklar eller GDPR-compliant.
