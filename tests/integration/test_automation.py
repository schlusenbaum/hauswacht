"""Integrationstests: Automatik pro Profil (Uhrzeit, Anwesenheit)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.alarm_control_panel import AlarmControlPanelState
from homeassistant.const import EVENT_HOMEASSISTANT_FINAL_WRITE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    async_capture_events,
    async_fire_time_changed,
)

from custom_components.hauswacht.const import EVENT_HAUSWACHT

from .conftest import (
    DOOR,
    PANEL,
    TEST_MODE,
    WINDOW,
    make_entry,
    panel_state,
    set_sensor,
    setup_entry,
)

A = "person.a"
B = "person.b"


async def _service(hass: HomeAssistant, domain: str, service: str, **data: Any) -> None:
    await hass.services.async_call(domain, service, data, blocking=True)
    await hass.async_block_till_done()


async def _at(hass: HomeAssistant, hour: int, minute: int, days: int = 1) -> None:
    """Simuliert die Uhrzeit an einem künftigen Tag (geplante Zeitpunkte liegen in der Zukunft)."""
    moment = (dt_util.now() + timedelta(days=days)).replace(
        hour=hour, minute=minute, second=0, microsecond=0
    )
    async_fire_time_changed(hass, moment)
    await hass.async_block_till_done()


def _next(after: Any, hour: int, minute: int) -> Any:
    """Nächstes Vorkommen einer Uhrzeit nach ``after`` (unabhängig von der Tageszeit des Tests)."""
    moment = after.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return moment if moment > after else moment + timedelta(days=1)


async def _fire(hass: HomeAssistant, moment: Any) -> None:
    async_fire_time_changed(hass, moment)
    await hass.async_block_till_done()


async def _later(hass: HomeAssistant, minutes: int) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=minutes))
    await hass.async_block_till_done()


# Ortung weit weg vom Zuhause – „weg“ braucht seit 0.61 einen Beleg (ADR 0015)
FAR = {"latitude": 0.0, "longitude": 0.0, "gps_accuracy": 10}


async def _person(hass: HomeAssistant, entity_id: str, state: str) -> None:
    hass.states.async_set(entity_id, state, FAR if state not in ("home", "unknown") else {})
    await hass.async_block_till_done()


async def _setup(hass: HomeAssistant, extra: dict[str, Any] | None = None, **auto: Any) -> None:
    hass.states.async_set(A, "home")
    hass.states.async_set(B, "home")
    await setup_entry(
        hass, make_entry({"profiles": {"away": {**auto, "exit_delay": 0}}, **(extra or {})})
    )


# --- Uhrzeit ----------------------------------------------------------------


async def test_arm_and_disarm_by_time(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    # Fester Start um 12:00: Läuft der Test vor 06:30, lägen sonst beide geplanten Zeitpunkte
    # im ersten Schritt, und das Ergebnis hinge wieder von der Tageszeit des Testlaufs ab.
    freezer.move_to(dt_util.now().replace(hour=12, minute=0, second=0, microsecond=0))
    await _setup(hass, auto_arm_time="23:00:00", auto_disarm_time="06:30:00")
    # Die Uhr wirklich vorstellen und dabei nie über einen geplanten Zeitpunkt springen: Sonst
    # feuern Scharf und Unscharf im selben Schritt, und das Ergebnis hängt von der Tageszeit des
    # Testlaufs ab. Ein 06:30 vor dem ersten 23:00 ist harmlos (unscharf bleibt unscharf).
    arm_at = _next(dt_util.now(), 23, 0)
    freezer.move_to(arm_at)
    await _fire(hass, arm_at)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY
    disarm_at = _next(arm_at, 6, 30)
    freezer.move_to(disarm_at)
    await _fire(hass, disarm_at)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED
    again = _next(disarm_at, 23, 0)
    freezer.move_to(again)
    await _fire(hass, again)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY


async def test_time_on_other_weekday_does_nothing(hass: HomeAssistant) -> None:
    today = dt_util.now().weekday()
    other = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"][(today + 1) % 7]
    await _setup(hass, auto_arm_time="23:00:00", auto_weekdays=[other])
    await _at(hass, 23, 0)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED


async def test_automatic_arming_never_overrides_other_profile(hass: HomeAssistant) -> None:
    await _setup(hass, auto_arm_time="23:00:00")
    await _service(hass, "alarm_control_panel", "alarm_arm_night", entity_id=PANEL)
    await _at(hass, 23, 0)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_NIGHT


async def test_disarm_time_does_not_end_running_alarm(hass: HomeAssistant) -> None:
    await _setup(hass, auto_disarm_time="06:30:00")
    await _service(hass, "alarm_control_panel", "alarm_arm_away", entity_id=PANEL)
    set_sensor(hass, WINDOW, "on")
    await hass.async_block_till_done()
    await _at(hass, 6, 30, days=2)
    assert panel_state(hass) == AlarmControlPanelState.TRIGGERED


async def test_automatic_arming_fails_with_open_window(hass: HomeAssistant) -> None:
    await _setup(hass, auto_arm_time="23:00:00")
    events = async_capture_events(hass, EVENT_HAUSWACHT)
    set_sensor(hass, WINDOW, "on")
    await hass.async_block_till_done()
    await _at(hass, 23, 0)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED
    assert [e for e in events if e.data["type"] == "AutoArmFailed"]


# --- Anwesenheit ------------------------------------------------------------


async def test_arm_when_all_away_at_once(hass: HomeAssistant) -> None:
    """Bestätigungsfenster (ADR 0022): bestätigt weg -> sofort scharf, ohne Wartezeit."""
    await _setup(hass, auto_away_persons=[A, B], auto_away_delay=15)
    events = async_capture_events(hass, EVENT_HAUSWACHT)
    await _person(hass, A, "not_home")
    assert panel_state(hass) == AlarmControlPanelState.DISARMED
    await _person(hass, B, "Arbeit")
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY
    assert [e for e in events if e.data["type"] == "AutoArmConfirmed"]


async def test_return_cancels_window(hass: HomeAssistant) -> None:
    """B ist „nicht zuhause“, aber ohne Beleg (Fenster offen) und kommt zurück: abgebrochen."""
    await _setup(hass, auto_away_persons=[A, B], auto_away_delay=15)
    events = async_capture_events(hass, EVENT_HAUSWACHT)
    await _person(hass, A, "not_home")
    hass.states.async_set(B, "not_home")  # ohne Koordinaten: erstes „weg“, Beleg fehlt
    await hass.async_block_till_done()
    assert [e for e in events if e.data["type"] == "AutoArmScheduled"]
    await _person(hass, B, "home")  # doch noch da
    assert [e for e in events if e.data["type"] == "AutoArmCancelled"]
    await _later(hass, 20)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED


async def test_window_expires_without_confirmation(hass: HomeAssistant) -> None:
    """Kommt die Bestätigung erst nach dem Fenster, wird nicht scharf – mit Meldung."""
    await _setup(hass, auto_away_persons=[A], auto_away_delay=1)
    events = async_capture_events(hass, EVENT_HAUSWACHT)
    hass.states.async_set(A, "not_home")  # ohne Koordinaten: kein Beleg
    await hass.async_block_till_done()
    await _later(hass, 2)
    assert [e for e in events if e.data["type"] == "AutoArmExpired"]
    await _person(hass, A, "not_home")  # jetzt mit Ortung – aber zu spät
    assert panel_state(hass) == AlarmControlPanelState.DISARMED


# --- 0.61: „weg“ nur mit Beleg (ADR 0015) -------------------------------------


async def test_away_without_location_never_arms(hass: HomeAssistant) -> None:
    """Nur „nicht zuhause“ ohne Koordinaten (Router, WLAN): kein Beleg, nie weg."""
    await _setup(hass, auto_away_persons=[A], auto_away_delay=1)
    events = async_capture_events(hass, EVENT_HAUSWACHT)
    hass.states.async_set(A, "not_home")
    await hass.async_block_till_done()
    await _later(hass, 5)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED
    assert not [e for e in events if e.data["type"] == "AutoArmConfirmed"]


async def test_gps_jump_in_house_needs_door(hass: HomeAssistant) -> None:
    """Ungenaue Ortung kurz neben dem Haus zählt nur nach einer Türöffnung."""
    near = {
        "latitude": hass.config.latitude + 0.002,  # gut 200 m daneben
        "longitude": hass.config.longitude,
        "gps_accuracy": 300,
    }
    await _setup(hass, auto_away_persons=[A], auto_away_delay=1)
    hass.states.async_set(A, "not_home", near)
    await hass.async_block_till_done()
    await _later(hass, 5)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED  # GPS-Sprung im Haus
    hass.states.async_set(A, "home")
    await hass.async_block_till_done()
    set_sensor(hass, DOOR, "on")
    await hass.async_block_till_done()
    set_sensor(hass, DOOR, "off")
    hass.states.async_set(A, "not_home", near)  # nach der Tür geortet
    await hass.async_block_till_done()
    await _later(hass, 2)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY


async def test_weak_proof_door_then_wifi_gone(hass: HomeAssistant) -> None:
    """„Tür + Signal“ (unsicher): ohne Ortung weg, wenn das WLAN nach der Tür wegfällt."""
    hass.states.async_set(SIGNAL, "on")
    weak = {"homecoming_signals": {A: [SIGNAL]}, "away_proof_weak": [A]}
    await _setup(hass, weak, auto_away_persons=[A], auto_away_delay=1)
    hass.states.async_set(A, "not_home")  # Person ohne Koordinaten (z. B. Router)
    hass.states.async_set(SIGNAL, "off")  # WLAN fällt ohne Tür weg: schlafendes Handy
    await hass.async_block_till_done()
    await _later(hass, 3)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED
    hass.states.async_set(SIGNAL, "on")
    await hass.async_block_till_done()
    set_sensor(hass, DOOR, "on")
    await hass.async_block_till_done()
    set_sensor(hass, DOOR, "off")
    hass.states.async_set(SIGNAL, "off")  # nach der Tür
    await hass.async_block_till_done()
    await _later(hass, 3)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY


async def test_one_signal_after_door_arms_while_person_entity_still_home(
    hass: HomeAssistant,
) -> None:
    """„eines reicht (nach Tür)“ (ADR 0021): WLAN weg nach der Tür reicht, obwohl die
    Personen-Entität noch „home“ sagt; ohne Tür reicht es nie."""
    hass.states.async_set(SIGNAL, "on")
    rules = {"homecoming_signals": {A: [SIGNAL]}, "presence_leave_mode": {A: "one"}}
    await _setup(hass, rules, auto_away_persons=[A], auto_away_delay=1)
    hass.states.async_set(SIGNAL, "off")  # ohne Tür: schlafendes Handy
    await hass.async_block_till_done()
    await _later(hass, 3)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED
    hass.states.async_set(SIGNAL, "on")
    await hass.async_block_till_done()
    set_sensor(hass, DOOR, "on")
    await hass.async_block_till_done()
    set_sensor(hass, DOOR, "off")
    hass.states.async_set(SIGNAL, "off")  # nach der Tür; person.* sagt weiter „home“
    await hass.async_block_till_done()
    await _later(hass, 3)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY


async def test_one_signal_arms_at_once(hass: HomeAssistant) -> None:
    """„eines reicht (nach Tür)“: Tür, dann WLAN weg – seit 0.67 sofort scharf (ADR 0022)."""
    hass.states.async_set(SIGNAL, "on")
    rules = {"homecoming_signals": {A: [SIGNAL]}, "presence_leave_mode": {A: "one"}}
    await _setup(hass, rules, auto_away_persons=[A], auto_away_delay=5)
    set_sensor(hass, DOOR, "on")
    await hass.async_block_till_done()
    set_sensor(hass, DOOR, "off")
    hass.states.async_set(SIGNAL, "off")
    await hass.async_block_till_done()
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY


async def test_person_trigger_replaces_signals(hass: HomeAssistant) -> None:
    """Eigener Auslöser je Person: er allein entscheidet – person.a sagt weiter „home“."""
    hass.states.async_set("input_boolean.a_weg", "off")
    trigger = {"presence_trigger": {A: {"entity": "input_boolean.a_weg", "away": "on"}}}
    await _setup(hass, trigger, auto_away_persons=[A], auto_away_delay=1)
    hass.states.async_set("input_boolean.a_weg", "on")
    await hass.async_block_till_done()
    await _later(hass, 3)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY
    hass.states.async_set("input_boolean.a_weg", "unavailable")  # unbekannt: nie weg …
    await hass.async_block_till_done()
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY  # … aber schaltet nichts zurück


async def test_simple_accuracy_counts_gps_jump(hass: HomeAssistant) -> None:
    near = {
        "latitude": hass.config.latitude + 0.002,
        "longitude": hass.config.longitude,
        "gps_accuracy": 300,
    }
    await _setup(hass, {"away_proof_accuracy": "simple"}, auto_away_persons=[A], auto_away_delay=1)
    hass.states.async_set(A, "not_home", near)
    await hass.async_block_till_done()
    await _later(hass, 2)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY


async def test_unknown_person_is_not_away(hass: HomeAssistant) -> None:
    await _setup(hass, auto_away_persons=[A, B], auto_away_delay=1)
    await _person(hass, A, "not_home")
    await _person(hass, B, "unknown")
    await _later(hass, 5)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED


async def test_disarm_on_arrival_only_if_armed_automatically(hass: HomeAssistant) -> None:
    await _setup(hass, auto_away_persons=[A, B], auto_away_delay=1, auto_disarm_on_arrival=True)
    await _person(hass, A, "not_home")
    await _person(hass, B, "not_home")
    await _later(hass, 2)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY
    await _person(hass, A, "home")
    assert panel_state(hass) == AlarmControlPanelState.DISARMED


async def test_arrival_does_not_disarm_manual_arming(hass: HomeAssistant) -> None:
    await _setup(hass, auto_away_persons=[A, B], auto_disarm_on_arrival=True)
    await _service(hass, "alarm_control_panel", "alarm_arm_away", entity_id=PANEL)
    await _person(hass, A, "not_home")
    await _person(hass, B, "not_home")
    await _person(hass, A, "home")
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY


# --- Optionen ---------------------------------------------------------------


# --- 0.42: Unscharf mit Türbeleg ----------------------------------------------

SIGNAL = "binary_sensor.a_wlan"


async def _door(hass: HomeAssistant) -> None:
    """Haustür auf (und wieder zu); die Prüfung läuft nach der Reaktion der Anlage."""
    set_sensor(hass, DOOR, "on")
    await hass.async_block_till_done()
    await hass.async_block_till_done()
    set_sensor(hass, DOOR, "off")
    await hass.async_block_till_done()


async def _armed_and_away(hass: HomeAssistant, **auto: Any) -> None:
    """Von Hand scharf, dann gehen beide (seit 0.67 würde „alle weg“ sonst sofort selbst scharf
    schalten, ADR 0022)."""
    await _setup(hass, auto_away_persons=[A, B], auto_arrival_mode="door", **auto)
    await _service(hass, "alarm_control_panel", "alarm_arm_away", entity_id=PANEL)
    await _person(hass, A, "not_home")
    await _person(hass, B, "not_home")
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY


async def test_door_proof_disarms_during_entry_delay(hass: HomeAssistant) -> None:
    """Tür zuerst, Ortung 20 s später: noch in der Eingangsverzögerung unscharf."""
    await _armed_and_away(hass)
    events = async_capture_events(hass, EVENT_HAUSWACHT)
    await _door(hass)
    assert panel_state(hass) == AlarmControlPanelState.PENDING
    await _person(hass, A, "home")
    assert panel_state(hass) == AlarmControlPanelState.DISARMED
    disarmed = [e for e in events if e.data["type"] == "AutoDisarmed"]
    assert disarmed[0].data["reason"] == "Rückkehr mit Türbeleg"


DIRECTION = "sensor.nahe_a_direction_of_travel"


async def _seconds(hass: HomeAssistant, seconds: int) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
    await hass.async_block_till_done()


DISTANCE = "sensor.a_abstand"


async def _approach_setup(hass: HomeAssistant, km: str = "0.3") -> list[Any]:
    hass.states.async_set(DIRECTION, "stationary")
    hass.states.async_set(DISTANCE, km, {"unit_of_measurement": "km"})
    back = {"mode": "door", "persons": [A], "window": 5, "approach_delay": 90}
    await _setup(
        hass,
        {"homecoming_signals": {A: [DIRECTION]}, "presence_distance": {A: DISTANCE}},
        entry_delay=30,
        **{"return": back},
    )
    events = async_capture_events(hass, EVENT_HAUSWACHT)
    await _service(hass, "alarm_control_panel", "alarm_arm_away", entity_id=PANEL)
    return events


async def test_approach_extends_entry_delay(hass: HomeAssistant) -> None:
    """ADR 0015: „nähert sich“ vorher → 90 s statt 30 s Eingangsverzögerung."""
    events = await _approach_setup(hass)
    hass.states.async_set(DIRECTION, "towards")
    await hass.async_block_till_done()
    await _door(hass)
    assert panel_state(hass) == AlarmControlPanelState.PENDING
    extended = [e for e in events if e.data["type"] == "EntryDelayExtended"]
    assert extended[0].data["seconds"] == 90
    assert extended[0].data["persons"] == [A]
    await _seconds(hass, 45)
    assert panel_state(hass) == AlarmControlPanelState.PENDING  # normal wäre schon Alarm
    await _seconds(hass, 95)
    assert panel_state(hass) == AlarmControlPanelState.TRIGGERED


async def test_far_away_approach_does_not_extend(hass: HomeAssistant) -> None:
    """ADR 0028: 500 km weg und „nähert sich“ – zählt nicht (Höchstentfernung 2 km)."""
    events = await _approach_setup(hass, km="500")
    hass.states.async_set(DIRECTION, "towards")
    await hass.async_block_till_done()
    await _door(hass)
    await _seconds(hass, 35)
    assert panel_state(hass) == AlarmControlPanelState.TRIGGERED
    assert not [e for e in events if e.data["type"] == "EntryDelayExtended"]


async def test_approach_without_distance_does_not_extend(hass: HomeAssistant) -> None:
    """ADR 0028: ohne bekannte Entfernung zählt eine Annäherung nie – auch kein Rückgriff,
    wenn der eigene Sensor nichts liefert (er gilt allein)."""
    events = await _approach_setup(hass, km="unknown")
    # Ortung wäre da (direkt zuhause) – zählt trotzdem nicht, der eigene Sensor gilt allein
    hass.states.async_set("zone.home", "0", {"latitude": 50.0, "longitude": 8.0})
    hass.states.async_set(A, "home", {"latitude": 50.0, "longitude": 8.0})
    await hass.async_block_till_done()
    hass.states.async_set(DIRECTION, "towards")
    await hass.async_block_till_done()
    await _door(hass)
    await _seconds(hass, 35)
    assert panel_state(hass) == AlarmControlPanelState.TRIGGERED
    assert not [e for e in events if e.data["type"] == "EntryDelayExtended"]


async def test_proximity_distance_found_automatically(hass: HomeAssistant) -> None:
    """ADR 0028: Der Entfernungs-Sensor der Integration „Nähe“ gehört zum Richtungssensor."""
    from homeassistant.helpers import entity_registry as er  # noqa: PLC0415

    registry = er.async_get(hass)
    direction = registry.async_get_or_create(
        "sensor",
        "proximity",
        "eintrag_tracker_dir_of_travel",
        suggested_object_id="home_richtung_a",
    ).entity_id
    dist = registry.async_get_or_create(
        "sensor", "proximity", "eintrag_tracker_dist_to_zone", suggested_object_id="home_abstand_a"
    ).entity_id
    hass.states.async_set(direction, "stationary")
    hass.states.async_set(dist, "1.2", {"unit_of_measurement": "km"})
    back = {"mode": "door", "persons": [A], "window": 5, "approach_delay": 90}
    await _setup(hass, {"homecoming_signals": {A: [direction]}}, entry_delay=30, **{"return": back})
    events = async_capture_events(hass, EVENT_HAUSWACHT)
    await _service(hass, "alarm_control_panel", "alarm_arm_away", entity_id=PANEL)
    hass.states.async_set(direction, "towards")
    await hass.async_block_till_done()
    await _door(hass)
    extended = [e for e in events if e.data["type"] == "EntryDelayExtended"]
    assert extended
    assert extended[0].data["seconds"] == 90
    await _seconds(hass, 95)


async def test_no_approach_keeps_normal_entry_delay(hass: HomeAssistant) -> None:
    events = await _approach_setup(hass)
    await _door(hass)
    await _seconds(hass, 35)
    assert panel_state(hass) == AlarmControlPanelState.TRIGGERED
    assert not [e for e in events if e.data["type"] == "EntryDelayExtended"]


async def test_door_proof_arrival_first_then_door(hass: HomeAssistant) -> None:
    """Ortung vor der Tür (manuell scharf geschaltet): unscharf, sobald die Tür aufgeht."""
    await _armed_and_away(hass)
    await _person(hass, A, "home")
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY  # ohne Tür passiert nichts
    await _later(hass, 3)
    await _door(hass)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED


async def test_phantom_arrival_without_door_does_nothing(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await _armed_and_away(hass)
    await _person(hass, A, "home")
    freezer.tick(timedelta(minutes=10))
    await _later(hass, 0)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY
    # Eine Tür weit außerhalb des Zeitfensters zählt nicht als Beleg
    await _door(hass)
    assert panel_state(hass) == AlarmControlPanelState.PENDING


async def test_door_without_arrival_still_alarms(hass: HomeAssistant) -> None:
    await _armed_and_away(hass)
    await _door(hass)
    assert panel_state(hass) == AlarmControlPanelState.PENDING
    await _later(hass, 2)
    assert panel_state(hass) == AlarmControlPanelState.TRIGGERED


async def test_door_proof_never_ends_running_alarm(hass: HomeAssistant) -> None:
    await _armed_and_away(hass)
    await _door(hass)
    await _later(hass, 2)
    assert panel_state(hass) == AlarmControlPanelState.TRIGGERED
    await _person(hass, A, "home")
    assert panel_state(hass) == AlarmControlPanelState.TRIGGERED


async def test_door_proof_needs_known_absence(hass: HomeAssistant) -> None:
    """Wer die ganze Zeit zuhause war, "kommt nicht heim" – die Tür allein schaltet nichts."""
    await _setup(hass, auto_away_persons=[A, B], auto_arrival_mode="door")
    await _person(hass, B, "not_home")
    await _service(hass, "alarm_control_panel", "alarm_arm_away", entity_id=PANEL)
    await _door(hass)
    await _person(hass, A, "home")  # unverändert zuhause
    assert panel_state(hass) == AlarmControlPanelState.PENDING


async def test_signal_keeps_person_home(hass: HomeAssistant) -> None:
    """Zusätzliches Signal meldet zuhause: nicht "alle weg", also nicht scharf."""
    hass.states.async_set(SIGNAL, "on")
    await _setup(
        hass,
        {"homecoming_signals": {A: [SIGNAL]}},
        auto_away_persons=[A, B],
        auto_away_delay=15,  # Fenster ab dem ersten „weg“ (ADR 0022)
    )
    await _person(hass, A, "not_home")
    await _person(hass, B, "not_home")
    await _later(hass, 3)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED
    await _person(hass, SIGNAL, "off")
    await _later(hass, 3)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY


async def test_unavailable_signal_is_not_away(hass: HomeAssistant) -> None:
    hass.states.async_set(SIGNAL, "unavailable")
    await _setup(
        hass,
        {"homecoming_signals": {A: [SIGNAL]}},
        auto_away_persons=[A, B],
        auto_away_delay=1,
    )
    await _person(hass, A, "not_home")
    await _person(hass, B, "not_home")
    await _later(hass, 3)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED


async def test_earliest_signal_counts_as_arrival(hass: HomeAssistant) -> None:
    """Das WLAN meldet zuhause, bevor die Person umschaltet: Das genügt als Rückkehr."""
    hass.states.async_set(SIGNAL, "off")
    await _setup(
        hass,
        {"homecoming_signals": {A: [SIGNAL]}},
        auto_away_persons=[A, B],
        auto_arrival_mode="door",
    )
    await _service(hass, "alarm_control_panel", "alarm_arm_away", entity_id=PANEL)
    await _person(hass, A, "not_home")
    await _person(hass, B, "not_home")
    await _door(hass)
    await _person(hass, SIGNAL, "on")
    assert panel_state(hass) == AlarmControlPanelState.DISARMED


async def test_old_settings_are_migrated_to_return(hass: HomeAssistant) -> None:
    """Update auf 0.61: „Unscharf bei Rückkehr“ wird zu „Bei Rückkehr“ (Version 5.2)."""
    entry = make_entry(
        {
            "profiles": {
                "away": {
                    "auto_away_persons": [A],
                    "auto_arrival_mode": "door",
                    "auto_arrival_window": 4,
                }
            }
        }
    )
    await setup_entry(hass, entry)
    assert entry.minor_version == 2
    away = entry.options["profiles"]["away"]
    assert away["return"] == {
        "mode": "door",
        "persons": [A],
        "window": 4,
        "approach_delay": 0,
        "approach_valid": 15,
        "approach_max": 2000,
        "min_away": 5,
    }
    assert away["auto_arrival_mode"] == "door"  # bleibt für ältere Versionen stehen
    from homeassistant.components.persistent_notification import (  # noqa: PLC0415
        _async_get_or_create_notifications,
    )

    notes = _async_get_or_create_notifications(hass)
    assert not any(key.startswith("hauswacht_return_") for key in notes)


# --- Gastmodus ----------------------------------------------------------------


async def test_guest_mode_blocks_automatic_arming(hass: HomeAssistant) -> None:
    await _setup(hass, auto_away_persons=[A, B], auto_away_delay=5)
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": "switch.hauswacht_guest_mode"}, blocking=True
    )
    state = hass.states.get("switch.hauswacht_guest_mode")
    assert state is not None
    assert state.state == "on"
    panel = hass.states.get(PANEL)
    assert panel is not None
    assert panel.attributes["guest_mode"] is True
    assert panel.attributes["guest_until"] is None  # bis zum Ausschalten
    await _person(hass, A, "not_home")
    await _person(hass, B, "not_home")
    await _later(hass, 6)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED
    # von Hand geht weiterhin
    await hass.services.async_call(
        "hauswacht", "arm", {"entity_id": PANEL, "profile": "away"}, blocking=True
    )
    assert panel_state(hass) != AlarmControlPanelState.DISARMED


async def test_guest_mode_until_ends_by_itself(hass: HomeAssistant) -> None:
    await _setup(hass, auto_away_persons=[A, B], auto_away_delay=5)
    until = dt_util.now() + timedelta(hours=1)
    await hass.services.async_call(
        "hauswacht", "guest_mode", {"entity_id": PANEL, "until": until}, blocking=True
    )
    panel = hass.states.get(PANEL)
    assert panel is not None
    assert panel.attributes["guest_mode"] is True
    assert panel.attributes["guest_until"] is not None
    await _later(hass, 61)
    panel = hass.states.get(PANEL)
    assert panel is not None
    assert panel.attributes["guest_mode"] is False
    # danach greift die Automatik wieder
    await _person(hass, A, "not_home")
    await _person(hass, B, "not_home")
    await _later(hass, 6)
    assert panel_state(hass) != AlarmControlPanelState.DISARMED


async def test_guest_mode_from_alarm_card(hass: HomeAssistant, hass_ws_client: Any) -> None:
    await _setup(hass)
    client = await hass_ws_client(hass)
    until = (dt_util.utcnow() + timedelta(hours=4)).isoformat()
    await client.send_json({"id": 1, "type": "hauswacht/alarm/guest", "on": True, "until": until})
    result = await client.receive_json()
    assert result["result"]["ok"] is True
    panel = hass.states.get(PANEL)
    assert panel is not None
    assert panel.attributes["guest_mode"] is True
    await client.send_json({"id": 2, "type": "hauswacht/alarm/guest", "on": False})
    result = await client.receive_json()
    assert result["result"]["ok"] is True
    panel = hass.states.get(PANEL)
    assert panel is not None
    assert panel.attributes["guest_mode"] is False


# --- Zeitplan-Helfer -----------------------------------------------------------

SCHEDULE = "schedule.nacht"


async def _schedule(hass: HomeAssistant, state: str, next_in: float | None = None) -> None:
    attrs = {}
    if next_in is not None:
        attrs["next_event"] = (dt_util.now() + timedelta(seconds=next_in)).isoformat()
    hass.states.async_set(SCHEDULE, state, attrs)
    await hass.async_block_till_done()


async def test_schedule_arms_and_disarms(hass: HomeAssistant) -> None:
    hass.states.async_set(SCHEDULE, "off")
    await _setup(hass, auto_schedule=SCHEDULE)
    events = async_capture_events(hass, EVENT_HAUSWACHT)
    await _schedule(hass, "on", next_in=3600)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY
    assert any(e.data["type"] == "AutoArmed" and e.data["reason"] == "Zeitplan" for e in events)
    await _schedule(hass, "off", next_in=3600)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED


async def test_schedule_gap_at_midnight_is_continuous(hass: HomeAssistant) -> None:
    hass.states.async_set(SCHEDULE, "off")
    await _setup(hass, auto_schedule=SCHEDULE)
    await _schedule(hass, "on", next_in=3600)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY
    # Block bis 24:00, nächster ab 0:00: kurz "aus" -> bleibt scharf
    await _schedule(hass, "off", next_in=1)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY


async def test_schedule_after_restart_does_not_arm(hass: HomeAssistant) -> None:
    hass.states.async_set(SCHEDULE, "unavailable")
    await _setup(hass, auto_schedule=SCHEDULE)
    await _schedule(hass, "on")
    assert panel_state(hass) == AlarmControlPanelState.DISARMED


async def test_schedule_respects_guest_mode(hass: HomeAssistant) -> None:
    hass.states.async_set(SCHEDULE, "off")
    await _setup(hass, auto_schedule=SCHEDULE)
    await _service(hass, "hauswacht", "guest_mode", entity_id=PANEL, **{"on": True})
    await _schedule(hass, "on")
    assert panel_state(hass) == AlarmControlPanelState.DISARMED


async def test_schedule_end_leaves_other_profile_armed(hass: HomeAssistant) -> None:
    hass.states.async_set(SCHEDULE, "on")
    await _setup(hass, auto_schedule=SCHEDULE)
    await _service(hass, "alarm_control_panel", "alarm_arm_night", entity_id=PANEL)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_NIGHT
    await _schedule(hass, "off")
    assert panel_state(hass) == AlarmControlPanelState.ARMED_NIGHT


async def test_direction_towards_is_no_arrival(hass: HomeAssistant) -> None:
    """Richtung "nähert sich" macht niemanden zuhause – keine Rückkehr, kein Unscharf."""
    direction = "sensor.home_bewegung_von_a"
    hass.states.async_set(direction, "away_from")
    await _setup(
        hass,
        {"homecoming_signals": {A: [direction]}},
        auto_away_persons=[A, B],
        auto_away_delay=1,
        auto_disarm_on_arrival=True,
    )
    await _person(hass, A, "not_home")
    await _person(hass, B, "not_home")
    await _later(hass, 2)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY
    # Fahrt in der Umgebung Richtung Zuhause: bleibt scharf
    await _person(hass, direction, "towards")
    await _later(hass, 1)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY
    # Angekommen in der Zone: das ist ein Beleg
    await _person(hass, direction, "arrived")
    assert panel_state(hass) == AlarmControlPanelState.DISARMED


async def test_direction_stationary_does_not_block_all_away(hass: HomeAssistant) -> None:
    """Richtung "steht" (z. B. im Büro) hält "alle weg" nicht auf."""
    direction = "sensor.home_bewegung_von_a"
    hass.states.async_set(direction, "stationary")
    await _setup(
        hass, {"homecoming_signals": {A: [direction]}}, auto_away_persons=[A, B], auto_away_delay=1
    )
    await _person(hass, A, "not_home")
    await _person(hass, B, "not_home")
    await _later(hass, 3)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY


# --- 0.63: Anwesenheit in der Testkarte (ADR 0016) ----------------------------


async def _sim_presence(hass: HomeAssistant, person: str, state: str) -> None:
    await _service(
        hass, "hauswacht", "simulate_presence", entity_id=PANEL, person=person, state=state
    )


def _presence(hass: HomeAssistant) -> dict[str, Any]:
    sim = next(s for s in hass.states.async_all("sensor") if "presence" in s.attributes)
    return sim.attributes["presence"]


async def _test_mode(hass: HomeAssistant, on: bool = True) -> None:
    await _service(hass, "switch", "turn_on" if on else "turn_off", entity_id=TEST_MODE)


async def test_presence_status_shows_reason(hass: HomeAssistant) -> None:
    await _setup(hass, auto_away_persons=[A, B], auto_away_delay=15)
    hass.states.async_set(A, "not_home")  # ohne Ortung: kein Beleg
    await hass.async_block_till_done()
    status = _presence(hass)
    assert status["persons"][A]["reason"]["kind"] == "no_proof"
    assert status["persons"][B]["state"] == "home"
    assert status["test_mode"] is False


async def test_simulate_presence_requires_test_mode(hass: HomeAssistant) -> None:
    await _setup(hass, auto_away_persons=[A, B], auto_away_delay=15)
    with pytest.raises(ServiceValidationError):
        await _sim_presence(hass, A, "away")


async def test_simulate_unknown_person_rejected(hass: HomeAssistant) -> None:
    await _setup(hass, auto_away_persons=[A, B], auto_away_delay=15)
    await _test_mode(hass)
    with pytest.raises(ServiceValidationError):
        await _sim_presence(hass, "person.fremd", "away")


async def test_simulated_away_arms_at_once(hass: HomeAssistant) -> None:
    """Simuliert weg (mit Beleg): sofort scharf, sobald beide weg sind (ADR 0022)."""
    await _setup(hass, auto_away_persons=[A, B], auto_away_delay=15)
    await _test_mode(hass)
    events = async_capture_events(hass, EVENT_HAUSWACHT)
    await _sim_presence(hass, A, "away")
    assert hass.states.get(A).state == "home"  # Person in Home Assistant unverändert
    status = _presence(hass)
    assert status["persons"][A]["reason"]["kind"] == "simulated"
    assert panel_state(hass) == AlarmControlPanelState.DISARMED
    await _sim_presence(hass, B, "away")
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY
    assert [e for e in events if e.data["type"] == "PresenceSimulated"]


async def test_simulated_away_without_proof_never_arms(hass: HomeAssistant) -> None:
    await _setup(hass, auto_away_persons=[A, B], auto_away_delay=1)
    await _test_mode(hass)
    await _sim_presence(hass, A, "away_no_proof")
    await _sim_presence(hass, B, "away_no_proof")
    await _later(hass, 5)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED
    assert len(_presence(hass)["profiles"][0]["waiting"]) == 2


async def test_test_mode_off_resets_presence(hass: HomeAssistant) -> None:
    await _setup(hass, auto_away_persons=[A, B], auto_away_delay=15)
    await _test_mode(hass)
    await _sim_presence(hass, A, "away")
    await _sim_presence(hass, B, "away_no_proof")  # B: erstes „weg“, Beleg fehlt – Fenster offen
    assert _presence(hass)["profiles"][0]["due"]
    await _test_mode(hass, on=False)
    status = _presence(hass)
    assert status["persons"][A]["state"] == "home"
    assert not status["profiles"][0]["due"]
    await _later(hass, 20)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED


async def test_simulated_return_disarms(hass: HomeAssistant) -> None:
    await _setup(hass, auto_away_persons=[A, B], auto_away_delay=15, auto_disarm_on_arrival=True)
    await _test_mode(hass)
    await _sim_presence(hass, A, "away")
    await _sim_presence(hass, B, "away")
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY
    await _sim_presence(hass, A, "home")
    assert panel_state(hass) == AlarmControlPanelState.DISARMED


async def test_simulated_home_after_approaching_ends_approach(hass: HomeAssistant) -> None:
    """0.63.0b2: erst „Nähert sich“, dann „Zuhause“ – Anzeige zeigt zuhause ohne „nähert sich“."""
    await _setup(hass, auto_away_persons=[A, B], auto_away_delay=15)
    await _test_mode(hass)
    await _sim_presence(hass, A, "approaching")
    row = _presence(hass)["persons"][A]
    assert row["state"] == "away"
    assert row["approach_at"]
    await _sim_presence(hass, A, "home")
    row = _presence(hass)["persons"][A]
    assert row["state"] == "home"
    assert row["simulated"] == "home"
    assert row["approach_at"] is None
    await _sim_presence(hass, A, "approaching")
    await _sim_presence(hass, A, "away")
    assert _presence(hass)["persons"][A]["approach_at"] is None


# --- 0.63.0b3: simulierte Tür zählt, Anzeige „Bei Rückkehr“ -------------------


async def _sim_door(hass: HomeAssistant, state: str) -> None:
    await _service(hass, "hauswacht", "simulate_state", entity_id=PANEL, sensor=DOOR, state=state)
    await hass.async_block_till_done()


async def _sim_armed(hass: HomeAssistant, mode: str = "door") -> None:
    back = {"mode": mode, "persons": [A], "window": 5}
    await _setup(hass, auto_away_persons=[A, B], auto_away_delay=15, **{"return": back})
    await _test_mode(hass)
    await _sim_presence(hass, A, "away")
    await _sim_presence(hass, B, "away")
    await _service(hass, "hauswacht", "skip_wait", entity_id=PANEL)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY


async def test_simulated_door_counts_for_return(hass: HomeAssistant) -> None:
    """Testmodus: simulierte Haustür + simuliertes „Zuhause“ = Türbeleg, unscharf."""
    await _sim_armed(hass)
    await _sim_door(hass, "on")
    assert panel_state(hass) == AlarmControlPanelState.PENDING
    line = _presence(hass)["profiles"][0]
    assert line["armed"] is True
    assert line["return"]["door_until"]
    assert not line["return"]["arrival_until"]
    await _sim_presence(hass, A, "home")
    assert panel_state(hass) == AlarmControlPanelState.DISARMED


async def test_simulated_home_then_door_disarms(hass: HomeAssistant) -> None:
    await _sim_armed(hass)
    await _sim_presence(hass, A, "home")
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY
    line = _presence(hass)["profiles"][0]
    assert line["auto"] is True
    assert line["return"]["arrival_until"]
    await _sim_door(hass, "on")
    assert panel_state(hass) == AlarmControlPanelState.DISARMED


async def test_profile_line_without_armed_profile(hass: HomeAssistant) -> None:
    await _setup(hass, auto_away_persons=[A, B], auto_away_delay=15)
    line = _presence(hass)["profiles"][0]
    assert line["armed"] is False
    assert line["away_persons"] is True
    assert line["other_armed"] is None
    assert len(line["waiting"]) == 2


# --- 0.65.0b4: Geofence als Ortung, eigener Auslöser (ADR 0018) ------------------------------


async def test_geofence_signal_counts_as_location(hass: HomeAssistant) -> None:
    """Ein Tracker ohne Koordinaten, als Ortung markiert, belegt „weg“ (z. B. Apple Home)."""
    geo = "device_tracker.a_homekit"
    hass.states.async_set(geo, "home")
    await _setup(
        hass,
        {"homecoming_signals": {A: [geo]}, "away_proof_geofence": [geo]},
        auto_away_persons=[A],
        auto_away_delay=1,
    )
    hass.states.async_set(A, "not_home")  # Person ohne Koordinaten
    hass.states.async_set(geo, "not_home")  # Geofence verlassen
    await hass.async_block_till_done()
    await _later(hass, 2)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY


async def test_geofence_unmarked_is_only_a_signal(hass: HomeAssistant) -> None:
    geo = "device_tracker.a_homekit"
    hass.states.async_set(geo, "home")
    await _setup(hass, {"homecoming_signals": {A: [geo]}}, auto_away_persons=[A], auto_away_delay=1)
    hass.states.async_set(A, "not_home")
    hass.states.async_set(geo, "not_home")
    await hass.async_block_till_done()
    await _later(hass, 5)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED  # kein Beleg ohne Markierung


async def test_own_trigger_for_all_away(hass: HomeAssistant) -> None:
    """Eigener Auslöser: die Entität entscheidet „alle weg“, Personen spielen keine Rolle."""
    switch = "input_boolean.alle_weg"
    hass.states.async_set(switch, "off")
    await _setup(
        hass,
        auto_away_entity=switch,
        auto_away_entity_state="on",
        auto_away_delay=1,
        auto_away_persons=[A],
    )
    await _later(hass, 3)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED  # A ist zuhause, Schalter aus
    hass.states.async_set(switch, "on")
    await hass.async_block_till_done()
    await _later(hass, 2)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY


async def test_own_trigger_unavailable_is_never_away(hass: HomeAssistant) -> None:
    switch = "binary_sensor.alle_weg"
    hass.states.async_set(switch, "off")
    await _setup(hass, auto_away_entity=switch, auto_away_entity_state="off", auto_away_delay=1)
    hass.states.async_set(switch, "unavailable")
    await hass.async_block_till_done()
    await _later(hass, 3)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED


async def test_conflict_hint_after_threshold(hass: HomeAssistant) -> None:
    """Home Assistant sagt „weg“, Hauswacht nicht (kein Beleg): nach der Schwelle ein Hinweis."""
    await _setup(hass, {"presence_conflict_minutes": 1}, auto_away_persons=[A], auto_away_delay=30)
    events = async_capture_events(hass, EVENT_HAUSWACHT)
    hass.states.async_set(A, "not_home")  # ohne Koordinaten: kein Beleg
    await hass.async_block_till_done()
    assert not [e for e in events if e.data["type"] == "PresenceConflict"]
    await _later(hass, 2)
    found = [e for e in events if e.data["type"] == "PresenceConflict"]
    assert found
    assert found[0].data["person"] == A
    assert found[0].data["direction"] == "ha_away"
    assert found[0].data["reason"] == "no_proof"
    status = _presence(hass)
    assert status["persons"][A]["conflict"]["direction"] == "ha_away"
    await _person(hass, A, "home")
    assert _presence(hass)["persons"][A]["conflict"] is None


async def test_no_conflict_with_home_assistant_decides(hass: HomeAssistant) -> None:
    """„Home Assistant entscheidet“: Hauswacht folgt der Person – kein Widerspruch möglich."""
    await _setup(
        hass,
        {"presence_conflict_minutes": 1, "presence_leave_mode": {A: "ha"}},
        auto_away_persons=[A],
        auto_away_delay=30,
    )
    events = async_capture_events(hass, EVENT_HAUSWACHT)
    hass.states.async_set(A, "not_home")
    await hass.async_block_till_done()
    await _later(hass, 2)
    assert not [e for e in events if e.data["type"] == "PresenceConflict"]
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY  # nach der Mindestdauer


async def test_conflict_hint_for_return_only_profile(hass: HomeAssistant) -> None:
    """Ein Rückkehr-Profil allein ist eine Folge – auch ohne „Scharf, wenn alle weg“."""
    back = {"mode": "always", "persons": [A]}
    await _setup(
        hass,
        {"presence_conflict_minutes": 1},
        **{"return": back},
    )
    await _service(hass, "alarm_control_panel", "alarm_arm_away", entity_id=PANEL)
    events = async_capture_events(hass, EVENT_HAUSWACHT)
    hass.states.async_set(A, "not_home")  # HA sagt weg, Hauswacht hat keinen Beleg
    await hass.async_block_till_done()
    assert not [e for e in events if e.data["type"] == "PresenceConflict"]
    await _later(hass, 2)
    found = [e for e in events if e.data["type"] == "PresenceConflict"]
    assert found
    assert found[0].data["person"] == A
    assert found[0].data["direction"] == "ha_away"


async def test_no_conflict_for_return_only_with_home_assistant_decides(
    hass: HomeAssistant,
) -> None:
    """Auch bei Rückkehr allein gibt es im HA-Modus keinen Widerspruch."""
    back = {"mode": "always", "persons": [A]}
    await _setup(
        hass,
        {"presence_conflict_minutes": 1, "presence_leave_mode": {A: "ha"}},
        **{"return": back},
    )
    await _service(hass, "alarm_control_panel", "alarm_arm_away", entity_id=PANEL)
    events = async_capture_events(hass, EVENT_HAUSWACHT)
    hass.states.async_set(A, "not_home")
    await hass.async_block_till_done()
    await _later(hass, 2)
    assert not [e for e in events if e.data["type"] == "PresenceConflict"]


async def test_no_conflict_for_return_switched_off(hass: HomeAssistant) -> None:
    """„Bei Rückkehr: aus“ mit gespeicherten Personen ist keine Folge – kein Widerspruch."""
    back = {"mode": "off", "persons": [A]}
    await _setup(hass, {"presence_conflict_minutes": 1}, **{"return": back})
    await _service(hass, "alarm_control_panel", "alarm_arm_away", entity_id=PANEL)
    events = async_capture_events(hass, EVENT_HAUSWACHT)
    hass.states.async_set(A, "not_home")
    await hass.async_block_till_done()
    await _later(hass, 2)
    assert not [e for e in events if e.data["type"] == "PresenceConflict"]


# --- Nachtrag 0.68 (ADR 0022): neu prüfen, wenn ein Zeitprofil endet ----------------


async def _night_and_away(hass: HomeAssistant) -> None:
    """„Nacht“ per Zeitplan, „Abwesend“ scharf, wenn Anna und Ben weg sind (HA entscheidet)."""
    hass.states.async_set(SCHEDULE, "off")
    hass.states.async_set(A, "home")
    hass.states.async_set(B, "home")
    await setup_entry(
        hass,
        make_entry(
            {
                "presence_leave_mode": {A: "ha", B: "ha"},
                "profiles": {
                    "away": {"exit_delay": 0, "auto_away_persons": [A, B]},
                    "night": {"auto_schedule": SCHEDULE},
                },
            }
        ),
    )
    await _schedule(hass, "on", next_in=3600)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_NIGHT


async def test_all_away_waits_for_night_and_arms_after_it_ends(hass: HomeAssistant) -> None:
    """Alle fahren los, während „Nacht“ scharf ist: endet „Nacht“ von selbst, wird „Abwesend“
    scharf."""
    await _night_and_away(hass)
    events = async_capture_events(hass, EVENT_HAUSWACHT)
    await _person(hass, A, "not_home")
    await _later(hass, 2)  # Mindestdauer
    await _person(hass, B, "not_home")
    await _later(hass, 2)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_NIGHT
    assert [e for e in events if e.data["type"] == "AutoArmWaiting"]
    await _schedule(hass, "off", next_in=3600)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY
    assert [e for e in events if e.data["type"] == "AutoArmRecheck"]


async def test_manual_disarm_of_night_while_all_away_stays_disarmed(hass: HomeAssistant) -> None:
    """Unscharf von Hand ist eine bewusste Entscheidung: bleibt unscharf, bis jemand heimkommt."""
    await _night_and_away(hass)
    await _person(hass, A, "not_home")
    await _later(hass, 2)  # Mindestdauer
    await _person(hass, B, "not_home")
    await _later(hass, 2)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_NIGHT
    await _service(hass, "alarm_control_panel", "alarm_disarm", entity_id=PANEL)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED
    await _later(hass, 10)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED
    # Anna kommt heim und fährt wieder: jetzt wie gewohnt
    await _person(hass, A, "home")
    await _person(hass, A, "not_home")
    await _later(hass, 2)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY


async def test_return_min_away_zero_disarms_at_once(hass: HomeAssistant) -> None:
    """Rückkehr-Mindestzeit 0: jede Rückkehr schaltet unscharf (Nachtrag 0.68)."""
    back = {"mode": "always", "persons": [A], "min_away": 0}
    await _setup(hass, {"presence_leave_mode": {A: "ha"}}, **{"return": back})
    await _service(hass, "alarm_control_panel", "alarm_arm_away", entity_id=PANEL)
    await _later(hass, 2)  # Ausgangsverzögerung
    await _person(hass, A, "not_home")
    await _later(hass, 2)  # Mindestdauer: sicher weg
    events = async_capture_events(hass, EVENT_HAUSWACHT)
    await _person(hass, A, "home")
    assert panel_state(hass) == AlarmControlPanelState.DISARMED
    assert not [e for e in events if e.data["type"] == "ReturnTooShort"]


async def test_return_too_short_is_reported(hass: HomeAssistant) -> None:
    back = {"mode": "always", "persons": [A], "min_away": 15}
    await _setup(hass, {"presence_leave_mode": {A: "ha"}}, **{"return": back})
    await _service(hass, "alarm_control_panel", "alarm_arm_away", entity_id=PANEL)
    await _later(hass, 2)
    await _person(hass, A, "not_home")
    await _later(hass, 2)
    events = async_capture_events(hass, EVENT_HAUSWACHT)
    await _person(hass, A, "home")
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY
    found = [e for e in events if e.data["type"] == "ReturnTooShort"]
    assert found
    assert found[0].data["need"] == 15
    # Steht auch in den letzten Entscheidungen (Testkarte, Nachtrag 0.68)
    await _later(hass, 0)
    latest = _presence(hass)["decisions"][0]
    assert latest["type"] == "ReturnTooShort"
    assert latest["profile_name"] == "Abwesend"
    assert latest["need"] == 15


async def test_manual_disarm_while_all_away_survives_reload(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Unscharf von Hand bleibt unscharf – auch nach Neuladen (Gedächtnis, Nachtrag 0.68)."""
    hass.states.async_set(A, "home")
    hass.states.async_set(B, "home")
    entry = make_entry(
        {
            "presence_leave_mode": {A: "ha", B: "ha"},
            "profiles": {"away": {"exit_delay": 0, "auto_away_persons": [A, B]}},
        }
    )
    await setup_entry(hass, entry)
    await _person(hass, A, "not_home")
    await _later(hass, 2)
    await _person(hass, B, "not_home")
    await _later(hass, 2)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY
    await _service(hass, "alarm_control_panel", "alarm_disarm", entity_id=PANEL)
    await _later(hass, 1)  # speichern
    saved = hass_storage[f"hauswacht.{entry.entry_id}"]["data"]["presence_memory"]
    assert saved["away_done"] == ["away"]
    assert set(saved["away_since"]) == {A, B}
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await _later(hass, 5)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED


async def test_return_while_unloaded_disarms(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """0.70.1: Beide waren weg (automatisch scharf), kommen heim, während Hauswacht nicht läuft
    (Neustart) – nach dem Start zählt das als Rückkehr. Letzte Entscheidungen bleiben erhalten."""
    hass.states.async_set(A, "home")
    hass.states.async_set(B, "home")
    entry = make_entry(
        {
            "presence_leave_mode": {A: "ha", B: "ha"},
            "profiles": {
                "away": {
                    "exit_delay": 0,
                    "auto_away_persons": [A, B],
                    "return": {"mode": "always", "persons": [A, B], "min_away": 0},
                }
            },
        }
    )
    await setup_entry(hass, entry)
    await _person(hass, A, "not_home")
    await _later(hass, 2)
    await _person(hass, B, "not_home")
    await _later(hass, 2)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY
    # Wie beim Herunterfahren: ausstehende Speicherungen schreiben
    hass.bus.async_fire(EVENT_HOMEASSISTANT_FINAL_WRITE)
    await hass.async_block_till_done()
    saved = hass_storage[f"hauswacht.{entry.entry_id}"]["data"]["presence_memory"]
    assert set(saved["away_since"]) == {A, B}
    assert saved["decisions"]
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    hass.states.async_set(A, "home")
    hass.states.async_set(B, "home")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await _later(hass, 1)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED
    types = [d["type"] for d in _presence(hass)["decisions"]]
    assert "AutoArmed" in types
    await _later(hass, 3)  # Schonfrist nach dem Start ablaufen lassen


# --- Nachtrag 0.75 (ADR 0022): „Nur in dieser Zeit“ für „alle weg“ --------------------


async def test_away_only_in_schedule_waits_and_arms_when_it_starts(hass: HomeAssistant) -> None:
    """Alle weg außerhalb des Zeitplans: nicht scharf, Hinweis; beginnt der Zeitblock, während
    noch alle weg sind, wird scharf geschaltet. Ende des Blocks schaltet nicht unscharf."""
    hass.states.async_set(SCHEDULE, "off")
    hass.states.async_set(A, "home")
    hass.states.async_set(B, "home")
    await setup_entry(
        hass,
        make_entry(
            {
                "presence_leave_mode": {A: "ha", B: "ha"},
                "profiles": {
                    "away": {
                        "exit_delay": 0,
                        "auto_away_persons": [A, B],
                        "auto_away_schedule": SCHEDULE,
                    },
                },
            }
        ),
    )
    events = async_capture_events(hass, EVENT_HAUSWACHT)
    await _person(hass, A, "not_home")
    await _later(hass, 2)  # Mindestdauer
    await _person(hass, B, "not_home")
    await _later(hass, 2)
    assert panel_state(hass) == AlarmControlPanelState.DISARMED
    assert [e for e in events if e.data["type"] == "AutoArmOutsideTime"]
    await _schedule(hass, "on", next_in=3600)
    await hass.async_block_till_done()
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY
    await _schedule(hass, "off", next_in=3600)
    assert panel_state(hass) == AlarmControlPanelState.ARMED_AWAY


async def test_ha_decides_is_not_unlocatable_in_overview(hass: HomeAssistant) -> None:
    """0.75.1 (Forum #85): „Home Assistant entscheidet“ braucht keine Koordinaten – die Übersicht
    darf nicht „kann nicht als weg erkannt werden“ melden. Ohne Weg (Hauswacht bestätigt) schon."""
    await _setup(hass, {"presence_leave_mode": {A: "ha"}}, auto_away_persons=[A, B])
    entry = hass.config_entries.async_entries("hauswacht")[0]
    unlocatable = {p for a in entry.runtime_data.areas.values() for p in a.automation.unlocatable()}
    assert unlocatable == {B}
