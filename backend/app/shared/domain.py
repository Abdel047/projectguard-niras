"""Shared kernel: byggesten, som alle bounded contexts bruger.

Indeholder kun generiske DDD-byggesten (domænefejl, domain events og
aggregate root-basisklassen) og value objectet Money. Forretningsbegreber,
der tilhører én kontekst, må ikke ligge her.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal


class DomainError(Exception):
    """Et brud på en forretningsregel (invariant). Oversættes til HTTP 409/422 i API-laget."""


class NotFound(Exception):
    """Et efterspurgt aggregat findes ikke. Oversættes til HTTP 404 i API-laget."""


def new_id() -> uuid.UUID:
    return uuid.uuid4()


def utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, kw_only=True)
class DomainEvent:
    """Noget forretningsmæssigt relevant, der ER sket (datid i navnet)."""

    event_id: uuid.UUID = field(default_factory=new_id)
    occurred_at: datetime = field(default_factory=utcnow)

    @property
    def name(self) -> str:
        return type(self).__name__


class AggregateRoot:
    """Basisklasse for aggregate roots. Samler events, som publiceres efter commit."""

    def __init__(self) -> None:
        self._pending_events: list[DomainEvent] = []

    def _raise(self, event: DomainEvent) -> None:
        self._pending_events.append(event)

    def pull_events(self) -> list[DomainEvent]:
        events, self._pending_events = self._pending_events, []
        return events


_CENT = Decimal("0.01")


@dataclass(frozen=True)
class Money:
    """Value object for et beløb i en valuta. Uforanderligt og sammenlignes på værdi."""

    amount: Decimal
    currency: str = "DKK"

    def __post_init__(self) -> None:
        if not isinstance(self.amount, Decimal):
            object.__setattr__(self, "amount", Decimal(str(self.amount)))
        object.__setattr__(self, "amount", self.amount.quantize(_CENT, rounding=ROUND_HALF_UP))
        if len(self.currency) != 3:
            raise DomainError("Valuta skal være en ISO 4217-kode på tre bogstaver")

    @classmethod
    def dkk(cls, amount: Decimal | int | float | str) -> Money:
        return cls(Decimal(str(amount)), "DKK")

    def _check(self, other: Money) -> None:
        if other.currency != self.currency:
            raise DomainError("Beløb i forskellige valutaer kan ikke kombineres")

    def __add__(self, other: Money) -> Money:
        self._check(other)
        return Money(self.amount + other.amount, self.currency)

    def __sub__(self, other: Money) -> Money:
        self._check(other)
        return Money(self.amount - other.amount, self.currency)

    def ratio_to(self, other: Money) -> float:
        """Forholdet self/other, fx Actual Cost i forhold til budget."""
        self._check(other)
        if other.amount == 0:
            raise DomainError("Kan ikke dividere med et beløb på 0")
        return float(self.amount / other.amount)

    def is_negative(self) -> bool:
        return self.amount < 0
