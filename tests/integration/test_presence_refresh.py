"""Integrationstests: Ortung auffrischen, wenn eine Eingangstür aufgeht (ADR 0027).

Es wird nichts geschaltet: der Handy-Dienst ist eine Attrappe, die Tür ein Testzustand.
"""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from .conftest import DOOR, make_entry, set_sensor, setup_entry

A = "person.a"
PHONE = "device_tracker.annas_handy"


def _phone(hass: HomeAssistant, manufacturer: str) -> None:
    app = MockConfigEntry(domain="mobile_app")
    app.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=app.entry_id,
        identifiers={("mobile_app", "anna")},
        name="Annas Handy",
        manufacturer=manufacturer,
    )
    er.async_get(hass).async_get_or_create(
        "device_tracker",
        "mobile_app",
        "anna",
        device_id=device.id,
        suggested_object_id="annas_handy",
    )
    hass.states.async_set(PHONE, "home")
    hass.states.async_set(A, "home", {"device_trackers": [PHONE]})


def _entry(refresh: bool) -> MockConfigEntry:
    return make_entry(
        {
            "presence_refresh_on_door": refresh,
            "profiles": {"away": {"auto_away_persons": [A]}},
        }
    )


async def test_door_asks_phone_for_location(hass: HomeAssistant) -> None:
    calls = async_mock_service(hass, "notify", "mobile_app_annas_handy")
    _phone(hass, "Google")
    await setup_entry(hass, _entry(True))
    set_sensor(hass, DOOR, "on")
    await hass.async_block_till_done()
    assert sorted(c.data["message"] for c in calls) == [
        "command_update_sensors",
        "request_location_update",
    ]
    # Höchstens einmal pro Minute je Person
    set_sensor(hass, DOOR, "off")
    set_sensor(hass, DOOR, "on")
    await hass.async_block_till_done()
    assert len(calls) == 2


async def test_iphone_only_location(hass: HomeAssistant) -> None:
    calls = async_mock_service(hass, "notify", "mobile_app_annas_handy")
    _phone(hass, "Apple")
    await setup_entry(hass, _entry(True))
    set_sensor(hass, DOOR, "on")
    await hass.async_block_till_done()
    assert [c.data["message"] for c in calls] == ["request_location_update"]


async def test_off_sends_nothing(hass: HomeAssistant) -> None:
    calls = async_mock_service(hass, "notify", "mobile_app_annas_handy")
    _phone(hass, "Google")
    await setup_entry(hass, _entry(False))
    set_sensor(hass, DOOR, "on")
    await hass.async_block_till_done()
    assert calls == []
