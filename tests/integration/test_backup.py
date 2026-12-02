"""Integrationstests: Sichern und wiederherstellen (ADR 0024).

Es wird nichts geschaltet; Sirenen und Geräte werden nicht angesprochen.
"""

from __future__ import annotations

import json
from typing import Any

from homeassistant.components.alarm_control_panel import AlarmControlPanelState
from homeassistant.core import HomeAssistant

from .conftest import make_entry, setup_entry

DOOR = "binary_sensor.haustuer"
GONE = "binary_sensor.alte_tuer"

OPTIONS = {
    "users": {"clara": {"name": "Clara", "pin_salt": "c2FsdA", "pin_digest": "abcdef0123"}},
    "action_codes": {"licht": {"name": "Licht", "code": "7777", "key": "home"}},
}


async def _ws(hass: HomeAssistant, hass_ws_client: Any, **msg: Any) -> Any:
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(msg)
    response = await client.receive_json()
    assert response["success"], response
    return response["result"]


async def test_export_without_and_with_password(hass: HomeAssistant, hass_ws_client: Any) -> None:
    hass.states.async_set(DOOR, "off")
    await setup_entry(hass, make_entry(OPTIONS))
    plain = await _ws(
        hass, hass_ws_client, type="hauswacht/backup/export", sections=["users", "controls"]
    )
    assert plain["ok"]
    assert plain["filename"].startswith("hauswacht-sicherung-")
    text = json.dumps(plain["backup"])
    assert "abcdef0123" not in text
    assert "7777" not in text
    assert "secrets" not in plain["backup"]
    short = await _ws(
        hass, hass_ws_client, type="hauswacht/backup/export", sections=["users"], password="kurz"
    )
    assert short == {"ok": False, "error": "password_short"}
    locked = await _ws(
        hass,
        hass_ws_client,
        type="hauswacht/backup/export",
        sections=["users", "controls"],
        password="langes-passwort",
    )
    assert "abcdef0123" not in json.dumps(locked["backup"])
    assert locked["backup"]["secrets"]["cipher"] == "aes-256-gcm"


async def test_inspect_apply_and_undo(hass: HomeAssistant, hass_ws_client: Any) -> None:
    hass.states.async_set(DOOR, "off")
    await setup_entry(hass, make_entry(OPTIONS))
    backup = (
        await _ws(hass, hass_ws_client, type="hauswacht/backup/export", sections=["sensors"])
    )["backup"]
    # Die Sicherung bekommt eine Gruppe mit einer Tür, die es hier nicht gibt
    backup["sections"]["sensors"]["zones"] = {
        "neu": {"name": "Neue Gruppe", "entities": [DOOR, GONE]}
    }
    selection = {"sections": {"sensors": "replace"}}
    info = await _ws(
        hass, hass_ws_client, type="hauswacht/backup/inspect", backup=backup, selection=selection
    )
    assert info["ok"]
    assert info["info"]["same_system"]
    assert [m["value"] for m in info["missing"]] == [GONE]
    preview = await _ws(
        hass,
        hass_ws_client,
        type="hauswacht/backup/apply",
        backup=backup,
        selection=selection,
        mapping={GONE: None},
    )
    assert preview["ok"]
    assert "zones" in preview["changed"]["sensors"]
    done = await _ws(
        hass,
        hass_ws_client,
        type="hauswacht/backup/apply",
        backup=backup,
        selection=selection,
        mapping={GONE: None},
        revision=preview["revision"],
        dry_run=False,
    )
    assert done["ok"], done
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries("hauswacht")[0]
    assert entry.options["zones"]["neu"]["entities"] == [DOOR]
    assert entry.options["users"]["clara"]["pin_digest"] == "abcdef0123"  # unberührt
    status = await _ws(hass, hass_ws_client, type="hauswacht/backup/status")
    assert status["undo"]
    assert (await _ws(hass, hass_ws_client, type="hauswacht/backup/undo"))["ok"]
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries("hauswacht")[0]
    assert "neu" not in entry.options.get("zones", {})
    assert not (await _ws(hass, hass_ws_client, type="hauswacht/backup/status"))["undo"]


async def test_apply_refused_while_armed(hass: HomeAssistant, hass_ws_client: Any) -> None:
    hass.states.async_set(DOOR, "off")
    await setup_entry(hass, make_entry(OPTIONS))
    backup = (await _ws(hass, hass_ws_client, type="hauswacht/backup/export", sections=["system"]))[
        "backup"
    ]
    await hass.services.async_call(
        "alarm_control_panel",
        "alarm_arm_away",
        {"entity_id": "alarm_control_panel.hauswacht"},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert hass.states.get("alarm_control_panel.hauswacht").state != (
        AlarmControlPanelState.DISARMED
    )
    selection = {"sections": {"system": "replace"}}
    preview = await _ws(
        hass, hass_ws_client, type="hauswacht/backup/apply", backup=backup, selection=selection
    )
    result = await _ws(
        hass,
        hass_ws_client,
        type="hauswacht/backup/apply",
        backup=backup,
        selection=selection,
        revision=preview["revision"],
        dry_run=False,
    )
    assert result == {"ok": False, "error": "disarm_first"}


async def test_foreign_file_and_wrong_password(hass: HomeAssistant, hass_ws_client: Any) -> None:
    await setup_entry(hass, make_entry(OPTIONS))
    bad = await _ws(hass, hass_ws_client, type="hauswacht/backup/inspect", backup={"x": 1})
    assert bad == {"ok": False, "error": "not_a_backup"}
    locked = (
        await _ws(
            hass,
            hass_ws_client,
            type="hauswacht/backup/export",
            sections=["users"],
            password="richtiges-passwort",
        )
    )["backup"]
    wrong = await _ws(
        hass,
        hass_ws_client,
        type="hauswacht/backup/inspect",
        backup=locked,
        password="falsches-passwort",
    )
    assert wrong == {"ok": False, "error": "wrong_password"}
