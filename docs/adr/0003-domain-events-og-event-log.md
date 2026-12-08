# ADR-0003: In-process MessageBus med transaktionel event log

**Status:** Accepteret · **Dato:** 2026-12-08

## Kontekst
Event Storming-modellen viser, at en opdateret projektøkonomi skal udløse en risikovurdering, og at høj risiko skal udløse en alarm. Kontekstenerne må ikke kalde hinandens domæne direkte (ADR-0001).

## Beslutning
Aggregater rejser domain events (`ProjectFinancialsUpdated`, `HighRiskDetected` m.fl.). `MessageBus.execute()` gemmer aggregatets ændringer **og** eventene i `integration.domain_event_log` i samme transaktion. Efter commit dispatches eventene synkront til abonnerende handlers (policies). Lykkes alle handlers, markeres eventet `dispatched = true`. En fejlende policy logges og vælter ikke den oprindelige kommando.

## Alternativer
- **Direkte servicekald mellem moduler:** fravalgt (stærk kobling).
- **Ekstern broker (RabbitMQ/Azure Service Bus):** fravalgt for MVP'en; øger drift uden behov. Event-loggen gør det muligt at indføre en broker senere (outbox-mønster).

## Konsekvenser
+ Sporbarhed: alle hændelser ligger i loggen.
+ Idempotens i modtageren: en vurdering er unik pr. (snapshot, modelversion, risikotype), og en alarm eskaleres i stedet for at blive duplikeret.
− Ikke-dispatchede events genafspilles ikke automatisk endnu (en relay-proces er videreudvikling).
