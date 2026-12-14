"""Einstellungsseite, Stufe 3: Daten zum Bearbeiten der Alarmprofile (ADR 0011).

Liefert je Profil alle Werte im Format des Einstellungsdialogs und die Auswahlmöglichkeiten
(Sirenen, Empfänger, Lautsprecher, Personen, Zeitpläne …). Gespeichert wird über
``save_profile`` – dieselbe Funktion wie im Dialog.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .approach_distance import has_source as has_distance
from .approach_distance import manual_sensors
from .core.always_active import DEFAULT_SETTLE, MAX_SETTLE, parse_arm_on_close
from .core.areas import MAIN_AREA, parse_areas, profile_area
from .core.automation import (
    DEFAULT_AWAY_DELAY,
    MAX_AWAY_DELAY,
    WEEKDAYS,
    parse_automation,
)
from .core.away_proof import parse_proof_settings
from .core.exit_detection import MAX_WAIT, MAX_WAIT_EXPERT, exit_from_input, parse_exit
from .core.homecoming import door_proof_advice, entry_stats
from .core.passage import MAX_DURATION as PASSAGE_MAX_DURATION
from .core.passage import MAX_PATH_AFTER as PASSAGE_MAX_AFTER
from .core.passage import parse_passage, passage_from_input
from .core.presence_rules import (
    DEFAULT_RULES,
    MODE_HA,
    leaves_by_door,
    parse_presence_rules,
)
from .core.presence_rules import person_signals as _signals
from .core.profiles import (
    DEFAULT_ALARM_CYCLES,
    DEFAULT_ENTRY_DELAY,
    DEFAULT_EXIT_DELAY,
    DEFAULT_ICON,
    DEFAULT_REACTION_TIME,
    MAX_ALARM_CYCLES,
    MAX_DELAY,
    MAX_REACTION_TIME,
    PANEL_MODES,
    profile_behaviour,
    profile_enabled,
    profile_info,
    profile_settings,
)
from .core.reactions import DEFAULT_TONE, DEFAULT_VOLUME, parse_reaction
from .core.returning import (
    MAX_APPROACH_DELAY,
    MAX_APPROACH_MAX,
    MAX_APPROACH_VALID,
    MAX_MIN_AWAY,
    RETURN_MODES,
    ReturnConfig,
    parse_return,
    return_to_storage,
)
from .core.returning import MAX_WINDOW as RETURN_MAX_WINDOW
from .core.rules import parse_rules, profile_rule_ids
from .core.sensor_types import excluded_sensors
from .core.siren_guard import BURGLAR_TONE_ORDER, VOLUME_LEVELS
from .core.speech import profile_speakers
from .core.state_machine import OpenSensorPolicy, UnavailableSensorPolicy
from .core.tilt import parse_tilt_sources
from .names import display_name
from .notify_targets import notify_choices
from .presence_proof import locatable


def _time(value: Any) -> str | None:
    return value.strftime("%H:%M") if value is not None else None


def _profile(options: Any, pid: str) -> dict[str, Any]:
    info = profile_info(options, pid)
    times = profile_settings(options, pid)
    behaviour = profile_behaviour(options, pid)
    reaction = parse_reaction(options, pid)
    auto = parse_automation(options, pid)
    close = parse_arm_on_close(options, pid)
    passage = parse_passage(options, pid)
    return {
        "id": pid,
        "name": info.name,
        "icon": info.icon,
        "panel_mode": info.panel_mode or "none",
        "area": profile_area(options, pid),
        "zones": list(behaviour.zones),
        "excluded": sorted(excluded_sensors(options, pid)),
        "rules": list(profile_rule_ids(options, pid)),
        "exit_delay": times["exit_delay"],
        "entry_delay": times["entry_delay"],
        "reaction_time": times["reaction_time"],
        "open_policy": behaviour.open_policy.value,
        "unavailable_policy": behaviour.unavailable_policy.value,
        "max_alarm_cycles": behaviour.max_alarm_cycles,
        "tamper_triggers_alarm": behaviour.tamper_triggers_alarm,
        "tilt_allowed": behaviour.tilt_allowed,
        "sirens": list(reaction.sirens),
        "siren_tone": reaction.tone,
        "siren_volume": reaction.volume,
        "silent": reaction.silent,
        "notify": list(reaction.notify),
        "speakers": list(profile_speakers(options, pid)),
        "automation": {
            "auto_arm_time": _time(auto.arm_time),
            "auto_disarm_time": _time(auto.disarm_time),
            "auto_weekdays": sorted(auto.weekdays, key=WEEKDAYS.index),
            "auto_schedule": auto.schedule,
            "auto_away_persons": list(auto.away_persons),
            "auto_away_delay": auto.away_delay,
            "auto_away_entity": auto.away_entity,
            "auto_away_entity_state": auto.away_entity_state,
            "auto_away_entity_min": auto.away_entity_min,
            # „Nur in dieser Zeit“ (ADR 0022, Nachtrag 0.75)
            "auto_away_from": _time(auto.away_from),
            "auto_away_until": _time(auto.away_until),
            "auto_away_days": sorted(auto.away_days, key=WEEKDAYS.index),
            "auto_away_schedule": auto.away_schedule,
        },
        # Profil an/aus und Automatik an/aus (ADR 0023)
        "enabled": profile_enabled(options, pid),
        "auto_enabled": options.get("profiles", {}).get(pid, {}).get("auto_enabled", True)
        is not False,
        # „Bei Rückkehr“ (ADR 0015)
        "return": return_to_storage(parse_return(options, pid)),
        "arm_on_close": {
            "enabled": close.enabled,
            "doors": sorted(close.doors),
            "settle": close.settle,
        },
        "exit_detect": _exit(options, pid),
        "passage": passage_from_input(
            {
                "enabled": passage.enabled,
                "duration": passage.duration,
                "out_doors": passage.out_doors.value,
                "out_end": passage.out_end.value,
                "path": sorted(passage.path),
                "path_after": passage.path_after,
            }
        ),
    }


def _notify_choices(hass: HomeAssistant) -> list[dict[str, str]]:
    """Empfänger wie im Dialog – jedes Handy nur einmal (siehe ``notify_targets``)."""
    return [{"id": c["id"], "name": c["name"]} for c in notify_choices(hass)]


def _speaker_choices(hass: HomeAssistant) -> list[dict[str, str]]:
    """Geräte mit einer Benachrichtigungs-Entität (wie die Geräteauswahl im Dialog)."""
    registry = er.async_get(hass)
    devices = dr.async_get(hass)
    found: dict[str, str] = {}
    for entry in registry.entities.values():
        if entry.domain != "notify" or entry.device_id is None or entry.disabled_by:
            continue
        device = devices.async_get(entry.device_id)
        if device is not None:
            found[device.id] = device.name_by_user or device.name or device.id
    return [{"id": k, "name": v} for k, v in sorted(found.items(), key=lambda i: i[1].casefold())]


def _return_advice(main: Any) -> dict[str, Any]:
    observer = getattr(main, "homecoming", None)
    return observer.approach_advice() if observer is not None else {}


def _measured(main: Any) -> dict[str, Any]:
    """Messwerte für die Felder des Profils (ADR 0025) – leer, wenn nicht gemessen wird."""
    observer = getattr(main, "homecoming", None)
    if observer is None or not observer.enabled:
        return {}
    return {
        # Tür auf → unscharf: je Tür typisch, längstens, Empfehlung Eingangsverzögerung
        "entry": entry_stats(observer.entry_timings()),
        # Tür ↔ Handy „zuhause“: je Person längste Zeit nach der Tür
        "arrive": door_proof_advice(observer.stats()),
        # Tür → alle Signale „weg“: je Person längste Zeit, Wartezeit
        "leave": observer.departure_advice(),
    }


def _exit(options: Mapping[str, Any], pid: str) -> dict[str, Any]:
    config = parse_exit(options, pid)
    return {
        "enabled": config.enabled,
        "wait": config.wait,
        "expert": config.expert,
        "inside": sorted(config.inside),
    }


def profile_payload(options: Any, pid: str) -> dict[str, Any]:
    """Formular eines Profils, wie das Seitenblatt es schickt (für Vorschläge des Assistenten)."""
    return _profile(options, pid)


def _person_choice(
    hass: HomeAssistant,
    options: Mapping[str, Any],
    state: Any,
    proof: Any,
    ways: Mapping[str, Any],
) -> dict[str, Any]:
    """Eine Person für „Scharf, wenn alle weg“, mit ihrem Weg unter System → Anwesenheit."""
    person = state.entity_id
    # Fehlt die Person, gilt „Hauswacht bestätigt“ (ausdrücklich gewählt oder Standard)
    rule = ways.get(person, DEFAULT_RULES)
    ha = rule.mode == MODE_HA
    return {
        "id": person,
        "name": state.name,
        "locatable": ha
        or person in proof.weak
        or person in leaves_by_door(options)
        or locatable(hass, person, _signals(options, person), proof.geofence),
        "way": rule.mode,
        "trigger": (rule.trigger or person) if ha else None,
        "trigger_name": display_name(hass, rule.trigger or person) if ha else None,
        "min": rule.trigger_min if ha else None,
        # Entfernung bekannt? Sonst zählt eine Annäherung nie (ADR 0028)
        "distance": has_distance(hass, person, _signals(options, person), manual_sensors(options)),
    }


def build_profile_settings(hass: HomeAssistant, main: Any) -> dict[str, Any]:
    options = main.entry.options
    rules = parse_rules(options)
    areas = parse_areas(options)
    proof = parse_proof_settings(options)
    registered = [s for s in options.get("sirens", []) if isinstance(s, str)]
    people = hass.states.async_all("person")
    ways = parse_presence_rules(options, tuple(x.entity_id for x in people))
    return {
        "profiles": [_profile(options, pid) for pid in options.get("profiles", {})],
        # Empfehlungen aus der Heimkehr-Beobachtung je Person (Annäherung, ADR 0015)
        "return_advice": _return_advice(main),
        "measured": _measured(main),
        "choices": {
            "panel_modes": ["none", *PANEL_MODES],
            "areas": [{"id": a.area_id, "name": a.name} for a in areas.values()],
            "rules": [{"id": r.rule_id, "name": r.name} for r in rules.values()],
            "open_policies": [p.value for p in OpenSensorPolicy],
            "unavailable_policies": [p.value for p in UnavailableSensorPolicy],
            "sirens": [{"id": s, "name": display_name(hass, s)} for s in registered],
            "tones": list(BURGLAR_TONE_ORDER),
            "volumes": list(VOLUME_LEVELS),
            "notify": _notify_choices(hass),
            "speakers": _speaker_choices(hass),
            # locatable: kann als weg erkannt werden (Ortung oder „Tür + Signal“) – sonst nie;
            # way/trigger/min: wie System → Anwesenheit entscheidet (ADR 0022), nur zur Anzeige
            "persons": [_person_choice(hass, options, s, proof, ways) for s in people],
            # Melder im Haus für die Ausgangserkennung (ADR 0014): Bewegung, Licht, Schalter
            "inside": sorted(
                (
                    {"id": s.entity_id, "name": display_name(hass, s.entity_id)}
                    for s in hass.states.async_all(
                        ["binary_sensor", "light", "switch", "input_boolean"]
                    )
                    if not s.entity_id.startswith("binary_sensor.")
                    or s.attributes.get("device_class") in ("motion", "occupancy", "presence")
                ),
                key=lambda x: (x["id"].split(".")[0] != "binary_sensor", x["name"].casefold()),
            ),
            # Eigener Auslöser für „alle weg“ (ADR 0018): Schalter, Binärsensoren, Gruppen
            "away_entities": sorted(
                (
                    {"id": s.entity_id, "name": display_name(hass, s.entity_id)}
                    for s in hass.states.async_all(["input_boolean", "binary_sensor", "group"])
                ),
                # nach Art (Schalter, Gruppen, Binärsensoren), darin nach Name
                key=lambda x: (
                    ("input_boolean", "group", "binary_sensor").index(x["id"].split(".")[0]),
                    x["name"].casefold(),
                ),
            ),
            "schedules": [
                {"id": s.entity_id, "name": s.name} for s in hass.states.async_all("schedule")
            ],
            "weekdays": list(WEEKDAYS),
            "return_modes": list(RETURN_MODES),
            "tilt": bool(parse_tilt_sources(options)),
        },
        "defaults": {
            "name": "",
            "icon": DEFAULT_ICON,
            "panel_mode": "none",
            "area": MAIN_AREA,
            "zones": [],
            "excluded": [],
            "rules": [],
            "exit_delay": DEFAULT_EXIT_DELAY,
            "entry_delay": DEFAULT_ENTRY_DELAY,
            "reaction_time": DEFAULT_REACTION_TIME,
            "open_policy": OpenSensorPolicy.REFUSE.value,
            "unavailable_policy": UnavailableSensorPolicy.REFUSE.value,
            "max_alarm_cycles": DEFAULT_ALARM_CYCLES,
            "tamper_triggers_alarm": False,
            "tilt_allowed": False,
            "sirens": [],
            "siren_tone": DEFAULT_TONE,
            "siren_volume": DEFAULT_VOLUME,
            "silent": False,
            "notify": [],
            "speakers": [],
            "automation": {
                "auto_arm_time": None,
                "auto_disarm_time": None,
                "auto_weekdays": [],
                "auto_schedule": None,
                "auto_away_persons": [],
                "auto_away_delay": DEFAULT_AWAY_DELAY,
                "auto_away_entity": None,
                "auto_away_entity_state": "on",
                "auto_away_entity_min": 60,
                "auto_away_from": None,
                "auto_away_until": None,
                "auto_away_days": [],
                "auto_away_schedule": None,
            },
            "enabled": True,
            "auto_enabled": True,
            "return": return_to_storage(ReturnConfig()),
            "arm_on_close": {"enabled": False, "doors": [], "settle": DEFAULT_SETTLE},
            "passage": passage_from_input({}),
            "exit_detect": exit_from_input({}),
        },
        "limits": {
            "delay": MAX_DELAY,
            "reaction": MAX_REACTION_TIME,
            "cycles": MAX_ALARM_CYCLES,
            "away_delay": MAX_AWAY_DELAY,
            "return_window": RETURN_MAX_WINDOW,
            "approach_delay": MAX_APPROACH_DELAY,
            "exit_wait": MAX_WAIT,
            "exit_wait_expert": MAX_WAIT_EXPERT,
            "approach_valid": MAX_APPROACH_VALID,
            "approach_max": MAX_APPROACH_MAX,
            "min_away": MAX_MIN_AWAY,
            "settle": MAX_SETTLE,
            "passage_duration": PASSAGE_MAX_DURATION,
            "passage_after": PASSAGE_MAX_AFTER,
        },
    }
