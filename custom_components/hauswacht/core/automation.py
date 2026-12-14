"""Automatik pro Profil (reine Logik): wann ein Profil von selbst scharf oder unscharf wird.

Gespeichert im jeweiligen Profil:

- ``auto_arm_time`` / ``auto_disarm_time``: Uhrzeit "HH:MM[:SS]" oder leer
- ``auto_weekdays``: Wochentage für die Uhrzeiten (leer = jeden Tag)
- ``auto_schedule``: Zeitplan-Helfer (``schedule.…``) – scharf, wenn ein Zeitblock beginnt,
  unscharf, wenn er endet. Damit gehen je Wochentag andere Zeiten; die Wochentage oben gelten
  dafür nicht (der Zeitplan hat seine eigenen).
- ``auto_away_persons``: Personen; sind alle weg, wird scharf geschaltet – sofort, wenn die letzte
  Person innerhalb des Bestätigungsfensters ``auto_away_delay`` (Minuten, ab ihrem ersten „weg“)
  bestätigt weg ist (ADR 0022; bis 0.66 eine Wartezeit danach)
- ``auto_away_entity`` / ``auto_away_entity_state`` (ADR 0018): eigener Auslöser statt der
  Personen – zeigt die Entität den Zustand (Standard „on“), gilt „alle weg“. Hauswacht prüft dann
  nicht selbst, ob wirklich alle weg sind; unbekannt oder nicht verfügbar zählt nie als weg.
  ``auto_away_entity_min``: so viele Sekunden muss der Zustand stabil sein (Standard 60, ADR 0022).
- „Nur in dieser Zeit“ für „alle weg“ (ADR 0022, Nachtrag 0.75): ``auto_away_from`` /
  ``auto_away_until`` (Zeitfenster, auch über Mitternacht) mit ``auto_away_days`` (leer =
  täglich) – oder ``auto_away_schedule`` (Zeitplan-Helfer, an = erlaubt). Leer = rund um die Uhr.
  Das ist nur eine Bedingung für das Scharfschalten, kein Auslöser: Am Ende des Fensters bleibt
  das Profil scharf; beginnt es, während schon alle weg sind, wird scharf geschaltet.

Was bei Rückkehr passiert, steht seit 0.61 in core/returning.py („Bei Rückkehr“, ADR 0015).

Anwesenheit je Person: die Person selbst plus die zusätzlichen Signale aus
"Anwesenheit & Heimkehr" (WLAN, Bluetooth, Nähe, Binärsensoren).
- zuhause: irgendein Signal meldet zuhause
- weg: ALLE Signale melden sicher weg (unbekannt oder nicht verfügbar zählt nie als weg)

Sicherheitsregeln:
- Automatisch scharf geschaltet wird nur aus "unscharf" heraus, nie über ein anderes Profil.
- Offene Sensoren werden automatisch nie bestätigt – dann wird nur gemeldet.
- Eine Person mit unbekanntem oder nicht verfügbarem Aufenthalt gilt NICHT als weg.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, time
from typing import Any

WEEKDAYS: tuple[str, ...] = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
HOME_STATE = "home"
UNKNOWN_STATES = frozenset({"unavailable", "unknown"})
DEFAULT_AWAY_DELAY = 15  # Minuten
DEFAULT_AWAY_ENTITY_STATE = "on"
DEFAULT_ENTITY_MIN = 60
MAX_ENTITY_MIN = 30 * 60
MAX_AWAY_DELAY = 240


@dataclass(frozen=True)
class AutoConfig:
    arm_time: time | None = None
    disarm_time: time | None = None
    weekdays: frozenset[str] = frozenset()
    away_persons: tuple[str, ...] = ()
    away_delay: int = DEFAULT_AWAY_DELAY
    schedule: str | None = None
    # Eigener Auslöser für „alle weg“ statt der Personen (ADR 0018)
    away_entity: str | None = None
    away_entity_state: str = DEFAULT_AWAY_ENTITY_STATE
    away_entity_min: int = DEFAULT_ENTITY_MIN  # Mindestdauer in Sekunden (ADR 0022)
    # „Nur in dieser Zeit“ für „alle weg“ (ADR 0022, Nachtrag 0.75)
    away_from: time | None = None
    away_until: time | None = None
    away_days: frozenset[str] = frozenset()
    away_schedule: str | None = None

    @property
    def away_limited(self) -> bool:
        """„Alle weg“ schaltet nur zu bestimmten Zeiten scharf."""
        return bool(self.away_schedule or (self.away_from and self.away_until) or self.away_days)

    @property
    def away_sources(self) -> tuple[str, ...]:
        """Was für „alle weg“ zählt: die eigene Entität – oder die Personen."""
        return (self.away_entity,) if self.away_entity else self.away_persons

    @property
    def timed(self) -> bool:
        """Scharf/unscharf nach Uhrzeit oder Zeitplan."""
        return bool(self.arm_time or self.disarm_time or self.schedule)

    @property
    def mixed(self) -> bool:
        """Uhrzeit und „alle weg“ in einem Profil – ab 0.68 nicht mehr speicherbar (ADR 0022,
        Nachtrag 0.68); ältere Profile laufen weiter, der Check-up warnt."""
        return self.timed and bool(self.away_sources)

    @property
    def enabled(self) -> bool:
        return bool(self.arm_time or self.disarm_time or self.away_sources or self.schedule)


def parse_time(value: Any) -> time | None:
    if not isinstance(value, str) or not value.strip():
        return None
    parts = value.strip().split(":")
    if len(parts) not in (2, 3):
        return None
    try:
        numbers = [int(p) for p in parts]
        return time(numbers[0], numbers[1], numbers[2] if len(numbers) == 3 else 0)
    except ValueError:
        return None


def parse_automation(options: Mapping[str, Any], profile_id: str) -> AutoConfig:
    stored = options.get("profiles", {}).get(profile_id, {})
    if not isinstance(stored, Mapping):
        return AutoConfig()
    days = stored.get("auto_weekdays", [])
    away_days = stored.get("auto_away_days", [])
    persons = stored.get("auto_away_persons", [])
    delay = stored.get("auto_away_delay", DEFAULT_AWAY_DELAY)
    try:
        delay_int = int(delay)
    except (TypeError, ValueError):
        delay_int = DEFAULT_AWAY_DELAY
    if not 1 <= delay_int <= MAX_AWAY_DELAY:
        delay_int = DEFAULT_AWAY_DELAY
    return AutoConfig(
        arm_time=parse_time(stored.get("auto_arm_time")),
        disarm_time=parse_time(stored.get("auto_disarm_time")),
        weekdays=frozenset(d for d in days if d in WEEKDAYS)
        if isinstance(days, list)
        else frozenset(),
        away_persons=tuple(dict.fromkeys(p for p in persons if isinstance(p, str)))
        if isinstance(persons, list)
        else (),
        away_delay=delay_int,
        schedule=_schedule(stored.get("auto_schedule")),
        away_entity=_entity(stored.get("auto_away_entity")),
        away_entity_state=_away_state(stored.get("auto_away_entity_state")),
        away_entity_min=_entity_min(stored.get("auto_away_entity_min")),
        away_from=parse_time(stored.get("auto_away_from")),
        away_until=parse_time(stored.get("auto_away_until")),
        away_days=frozenset(d for d in away_days if d in WEEKDAYS)
        if isinstance(away_days, list)
        else frozenset(),
        away_schedule=_schedule(stored.get("auto_away_schedule")),
    )


def _entity_min(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return DEFAULT_ENTITY_MIN
    return max(0, min(MAX_ENTITY_MIN, int(value)))


def _entity(value: Any) -> str | None:
    return value if isinstance(value, str) and "." in value.strip(".") else None


def _away_state(value: Any) -> str:
    return value.strip() if isinstance(value, str) and value.strip() else DEFAULT_AWAY_ENTITY_STATE


def entity_away_value(state: str | None, away_state: str) -> bool | None:
    """Eigener Auslöser als „Person“: weg (False), da (True) oder unbekannt (None)."""
    if state is None or state in UNKNOWN_STATES or state == "":
        return None
    return state != away_state


def _schedule(value: Any) -> str | None:
    return value if isinstance(value, str) and value.startswith("schedule.") else None


SCHEDULE_GAP = 60  # Sekunden: so kurz "aus" zählt als durchgehend (Block bis 24:00 + ab 0:00)


def schedule_action(
    old: str | None, new: str | None, seconds_to_next: float | None = None
) -> str | None:
    """Was ein Zustandswechsel des Zeitplans bedeutet: "arm", "disarm" oder nichts.

    Nur echte Wechsel zwischen "off" und "on" zählen. Wird der Zeitplan nach einem Neustart oder
    Ausfall wieder verfügbar (unknown/unavailable -> on), schaltet Hauswacht nichts – sonst würde
    eine von Hand unscharf geschaltete Anlage beim Neustart wieder scharf.

    ``seconds_to_next``: Sekunden bis zum nächsten Wechsel des Zeitplans (Attribut
    ``next_event``). Geht er nach dem Ende gleich wieder an (z. B. Block bis 24:00 und nächster ab
    0:00), ist das kein echtes Ende – dann wird nicht unscharf geschaltet.
    """
    if old == "off" and new == "on":
        return "arm"
    if old == "on" and new == "off":
        if seconds_to_next is not None and 0 <= seconds_to_next <= SCHEDULE_GAP:
            return None
        return "disarm"
    return None


def is_active_day(config: AutoConfig, weekday_index: int) -> bool:
    """weekday_index: 0 = Montag (wie datetime.weekday())."""
    return not config.weekdays or WEEKDAYS[weekday_index] in config.weekdays


def overnight(config: AutoConfig) -> bool:
    """Scharf am Abend, unscharf am nächsten Morgen (Unscharf-Uhrzeit vor der Scharf-Uhrzeit)."""
    return (
        config.arm_time is not None
        and config.disarm_time is not None
        and config.disarm_time < config.arm_time
    )


def disarm_due(config: AutoConfig, weekday_index: int) -> bool:
    """Gilt "Unscharf um" heute?

    An einem aktiven Tag immer. Geht das Profil über Nacht (z. B. scharf 23:00, unscharf 06:30),
    zusätzlich am Morgen nach einem aktiven Tag: Bei Mo–Fr wird Freitagnacht scharf geschaltet
    und Samstag früh wieder unscharf – sonst bliebe die Anlage das ganze Wochenende scharf.
    """
    if is_active_day(config, weekday_index):
        return True
    return overnight(config) and is_active_day(config, (weekday_index - 1) % 7)


def away_time_open(config: AutoConfig, now: datetime, schedule_state: str | None = None) -> bool:
    """Darf „alle weg“ jetzt scharf schalten? („Nur in dieser Zeit“, Nachtrag 0.75)

    ``now``: Ortszeit. ``schedule_state``: Zustand des Zeitplans ``away_schedule``.
    Ohne Einschränkung immer. Mit Zeitplan nur, solange er „on“ ist – unbekannt oder nicht
    verfügbar heißt nein (lieber nicht scharf als zur falschen Zeit). Ein Fenster über Mitternacht
    (z. B. 22:00–02:00) gehört zum Tag, an dem es beginnt: Freitag 22:00–02:00 gilt auch
    Samstag 01:00. Gleiche Uhrzeit für Beginn und Ende heißt den ganzen Tag.
    """
    if config.away_schedule:
        return schedule_state == "on"
    day = now.weekday()
    start, end = config.away_from, config.away_until
    if start is None or end is None:
        return is_away_day(config, day)
    current = now.time().replace(tzinfo=None)
    if start == end:
        return is_away_day(config, day)
    if start < end:
        return start <= current < end and is_away_day(config, day)
    # über Mitternacht
    if current >= start:
        return is_away_day(config, day)
    return current < end and is_away_day(config, (day - 1) % 7)


def is_away_day(config: AutoConfig, weekday_index: int) -> bool:
    """Tage für „Nur in dieser Zeit“ (leer = täglich). 0 = Montag."""
    return not config.away_days or WEEKDAYS[weekday_index] in config.away_days


def all_away(person_states: Iterable[str | None]) -> bool:
    """True nur, wenn ALLE Personen sicher nicht zu Hause sind.

    Ein unbekannter Aufenthalt zählt nicht als weg (sichere Seite: lieber nicht automatisch
    scharf schalten, als jemanden im Haus einzuschließen).
    """
    states = list(person_states)
    if not states:
        return False
    return all(s is not None and s not in UNKNOWN_STATES and s != HOME_STATE for s in states)


def anyone_home(person_states: Iterable[str | None]) -> bool:
    return any(s == HOME_STATE for s in person_states)


# --- Anwesenheit aus mehreren Signalen ---------------------------------------------------


def person_value(state: str | None) -> bool | None:
    """Personen-Entität: zuhause, weg (andere Zone/not_home) oder unbekannt."""
    if state is None or state in UNKNOWN_STATES or state == "":
        return None
    return state == HOME_STATE


def combine(values: Iterable[bool | None]) -> bool | None:
    """Ein Signal zuhause -> zuhause; alle sicher weg -> weg; sonst unbekannt."""
    items = list(values)
    if any(v is True for v in items):
        return True
    if items and all(v is False for v in items):
        return False
    return None


def all_away_values(values: Iterable[bool | None]) -> bool:
    """Alle Personen sicher weg (unbekannt zählt nicht als weg)."""
    items = list(values)
    return bool(items) and all(v is False for v in items)


def anyone_home_values(values: Iterable[bool | None]) -> bool:
    return any(v is True for v in values)


def door_proof_ok(arrival_at: float | None, door_at: float | None, window_minutes: int) -> bool:
    """Rückkehr und Türöffnung liegen höchstens ``window_minutes`` auseinander."""
    if arrival_at is None or door_at is None:
        return False
    return abs(arrival_at - door_at) <= window_minutes * 60
