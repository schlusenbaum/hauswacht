"""Einstellungsseite, Stufe 5: System, PIN-Regeln, Aktions-Codes, Bedienteile (ADR 0011).

Liefert die Werte für die Seitenblätter. Gespeichert wird über ``core.changes.system`` und
``core.changes.action_codes`` – dieselben Regeln wie im Dialog.

Bedienteile und Karten lassen sich auf der Seite anlegen, einstellen und anlernen; unbekannte
allgemeine Keypads, die sich gemeldet haben, lassen sich mit einem Klick anlegen (ADR 0012).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util

from .approach_distance import manual_sensors, proximity_sensor
from .const import MASTER_USER_ID
from .core.action_codes import ACTION_CODE_KEYS, ALL_KEYPADS, CodeAction, parse_action_codes
from .core.advisor import person_uses
from .core.areas import parse_areas, profile_area
from .core.automation import parse_automation, person_value
from .core.away_proof import ACCURACY_MODES, is_locator, parse_proof_settings
from .core.away_proof import MAX_WEAK_WINDOW as PROOF_MAX_WEAK_WINDOW
from .core.away_proof import MAX_WINDOW as PROOF_MAX_WINDOW
from .core.changes.cards import all_cards
from .core.conflicts import conflict_minutes, conflict_notify
from .core.controls import (
    ALL_AREAS,
    ARM_KEYS,
    MAX_LEARN_MINUTES,
    ControlKind,
    learn_minutes,
    lock_id_label,
    parse_controls,
)
from .core.homecoming import (
    MEASURE_DAYS,
    direction_hint,
    is_direction,
    measure_days,
    measuring,
    presence,
)
from .core.presence_refresh import refresh_enabled
from .core.presence_rules import (
    DEFAULT_RULES,
    default_way,
    leaves_by_door,
    parse_presence_rules,
)
from .core.profiles import MAX_STALE_HOURS, profile_ids, profile_info, stale_override_hours
from .core.restart import BEHAVIORS, continue_alarm, restart_behavior
from .core.returning import parse_return
from .core.silence import format_duration
from .names import display_name
from .presence_proof import locatable
from .presence_whatif_ws import build_whatif


def _measurements(main: Any) -> dict[str, Any] | None:
    observer = getattr(main, "homecoming", None)
    if observer is None or not observer.enabled:
        return None
    return observer.measurements()  # type: ignore[no-any-return]


def _signals(options: Mapping[str, Any], person: str) -> tuple[str, ...]:
    raw = options.get("homecoming_signals", {})
    entities = raw.get(person, []) if isinstance(raw, Mapping) else []
    return tuple(e for e in entities if isinstance(e, str))


def _geofence_choices(
    hass: HomeAssistant, person: str, signals: tuple[str, ...]
) -> list[dict[str, str]]:
    """Was sich als Ortung markieren lässt: Tracker der Person und Signale ohne Koordinaten."""
    state = hass.states.get(person)
    trackers = state.attributes.get("device_trackers", []) if state is not None else []
    found = [t for t in trackers if isinstance(t, str)] if isinstance(trackers, list) else []
    found.extend(signals)
    result = []
    for entity_id in dict.fromkeys(found):
        tracked = hass.states.get(entity_id)
        if tracked is None:
            continue
        # Auch mit Koordinaten markierbar (ADR 0022): Vorlagen-Tracker mit festen Koordinaten
        result.append(
            {
                "id": entity_id,
                "name": display_name(hass, entity_id),
                "coordinates": is_locator(tracked.attributes),
            }
        )
    return result


def _presence_rules(options: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Weg je Person (ADR 0022) und Ankommen/Weggehen je Signal (ADR 0021) – für jede Person."""
    persons = tuple(_presence_persons(options))
    rules = parse_presence_rules(options, persons)
    result = {}
    for person in persons:
        # Fehlt die Person, hat sie ausdrücklich „Hauswacht bestätigt“ (Standard-Regeln): Mit
        # ``persons`` nimmt parse_presence_rules beim Standard-Weg „ha“ alle anderen auf.
        rule = rules.get(person, DEFAULT_RULES)
        result[person] = {
            "arrive_off": sorted(rule.arrive_off),
            "leave_off": sorted(rule.leave_off),
            "leave_on": sorted(rule.leave_on),
            "mode": rule.mode,
            "door": rule.door,
            "trigger": rule.trigger,
            "trigger_away": list(rule.trigger_away),
            "trigger_home": list(rule.trigger_home),
            "trigger_attr": rule.trigger_attr,
            "trigger_unknown": rule.trigger_unknown,
            "trigger_min": rule.trigger_min,
        }
    return result


def _distances(hass: HomeAssistant, options: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Je Person: eigener Entfernungs-Sensor (von Hand) und was Hauswacht sonst nimmt."""
    manual = manual_sensors(options)
    result: dict[str, dict[str, Any]] = {}
    for person in _presence_persons(options):
        signals = _signals(options, person)
        found = proximity_sensor(hass, signals)
        state = hass.states.get(person)
        gps = state is not None and "latitude" in state.attributes
        result[person] = {
            "manual": manual.get(person),
            "auto": found or ("gps" if gps else None),
            "auto_name": display_name(hass, found) if found else None,
        }
    return result


def _directions(hass: HomeAssistant, options: Mapping[str, Any]) -> list[str]:
    """Signale, die Richtungssensoren sind – sie zählen standardmäßig nur fürs Ankommen."""
    found: list[str] = []
    for person in _presence_persons(options):
        for signal in _signals(options, person):
            state = hass.states.get(signal)
            if state is not None and is_direction(state.state, state.attributes):
                found.append(signal)
    return sorted(set(found))


def _signal_now(hass: HomeAssistant, options: Mapping[str, Any]) -> dict[str, Any]:
    """Was jedes Signal gerade sagt: True zuhause, False weg, None unbekannt, "direction"."""
    ssids = frozenset(
        s.strip() for s in options.get("homecoming_ssids", []) if isinstance(s, str) and s
    )
    now: dict[str, Any] = {}
    for person in _presence_persons(options):
        state = hass.states.get(person)
        now[person] = person_value(state.state if state else None)
        for signal in _signals(options, person):
            tracked = hass.states.get(signal)
            value = tracked.state if tracked else None
            now[signal] = "direction" if direction_hint(value) else presence(value, ssids)
    return now


def _presence_persons(options: Mapping[str, Any]) -> list[str]:
    """Personen der Heimkehr-Beobachtung, der Automatik und „Bei Rückkehr“ (ohne Doppelte)."""
    persons = [p for p in options.get("homecoming_persons", []) if isinstance(p, str)]
    for pid in profile_ids(options):
        persons.extend(parse_automation(options, pid).away_persons)
        persons.extend(parse_return(options, pid).persons)  # „Bei Rückkehr“ (0.61)
    return list(dict.fromkeys(persons))


def _presence_status(main: Any) -> dict[str, Any] | None:
    """Anwesenheit je Person mit Grund – derselbe Stand wie in der Testkarte."""
    overview = getattr(main, "presence_overview", None)
    if overview is None:
        return None
    try:
        return overview()
    except (AttributeError, KeyError):
        return None


def _entities(hass: HomeAssistant, domains: list[str]) -> list[dict[str, str]]:
    found = [
        {"id": s.entity_id, "name": display_name(hass, s.entity_id)}
        for s in hass.states.async_all(domains)
    ]
    return sorted(found, key=lambda e: e["name"].casefold())


Z2M_BASE_TOPIC = "zigbee2mqtt"


def keypad_topic(hass: HomeAssistant, device_id: str | None) -> str:
    """MQTT-Topic eines Zigbee2MQTT-Geräts: Basis-Topic + Gerätename in Zigbee2MQTT."""
    device = dr.async_get(hass).async_get(device_id) if device_id else None
    if device is None or not device.name:
        return ""
    return f"{Z2M_BASE_TOPIC}/{device.name}"


def all_devices(hass: HomeAssistant) -> list[dr.DeviceEntry]:
    """Alle Geräte – ohne die veralteten Zugriffe auf ``device_registry.devices``.

    Seit HA 2026.x liefert das Durchlaufen von ``devices`` die Geräte selbst; Zugriffe wie auf
    ein Wörterbuch (``.values()``, ``.get()``) sind veraltet und gehen ab 2027.9 nicht mehr.
    Ältere Versionen liefern beim Durchlaufen die IDs – beides wird hier verstanden.
    """
    registry = dr.async_get(hass)
    found: list[dr.DeviceEntry] = []
    for item in registry.devices:
        device = item if isinstance(item, dr.DeviceEntry) else registry.async_get(item)
        if device is not None:
            found.append(device)
    return found


def _devices(hass: HomeAssistant, *, domain: str | None = None) -> list[dict[str, str]]:
    if domain is None:
        devices = all_devices(hass)
    else:
        # Geräte einer Integration über ihre Einträge – ohne DeviceEntry.config_entries
        # (veraltet, geht ab HA 2027.10 nicht mehr)
        registry = dr.async_get(hass)
        devices = list(
            {
                device.id: device
                for entry in hass.config_entries.async_entries(domain)
                for device in dr.async_entries_for_config_entry(registry, entry.entry_id)
            }.values()
        )
    found = [
        {"id": device.id, "name": str(device.name_by_user or device.name or device.id)}
        for device in devices
    ]
    return sorted(found, key=lambda d: d["name"].casefold())


def _control_choices(hass: HomeAssistant) -> dict[str, Any]:
    events = {
        s.entity_id: [t for t in s.attributes.get("event_types", []) or [] if isinstance(t, str)]
        for s in hass.states.async_all("event")
    }
    return {
        "mqtt_devices": _devices(hass, domain="mqtt"),
        "devices": _devices(hass),
        "button_entities": _entities(hass, ["event", "sensor"]),
        "event_types": events,
        "locks": _entities(hass, ["lock"]),
        "who_entities": _entities(hass, ["sensor", "event"]),
        "arm_keys": list(ARM_KEYS),
        "all_areas": ALL_AREAS,
        "kinds": [k.value for k in ControlKind],
    }


def _last_used(main: Any, key: str) -> str:
    used = getattr(main, "last_used", {}).get(key)
    if not used:
        return ""
    return dt_util.as_local(dt_util.utc_from_timestamp(used)).isoformat()


def build_cards(hass: HomeAssistant, main: Any) -> dict[str, Any]:
    """Karten der Benutzer und zuletzt gelesene unbekannte Karten zum Anlernen."""
    options = main.entry.options
    lang = "de" if (hass.config.language or "").startswith("de") else "en"
    users = {k: v for k, v in options.get("users", {}).items() if k != MASTER_USER_ID}
    controls = getattr(main, "controls", None)
    unknown = controls.learnable_cards() if controls is not None else {}
    random = controls.recent_random() if controls is not None else None
    return {
        "cards": [
            {
                "tag": tag,
                "label": lock_id_label(tag, lang),
                "user": uid,
                "user_name": str(users[uid].get("name") or uid),
                "name": name,
                "active": active,
                "last_used": _last_used(main, f"card:{tag}"),
            }
            for tag, uid, name, active in all_cards(users)
        ],
        "unknown": [
            {
                "tag": tag,
                "label": lock_id_label(tag, lang),
                "source": source,
                "when": dt_util.as_local(dt_util.utc_from_timestamp(when)).strftime("%H:%M"),
            }
            for tag, (source, when) in unknown.items()
        ],
        "random_seen": (
            {
                "source": random[0],
                "when": dt_util.as_local(dt_util.utc_from_timestamp(random[1])).strftime("%H:%M"),
            }
            if random
            else None
        ),
        "learn_minutes": learn_minutes(options),
        "users": [{"id": uid, "name": str(d.get("name") or uid)} for uid, d in users.items()],
    }


def _silence_sensors(hass: HomeAssistant, silence: Any) -> dict[str, dict[str, Any]]:
    if silence is None:
        return {}
    return {
        entity: {
            "name": display_name(hass, entity),
            "longest": format_duration(record.longest),
            "longest_s": round(record.longest),
            "contacts": record.contacts,
            "advice": silence.sensor_advice(entity),
        }
        for entity, record in sorted(silence.records.items(), key=lambda i: -i[1].longest)
    }


def _unknown_keypads(main: Any) -> list[dict[str, str]]:
    controls = getattr(main, "controls", None)
    seen = getattr(controls, "unknown_keypads", None) or {}
    return [
        {"ref": ref, "when": dt_util.as_local(dt_util.utc_from_timestamp(when)).strftime("%H:%M")}
        for ref, when in seen.items()
    ]


def build_system_settings(hass: HomeAssistant, main: Any) -> dict[str, Any]:
    options = main.entry.options
    areas = parse_areas(options)
    proof = parse_proof_settings(options)
    profiles = [
        {"id": pid, "name": profile_info(options, pid).name, "area": profile_area(options, pid)}
        for pid in profile_ids(options)
    ]
    silence = getattr(main, "silence", None)
    german = (hass.config.language or "").startswith("de")
    observation = silence.summary_text(german) if silence is not None else ""
    stale = options.get("stale_after_hours", 0)
    users = options.get("users", {})
    controls = parse_controls(options)
    keypads = [
        {"id": c.control_id, "name": c.name}
        for c in controls.values()
        if c.kind in (ControlKind.KEYPAD, ControlKind.GENERIC_KEYPAD, ControlKind.MQTT_KEYPAD)
    ]
    return {
        "restart": {
            "behavior": restart_behavior(options),
            "behaviors": list(BEHAVIORS),
            "continue_alarm": continue_alarm(options),
            "profiles": dict(options.get("restart_profiles") or {}),
        },
        "silence": {
            "hours": int(stale or 0),
            "max": MAX_STALE_HOURS,
            "observation": observation,
            "advice": silence.advice_hours() if silence is not None else None,
            "days": round(silence.days(), 1) if silence is not None else 0,
            "since": (
                dt_util.as_local(dt_util.utc_from_timestamp(silence.since)).strftime(
                    "%d.%m.%Y" if german else "%Y-%m-%d"
                )
                if silence is not None and silence.since
                else None
            ),
            # Eigene Grenzen je Melder: Stunden, 0 = nie prüfen
            "overrides": stale_override_hours(options),
            # Beobachtung je Melder: längste Pause und Empfehlung für genau diesen Melder
            "sensors": _silence_sensors(hass, silence),
        },
        "network": {
            "entities": list(options.get("infrastructure", [])),
            "choices": _entities(hass, ["binary_sensor"]),
        },
        # Messwerte (ADR 0025): sammeln an/aus, Aufbewahrung
        "measure": {
            "enabled": measuring(options),
            "days": measure_days(options),
            "choices": list(MEASURE_DAYS),
        },
        "homecoming": {
            "observe": measuring(options),
            "persons": list(options.get("homecoming_persons", [])),
            "ssids": list(options.get("homecoming_ssids", [])),
            "signals": dict(options.get("homecoming_signals", {})),
            # Personen, für die es Zusatzsignale gibt (Beobachtung und Profil-Automatik)
            "signal_persons": _presence_persons(options),
            "person_choices": _entities(hass, ["person"]),
            "signal_choices": _entities(hass, ["device_tracker", "binary_sensor", "sensor"]),
            # Ankommen/Weggehen je Signal und Person (ADR 0021) und was die Signale gerade sagen
            "presence": _presence_rules(options),
            "default_way": default_way(options),
            # Hinweis bei Widerspruch (ADR 0022)
            "conflict_minutes": conflict_minutes(options),
            "conflict_notify": conflict_notify(options),
            "refresh_on_door": refresh_enabled(options),  # ADR 0027
            # Entfernung für die Annäherung (ADR 0028): eigener Sensor und was gefunden wurde
            "distance": _distances(hass, options),
            "distance_choices": [
                {"id": s.entity_id, "name": display_name(hass, s.entity_id)}
                for s in sorted(hass.states.async_all("sensor"), key=lambda s: s.entity_id)
                if s.attributes.get("device_class") == "distance"
                or s.attributes.get("unit_of_measurement") in ("m", "km", "mi", "ft", "yd")
            ],
            "signal_now": _signal_now(hass, options),
            "directions": _directions(hass, options),
            # „Home Assistant entscheidet“ (ADR 0022): wählbare Entitäten jeder Art
            "trigger_choices": [
                {"id": s.entity_id, "name": display_name(hass, s.entity_id)}
                for s in sorted(
                    hass.states.async_all(
                        [
                            "person",
                            "device_tracker",
                            "input_boolean",
                            "input_select",
                            "binary_sensor",
                            "sensor",
                            "group",
                            "switch",
                        ]
                    ),
                    key=lambda s: display_name(hass, s.entity_id).casefold(),
                )
            ],
            "trigger_now": {
                r.trigger: (st.state if (st := hass.states.get(r.trigger)) else None)
                for r in parse_presence_rules(options).values()
                if r.trigger
            },
            # „Was wäre wenn“ mit den gespeicherten Einstellungen (ADR 0021)
            "whatif": build_whatif(main, options),
            # Wofür die Anwesenheit jeder Person zählt (Profil-Automatik, Rückkehr, Beobachtung)
            "uses": {
                p: [
                    {"kind": kind, "profile": profile_info(options, pid).name if pid else None}
                    for kind, pid in person_uses(options, p)
                ]
                for p in _presence_persons(options)
            },
            # Wer gilt gerade als zuhause/weg und warum (ADR 0016)
            "status": _presence_status(main),
            # Messungen der Beobachtung (Heimkehr, Eingänge, Weggehen) – nur wenn sie läuft
            "measurements": _measurements(main),
            # „weg“ nur mit Beleg (ADR 0015)
            "proof_window": proof.window,
            "proof_accuracy": proof.accuracy,
            "proof_max_window": PROOF_MAX_WINDOW,
            "proof_accuracies": list(ACCURACY_MODES),
            "proof_weak": sorted(proof.weak),
            "proof_weak_window": proof.weak_window,
            "proof_weak_max": PROOF_MAX_WEAK_WINDOW,
            # Signale und Tracker, die als Ortung zählen (Geofence ohne Koordinaten, ADR 0018)
            "proof_geofence": sorted(proof.geofence),
            "geofence_choices": {
                p: _geofence_choices(hass, p, _signals(options, p))
                for p in _presence_persons(options)
            },
            # ohne Ortung und ohne „Tür + Signal“: gilt nie als weg
            "no_fix": [
                display_name(hass, p)
                for p in _presence_persons(options)
                if p not in proof.weak
                and p not in leaves_by_door(options)
                and not locatable(hass, p, _signals(options, p), proof.geofence)
            ],
        },
        "areas": [
            {
                "id": a.area_id,
                "name": a.name,
                "icon": a.icon,
                "profiles": [p["name"] for p in profiles if p["area"] == a.area_id],
            }
            for a in areas.values()
        ],
        "profiles": profiles,
        "settings_page": bool(options.get("settings_page", True)),
        "pin_rules": {
            "master": MASTER_USER_ID in users,
            "code_arm_required": bool(options.get("code_arm_required", False)),
            "end_alarm_without_pin": bool(options.get("end_alarm_without_pin", False)),
            "buttons_without_pin": bool(options.get("buttons_without_pin", False)),
            "card_pin_unlinked": bool(options.get("card_pin_unlinked", True)),
            "pin_users": sorted(
                str(d.get("name") or uid)
                for uid, d in users.items()
                if uid != MASTER_USER_ID and isinstance(d, Mapping) and d.get("pin_digest")
            ),
        },
        "action_codes": {
            "codes": [
                {
                    "id": c.code_id,
                    "name": c.name,
                    "code": c.code,
                    "key": c.key,
                    "keypad": c.keypad,
                    "action": c.action.value,
                    "profile": c.profile,
                }
                for c in sorted(parse_action_codes(options), key=lambda c: c.name.casefold())
            ],
            "keys": list(ACTION_CODE_KEYS),
            "actions": [a.value for a in CodeAction],
            "keypads": keypads,
            "all_keypads": ALL_KEYPADS,
        },
        "controls": {
            "items": [
                {**dict(data), "id": cid, "kind": controls[cid].kind.value}
                for cid, data in options.get("controls", {}).items()
                if cid in controls
            ],
            "learn_minutes": learn_minutes(options),
            "learn_max": MAX_LEARN_MINUTES,
            "choices": _control_choices(hass),
            # Allgemeine Keypads, die sich gemeldet haben, aber nicht angelegt sind (ADR 0012)
            "unknown_keypads": _unknown_keypads(main),
        },
        "cards": build_cards(hass, main),
    }
