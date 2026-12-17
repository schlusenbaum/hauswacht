"""Integrationstests: Push-Knopf "Unscharf schalten" und Heimkehr-Beobachtung.

notify-Dienste sind ATTRAPPEN. Personen und Ortungsquellen sind reine Testzustände.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.alarm_control_panel import AlarmControlPanelState
from homeassistant.components.persistent_notification import (
    _async_get_or_create_notifications,
)
from homeassistant.core import Context, HomeAssistant, ServiceCall
from pytest_homeassistant_custom_component.common import MockUser, async_mock_service
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.hauswacht.const import PUSH_ACTION_EVENT, PUSH_ACTION_PREFIX

from .conftest import DOOR, PANEL, make_entry, set_sensor, setup_entry

PHONE = "mobile_app_testhandy"
PERSON = "person.anna"
ROUTER = "device_tracker.anna_router"
OBSERVER = "sensor.hauswacht_homecoming_observation"
REPORT = "button.hauswacht_homecoming_report"
WIFI = "sensor.anna_handy_wifi_connection"
DIRECTION = "sensor.home_anna_direction_of_travel"


def _night(**extra: Any) -> dict[str, Any]:
    night = {"entry_delay": 30, "notify": [PHONE]}
    return {"profiles": {"night": night}, **extra}


async def _service(hass: HomeAssistant, domain: str, service: str, **data: Any) -> None:
    await hass.services.async_call(domain, service, data, blocking=True)
    await hass.async_block_till_done()


def _panel(hass: HomeAssistant) -> str:
    state = hass.states.get(PANEL)
    assert state is not None
    return state.state


def _action(call: ServiceCall, title: str = "Disarm") -> str:
    actions = call.data["data"]["actions"]
    assert actions[0]["title"] == title
    assert actions[0]["authenticationRequired"] is True
    return str(actions[0]["action"])


async def _press(hass: HomeAssistant, action: str, user_id: str | None) -> None:
    hass.bus.async_fire(PUSH_ACTION_EVENT, {"action": action}, context=Context(user_id=user_id))
    await hass.async_block_till_done()


async def _arm_and_open(hass: HomeAssistant) -> None:
    await _service(hass, "alarm_control_panel", "alarm_arm_night", entity_id=PANEL)
    set_sensor(hass, DOOR, "on")
    await hass.async_block_till_done()
    assert _panel(hass) == AlarmControlPanelState.PENDING


# --- Push-Knopf -------------------------------------------------------------


async def test_push_button_disarms_from_notification(
    hass: HomeAssistant, hass_admin_user: MockUser
) -> None:
    push = async_mock_service(hass, "notify", PHONE)
    await setup_entry(hass, make_entry(_night(push_disarm=True)))
    await _arm_and_open(hass)

    assert len(push) == 1
    assert "door opened" in push[0].data["title"]
    action = _action(push[0])
    assert action.startswith(PUSH_ACTION_PREFIX)

    await _press(hass, action, hass_admin_user.id)
    assert _panel(hass) == AlarmControlPanelState.DISARMED
    messages = [c.data["message"] for c in push[1:]]
    assert "clear_notification" in messages
    assert any("push button" in m for m in messages)


async def test_push_button_also_on_alarm(hass: HomeAssistant, hass_admin_user: MockUser) -> None:
    push = async_mock_service(hass, "notify", PHONE)
    await setup_entry(hass, make_entry(_night(push_disarm=True)))
    await _service(hass, "alarm_control_panel", "alarm_arm_night", entity_id=PANEL)
    set_sensor(hass, "binary_sensor.kuechenfenster", "on")
    await hass.async_block_till_done()
    assert _panel(hass) == AlarmControlPanelState.TRIGGERED
    await _press(hass, _action(push[0], "End alarm"), hass_admin_user.id)
    # Während eines Alarms beendet der Knopf nur den Alarm, das Profil bleibt scharf
    assert _panel(hass) == AlarmControlPanelState.ARMED_NIGHT


async def test_stale_button_from_earlier_arming_is_ignored(
    hass: HomeAssistant, hass_admin_user: MockUser
) -> None:
    push = async_mock_service(hass, "notify", PHONE)
    await setup_entry(hass, make_entry(_night(push_disarm=True)))
    await _arm_and_open(hass)
    old_action = _action(push[0])
    await _service(hass, "alarm_control_panel", "alarm_disarm", entity_id=PANEL)
    set_sensor(hass, DOOR, "off")
    await _service(hass, "alarm_control_panel", "alarm_arm_night", entity_id=PANEL)

    await _press(hass, old_action, hass_admin_user.id)
    assert _panel(hass) == AlarmControlPanelState.ARMED_NIGHT


async def test_button_without_user_is_ignored(hass: HomeAssistant) -> None:
    push = async_mock_service(hass, "notify", PHONE)
    await setup_entry(hass, make_entry(_night(push_disarm=True)))
    await _arm_and_open(hass)
    await _press(hass, _action(push[0]), None)
    assert _panel(hass) == AlarmControlPanelState.PENDING


async def test_push_disarm_off_by_default(hass: HomeAssistant) -> None:
    push = async_mock_service(hass, "notify", PHONE)
    await setup_entry(hass, make_entry(_night()))
    await _arm_and_open(hass)
    assert push == []  # kein Push bei Türöffnung
    set_sensor(hass, "binary_sensor.kuechenfenster", "on")
    await hass.async_block_till_done()
    assert "actions" not in push[0].data["data"]  # Alarm-Push ohne Knopf


# --- Heimkehr-Beobachtung ----------------------------------------------------


# Ortung weit weg vom Zuhause – „weg“ braucht seit 0.61 einen Beleg (ADR 0015)
FAR = {"latitude": 0.0, "longitude": 0.0, "gps_accuracy": 10}


def _person(hass: HomeAssistant, state: str, tracker: str) -> None:
    where = FAR if state == "not_home" else {}
    hass.states.async_set(
        PERSON, state, {"friendly_name": "Anna", "device_trackers": [ROUTER], **where}
    )
    hass.states.async_set(ROUTER, tracker, {"friendly_name": "Router"})


async def test_observation_records_and_switches_nothing(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    push = async_mock_service(hass, "notify", PHONE)
    _person(hass, "not_home", "not_home")
    options = _night(homecoming_observe=True, homecoming_persons=[PERSON], push_disarm=True)
    await setup_entry(hass, make_entry(options))

    freezer.tick(timedelta(minutes=20))
    set_sensor(hass, DOOR, "on")
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=10))
    hass.states.async_set(ROUTER, "home", {"friendly_name": "Router"})
    freezer.tick(timedelta(seconds=30))
    _person(hass, "home", "home")
    await hass.async_block_till_done()

    # nichts geschaltet, nichts verschickt
    assert _panel(hass) == AlarmControlPanelState.DISARMED
    assert push == []

    state = hass.states.get(OBSERVER)
    assert state is not None
    assert state.state == "1"
    sources = state.attributes["sources"]
    assert sources["Anna (overall)"]["with_door"] == 1
    assert sources["Anna (overall)"]["median_delay"] == 40
    assert sources["Anna – Router"]["median_delay"] == 10
    assert sources["Anna (overall)"]["false_alarms_at"]["30"] == 1
    assert "40 s after opening" in state.attributes["recent"][0]


async def test_arrival_without_door_is_counted(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _person(hass, "not_home", "not_home")
    options = {"homecoming_observe": True, "homecoming_persons": [PERSON]}
    await setup_entry(hass, make_entry(options))
    freezer.tick(timedelta(minutes=20))
    _person(hass, "home", "home")
    await hass.async_block_till_done()
    state = hass.states.get(OBSERVER)
    assert state is not None
    assert state.attributes["sources"]["Anna (overall)"]["without_door"] == 1


async def test_report_button_creates_notification(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _person(hass, "not_home", "not_home")
    options = {"homecoming_observe": True, "homecoming_persons": [PERSON]}
    await setup_entry(hass, make_entry(options))
    freezer.tick(timedelta(minutes=20))
    set_sensor(hass, DOOR, "on")
    freezer.tick(timedelta(seconds=20))
    _person(hass, "home", "home")
    await hass.async_block_till_done()
    await _service(hass, "button", "press", entity_id=REPORT)
    notifications = _async_get_or_create_notifications(hass)
    report = notifications["hauswacht_homecoming_report"]
    assert "| Anna (overall) | 1 | 1 | 0 | 20 s |" in report["message"]
    assert "Hauswacht Übersicht" in report["message"]


async def test_report_download(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
) -> None:
    _person(hass, "not_home", "not_home")
    options = {"homecoming_observe": True, "homecoming_persons": [PERSON]}
    await setup_entry(hass, make_entry(options))
    freezer.tick(timedelta(minutes=20))
    set_sensor(hass, DOOR, "on")
    freezer.tick(timedelta(seconds=20))
    _person(hass, "home", "home")
    await hass.async_block_till_done()

    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "hauswacht/homecoming/report"})
    reply = await client.receive_json()
    assert reply["success"], reply
    result = reply["result"]
    assert result["filename"].startswith("hauswacht-homecoming-")
    assert result["markdown"].startswith("# Hauswacht: homecoming observation")
    assert "| Anna (overall) | 1 | 1 | 0 | 20 s |" in result["markdown"]
    lines = result["csv"].lstrip("\ufeff").splitlines()
    assert lines[0].startswith("Kind,Time,")
    assert any(line.startswith("Homecoming,") and ",20," in line for line in lines[1:])

    viewer = await hass_ws_client(hass, hass_read_only_access_token)
    await viewer.send_json_auto_id({"type": "hauswacht/homecoming/report"})
    denied = await viewer.receive_json()
    assert not denied["success"]
    assert denied["error"]["code"] == "unauthorized"


async def test_observation_off_by_default(hass: HomeAssistant) -> None:
    await setup_entry(hass, make_entry())
    state = hass.states.get(OBSERVER)
    assert state is not None
    assert state.state == "unknown"


async def test_wifi_signal_and_earliest_signal(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _person(hass, "not_home", "not_home")
    hass.states.async_set(WIFI, "<not connected>")
    options = {
        "homecoming_observe": True,
        "homecoming_persons": [PERSON],
        "homecoming_ssids": ["Heimnetz"],
        "homecoming_signals": {PERSON: [WIFI]},
    }
    await setup_entry(hass, make_entry(options))
    freezer.tick(timedelta(minutes=20))
    hass.states.async_set(WIFI, "Heimnetz")  # 5 s VOR der Tür
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=5))
    set_sensor(hass, DOOR, "on")
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=50))
    _person(hass, "home", "home")
    await hass.async_block_till_done()
    sources = hass.states.get(OBSERVER).attributes["sources"]  # type: ignore[union-attr]
    wifi = next(v for k, v in sources.items() if "wifi" in k.casefold())
    assert wifi["median_delay"] == -5
    assert sources["Anna (earliest signal)"]["median_delay"] == -5
    assert sources["Anna (overall)"]["median_delay"] == 50


async def test_approach_counts_minutes_before_door(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    _person(hass, "not_home", "not_home")
    hass.states.async_set(DIRECTION, "away_from")
    options = {
        "homecoming_observe": True,
        "homecoming_persons": [PERSON],
        "homecoming_signals": {PERSON: [DIRECTION]},
    }
    await setup_entry(hass, make_entry(options))
    freezer.tick(timedelta(minutes=30))
    hass.states.async_set(DIRECTION, "towards")
    await hass.async_block_till_done()
    freezer.tick(timedelta(minutes=8))  # länger als das normale Fenster von 5 min
    set_sensor(hass, DOOR, "on")
    await hass.async_block_till_done()
    sources = hass.states.get(OBSERVER).attributes["sources"]  # type: ignore[union-attr]
    approach = next(v for k, v in sources.items() if "direction" in k.casefold())
    assert approach["with_door"] == 1
    assert approach["median_delay"] == -480


async def test_entry_time_door_to_disarm(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    options = _night(homecoming_observe=True, homecoming_persons=[PERSON])
    _person(hass, "home", "home")
    await setup_entry(hass, make_entry(options))
    await _service(hass, "alarm_control_panel", "alarm_arm_night", entity_id=PANEL)
    set_sensor(hass, DOOR, "on")
    await hass.async_block_till_done()
    assert _panel(hass) == AlarmControlPanelState.PENDING
    freezer.tick(timedelta(seconds=12))
    await _service(hass, "alarm_control_panel", "alarm_disarm", entity_id=PANEL)
    times = hass.states.get(OBSERVER).attributes["entry_times"]  # type: ignore[union-attr]
    (door,) = times.values()
    assert door["entries"] == 1
    assert door["in_time"] == 1
    assert door["max_seconds"] == 12
    assert door["recommended_entry_delay"] == 20


# --- Beobachtung Weggehen (ADR 0014) -------------------------------------------


async def test_departure_through_door_and_silent_pause(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    push = async_mock_service(hass, "notify", PHONE)
    _person(hass, "home", "home")
    hass.states.async_set(WIFI, "Heimnetz")
    options = {
        "homecoming_observe": True,
        "homecoming_persons": [PERSON],
        "homecoming_ssids": ["Heimnetz"],
        "homecoming_signals": {PERSON: [WIFI]},
    }
    await setup_entry(hass, make_entry(options))

    # Rausgehen: Tür auf, nach 90 s WLAN weg, nach 150 s auch der Router -> alle weg
    set_sensor(hass, DOOR, "on")
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=90))
    hass.states.async_set(WIFI, "<not connected>")
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=60))
    _person(hass, "not_home", "not_home")
    await hass.async_block_till_done()
    set_sensor(hass, DOOR, "off")

    # Zurück (mit Tür), dann eine Schweigepause ohne Tür: 40 min alles weg
    freezer.tick(timedelta(hours=2))
    set_sensor(hass, DOOR, "on")
    _person(hass, "home", "home")
    hass.states.async_set(WIFI, "Heimnetz")
    await hass.async_block_till_done()
    set_sensor(hass, DOOR, "off")
    freezer.tick(timedelta(hours=3))
    hass.states.async_set(WIFI, "<not connected>")
    _person(hass, "not_home", "not_home")
    await hass.async_block_till_done()
    freezer.tick(timedelta(minutes=40))
    hass.states.async_set(WIFI, "Heimnetz")
    await hass.async_block_till_done()

    assert push == []  # die Beobachtung schaltet und verschickt nichts
    attributes = hass.states.get(OBSERVER).attributes  # type: ignore[union-attr]
    earliest = attributes["departure"]["Anna (all signals)"]
    assert earliest["with_door"] == 1
    assert earliest["max_seconds"] == 150
    assert earliest["pauses"] == 1
    assert earliest["longest_pause_minutes"] == 40
    wifi = next(v for k, v in attributes["departure"].items() if "wifi" in k.casefold())
    assert wifi["max_seconds"] == 90
    assert attributes["departure_days"] < 1  # zählt erst ab Beginn der Messung "Weggehen"
    advice = attributes["leaving_advice"]["Anna"]
    assert advice["status"] == "few"  # erst ab 3× Rausgehen und 2 Tagen
    assert advice["wait_minutes"] == 4  # 150 s + 1 min Puffer, aufgerundet

    await _service(hass, "button", "press", entity_id=REPORT)
    markdown = _async_get_or_create_notifications(hass)["hauswacht_homecoming_report"]["message"]
    assert "**Leaving**" in markdown
    assert "| Anna (all signals) | 1 | 150 s | 150 s | 1 | 40 min |" in markdown
    assert "Anna: not enough data yet" in markdown


async def test_measurements_on_settings_page_and_reset(  # noqa: PLR0915
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    hass_ws_client: WebSocketGenerator,
) -> None:
    _person(hass, "home", "home")
    hass.states.async_set(WIFI, "Heimnetz")
    options = {
        "homecoming_observe": True,
        "homecoming_persons": [PERSON],
        "homecoming_ssids": ["Heimnetz"],
        "homecoming_signals": {PERSON: [WIFI]},
    }
    await setup_entry(hass, make_entry(options))
    client = await hass_ws_client(hass)

    # Rausgehen und wieder heimkommen (kurz, damit die Anmeldung gültig bleibt)
    set_sensor(hass, DOOR, "on")
    freezer.tick(timedelta(seconds=40))
    hass.states.async_set(WIFI, "<not connected>")
    _person(hass, "not_home", "not_home")
    await hass.async_block_till_done()
    set_sensor(hass, DOOR, "off")
    freezer.tick(timedelta(minutes=10))
    set_sensor(hass, DOOR, "on")
    _person(hass, "home", "home")
    hass.states.async_set(WIFI, "Heimnetz")
    await hass.async_block_till_done()

    async def measurements() -> dict[str, Any]:
        await client.send_json_auto_id({"type": "hauswacht/settings/get"})
        reply = await client.receive_json()
        assert reply["success"], reply
        result: dict[str, Any] = reply["result"]["system"]["homecoming"]["measurements"]
        return result

    data = await measurements()
    (anna,) = data["persons"]
    assert anna["name"] == "Anna"
    assert anna["arrivals"] == 1
    assert anna["arrivals_with_door"] == 1
    assert anna["left"] == 1
    assert anna["longest_left"] == 40
    assert anna["status"] == "few"
    assert data["doors"] == 2

    async def reset(what: str) -> None:
        await client.send_json_auto_id({"type": "hauswacht/measurements/reset", "what": what})
        reply = await client.receive_json()
        assert reply["success"], reply
        await hass.async_block_till_done()

    freezer.tick(timedelta(seconds=1))
    await reset("arrival")
    data = await measurements()
    assert data["persons"][0]["arrivals"] == 0
    assert data["persons"][0]["left"] == 1  # Weggehen bleibt
    assert data["doors"] == 0

    await reset("departure")
    data = await measurements()
    assert data["persons"][0]["left"] == 0
    assert "has not left yet" in data["persons"][0]["advice"]

    await reset("homecoming")
    data = await measurements()
    assert data["persons"][0]["arrivals"] == 0

    await reset("silence")
    await client.send_json_auto_id({"type": "hauswacht/measurements/reset", "what": "x"})
    assert not (await client.receive_json())["success"]

    # Nach dem Zurücksetzen wird sofort weiter gemessen
    set_sensor(hass, DOOR, "off")
    set_sensor(hass, DOOR, "on")
    freezer.tick(timedelta(seconds=30))
    hass.states.async_set(WIFI, "<not connected>")
    _person(hass, "not_home", "not_home")
    await hass.async_block_till_done()
    data = await measurements()
    assert data["persons"][0]["left"] == 1


async def test_direction_does_not_split_leaving(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Richtung zählt nur mit "angekommen"/"entfernt sich": "nähert sich" teilt nichts."""
    direction = "sensor.home_bewegung_von_anna"
    _person(hass, "home", "home")
    hass.states.async_set(WIFI, "Heimnetz")
    hass.states.async_set(direction, "arrived")
    options = {
        "homecoming_observe": True,
        "homecoming_persons": [PERSON],
        "homecoming_ssids": ["Heimnetz"],
        "homecoming_signals": {PERSON: [WIFI, direction]},
    }
    await setup_entry(hass, make_entry(options))

    set_sensor(hass, DOOR, "on")
    await hass.async_block_till_done()
    for seconds, entity, state in (
        (60, WIFI, "<not connected>"),
        (30, None, "not_home"),
        (30, direction, "away_from"),
        (80, direction, "towards"),
        (100, direction, "away_from"),
        (60, direction, "stationary"),
    ):
        freezer.tick(timedelta(seconds=seconds))
        if entity is None:
            _person(hass, state, state)
        else:
            hass.states.async_set(entity, state)
        await hass.async_block_till_done()
    freezer.tick(timedelta(minutes=20))
    set_sensor(hass, DOOR, "off")
    set_sensor(hass, DOOR, "on")
    _person(hass, "home", "home")
    hass.states.async_set(WIFI, "Heimnetz")
    await hass.async_block_till_done()

    attributes = hass.states.get(OBSERVER).attributes  # type: ignore[union-attr]
    everything = attributes["departure"]["Anna (all signals)"]
    assert everything["departures"] == 1
    assert everything["with_door"] == 1
    # Erst "entfernt sich" beendet "angekommen" – wie in der Automatik; "nähert sich" draußen
    # zählt nicht und teilt den Spaziergang nicht in zwei
    assert everything["max_seconds"] == 120
    assert everything["pauses"] == 0


async def test_earliest_signal_needs_a_real_homecoming(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Das frühestes Signal zählt wie die Automatik: "nähert sich" ist keine Heimkehr."""
    _person(hass, "not_home", "not_home")
    hass.states.async_set(DIRECTION, "away_from")
    options = {
        "homecoming_observe": True,
        "homecoming_persons": [PERSON],
        "homecoming_signals": {PERSON: [DIRECTION]},
    }
    await setup_entry(hass, make_entry(options))
    # Fahrt in der Umgebung: nähert sich, entfernt sich wieder – ohne heimzukommen
    for minutes, state in ((20, "towards"), (10, "away_from"), (10, "towards"), (5, "away_from")):
        freezer.tick(timedelta(minutes=minutes))
        hass.states.async_set(DIRECTION, state)
        await hass.async_block_till_done()
    # Echte Heimkehr: nähert sich, 8 min später Tür, dann meldet die Person zuhause
    freezer.tick(timedelta(minutes=10))
    hass.states.async_set(DIRECTION, "towards")
    await hass.async_block_till_done()
    freezer.tick(timedelta(minutes=8))
    set_sensor(hass, DOOR, "on")
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=30))
    _person(hass, "home", "home")
    await hass.async_block_till_done()

    sources = hass.states.get(OBSERVER).attributes["sources"]  # type: ignore[union-attr]
    earliest = sources["Anna (earliest signal)"]
    assert earliest["arrivals"] == 1
    assert earliest["with_door"] == 1
    assert earliest["median_delay"] == 30  # erst die Person zählt, nicht "nähert sich"
    assert sources["Anna (overall)"]["median_delay"] == 30


# --- Vorbereitung Ausgangserkennung (0.63.1) -----------------------------------


async def test_exit_check_measures_life_signs_and_switches_nothing(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Anna bleibt zuhause, die Tür geht auf: Ihr Router meldet sich nach 25 s wieder."""
    push = async_mock_service(hass, "notify", PHONE)
    _person(hass, "home", "home")
    options = _night(homecoming_observe=True, homecoming_persons=[PERSON], push_disarm=True)
    await setup_entry(hass, make_entry(options))

    freezer.tick(timedelta(seconds=30))
    hass.states.async_set(ROUTER, "home", {"friendly_name": "Router"})  # Lebenszeichen
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=40))
    set_sensor(hass, DOOR, "on")
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=25))
    hass.states.async_set(ROUTER, "home", {"friendly_name": "Router"})  # gleich: „gemeldet“
    await hass.async_block_till_done()
    set_sensor(hass, DOOR, "off")
    freezer.tick(timedelta(minutes=20))
    await hass.async_block_till_done()

    assert _panel(hass) == AlarmControlPanelState.DISARMED
    assert push == []
    client = await hass_ws_client(hass)  # erst jetzt: nach 20 min wäre die Anmeldung abgelaufen
    await client.send_json_auto_id({"type": "hauswacht/settings/get"})
    reply = await client.receive_json()
    assert reply["success"], reply
    (anna,) = reply["result"]["system"]["homecoming"]["measurements"]["persons"]
    exit_stats = anna["exit"]
    assert exit_stats["stayed"] == 1
    assert exit_stats["confirm_median"] == 25
    assert exit_stats["left"] == 0


async def test_ignore_sample_via_websocket(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """0.75: „nicht mitzählen“ schickt „sample“ – „id“ ist die Nummer der Nachricht selbst
    (vorher kam der Befehl nie an)."""
    entry = make_entry({"homecoming_observe": True, "homecoming_persons": [PERSON]})
    await setup_entry(hass, entry)
    observer = entry.runtime_data.homecoming
    observer.entry_started(DOOR, 30)
    observer.entry_finished(in_time=True)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "hauswacht/measurements/samples"})
    samples = (await client.receive_json())["result"]["samples"]["entries"]
    (sample,) = samples
    assert sample["ignored"] is False
    await client.send_json_auto_id(
        {"type": "hauswacht/measurements/ignore", "sample": sample["id"], "ignored": True}
    )
    reply = await client.receive_json()
    assert reply["success"], reply
    assert reply["result"]["samples"]["entries"][0]["ignored"] is True
    assert reply["result"]["entry"] == {}  # zählt nicht mehr mit
    await client.send_json_auto_id(
        {"type": "hauswacht/measurements/ignore", "sample": "entry|1|x", "ignored": True}
    )
    assert not (await client.receive_json())["success"]
