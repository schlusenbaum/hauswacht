"""Sichern und wiederherstellen (ADR 0024): ``hauswacht/backup/*``.

- ``export``: Sicherung bauen (gewählte Abschnitte, PINs und Karten nur mit Passwort).
- ``inspect``: Datei prüfen und sagen, was fehlt (schreibt nichts).
- ``apply``: Vorschau (``dry_run``) oder übernehmen – vorher wird der jetzige Stand für
  „Rückgängig“ abgelegt.
- ``undo``: den Stand vor dem letzten Import zurückholen.
- ``status``: ob es etwas zum Rückgängigmachen gibt.

Nur Administratoren; übernehmen und rückgängig nur, wenn alle Bereiche unscharf sind. Es wird
nichts geschaltet, und in Home Assistant wird nichts angelegt oder geändert.
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import instance_id
from homeassistant.helpers.storage import Store
from homeassistant.loader import async_get_integration
from homeassistant.util import dt as dt_util

from .advisor_ws import check
from .const import DOMAIN
from .core.areas import parse_areas
from .core.backup import (
    ADD,
    REPLACE,
    SECTIONS,
    BackupError,
    Merged,
    Reference,
    Selection,
    apply_mapping,
    build_backup,
    chosen_content,
    decrypt,
    inspect,
    merge,
    references,
    suggest,
    summary,
)
from .core.profiles import profile_behaviour, profile_ids, profile_infos
from .core.rules import parse_rules
from .core.sensors import parse_zones
from .core.users import parse_users
from .lookup import main_runtime
from .names import display_name
from .people_settings_ws import ha_user_choices
from .settings_ws import revision

_LOGGER = logging.getLogger(__name__)

WS_EXPORT = f"{DOMAIN}/backup/export"
WS_INSPECT = f"{DOMAIN}/backup/inspect"
WS_APPLY = f"{DOMAIN}/backup/apply"
WS_UNDO = f"{DOMAIN}/backup/undo"
WS_STATUS = f"{DOMAIN}/backup/status"
UNDO_VERSION = 1
MIN_PASSWORD = 8
MAX_CHOICES = 300

SELECTION = vol.Schema(
    {
        vol.Required("sections"): {vol.In(SECTIONS): vol.In((REPLACE, ADD))},
        vol.Optional("profiles"): vol.Any(None, [str]),
    }
)


async def _instance(hass: HomeAssistant) -> str:
    """Kurzer Prüfwert dieser Installation („dasselbe System?“) – keine ID im Klartext."""
    raw = await instance_id.async_get(hass)
    return hashlib.sha256(f"hauswacht-backup:{raw}".encode()).hexdigest()[:16]


def _undo_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    return Store(hass, UNDO_VERSION, f"{DOMAIN}.{entry_id}.backup_undo")


def _language(hass: HomeAssistant) -> str:
    return "de" if (hass.config.language or "").startswith("de") else "en"


def _selection(raw: Mapping[str, Any]) -> Selection:
    profiles = raw.get("profiles")
    return Selection(
        sections=dict(raw["sections"]),
        profiles=frozenset(profiles) if isinstance(profiles, list) else None,
    )


# --- Export -----------------------------------------------------------------


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_EXPORT,
        vol.Required("sections"): [vol.In(SECTIONS)],
        vol.Optional("password"): vol.Any(None, str),
    }
)
@websocket_api.async_response
async def ws_backup_export(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    main = main_runtime(hass)
    if main is None:
        connection.send_error(msg["id"], "not_loaded", "Hauswacht ist nicht geladen.")
        return
    password = msg.get("password") or None
    if password is not None and len(password) < MIN_PASSWORD:
        connection.send_result(msg["id"], {"ok": False, "error": "password_short"})
        return
    integration = await async_get_integration(hass, DOMAIN)
    now = dt_util.now()
    options = dict(main.entry.options)
    instance = await _instance(hass)
    backup = await hass.async_add_executor_job(
        lambda: build_backup(
            options,
            sections=msg["sections"],
            version=str(integration.version),
            created=now.isoformat(timespec="seconds"),
            instance=instance,
            language=_language(hass),
            password=password,
        )
    )
    connection.send_result(
        msg["id"],
        {
            "ok": True,
            "filename": f"hauswacht-sicherung-{now.strftime('%Y-%m-%d')}.json",
            "backup": backup,
        },
    )


# --- Import -----------------------------------------------------------------


def _exists(hass: HomeAssistant, ref: Reference, users: set[str]) -> bool:
    if ref.kind == "entity":
        return (
            hass.states.get(ref.value) is not None
            or er.async_get(hass).async_get(ref.value) is not None
        )
    if ref.kind == "notify":
        return hass.services.has_service("notify", ref.value.split(".", 1)[1])
    if ref.kind == "device":
        return dr.async_get(hass).async_get(ref.value) is not None
    if ref.kind == "user":
        return ref.value in users
    return True


def _choices(hass: HomeAssistant, ref: Reference, users: list[dict[str, str]]) -> list[dict]:
    if ref.kind == "entity":
        domain = ref.value.split(".", 1)[0]
        ids = sorted(
            {s.entity_id for s in hass.states.async_all(domain)}
            | {e for e in er.async_get(hass).entities if e.startswith(f"{domain}.")}
        )
        return [{"id": e, "name": display_name(hass, e)} for e in ids[:MAX_CHOICES]]
    if ref.kind == "notify":
        return [
            {"id": f"notify.{s}", "name": s}
            for s in sorted(hass.services.async_services_for_domain("notify"))
        ][:MAX_CHOICES]
    if ref.kind == "device":
        devices = dr.async_get(hass)
        ids = {e.device_id for e in er.async_get(hass).entities.values() if e.device_id}
        found = [d for d in (devices.async_get(i) for i in ids) if d is not None]
        return sorted(
            ({"id": d.id, "name": d.name_by_user or d.name or d.id} for d in found),
            key=lambda c: c["name"].casefold(),
        )[:MAX_CHOICES]
    if ref.kind == "user":
        return users
    return []


async def _missing(hass: HomeAssistant, content: Mapping[str, Any]) -> list[dict[str, Any]]:
    users = await ha_user_choices(hass)
    user_ids = {u["id"] for u in users}
    missing: list[dict[str, Any]] = []
    for ref in sorted(references(content), key=lambda r: (r.kind, r.value)):
        if _exists(hass, ref, user_ids):
            continue
        choices = _choices(hass, ref, users)
        hint = None
        if ref.kind in ("entity", "notify"):
            hint = suggest(ref.value, [c["id"] for c in choices], lambda e: display_name(hass, e))
        missing.append(
            {"kind": ref.kind, "value": ref.value, "suggestion": hint, "choices": choices}
        )
    return missing


async def _secrets(
    hass: HomeAssistant, raw: Mapping[str, Any], password: str | None
) -> dict[str, Any] | None:
    blob = raw.get("secrets")
    if not isinstance(blob, Mapping) or not password:
        return None
    return await hass.async_add_executor_job(decrypt, blob, password)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_INSPECT,
        vol.Required("backup"): dict,
        vol.Optional("selection"): SELECTION,
        vol.Optional("password"): vol.Any(None, str),
    }
)
@websocket_api.async_response
async def ws_backup_inspect(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    raw = msg["backup"]
    try:
        info = inspect(raw, instance=await _instance(hass))
        if info.has_secrets and msg.get("password"):
            await _secrets(hass, raw, msg["password"])
    except BackupError as err:
        connection.send_result(msg["id"], {"ok": False, "error": err.code})
        return
    integration = await async_get_integration(hass, DOMAIN)
    result: dict[str, Any] = {
        "ok": True,
        "info": {
            "format_version": info.format_version,
            "version": info.version,
            "created": info.created,
            "same_system": info.same_system,
            "sections": list(info.sections),
            "profiles": [{"id": i, "name": n} for i, n in info.profiles],
            "has_secrets": info.has_secrets,
            "newer": _newer(info.version, str(integration.version)),
        },
    }
    if "selection" in msg:
        content = chosen_content(raw, _selection(msg["selection"]))
        result["missing"] = await _missing(hass, content)
    connection.send_result(msg["id"], result)


def _newer(file_version: str, own: str) -> bool:
    """Sicherung aus einer neueren Hauswacht-Version?"""
    from awesomeversion import AwesomeVersion  # noqa: PLC0415

    try:
        return bool(file_version) and AwesomeVersion(file_version) > AwesomeVersion(own)
    except Exception:
        return False


def _validate(options: Mapping[str, Any]) -> None:
    """Dieselben Leser wie im Betrieb – was sie nicht verstehen, fällt hier auf."""
    parse_zones(options)
    profile_infos(options)
    for pid in profile_ids(options):
        profile_behaviour(options, pid)
    parse_rules(options)
    parse_users(options)
    parse_areas(options)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_APPLY,
        vol.Required("backup"): dict,
        vol.Required("selection"): SELECTION,
        vol.Optional("mapping", default={}): {str: vol.Any(None, str)},
        vol.Optional("password"): vol.Any(None, str),
        vol.Optional("revision"): str,
        vol.Optional("dry_run", default=True): bool,
    }
)
@websocket_api.async_response
async def ws_backup_apply(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    main = main_runtime(hass)
    if main is None:
        connection.send_error(msg["id"], "not_loaded", "Hauswacht ist nicht geladen.")
        return
    entry = main.entry
    raw = msg["backup"]
    selection = _selection(msg["selection"])
    integration = await async_get_integration(hass, DOMAIN)
    try:
        info = inspect(raw, instance=await _instance(hass))
        if _newer(info.version, str(integration.version)):
            raise BackupError("too_new")
        secrets = await _secrets(hass, raw, msg.get("password"))
        content = apply_mapping(chosen_content(raw, selection), msg["mapping"])
        merged: Merged = merge(
            entry.options, content, selection, secrets=secrets, language=_language(hass)
        )
        _validate(merged.options)
    except BackupError as err:
        connection.send_result(msg["id"], {"ok": False, "error": err.code})
        return
    except Exception:
        _LOGGER.exception("Sicherung konnte nicht übernommen werden")
        connection.send_result(msg["id"], {"ok": False, "error": "invalid"})
        return
    if msg["dry_run"]:
        before = {f["code"] + f.get("key", "") for f in check(hass, main, entry.options, "de")}
        lang = _language(hass)
        findings = [
            f
            for f in check(hass, main, merged.options, lang)
            if f["level"] != "tip" and f["code"] + f.get("key", "") not in before
        ]
        connection.send_result(
            msg["id"],
            {
                "ok": True,
                "revision": revision(entry.options),
                "changed": summary(entry.options, merged.options),
                "added": merged.added,
                "notes": [{"code": c, **v} for c, v in merged.notes],
                "findings": findings,
                "secrets": secrets is not None,
            },
        )
        return
    if not main.all_disarmed:
        connection.send_result(msg["id"], {"ok": False, "error": "disarm_first"})
        return
    if msg.get("revision") != revision(entry.options):
        connection.send_result(msg["id"], {"ok": False, "error": "changed_elsewhere"})
        return
    await _undo_store(hass, entry.entry_id).async_save(
        {"created": dt_util.now().isoformat(timespec="seconds"), "options": dict(entry.options)}
    )
    hass.config_entries.async_update_entry(entry, options=merged.options)
    connection.send_result(msg["id"], {"ok": True, "revision": revision(entry.options)})


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): WS_UNDO})
@websocket_api.async_response
async def ws_backup_undo(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    main = main_runtime(hass)
    if main is None:
        connection.send_error(msg["id"], "not_loaded", "Hauswacht ist nicht geladen.")
        return
    if not main.all_disarmed:
        connection.send_result(msg["id"], {"ok": False, "error": "disarm_first"})
        return
    store = _undo_store(hass, main.entry.entry_id)
    saved = await store.async_load()
    if not saved or not isinstance(saved.get("options"), dict):
        connection.send_result(msg["id"], {"ok": False, "error": "nothing_to_undo"})
        return
    await store.async_remove()
    hass.config_entries.async_update_entry(main.entry, options=saved["options"])
    connection.send_result(msg["id"], {"ok": True})


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): WS_STATUS})
@websocket_api.async_response
async def ws_backup_status(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    main = main_runtime(hass)
    saved = await _undo_store(hass, main.entry.entry_id).async_load() if main else None
    connection.send_result(
        msg["id"],
        {
            "undo": bool(saved and saved.get("options")),
            "undo_created": (saved or {}).get("created"),
            "sections": list(SECTIONS),
            "min_password": MIN_PASSWORD,
        },
    )


def async_register_backup_websocket(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_backup_export)
    websocket_api.async_register_command(hass, ws_backup_inspect)
    websocket_api.async_register_command(hass, ws_backup_apply)
    websocket_api.async_register_command(hass, ws_backup_undo)
    websocket_api.async_register_command(hass, ws_backup_status)
