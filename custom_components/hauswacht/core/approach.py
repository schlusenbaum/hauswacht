"""Annäherung nur in der Nähe (ADR 0028) – rein, ohne Home Assistant.

Eine Annäherung („nähert sich“) verlängert die Eingangsverzögerung. Die Richtung allein sagt
aber nichts über die Entfernung: Wer 500 km weg ist und 10 km Richtung Heimat fährt, „nähert
sich“ auch. Deshalb zählt eine Annäherung nur, wenn die Person beim Öffnen der Tür höchstens die
Höchstentfernung des Profils weg ist (Standard 2 km).

Die Entfernung kommt aus einem Entfernungs-Sensor, der bei der Person von Hand eingetragen ist –
dann **allein** aus ihm (liefert er nichts, ist sie unbekannt). Sonst in dieser Reihenfolge aus:

1. dem Entfernungs-Sensor der Integration „Nähe“ (gehört zum Richtungssensor),
2. den Koordinaten der Person (Abstand zur Zone „Zuhause“),
3. der Zone, in der die Person gerade ist (Abstand ihrer Mitte zu „Zuhause“).

Ohne Entfernung zählt eine Annäherung nie. Gerechnet wird nur live, gespeichert wird nichts.
"""

from __future__ import annotations

import math
from collections.abc import Iterable

OPT_DISTANCE = "presence_distance"  # Person -> eigener Entfernungs-Sensor (von Hand)
NOISE_LIMIT = 10  # so viele „nähert sich“ in 24 h fern von zuhause: Sensor flattert
NOISE_WINDOW = 24 * 3600

_UNITS = {
    "m": 1.0,
    "km": 1000.0,
    "mi": 1609.344,
    "ft": 0.3048,
    "yd": 0.9144,
    "cm": 0.01,
}


def within(distance: float | None, maximum: int) -> bool:
    """Nah genug? Ohne Entfernung nie, bei Höchstentfernung 0 nie."""
    return maximum > 0 and distance is not None and 0 <= distance <= maximum


def to_meters(value: object, unit: object) -> float | None:
    """Zustand eines Entfernungs-Sensors in Meter (Einheit m, km, mi …; ohne Einheit: m)."""
    if isinstance(value, bool):
        return None
    try:
        number = float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or number < 0:
        return None
    factor = _UNITS.get(str(unit).strip().lower() if unit else "m")
    return None if factor is None else number * factor


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Abstand zweier Punkte auf der Erde in Metern."""
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(min(1.0, a)))


def first(values: Iterable[float | None]) -> float | None:
    """Die erste bekannte Entfernung."""
    return next((v for v in values if v is not None), None)


def noisy(times: Iterable[float], now: float) -> bool:
    """Flattert der Richtungssensor? (zu viele „nähert sich“ weit weg von zuhause, 24 h)"""
    return sum(1 for t in times if now - t <= NOISE_WINDOW) >= NOISE_LIMIT
