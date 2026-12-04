"""Entfernung einer Person für die Annäherung (ADR 0028).

Ein eigener Sensor (von Hand) gilt allein. Sonst in dieser Reihenfolge: Entfernungs-Sensor der
Integration „Nähe“ (zum Richtungssensor) → Koordinaten der Person → Mitte ihrer Zone. Nur live
gerechnet, nichts gespeichert.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .core.approach import OPT_DISTANCE, first, haversine, to_meters

HOME_ZONE = "zone.home"
_DIR_KEY = "_dir_of_travel"
_DIST_KEY = "_dist_to_zone"


def manual_sensors(options: Mapping[str, Any]) -> dict[str, str]:
    raw = options.get(OPT_DISTANCE)
    if not isinstance(raw, Mapping):
        return {}
    return {
        str(p): str(e)
        for p, e in raw.items()
        if isinstance(p, str) and isinstance(e, str) and "." in e
    }


def proximity_sensor(hass: HomeAssistant, signals: Iterable[str]) -> str | None:
    """Entfernungs-Sensor der Integration „Nähe“, der zu einem Richtungssensor gehört."""
    registry = er.async_get(hass)
    for entity_id in signals:
        entry = registry.async_get(entity_id)
        if entry is None or entry.platform != "proximity":
            continue
        unique = entry.unique_id or ""
        if not unique.endswith(_DIR_KEY):
            continue
        sibling = registry.async_get_entity_id(
            "sensor", "proximity", unique[: -len(_DIR_KEY)] + _DIST_KEY
        )
        if sibling is not None:
            return sibling
    return None


def _sensor(hass: HomeAssistant, entity_id: str | None) -> float | None:
    state = hass.states.get(entity_id) if entity_id else None
    if state is None:
        return None
    return to_meters(state.state, state.attributes.get("unit_of_measurement"))


def _point(attributes: Mapping[str, Any]) -> tuple[float, float] | None:
    lat, lon = attributes.get("latitude"), attributes.get("longitude")
    if isinstance(lat, int | float) and isinstance(lon, int | float):
        return float(lat), float(lon)
    return None


def _from_home(hass: HomeAssistant, point: tuple[float, float] | None) -> float | None:
    home = hass.states.get(HOME_ZONE)
    center = _point(home.attributes) if home is not None else None
    if point is None or center is None:
        return None
    return haversine(point[0], point[1], center[0], center[1])


def _zone_point(hass: HomeAssistant, name: str) -> tuple[float, float] | None:
    for zone in hass.states.async_all("zone"):
        if name in (zone.name, zone.object_id):
            return _point(zone.attributes)
    return None


def has_source(
    hass: HomeAssistant, person: str, signals: Iterable[str], manual: Mapping[str, str]
) -> bool:
    """Gibt es überhaupt eine Entfernung (Sensor oder Koordinaten)?"""
    if person in manual or proximity_sensor(hass, signals) is not None:
        return True
    state = hass.states.get(person)
    return state is not None and _point(state.attributes) is not None


def distance(
    hass: HomeAssistant, person: str, signals: Iterable[str], manual: Mapping[str, str]
) -> float | None:
    """Entfernung der Person von zuhause in Metern (``None``: unbekannt).

    Ein eigener Sensor ist die alleinige Wahrheit: Liefert er nichts (unbekannt, nicht
    verfügbar), ist die Entfernung unbekannt – kein Rückgriff auf „Nähe“ oder die Ortung."""
    own = manual.get(person)
    if own is not None:
        return _sensor(hass, own)
    state = hass.states.get(person)
    attributes = state.attributes if state is not None else {}
    zone = (
        _zone_point(hass, state.state)
        if state is not None and state.state not in ("home", "not_home", "unknown", "unavailable")
        else None
    )
    return first(
        [
            _sensor(hass, proximity_sensor(hass, signals)),
            _from_home(hass, _point(attributes)),
            _from_home(hass, zone),
        ]
    )
