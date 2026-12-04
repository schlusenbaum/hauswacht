"""Hinweis bei Widerspruch (ADR 0022) – rein, ohne Home Assistant.

Bei „Hauswacht bestätigt“ und „eines reicht“ kann Hauswacht etwas anderes sagen als Home Assistant
(die Person-Entität). Das wird nie mehr still hingenommen:

- Richtung ``ha_away`` (A): Home Assistant sagt „weg“, Hauswacht noch nicht – es wird nicht
  scharf, obwohl alle weg sind.
- Richtung ``hw_away`` (B): Hauswacht sagt „weg“, Home Assistant „zuhause“ – es könnte scharf
  werden, obwohl jemand da ist. Bei „eines reicht“ ist das beim Weggehen gewollt und zählt dort
  live nicht.

Ein Hinweis entsteht erst, wenn der Widerspruch länger als die Schwelle dauert und eine Folge hat
– höchstens einmal je Weggehen bzw. Heimkommen. Gemerkt werden die letzten 14 Tage (für den
Check-up), ohne Orte: nur Person, Richtung, Zeitpunkt, Dauer und die Art des Grundes.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

HA_AWAY = "ha_away"  # A: Home Assistant „weg“, Hauswacht nicht
HW_AWAY = "hw_away"  # B: Hauswacht „weg“, Home Assistant „zuhause“
DIRECTIONS = (HA_AWAY, HW_AWAY)

OPT_CONFLICT_MINUTES = "presence_conflict_minutes"
OPT_CONFLICT_NOTIFY = "presence_conflict_notify"  # Richtung A auch als Nachricht
DEFAULT_MINUTES = 10
MAX_MINUTES = 120
KEEP_DAYS = 14
MAX_KEPT = 200


def conflict_minutes(options: Mapping[str, Any]) -> int:
    raw = options.get(OPT_CONFLICT_MINUTES, DEFAULT_MINUTES)
    if isinstance(raw, bool) or not isinstance(raw, int | float):
        return DEFAULT_MINUTES
    return max(1, min(MAX_MINUTES, int(raw)))


def conflict_notify(options: Mapping[str, Any]) -> bool:
    return options.get(OPT_CONFLICT_NOTIFY) is True


def direction_of(ha: bool | None, hw: bool | None, mode: str) -> str | None:
    """Welcher Widerspruch gerade besteht – oder keiner.

    ``ha``: Person-Entität (True zuhause, False weg, None unbekannt); ``hw``: Hauswachts Urteil.
    """
    if ha is False and hw is not False:
        return HA_AWAY
    if hw is False and ha is True and mode != "one":
        return HW_AWAY
    return None


@dataclass
class Conflict:
    person: str
    direction: str
    since: float
    reason: str = ""  # Art des Grundes (z. B. "unclear", "no_proof", "home", "frozen")
    reported: bool = False


@dataclass
class ConflictWatch:
    active: dict[str, Conflict] = field(default_factory=dict)
    history: list[dict[str, Any]] = field(default_factory=list)

    def update(
        self, person: str, direction: str | None, reason: str, now: float, relevant: bool
    ) -> None:
        """Stand einer Person nachführen. Ohne Folge (``relevant`` falsch) zählt nichts."""
        current = self.active.get(person)
        if direction is None or not relevant:
            if current is not None:
                self._close(current, now)
                del self.active[person]
            return
        if current is not None and current.direction == direction:
            current.reason = reason or current.reason
            return
        if current is not None:
            self._close(current, now)
        self.active[person] = Conflict(person, direction, now, reason)

    def due(self, threshold: float, now: float) -> list[Conflict]:
        """Widersprüche, die gerade die Schwelle erreicht haben (je Episode einmal)."""
        found = []
        for conflict in self.active.values():
            if not conflict.reported and now - conflict.since >= threshold:
                conflict.reported = True
                found.append(conflict)
        return found

    def next_due(self, threshold: float) -> float | None:
        times = [c.since + threshold for c in self.active.values() if not c.reported]
        return min(times) if times else None

    def shown(self, person: str) -> Conflict | None:
        """Für die Anzeige: nur gemeldete (über der Schwelle)."""
        conflict = self.active.get(person)
        return conflict if conflict is not None and conflict.reported else None

    def _close(self, conflict: Conflict, now: float) -> None:
        if not conflict.reported:
            return  # unter der Schwelle: kein Rückblick
        self.history.append(
            {
                "person": conflict.person,
                "direction": conflict.direction,
                "at": conflict.since,
                "seconds": round(now - conflict.since),
                "reason": conflict.reason,
            }
        )
        self.prune(now)

    def prune(self, now: float) -> None:
        cut = now - KEEP_DAYS * 86400
        self.history = [h for h in self.history if h["at"] >= cut][-MAX_KEPT:]

    def dump(self) -> list[dict[str, Any]]:
        return list(self.history)

    def load(self, data: Any) -> None:
        if not isinstance(data, list):
            return
        self.history = [
            dict(item)
            for item in data
            if isinstance(item, Mapping)
            and isinstance(item.get("person"), str)
            and item.get("direction") in DIRECTIONS
            and isinstance(item.get("at"), int | float)
            and isinstance(item.get("seconds"), int | float)
        ][-MAX_KEPT:]


def summary(
    history: Iterable[Mapping[str, Any]], now: float, skip: Iterable[str] = ()
) -> dict[str, dict[str, Any]]:
    """Rückblick je Person und Richtung: wie oft, längster, häufigster Grund (letzte 14 Tage).

    ``skip``: Personen, die nicht mehr widersprechen können (jetzt „Einfach“) – ihre alten
    Einträge zählen nicht mehr (0.72.1)."""
    cut = now - KEEP_DAYS * 86400
    left_out = set(skip)
    result: dict[str, dict[str, Any]] = {}
    for item in history:
        if item.get("at", 0) < cut or item.get("person") in left_out:
            continue
        key = f"{item['person']}|{item['direction']}"
        entry = result.setdefault(
            key,
            {
                "person": item["person"],
                "direction": item["direction"],
                "count": 0,
                "longest": 0,
                "reasons": {},
            },
        )
        entry["count"] += 1
        entry["longest"] = max(entry["longest"], int(item.get("seconds", 0)))
        reason = str(item.get("reason") or "")
        entry["reasons"][reason] = entry["reasons"].get(reason, 0) + 1
    for entry in result.values():
        reasons = entry.pop("reasons")
        entry["reason"] = max(reasons, key=reasons.get) if reasons else ""
    return result
