"""Gemeinsame Prüfung (ADR 0017): Fakten aus Home Assistant sammeln und der Websocket-Befehl.

Die Regeln stehen im Paket ``core/advisor/``. Hier wird nur eingesammelt, was dafür aus Home
Assistant kommt: wer geortet werden kann, wer ein Richtungs-Signal hat, die Eingangstüren je
Profil und die Messwerte der Heimkehr-Beobachtung.

``hauswacht/advisor/check`` prüft die gespeicherten Einstellungen – oder, mit ``action`` und
``data``, die Einstellungen, wie sie **nach** dieser Änderung wären. Gerechnet wird mit derselben
Logik wie beim Speichern (``apply_change``), gespeichert wird nichts. So zeigen die Seitenblätter
Hinweise schon vor dem Speichern. Der Befehl schaltet nichts und ändert nichts.

``hauswacht/advisor/scenarios`` rechnet die Szenario-Vorschau (``core/scenarios.py``) mit den
gespeicherten Einstellungen – nur gerechnet, nichts geschaltet.

``hauswacht/advisor/apply`` übernimmt **einen** Vorschlag aus dem Check-up (Reiter „Assistent“).
Sicherungen:

- nur Administratoren, nur wenn alle Bereiche unscharf sind und die Revision stimmt;
- nur ein Vorschlag, den der Assistent **gerade jetzt** selbst macht (nichts Beliebiges);
- Vorschläge, die die Anlage nachgiebiger machen (``weakens``), nur mit ``confirm``;
- gespeichert wird über dieselbe Logik wie im Seitenblatt (``profile_save`` bzw.
  ``homecoming_save``) – mit allen ihren Prüfungen.

Auch dieser Befehl ändert nur Einstellungen; er schaltet nichts und löst keine Sirene aus.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .approach_distance import has_source as has_distance
from .approach_distance import manual_sensors
from .const import DOMAIN
from .core.advisor import (
    LEVELS,
    Facts,
    Measured,
    advise,
    automation_findings,
    find_fix,
    patch,
)
from .core.automation import parse_automation, person_value
from .core.away_proof import parse_proof_settings
from .core.changes import Change
from .core.conflicts import conflict_minutes, summary
from .core.homecoming import DIRECTION_AWAY, DIRECTION_HOME, DIRECTION_NEUTRAL, door_proof_advice
from .core.homecoming import entry_stats as entry_stats_of
from .core.presence_rules import MODE_HA, ha_value, parse_presence_rules
from .core.presence_rules import person_signals as _signals
from .core.profiles import active_options, profile_behaviour, profile_ids
from .core.reactions import FIRE_DEVICE_CLASSES
from .core.returning import parse_return
from .core.scenarios import scenarios
from .core.sensor_types import SensorType, default_type, excluded_sensors
from .core.sensors import parse_zones, resolve_zones
from .core.tilt import effective_types
from .names import plain_name
from .presence_proof import frozen_locations, ha_raw, locatable

# So lange muss die an/aus-Entität der Person widersprechen, bis „Werte verdreht?“ kommt
INVERTED_AFTER = 10 * 60

_LOGGER = logging.getLogger(__name__)

WS_CHECK = f"{DOMAIN}/advisor/check"
WS_APPLY_FIX = f"{DOMAIN}/advisor/apply"
WS_SCENARIOS = f"{DOMAIN}/advisor/scenarios"
WS_PRESENCE = f"{DOMAIN}/presence/status"
# Nur diese Änderungen lassen sich vorab prüfen (Seitenblätter Profil und Anwesenheit)
CHECK_ACTIONS = ("profile_save", "homecoming_save")
_DIRECTIONS = DIRECTION_HOME | DIRECTION_AWAY | DIRECTION_NEUTRAL


def _persons(options: Mapping[str, Any]) -> list[str]:
    found = [p for p in options.get("homecoming_persons", []) if isinstance(p, str)]
    found.extend(p for p in options.get("away_proof_weak", []) or [] if isinstance(p, str))
    for pid in profile_ids(options):
        found.extend(parse_automation(options, pid).away_persons)
        found.extend(parse_return(options, pid).persons)
    return list(dict.fromkeys(found))


def _has_direction(hass: HomeAssistant, signals: tuple[str, ...]) -> bool:
    return any(
        (state := hass.states.get(entity_id)) is not None and state.state in _DIRECTIONS
        for entity_id in signals
    )


def _members(
    hass: HomeAssistant, options: Mapping[str, Any]
) -> tuple[dict[str, tuple[str, ...]], dict[str, tuple[str, ...]]]:
    """Eingangstüren und Fenster je Profil (Melder der Meldergruppen, ohne Ausgenommene)."""
    from .runtime_common import device_class_of, entities_by_label  # noqa: PLC0415 – Import-Kreis

    zones = parse_zones(options)
    labels = entities_by_label(hass)
    types = effective_types(options)
    doors: dict[str, tuple[str, ...]] = {}
    windows: dict[str, tuple[str, ...]] = {}
    for pid in profile_ids(options):
        members = resolve_zones(profile_behaviour(options, pid).zones, zones, labels)
        members -= excluded_sensors(options, pid)
        kinds = {e: types.get(e, default_type(e, device_class_of(hass, e))) for e in members}
        doors[pid] = tuple(sorted(e for e, t in kinds.items() if t == SensorType.DOOR))
        windows[pid] = tuple(sorted(e for e, t in kinds.items() if t == SensorType.WINDOW))
    return doors, windows


def _measured(main: Any) -> tuple[dict[str, Measured], dict[str, Measured]]:
    observer = getattr(main, "homecoming", None)
    if observer is None or not observer.enabled:
        return {}, {}

    def when(at: float | None) -> str:
        return observer._when(at, year=False) if at else ""

    entry = {
        door: Measured(
            v["recommended_entry_delay"], v["max_seconds"], v["in_time"], when(v.get("max_at"))
        )
        for door, v in entry_stats_of(observer.entry_timings()).items()
        if v.get("recommended_entry_delay") is not None
    }
    proof = {
        person: Measured(
            v["recommended_entry_delay"],
            v["longest_after_door"],
            v["with_door"],
            when(v.get("longest_at")),
        )
        for person, v in door_proof_advice(observer.stats()).items()
    }
    return entry, proof


def build_facts(
    hass: HomeAssistant,
    main: Any,
    options: Mapping[str, Any],
    extra_persons: tuple[str, ...] = (),
) -> Facts:
    """Fakten für die Prüfung; ``extra_persons``: zusätzlich (alle Personen fürs Einrichten)."""
    persons = list(dict.fromkeys([*_persons(options), *extra_persons]))
    geofence = parse_proof_settings(options).geofence
    entry, proof = _measured(main)
    doors, windows = _members(hass, options)
    frozen = {p: f for p in persons if (f := frozen_locations(hass, p, _signals(options, p)))}
    names = {p: plain_name(hass, p) for p in persons}
    for pid in profile_ids(options):
        if entity := parse_automation(options, pid).away_entity:
            names[entity] = plain_name(hass, entity)
    names.update({e: plain_name(hass, e) for f in frozen.values() for e in f})
    for group in (doors, windows):
        names.update({e: plain_name(hass, e) for ids in group.values() for e in ids})
    fire = _fire_stuck(hass)
    names.update({e: plain_name(hass, e) for e in fire})
    return Facts(
        located=frozenset(p for p in persons if locatable(hass, p, _signals(options, p), geofence)),
        geofenced=frozenset(p for p in persons if _geofenced(hass, p, geofence)),
        direction=frozenset(p for p in persons if _has_direction(hass, _signals(options, p))),
        # ADR 0028: Richtung ohne bekannte Entfernung, und flatternde Richtungssensoren
        no_distance=frozenset(
            p
            for p in persons
            if not has_distance(hass, p, _signals(options, p), manual_sensors(options))
        ),
        approach_noise=_approach_noise(main),
        entry_doors=doors,
        windows=windows,
        entry_needed=entry,
        proof_needed=proof,
        frozen=frozen,
        names=names,
        conflicts=_conflict_summary(main, options),
        conflict_minutes=conflict_minutes(options),
        leave_needed=_leave_needed(main),
        inverted=_inverted(hass, options),
        persons=tuple(_automation_persons(options)),
        fire_stuck=fire,
    )


FIRE_STUCK_SECONDS = 2 * 3600  # so lange „an“ – vermutlich kein echter Brand (0.75)


def _fire_stuck(hass: HomeAssistant) -> dict[str, tuple[float, str]]:
    """Brand-/Hitzemelder, die seit über zwei Stunden „an“ sind (sperren alle Sirenen)."""
    now = dt_util.utcnow()
    found: dict[str, tuple[float, str]] = {}
    for state in hass.states.async_all("binary_sensor"):
        device_class = state.attributes.get("device_class")
        if device_class not in FIRE_DEVICE_CLASSES or state.state != "on":
            continue
        seconds = (now - state.last_changed).total_seconds()
        if seconds >= FIRE_STUCK_SECONDS:
            found[state.entity_id] = (seconds, str(device_class))
    return found


def _automation_persons(options: Mapping[str, Any]) -> list[str]:
    found: list[str] = []
    for pid in profile_ids(options):
        found.extend(parse_automation(options, pid).away_persons)
        found.extend(parse_return(options, pid).persons)
    return list(dict.fromkeys(found))


def _inverted(hass: HomeAssistant, options: Mapping[str, Any]) -> dict[str, tuple[bool, str]]:
    """„Werte verdreht?“ (Nachtrag 0.68): an/aus-Entität und Person widersprechen sich, und
    beide stehen seit über 10 Minuten so."""
    now = dt_util.utcnow().timestamp()
    found: dict[str, tuple[bool, str]] = {}
    for person, rule in parse_presence_rules(options).items():
        entity = rule.trigger
        if entity is None or entity == person or rule.trigger_attr or rule.trigger_home:
            continue
        if entity.split(".")[0] not in ("binary_sensor", "input_boolean", "switch"):
            continue
        state, own = hass.states.get(entity), hass.states.get(person)
        if state is None or own is None or state.state not in ("on", "off"):
            continue
        says, real = ha_value(ha_raw(hass, rule), rule), person_value(own.state)
        if says is None or real is None or says == real:
            continue
        since = max(state.last_changed.timestamp(), own.last_changed.timestamp())
        if now - since >= INVERTED_AFTER:
            found[person] = (rule.trigger_away == ("on",), state.state)
    return found


def _leave_needed(main: Any) -> dict[str, int]:
    """Gemessen: Minuten, bis beim Weggehen alle Signale „weg“ sagen (ab genug Messungen)."""
    observer = getattr(main, "homecoming", None)
    if observer is None or not observer.enabled:
        return {}
    return {
        person: int(v["needed_minutes"])
        for person, v in observer.departure_advice().items()
        if v.get("status") != "few" and v.get("needed_minutes") is not None
    }


def _approach_noise(main: Any) -> dict[str, int]:
    """„Nähert sich“ weit weg von zuhause, letzte 24 h (alle Bereiche)."""
    found: dict[str, int] = {}
    for area in getattr(main, "areas", {}).values():
        runner = getattr(area, "automation", None)
        if runner is not None and hasattr(runner, "approach_noise"):
            for person, count in runner.approach_noise().items():
                found[person] = max(found.get(person, 0), count)
    return found


def _conflict_summary(main: Any, options: Mapping[str, Any]) -> dict[str, Any]:
    """Rückblick „Hinweis bei Widerspruch“ aller Bereiche (letzte 14 Tage)."""
    history: list[dict[str, Any]] = []
    for area in getattr(main, "areas", {}).values():
        watch = getattr(getattr(area, "automation", None), "conflicts", None)
        if watch is not None:
            history.extend(watch.history)
    # Wer jetzt „Einfach“ hat, kann nicht mehr widersprechen – alte Einträge sind erledigt (0.72.1)
    persons = tuple(sorted({str(item.get("person")) for item in history}))
    rules = parse_presence_rules(options, persons)
    simple = {p for p, rule in rules.items() if rule.mode == MODE_HA}
    return summary(history, dt_util.utcnow().timestamp(), skip=simple)


def _geofenced(hass: HomeAssistant, person: str, geofence: frozenset[str]) -> bool:
    """Hat die Person einen Geofence- oder Vorlagen-Tracker? Dann passt meist „Home Assistant
    entscheidet“ besser (ADR 0022: Vorlagen-Tracker mit festen Koordinaten)."""
    state = hass.states.get(person)
    trackers = state.attributes.get("device_trackers", []) if state is not None else []
    if not isinstance(trackers, list):
        return False
    registry = er.async_get(hass)
    for tracker in trackers:
        if not isinstance(tracker, str):
            continue
        if tracker in geofence:
            return True
        entry = registry.async_get(tracker)
        if entry is not None and entry.platform == "template":
            return True
    return False


def check(
    hass: HomeAssistant,
    main: Any,
    options: Mapping[str, Any],
    language: str,
    automations: bool = True,
) -> list[dict[str, Any]]:
    """``automations``: auch Automationen mit Hauswacht prüfen (ADR 0026) – nicht im Export,
    damit deren Namen dort nicht auftauchen."""
    active = active_options(options)  # ausgeschaltete Profile prüft der Check-up nicht
    found = advise(active, build_facts(hass, main, active), language)
    if automations:
        found.extend(_automation_findings(hass, main, options, language))
    return sorted(found, key=lambda f: LEVELS.index(f["level"]))


def _automation_findings(
    hass: HomeAssistant, main: Any, options: Mapping[str, Any], language: str
) -> list[dict[str, Any]]:
    from .automations_ws import collect  # noqa: PLC0415 – Kreis vermeiden

    try:
        refs = collect(hass, main)
    except Exception:
        _LOGGER.debug("Hauswacht: Automationen nicht lesbar", exc_info=True)
        return []
    return automation_findings(refs, options, main.entry.options, language)


def _language(hass: HomeAssistant, wanted: str | None) -> str:
    if wanted in ("de", "en"):
        return wanted
    return "de" if (hass.config.language or "").startswith("de") else "en"


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_CHECK,
        vol.Optional("action"): vol.In(CHECK_ACTIONS),
        vol.Optional("data", default={}): dict,
        vol.Optional("language"): str,
    }
)
@callback
def ws_advisor_check(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    from .lookup import main_runtime  # noqa: PLC0415
    from .settings_ws import apply_change  # noqa: PLC0415

    main = main_runtime(hass)
    if main is None:
        connection.send_error(msg["id"], "not_loaded", "Hauswacht ist nicht geladen.")
        return
    options: Mapping[str, Any] = main.entry.options
    item = None
    if action := msg.get("action"):
        # Wie nach dem Speichern – berechnet, nicht gespeichert
        change = apply_change(hass, main, action, msg["data"])
        if not change.ok or change.options is None:
            connection.send_result(msg["id"], {"findings": [], "errors": dict(change.errors)})
            return
        options = change.options
        item = change.item_id  # z. B. die ID eines neuen Profils
    language = _language(hass, msg.get("language"))
    connection.send_result(
        msg["id"], {"findings": check(hass, main, options, language), "item": item}
    )


def homecoming_payload(options: Mapping[str, Any]) -> dict[str, Any]:
    """Formular „Anwesenheit“ aus den gespeicherten Einstellungen (wie das Seitenblatt)."""
    proof = parse_proof_settings(options)
    signals = options.get("homecoming_signals", {})
    return {
        "observe": bool(options.get("homecoming_observe", False)),
        "persons": list(options.get("homecoming_persons", []) or []),
        "ssids": list(options.get("homecoming_ssids", []) or []),
        "signals": {k: list(v) for k, v in signals.items()} if isinstance(signals, Mapping) else {},
        "proof_window": proof.window,
        "proof_accuracy": proof.accuracy,
        "proof_weak": sorted(proof.weak),
        "proof_weak_window": proof.weak_window,
        "proof_geofence": sorted(proof.geofence),
        "conflict_minutes": conflict_minutes(options),
        "conflict_notify": options.get("presence_conflict_notify") is True,
    }


def fix_change(hass: HomeAssistant, main: Any, fix: Mapping[str, Any]) -> Change:
    """Den Vorschlag ins passende Formular eintragen und wie beim Speichern rechnen."""
    from .profile_settings_ws import profile_payload  # noqa: PLC0415
    from .settings_ws import apply_change  # noqa: PLC0415

    options = main.entry.options
    path, op, value = str(fix["path"]), str(fix["op"]), fix["value"]
    if fix.get("profile"):
        if fix["profile"] not in options.get("profiles", {}):
            return Change(errors={"base": "unknown_profile"})
        form = profile_payload(options, str(fix["profile"]))
        patch(form, path, op, value)
        return apply_change(hass, main, "profile_save", form)
    if path == "presence_way":
        # „Home Assistant entscheidet“ für eine Person (ADR 0022)
        from .system_settings_ws import _presence_rules  # noqa: PLC0415

        form = homecoming_payload(options)
        presence = _presence_rules(options)
        rule = dict(presence.get(str(value)) or {})
        rule["mode"] = "ha"
        rule["trigger"] = rule.get("trigger") or str(value)
        presence[str(value)] = rule
        form["presence"] = presence
        return apply_change(hass, main, "homecoming_save", form)
    if path == "presence_invert":
        # „Werte umkehren (an = weg)“ (Nachtrag 0.68): „weg“-Wert on bzw. Standard
        from .system_settings_ws import _presence_rules  # noqa: PLC0415

        form = homecoming_payload(options)
        presence = _presence_rules(options)
        rule = dict(presence.get(str(value)) or {})
        rule["trigger_away"] = ["on"] if op == "add" else []
        presence[str(value)] = rule
        form["presence"] = presence
        return apply_change(hass, main, "homecoming_save", form)
    if path != "away_proof_weak":
        return Change(errors={"base": "unknown_fix"})
    form = homecoming_payload(options)
    patch(form, "proof_weak", op, value)
    return apply_change(hass, main, "homecoming_save", form)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_APPLY_FIX,
        vol.Required("revision"): str,
        vol.Required("fix"): dict,
        vol.Optional("confirm", default=False): bool,
        vol.Optional("language"): str,
    }
)
@callback
def ws_advisor_apply(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    from .lookup import main_runtime  # noqa: PLC0415
    from .settings_ws import revision  # noqa: PLC0415

    main = main_runtime(hass)
    if main is None:
        connection.send_error(msg["id"], "not_loaded", "Hauswacht ist nicht geladen.")
        return
    entry = main.entry
    if not main.all_disarmed:
        connection.send_result(msg["id"], {"ok": False, "errors": {"base": "disarm_first"}})
        return
    if msg["revision"] != revision(entry.options):
        connection.send_result(msg["id"], {"ok": False, "errors": {"base": "changed_elsewhere"}})
        return
    language = _language(hass, msg.get("language"))
    found = find_fix(check(hass, main, entry.options, language, automations=False), msg["fix"])
    if found is None:
        # Nicht (mehr) vorgeschlagen – z. B. inzwischen behoben
        connection.send_result(msg["id"], {"ok": False, "errors": {"base": "fix_not_offered"}})
        return
    _finding, fix = found
    if fix["weakens"] and not msg["confirm"]:
        connection.send_result(msg["id"], {"ok": False, "errors": {"base": "confirm_needed"}})
        return
    change = fix_change(hass, main, fix)
    if not change.ok or change.options is None:
        connection.send_result(msg["id"], {"ok": False, "errors": dict(change.errors)})
        return
    hass.config_entries.async_update_entry(entry, options=change.options)
    connection.send_result(msg["id"], {"ok": True, "revision": revision(entry.options)})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): WS_SCENARIOS, vol.Optional("language"): str}
)
@callback
def ws_advisor_scenarios(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Szenario-Vorschau „Was passiert, wenn …?“ – nur gerechnet, nichts geschaltet."""
    from .lookup import main_runtime  # noqa: PLC0415

    main = main_runtime(hass)
    if main is None:
        connection.send_error(msg["id"], "not_loaded", "Hauswacht ist nicht geladen.")
        return
    options = main.entry.options
    facts = build_facts(hass, main, options)
    language = _language(hass, msg.get("language"))
    connection.send_result(
        msg["id"], {"scenarios": scenarios(active_options(options), facts, language)}
    )


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): WS_PRESENCE})
@callback
def ws_presence_status(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """„Wer gilt gerade als zuhause?“ – jetzt, mit Grund und was fehlt (ADR 0018). Nur lesen."""
    from .lookup import main_runtime  # noqa: PLC0415

    main = main_runtime(hass)
    if main is None:
        connection.send_error(msg["id"], "not_loaded", "Hauswacht ist nicht geladen.")
        return
    connection.send_result(msg["id"], main.presence_overview())


@callback
def async_register_advisor_websocket(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_advisor_check)
    websocket_api.async_register_command(hass, ws_advisor_apply)
    websocket_api.async_register_command(hass, ws_advisor_scenarios)
    websocket_api.async_register_command(hass, ws_presence_status)
