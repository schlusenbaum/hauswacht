"""Gemeinsames der Laufzeitschicht: Konstanten, kleine Hilfen und der Logger (aus runtime.py)."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field, fields
from enum import Enum
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import (
    PUSH_LOST_TAG,
)
from .core.passage import (
    OutEnd,
)
from .core.sensor_types import (
    MONITORED_DOMAINS,
)
from .core.state_machine import (
    Effect,
)

_LOGGER = logging.getLogger(f"{__package__}.runtime")  # Name wie bisher (Log-Einstellungen)

# Ausgefallener Melder: so lange warten, bevor er einzeln gemeldet wird (Infrastruktur zuerst)
LOST_SETTLE_SECONDS = 10


def lost_tag(entity_id: str) -> str:
    """Eigene Nachricht je ausgefallenem Melder: ersetzt sich selbst, weg, wenn er wieder da ist."""
    return f"{PUSH_LOST_TAG}_{entity_id}"


SIMULATION_REAL = "real"
SIMULATION_VALUES = frozenset({"on", "off", "tilted", "unavailable", SIMULATION_REAL})

# So lange gelten Push-Knöpfe zum Scharfschalten ("Trotzdem scharf", "Jetzt scharf")
PENDING_ARM_SECONDS = 15 * 60
REMINDER_ARM_SECONDS = 2 * 60 * 60  # Erinnerung wird oft erst später gelesen


SENSOR_DOMAIN = "binary_sensor"


def device_class_of(hass: HomeAssistant, entity_id: str) -> str | None:
    """Geräteklasse aus dem Zustand, sonst aus dem Entitätsregister (auch vor dem Start)."""
    if (state := hass.states.get(entity_id)) is not None and (
        dc := state.attributes.get("device_class")
    ):
        return str(dc)
    entry = er.async_get(hass).async_get(entity_id)
    if entry is None:
        return None
    return entry.device_class or entry.original_device_class


def entities_by_label(hass: HomeAssistant) -> dict[str, frozenset[str]]:
    """Label-ID -> binary_sensor-Entitäten mit diesem Label.

    Bewusst nur Labels direkt an der Entität (nicht am Gerät): Ein Geräte-Label würde sonst
    auch Batterie- oder Verbindungs-Sensoren desselben Geräts in die Zone ziehen.
    """
    index: dict[str, set[str]] = {}
    for entry in er.async_get(hass).entities.values():
        if entry.domain not in MONITORED_DOMAINS or entry.disabled_by is not None:
            continue
        for label in entry.labels:
            index.setdefault(label, set()).add(entry.entity_id)
    return {label: frozenset(ids) for label, ids in index.items()}


def _jsonable(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, frozenset | set):
        return sorted(_jsonable(v) for v in value)
    return value


def effect_payload(effect: Effect) -> dict[str, Any]:
    """Wandelt einen Effekt in Ereignisdaten für den HA-Event-Bus um."""
    payload: dict[str, Any] = {"type": type(effect).__name__}
    for item in fields(effect):
        payload[item.name] = _jsonable(getattr(effect, item.name))
    return payload


# Gastmodus "bis ich ausschalte" (gespeicherter Wert statt eines Zeitpunkts)
GUEST_UNTIL_OFF = -1.0


@dataclass
class PassageOutRun:
    """Laufender Durchgang "rausgehen" (ADR 0013)."""

    until: float  # Zeitpunkt (UTC-Sekunden)
    by: str
    end: OutEnd
    sensors: set[str] = field(default_factory=set)  # Wegmelder und benutzte Türen
    doors: set[str] = field(default_factory=set)  # benutzte Türen
    closes: int = 0
