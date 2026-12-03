"""Ortung auffrischen, wenn eine Eingangstür aufgeht (ADR 0027)."""

from __future__ import annotations

from custom_components.hauswacht.core.changes.system import save_homecoming
from custom_components.hauswacht.core.presence_refresh import (
    MIN_GAP,
    MSG_LOCATION,
    MSG_SENSORS,
    OPT_REFRESH,
    Plan,
    Source,
    due,
    person_entities,
    plan,
    refresh_enabled,
)


def test_off_by_default() -> None:
    assert not refresh_enabled({})
    assert refresh_enabled({OPT_REFRESH: True})


def test_person_entities_only_trackers_and_sensors() -> None:
    found = person_entities(
        ["device_tracker.anna_handy", "device_tracker.anna_handy"],
        "binary_sensor.anna_ping",
        ["sensor.anna_wlan", "person.anna", "input_boolean.anna_da"],
    )
    assert found == ["device_tracker.anna_handy", "binary_sensor.anna_ping", "sensor.anna_wlan"]


def test_plan_phone_gets_message_rest_is_updated() -> None:
    work = plan(
        [
            Source("device_tracker.anna_handy", "mobile_app_anna", apple=True),
            Source("sensor.anna_wlan", "mobile_app_anna", apple=True),
            Source("device_tracker.ben_handy", "mobile_app_ben"),
            Source("binary_sensor.anna_ping"),
        ]
    )
    assert work.update == ("binary_sensor.anna_ping",)
    assert work.notify == (
        ("mobile_app_anna", MSG_LOCATION),
        ("mobile_app_ben", MSG_LOCATION),
        ("mobile_app_ben", MSG_SENSORS),  # nur Android
    )
    assert not Plan()


def test_at_most_once_per_minute() -> None:
    last = {"person.anna": 1000.0}
    assert due(["person.anna", "person.ben"], last, 1000.0 + MIN_GAP - 1) == ["person.ben"]
    assert due(["person.anna"], last, 1000.0 + MIN_GAP) == ["person.anna"]


def test_saved_with_presence_settings() -> None:
    change = save_homecoming({}, {"persons": [], "refresh_on_door": True})
    assert change.options is not None
    assert change.options[OPT_REFRESH] is True
    change = save_homecoming({OPT_REFRESH: True}, {"persons": []})
    assert change.options is not None
    assert change.options[OPT_REFRESH] is True  # fehlt das Feld, bleibt es
