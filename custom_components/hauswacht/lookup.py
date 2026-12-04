"""Gemeinsame Nachschlage-Hilfen für die Websocket-Module."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .const import DOMAIN


def main_runtime(hass: HomeAssistant) -> Any:
    """Die geladene Hauswacht (Hauptbereich), sonst ``None``."""
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        runtime = getattr(entry, "runtime_data", None)
        if runtime is not None:
            return runtime
    return None
