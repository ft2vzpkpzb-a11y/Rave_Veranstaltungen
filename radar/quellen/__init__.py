"""Event-Quellen. Jede liefert ein QuellenErgebnis; fällt eine aus, laufen die anderen weiter."""

from __future__ import annotations

from dataclasses import dataclass, field

from ..modell import Event


@dataclass
class QuellenErgebnis:
    name: str
    url: str
    events: list[Event] = field(default_factory=list)
    fehler: str = ""
    abrufe: int = 0
    hinweis: str = ""

    @property
    def ok(self) -> bool:
        return not self.fehler
