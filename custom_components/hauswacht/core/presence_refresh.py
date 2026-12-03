"""Ortung auffrischen, wenn eine Eingangstür aufgeht (ADR 0027) – rein, ohne Home Assistant.

Geht eine Eingangstür auf, will Hauswacht schnell wissen, wer gerade kommt oder geht. Viele
Signale melden sich aber erst nach Minuten (Ping, Router, Handy-Ortung). Deshalb stößt Hauswacht
beim Öffnen einer Eingangstür eine frische Abfrage an:

- Entitäten, die Home Assistant selbst abfragt (Ping, Router, Bermuda …): einmal aktualisieren,
- Handys mit der Companion-App: stille Nachricht ``request_location_update`` (Standort);
  Android zusätzlich ``command_update_sensors`` (WLAN-Verbindung u. a.).

Gespeichert wird dabei nichts. Je Person höchstens einmal pro Minute. Aus, solange
``presence_refresh_on_door`` nicht eingeschaltet ist.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

OPT_REFRESH = "presence_refresh_on_door"
MIN_GAP = 60.0  # Sekunden je Person
MSG_LOCATION = "request_location_update"
MSG_SENSORS = "command_update_sensors"
DOMAINS = ("device_tracker", "binary_sensor", "sensor")


def refresh_enabled(options: Mapping[str, Any]) -> bool:
    return options.get(OPT_REFRESH) is True


@dataclass(frozen=True)
class Source:
    """Ein Signal einer Person: ``app`` ist der Benachrichtigungsdienst ihres Handys
    (Companion-App), sonst ``None``."""

    entity_id: str
    app: str | None = None
    apple: bool = False


@dataclass(frozen=True)
class Plan:
    update: tuple[str, ...] = ()
    notify: tuple[tuple[str, str], ...] = ()  # (Dienst, Nachricht)

    def __bool__(self) -> bool:
        return bool(self.update or self.notify)


def person_entities(
    trackers: Iterable[str], trigger: str | None, signals: Iterable[str]
) -> list[str]:
    """Alle Signale einer Person: ihre Geräte, der Auslöser von „Home Assistant entscheidet“ und
    die Zusatzsignale – nur Geräte-Tracker und Sensoren."""
    found = [*trackers, *([trigger] if trigger else []), *signals]
    return [e for e in dict.fromkeys(found) if e.split(".", 1)[0] in DOMAINS]


def plan(sources: Iterable[Source]) -> Plan:
    """Was aufgefrischt wird: Handys per Nachricht, alles andere per Aktualisieren."""
    update: list[str] = []
    notify: list[tuple[str, str]] = []
    for source in sources:
        if source.app is None:
            update.append(source.entity_id)
            continue
        notify.append((source.app, MSG_LOCATION))
        if not source.apple:
            notify.append((source.app, MSG_SENSORS))
    return Plan(tuple(dict.fromkeys(update)), tuple(dict.fromkeys(notify)))


def due(persons: Iterable[str], last: Mapping[str, float], now: float) -> list[str]:
    """Personen, deren letzte Auffrischung länger als ``MIN_GAP`` her ist."""
    return [p for p in persons if now - last.get(p, float("-inf")) >= MIN_GAP]
