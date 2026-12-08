"""In-process message bus: transaktioner, eventlog og politikker (policies).

Forløb for hver command:
  1. Application servicen ændrer ét aggregat i én transaktion.
  2. Aggregatets domain events skrives til `integration.domain_event_log` i SAMME
     transaktion (så ingen events går tabt, hvis aggregatet blev gemt).
  3. Efter commit sendes events til abonnerende politikker, som hver kører i
     deres EGEN transaktion. Konsistens mellem bounded contexts er derfor
     eventual – men i en modulær monolit sker det inden for millisekunder.

Fejler en politik, logges fejlen, og eventet står som ikke-afviklet i eventloggen.
Vurderingen kan derefter genkøres manuelt (idempotent). En rigtig outbox-worker
med automatisk genforsøg er beskrevet som videreudvikling.
"""

from __future__ import annotations

import dataclasses
import json
import logging
from collections import defaultdict
from collections.abc import Callable
from typing import Any, TypeVar

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.db import session_scope
from app.identity.orm import DomainEventLogRow
from app.shared.domain import AggregateRoot, DomainEvent

log = logging.getLogger("projectguard.events")
T = TypeVar("T")
Track = Callable[[AggregateRoot], AggregateRoot]


def _payload(e: DomainEvent) -> dict:
    return json.loads(json.dumps(dataclasses.asdict(e), default=str))


class MessageBus:
    def __init__(self) -> None:
        self._handlers: dict[type, list[Callable[[Any], None]]] = defaultdict(list)

    def subscribe(self, event_type: type, handler: Callable[[Any], None]) -> None:
        self._handlers[event_type].append(handler)

    def execute(self, work: Callable[[Session, Track], T]) -> T:
        tracked: list[AggregateRoot] = []

        def track(agg: AggregateRoot) -> AggregateRoot:
            tracked.append(agg)
            return agg

        with session_scope() as s:
            result = work(s, track)
            events = [e for agg in tracked for e in agg.pull_events()]
            for e in events:
                p = _payload(e)
                agg_id = next((str(v) for k, v in p.items() if k.endswith("_id") and k != "event_id"), None)
                s.add(DomainEventLogRow(event_id=e.event_id, event_name=e.name, aggregate_id=agg_id,
                                        occurred_at=e.occurred_at, payload=p))
        self._dispatch(events)
        return result

    def _dispatch(self, events: list[DomainEvent]) -> None:
        for e in events:
            ok = True
            for handler in self._handlers.get(type(e), []):
                try:
                    handler(e)
                except Exception:  # politikfejl må ikke vælte den oprindelige command
                    ok = False
                    log.exception("Politik fejlede", extra={"event": e.name, "event_id": str(e.event_id)})
            if ok:
                with session_scope() as s:
                    s.execute(update(DomainEventLogRow).where(DomainEventLogRow.event_id == e.event_id)
                              .values(dispatched=True))
