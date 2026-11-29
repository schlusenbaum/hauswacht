"""Integrationstests: Profil an/aus und Automatik an/aus (ADR 0023)."""

from __future__ import annotations

import pytest
from homeassistant.components.alarm_control_panel import AlarmControlPanelState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er

from .conftest import PANEL, make_entry, setup_entry


def _switch(hass: HomeAssistant, key: str) -> str:
    registry = er.async_get(hass)
    found = [e.entity_id for e in registry.entities.values() if e.unique_id.endswith(key)]
    assert found, key
    return found[0]


async def test_disabled_profile_cannot_be_armed(hass: HomeAssistant) -> None:
    entry = make_entry({"profiles": {"night": {"enabled": False}}})
    await setup_entry(hass, entry)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "alarm_control_panel", "alarm_arm_night", {"entity_id": PANEL}, blocking=True
        )
    state = hass.states.get(PANEL)
    assert state is not None
    assert state.state == AlarmControlPanelState.DISARMED
    select = hass.states.get("select.hauswacht_profile")
    assert select is not None
    assert not {"Nacht", "Night"} & set(select.attributes["options"])


async def test_switch_profile_off_and_on(hass: HomeAssistant) -> None:
    entry = make_entry()
    await setup_entry(hass, entry)
    profile = _switch(hass, "profile_enabled_night")
    await hass.services.async_call("switch", "turn_off", {"entity_id": profile}, blocking=True)
    await hass.async_block_till_done()
    assert entry.options["profiles"]["night"]["enabled"] is False
    profile = _switch(hass, "profile_enabled_night")
    state = hass.states.get(profile)
    assert state is not None
    assert state.state == "off"
    await hass.services.async_call("switch", "turn_on", {"entity_id": profile}, blocking=True)
    await hass.async_block_till_done()
    assert "enabled" not in entry.options["profiles"]["night"]


async def test_armed_profile_cannot_be_switched_off(hass: HomeAssistant) -> None:
    entry = make_entry()
    await setup_entry(hass, entry)
    await hass.services.async_call(
        "alarm_control_panel", "alarm_arm_home", {"entity_id": PANEL}, blocking=True
    )
    await hass.async_block_till_done()
    switch = _switch(hass, "profile_enabled_home")
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call("switch", "turn_off", {"entity_id": switch}, blocking=True)
    assert "enabled" not in entry.options["profiles"]["home"]


async def test_automation_off_stops_time_arming(hass: HomeAssistant) -> None:
    entry = make_entry({"profiles": {"home": {"auto_arm_time": "23:00:00", "auto_enabled": False}}})
    await setup_entry(hass, entry)
    runtime = entry.runtime_data
    assert "home" not in runtime.automation.configs
