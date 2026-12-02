"""Automationen mit Hauswacht (ADR 0026) – nur lesen.

``hauswacht/automations/list`` zeigt, welche Automationen und Skripte Hauswacht benutzen: eine
Hauswacht-Entität nennen (auch in Templates) oder auf ``hauswacht_event`` reagieren. Hauswacht
schaltet und ändert dabei nichts – die Seite verlinkt nur in den Editor von Home Assistant.

Gelesen wird die Konfiguration, die Home Assistant geladen hat (``raw_config`` der Automation
bzw. des Skripts). Das kostet nur etwas, wenn die Liste oder der Check-up geöffnet wird – es gibt
keinen dauernden Listener.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .core.automation_usage import scan, unknown_profiles
from .core.profiles import profile_ids, profile_infos

_LOGGER = logging.getLogger(__name__)

WS_LIST = f"{DOMAIN}/automations/list"
KINDS = ("automation", "script")


def _ours(hass: HomeAssistant, main: Any) -> tuple[frozenset[str], frozenset[str]]:
    """Entitäten von Hauswacht und die Auswahl-Entitäten „Profil“."""
    registry = er.async_get(hass)
    entries = er.async_entries_for_config_entry(registry, main.entry.entry_id)
    ours = frozenset(e.entity_id for e in entries)
    selects = frozenset(
        e.entity_id for e in entries if e.domain == "select" and e.translation_key == "profile"
    )
    return ours, selects


def _entities(hass: HomeAssistant, kind: str) -> list[Any]:
    component = hass.data.get(kind)
    entities = getattr(component, "entities", None)
    return list(entities) if entities is not None else []


def _referenced(entity: Any) -> set[str]:
    try:
        found = entity.referenced_entities
    except Exception:  # fremder Code – nie die Liste kaputt machen
        return set()
    if not isinstance(found, (set, frozenset)):
        return set()
    return {e for e in found if isinstance(e, str)}


def _edit_id(kind: str, entity: Any, config: Any) -> str | None:
    """ID für den Editor (``/config/automation/edit/<id>``), wenn es eine gibt."""
    if kind == "automation":
        if isinstance(config, Mapping) and config.get("id") is not None:
            return str(config["id"])
        return None
    return str(entity.entity_id).split(".", 1)[1]


def collect(hass: HomeAssistant, main: Any) -> list[dict[str, Any]]:
    """Alle Automationen und Skripte, die Hauswacht benutzen."""
    ours, selects = _ours(hass, main)
    existing = frozenset(hass.states.async_entity_ids()) | ours
    names = [i.name for i in profile_infos(main.entry.options)]
    found: list[dict[str, Any]] = []
    for kind in KINDS:
        for entity in _entities(hass, kind):
            try:
                config = getattr(entity, "raw_config", None)
                usage = scan(
                    config,
                    ours=ours,
                    existing=existing,
                    selects=selects,
                    referenced=_referenced(entity),
                    profile_names=names,
                )
            except Exception:
                _LOGGER.debug("Hauswacht: %s nicht lesbar", getattr(entity, "entity_id", "?"))
                continue
            if not usage.uses:
                continue
            state = hass.states.get(entity.entity_id)
            attributes = state.attributes if state is not None else {}
            last = attributes.get("last_triggered")
            found.append(
                {
                    "kind": kind,
                    "entity_id": entity.entity_id,
                    "name": str(attributes.get("friendly_name") or entity.entity_id),
                    # Skripte sind „off“, solange sie nicht laufen – zählen trotzdem als an
                    "on": kind == "script" or (state is not None and state.state != "off"),
                    "state": state.state if state is not None else "unavailable",
                    "last": last.isoformat() if hasattr(last, "isoformat") else last,
                    "edit_id": _edit_id(kind, entity, config),
                    "entities": list(usage.entities),
                    "event": usage.event,
                    "profiles": list(usage.profiles),
                    "missing": list(usage.missing),
                }
            )
    return sorted(found, key=lambda r: (r["kind"], r["name"].casefold()))


def payload(hass: HomeAssistant, main: Any) -> dict[str, Any]:
    refs = collect(hass, main)
    options = main.entry.options
    known = [i.name for i in profile_infos(options)] + list(profile_ids(options))
    names = {e: _name(hass, e) for r in refs for e in r["entities"]}
    for ref in refs:
        ref["unknown_profiles"] = unknown_profiles(ref["profiles"], known)
    return {"items": refs, "names": names}


def _name(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    return str(state.attributes.get("friendly_name") or entity_id) if state else entity_id


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): WS_LIST})
@callback
def ws_automations_list(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    from .settings_ws import _main  # noqa: PLC0415 – Kreis vermeiden

    main = _main(hass)
    if main is None:
        connection.send_error(msg["id"], "not_loaded", "Hauswacht ist nicht geladen.")
        return
    connection.send_result(msg["id"], payload(hass, main))


def async_register_automations_websocket(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_automations_list)
