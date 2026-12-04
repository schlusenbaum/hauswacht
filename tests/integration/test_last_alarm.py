"""Integrationstests: letzter Alarm (`last_alarm_at`) bleibt bis zum Unscharfschalten.

Keine echten Geräte, keine Sirenen (Testkonfiguration ohne Sirenen).
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.alarm_control_panel import AlarmControlPanelState
from homeassistant.const import EVENT_HOMEASSISTANT_FINAL_WRITE
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.hauswacht.const import DOMAIN

from .conftest import DOOR, PANEL, WINDOW, make_entry, set_sensor, setup_entry

pytestmark = pytest.mark.parametrize("expected_lingering_timers", [True])


async def _service(hass: HomeAssistant, domain: str, service: str, **data: Any) -> None:
    await hass.services.async_call(domain, service, data, blocking=True)
    await hass.async_block_till_done()


def _panel(hass: HomeAssistant) -> Any:
    state = hass.states.get(PANEL)
    assert state is not None
    return state


async def _later(hass: HomeAssistant, seconds: float) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
    await hass.async_block_till_done()


async def _alarm_by_window(hass: HomeAssistant) -> None:
    set_sensor(hass, WINDOW, "on")
    await hass.async_block_till_done()
    assert _panel(hass).state == AlarmControlPanelState.TRIGGERED


async def test_last_alarm_stays_until_disarmed(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await setup_entry(hass, make_entry())
    await _service(hass, "alarm_control_panel", "alarm_arm_night", entity_id=PANEL)
    assert _panel(hass).attributes["last_alarm_at"] is None

    # Eingangstür: erst Eingangsverzögerung, dann Alarm
    set_sensor(hass, DOOR, "on")
    await hass.async_block_till_done()
    assert _panel(hass).state == AlarmControlPanelState.PENDING
    assert _panel(hass).attributes["last_alarm_at"] is None
    await _later(hass, 600)
    assert _panel(hass).state == AlarmControlPanelState.TRIGGERED
    first = _panel(hass).attributes["last_alarm_at"]
    assert first is not None

    # Alarm beenden: bleibt scharf, Zeit bleibt
    await _service(hass, "alarm_control_panel", "alarm_disarm", entity_id=PANEL)
    assert _panel(hass).state == AlarmControlPanelState.ARMED_NIGHT
    assert _panel(hass).attributes["last_alarm_at"] == first

    # Neuer Alarm ersetzt die Zeit
    freezer.tick(timedelta(minutes=5))
    set_sensor(hass, DOOR, "off")
    await _alarm_by_window(hass)
    second = _panel(hass).attributes["last_alarm_at"]
    assert second != first

    # Alarm beenden, dann wirklich unscharf: Zeit weg
    await _service(hass, "alarm_control_panel", "alarm_disarm", entity_id=PANEL)
    assert _panel(hass).attributes["last_alarm_at"] == second
    await _service(hass, "alarm_control_panel", "alarm_disarm", entity_id=PANEL)
    assert _panel(hass).state == AlarmControlPanelState.DISARMED
    assert _panel(hass).attributes["last_alarm_at"] is None

    # Wieder scharf: keine alte Anzeige
    set_sensor(hass, WINDOW, "off")
    await _service(hass, "alarm_control_panel", "alarm_arm_night", entity_id=PANEL)
    assert _panel(hass).attributes["last_alarm_at"] is None
    await _service(hass, "alarm_control_panel", "alarm_disarm", entity_id=PANEL)


async def test_last_alarm_survives_reload_and_rearm(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    entry = make_entry()
    await setup_entry(hass, entry)
    await _service(hass, "alarm_control_panel", "alarm_arm_night", entity_id=PANEL)
    await _alarm_by_window(hass)
    when = _panel(hass).attributes["last_alarm_at"]
    await _service(hass, "alarm_control_panel", "alarm_disarm", entity_id=PANEL)  # beendet
    set_sensor(hass, WINDOW, "off")
    await hass.async_block_till_done()

    hass.bus.async_fire(EVENT_HOMEASSISTANT_FINAL_WRITE)
    await hass.async_block_till_done()
    stored = hass_storage[f"{DOMAIN}.{entry.entry_id}"]["data"]
    assert stored["last_alarm_at"] is not None

    # Neu laden (wie ein Neustart mit „Zustand wiederherstellen“)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _panel(hass).state == AlarmControlPanelState.ARMED_NIGHT
    assert _panel(hass).attributes["last_alarm_at"] == when
    await _later(hass, 200)  # Schonfrist nach dem Start
    await _service(hass, "alarm_control_panel", "alarm_disarm", entity_id=PANEL)
    assert _panel(hass).attributes["last_alarm_at"] is None


async def test_restart_disarmed_clears_last_alarm(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Neustart mit „unscharf“: die Anlage ist unscharf – kein letzter Alarm."""
    entry = make_entry({"restart_behavior": "disarmed"})
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = {
        "version": 1,
        "minor_version": 1,
        "key": f"{DOMAIN}.{entry.entry_id}",
        "data": {
            "restore": {"profile": "night", "state": "armed"},
            "last_alarm_at": dt_util.utcnow().timestamp() - 600,
        },
    }
    await setup_entry(hass, entry)
    assert _panel(hass).state == AlarmControlPanelState.DISARMED
    assert _panel(hass).attributes["last_alarm_at"] is None
