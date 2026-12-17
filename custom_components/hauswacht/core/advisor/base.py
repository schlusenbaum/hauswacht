"""Grundbausteine der gemeinsamen Prüfung (ADR 0017): Stufen, Fakten, Befund und Vorschlag."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from .texts import FIX_TEXTS, TEXTS

ERROR = "error"
WARNING = "warning"
TIP = "tip"
LEVELS = (ERROR, WARNING, TIP)

# So viele Messungen braucht eine Empfehlung, bevor der Assistent sich darauf beruft
MIN_SAMPLES = 3

OP_SET = "set"
OP_ADD = "add"
OP_REMOVE = "remove"


@dataclass(frozen=True)
class Measured:
    """Ein Messwert: nötige Sekunden (mit Puffer), längste Messung und Anzahl Messungen."""

    seconds: int
    longest: int
    count: int
    when: str = ""  # wann der größte Wert war, lesbar (0.75) – zum Nachsehen/„nicht mitzählen“


@dataclass(frozen=True)
class Facts:
    """Was nur Home Assistant weiß – für die Prüfung vorab eingesammelt."""

    # Personen mit einer Ortung (Koordinaten) – ohne den unsicheren Beleg „Tür + Signal“
    located: frozenset[str] = frozenset()
    # Personen mit Geofence- oder Vorlagen-Tracker (ADR 0022: „Home Assistant entscheidet“)
    geofenced: frozenset[str] = frozenset()
    # Personen mit einem Richtungs-Signal („nähert sich“, z. B. Nähe/Proximity)
    direction: frozenset[str] = frozenset()
    # Personen ohne bekannte Entfernung – eine Annäherung zählt für sie nie (ADR 0028)
    no_distance: frozenset[str] = frozenset()
    # Person -> wie oft „nähert sich“ weit weg von zuhause in 24 h (Sensor flattert, ADR 0028)
    approach_noise: Mapping[str, int] = field(default_factory=dict)

    def approaches(self, person: str) -> bool:
        """Kann bei dieser Person eine Annäherung zählen? (Richtung und Entfernung)"""
        return person in self.direction and person not in self.no_distance

    # Eingangstüren (Typ Tür) je Profil
    entry_doors: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    # Fenster (Typ Fenster) je Profil – für die Szenario-Vorschau
    windows: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    # Gemessen: nötige Eingangsverzögerung je Tür (Tür auf → unscharf, mit Puffer)
    entry_needed: Mapping[str, Measured] = field(default_factory=dict)
    # Gemessen: nötige Eingangsverzögerung je Person für „Unscharf mit Türbeleg“
    proof_needed: Mapping[str, Measured] = field(default_factory=dict)
    # Eingefrorene Ortungen je Person: Entität -> seit wie vielen Sekunden (0.64.0b5)
    frozen: Mapping[str, Mapping[str, float]] = field(default_factory=dict)
    # Anzeigenamen (Personen, Türen, Ortungen)
    names: Mapping[str, str] = field(default_factory=dict)
    # Widersprüche Home Assistant/Hauswacht der letzten 14 Tage (ADR 0022), aus ``summary``
    conflicts: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    conflict_minutes: int = 10
    # Gemessen: so viele Minuten braucht das Weggehen je Person (Tür -> alle Signale „weg“)
    leave_needed: Mapping[str, int] = field(default_factory=dict)
    # „Home Assistant entscheidet“ mit an/aus-Entität, die seit über 10 Minuten der Person in
    # Home Assistant widerspricht – Werte vermutlich verdreht (Nachtrag 0.68).
    # Person -> (ob „Werte umkehren“ gerade an ist, Zustand der Entität „on“/„off“)
    inverted: Mapping[str, tuple[bool, str]] = field(default_factory=dict)
    # Personen der Automatik (für „kein Weg gewählt“, Nachtrag 0.68)
    persons: tuple[str, ...] = ()
    # Brand-/Hitzemelder, die seit über FIRE_STUCK_SECONDS „an“ sind (0.75): Entität ->
    # (Sekunden, Geräteklasse). Solange sperrt Hauswacht alle Einbruchsirenen – oft ein falsch
    # eingestufter Sensor (z. B. Heizung „Sommerbetrieb“ als Hitze).
    fire_stuck: Mapping[str, tuple[float, str]] = field(default_factory=dict)

    def name(self, entity_id: str) -> str:
        return self.names.get(entity_id, entity_id)


def _lang(language: str) -> str:
    return "de" if language == "de" else "en"


def _fix(  # noqa: PLR0913
    kind: str,
    lang: str,
    *,
    profile: str | None,
    path: str,
    op: str,
    value: Any,
    weakens: bool = False,
    current: Any = None,
    **values: Any,
) -> dict[str, Any]:
    return {
        "label": FIX_TEXTS[kind][lang].format(value=value, **values),
        "profile": profile,
        "path": path,
        "op": op,
        "value": value,
        "current": current,  # bisheriger Wert (nur bei "set") – für die Vorschau „vorher → nachher“
        "weakens": weakens,
    }


def _finding(  # noqa: PLR0913
    code: str,
    level: str,
    lang: str,
    *,
    key: str,
    profile: str | None = None,
    fixes: list[dict[str, Any]] | None = None,
    **values: Any,
) -> dict[str, Any]:
    texts = TEXTS[code][lang]
    return {
        "code": code,
        "key": key,
        "level": level,
        "profile": profile,
        "text": texts["text"].format(**values),
        "why": texts["why"].format(**values),
        "fixes": fixes or [],
    }


def _duration(seconds: float, lang: str) -> str:
    hours = int(seconds // 3600)
    if hours < 48:
        return f"{hours} Stunden" if lang == "de" else f"{hours} hours"
    days = hours // 24
    return f"{days} Tagen" if lang == "de" else f"{days} days"
