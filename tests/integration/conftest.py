"""Gemeinsame Fixtures für Integrationstests mit Home Assistant.

Diese Tests brauchen ``pytest-homeassistant-custom-component`` und laufen in der CI.
Ist das Paket nicht installiert, werden sie gar nicht erst eingesammelt.

Alle Sensoren sind reine Testzustände (``hass.states.async_set``) – es gibt keine Geräte.
"""

from __future__ import annotations

import importlib.util
from typing import Any

import pytest

PANEL = "alarm_control_panel.hauswacht"
TEST_MODE = "switch.hauswacht_test_mode"

DOOR = "binary_sensor.haustuer"
WINDOW = "binary_sensor.kuechenfenster"
MOTION = "binary_sensor.bwm_keller"
TAMPER = "binary_sensor.kontakt_tamper"

DEVICE_CLASSES = {DOOR: "door", WINDOW: "window", MOTION: "occupancy", TAMPER: "tamper"}

ZONE_OPTIONS: dict[str, Any] = {
    # Wie eine ältere Installation („Hauswacht bestätigt“), aber ausdrücklich gewählt – sonst
    # käme bei jeder Person der Tipp „kein Weg gewählt“ (Nachtrag 0.68)
    "presence_default_way": "all",
    "zones": {
        "aussen": {"name": "Außen", "entities": [DOOR, WINDOW, TAMPER], "label": None},
        "keller": {"name": "Keller", "entities": [MOTION], "label": None},
    },
    "profiles": {
        "home": {"name": "Zuhause", "panel_mode": "home", "exit_delay": 0, "zones": ["aussen"]},
        "night": {
            "name": "Nacht",
            "panel_mode": "night",
            "exit_delay": 0,
            "zones": ["aussen", "keller"],
        },
        "away": {
            "name": "Abwesend",
            "panel_mode": "away",
            "exit_delay": 60,
            "zones": ["aussen", "keller"],
        },
        "vacation": {
            "name": "Urlaub",
            "panel_mode": "vacation",
            "exit_delay": 60,
            "zones": ["aussen", "keller"],
        },
        "custom": {
            "name": "Individuell",
            "panel_mode": "custom",
            "exit_delay": 0,
            "zones": ["keller"],
        },
    },
}

if importlib.util.find_spec("pytest_homeassistant_custom_component") is None:
    collect_ignore_glob = ["test_*.py"]
else:
    from datetime import timedelta

    from homeassistant.core import HomeAssistant
    from homeassistant.util import dt as dt_util
    from pytest_homeassistant_custom_component.common import (
        MockConfigEntry,
        async_fire_time_changed,
    )

    from custom_components.hauswacht.const import DOMAIN

    @pytest.fixture(autouse=True)
    def auto_enable_custom_integrations(enable_custom_integrations: Any) -> None:
        return None

    def make_entry(options: dict[str, Any] | None = None) -> MockConfigEntry:
        merged: dict[str, Any] = {**ZONE_OPTIONS}
        for key, value in (options or {}).items():
            if key == "profiles":
                profiles = {k: dict(v) for k, v in ZONE_OPTIONS["profiles"].items()}
                for profile_id, settings in value.items():
                    profiles.setdefault(profile_id, {}).update(settings)
                merged["profiles"] = profiles
            else:
                merged[key] = value
        return MockConfigEntry(domain=DOMAIN, title="Hauswacht", data={}, options=merged, version=5)

    def set_sensor(hass: HomeAssistant, entity_id: str, state: str) -> None:
        hass.states.async_set(entity_id, state, {"device_class": DEVICE_CLASSES.get(entity_id)})

    def all_closed(hass: HomeAssistant) -> None:
        for entity_id in DEVICE_CLASSES:
            set_sensor(hass, entity_id, "off")

    async def setup_entry(
        hass: HomeAssistant, entry: MockConfigEntry, *, sensors: bool = True
    ) -> None:
        if sensors:
            all_closed(hass)
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    async def later(hass: HomeAssistant, seconds: float) -> None:
        """Uhr um ``seconds`` vorstellen und warten, bis alles abgearbeitet ist."""
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
        await hass.async_block_till_done()

    def panel_state(hass: HomeAssistant) -> str:
        """Zustand des Bedienfelds (Hauptbereich)."""
        state = hass.states.get(PANEL)
        assert state is not None
        return state.state

    async def ws_call(hass: HomeAssistant, hass_ws_client: Any, **msg: Any) -> Any:
        """Einen Websocket-Befehl schicken; muss gelingen, gibt das Ergebnis zurück."""
        client = await hass_ws_client(hass)
        await client.send_json_auto_id(msg)
        response = await client.receive_json()
        assert response["success"], response
        return response["result"]
