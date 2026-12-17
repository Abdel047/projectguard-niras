# Domain Events – ProjectGuard

ProjectGuard anvender Domain Events til at kommunikere
forretningsmæssige hændelser mellem bounded contexts.

Kommunikationen foregår gennem en in-process message bus
i den modulære monolit.

## Oversigt over Domain Events

| Domain Event | Bounded Context | Betydning |
|---|---|---|
| ProjectCreated | Project Financials | Et projekt er oprettet |
| ProjectFinancialsUpdated | Project Financials | Et økonomisk snapshot er registreret |
| ProjectCompleted | Project Financials | Et projekt er afsluttet |
| RiskAssessmentCompleted | Risk Assessment | En risikovurdering er gennemført |
| HighRiskDetected | Risk Assessment | En høj økonomisk risiko er identificeret |
| RiskAlertCreated | Risk Actions | En risikoalarm er oprettet |
| RiskAlertEscalated | Risk Actions | En eksisterende alarm er eskaleret |
| MitigationActionRegistered | Risk Actions | En korrigerende handling er registreret |
| RiskAlertClosed | Risk Actions | En risikoalarm er afsluttet |

## Centralt hændelsesforløb

1. Projektlederen registrerer et økonomisk snapshot.
2. Project Financials udsender ProjectFinancialsUpdated.
3. Risk Assessment beregner projektets økonomiske risiko.
4. RiskAssessmentCompleted registreres.
5. Ved høj risiko udsendes HighRiskDetected.
6. Risk Actions opretter eller eskalerer en risikoalarm.
7. Projektlederen registrerer en korrigerende handling.
8. Risikoalarmen kan afsluttes med en begrundelse.

## Arkitekturmæssig begrundelse

Domain Events reducerer den direkte kobling mellem
bounded contexts og gør forretningsmæssige hændelser
eksplicitte i domænemodellen.

Hændelserne gemmes i integration.domain_event_log
i samme transaktion som ændringerne i aggregatet.
Dette understøtter sporbarhed og konsistens.
