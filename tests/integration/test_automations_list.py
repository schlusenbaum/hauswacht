"""Integrationstests: Automationen mit Hauswacht (ADR 0026) – nur lesen.

Die Automationen werden nie ausgelöst (Auslöser: ein Ereignis, das niemand sendet); es wird
nichts geschaltet.
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from .conftest import PANEL, make_entry, setup_entry

NEVER = {"trigger": "event", "event_type": "hauswacht_test_nie"}

AUTOMATIONS = [
    {
        "id": "tuer_abschliessen",
        "alias": "Haustür abschließen",
        "triggers": [NEVER],
        "conditions": [
            {
                "condition": "template",
                "value_template": "{{ state_attr('" + PANEL + "', 'profile_name') "
                "in ['Abwesend', 'Gibtsnicht'] }}",
            }
        ],
        "actions": [{"delay": {"seconds": 1}}],
    },
    {
        "id": "auf_ereignis",
        "alias": "Bei Hauswacht-Ereignis",
        "triggers": [{"trigger": "event", "event_type": "hauswacht_event"}],
        "conditions": [{"condition": "template", "value_template": "{{ false }}"}],
        "actions": [{"delay": {"seconds": 1}}],
    },
    {
        "id": "fremd",
        "alias": "Flurlicht",
        "triggers": [NEVER],
        "actions": [{"delay": {"seconds": 1}}],
    },
]

# Wird nie gestartet – nur gelesen
SCRIPTS = {
    "urlaub_scharf": {
        "alias": "Urlaub scharf",
        "sequence": [
            {
                "action": "hauswacht.arm",
                "target": {"entity_id": PANEL},
                "data": {"profile": "Ferien"},
            }
        ],
    }
}


async def _ws(hass: HomeAssistant, hass_ws_client: Any, **msg: Any) -> Any:
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(msg)
    response = await client.receive_json()
    assert response["success"], response
    return response["result"]


async def test_list_and_checkup(hass: HomeAssistant, hass_ws_client: Any) -> None:
    await setup_entry(hass, make_entry())
    assert await async_setup_component(hass, "automation", {"automation": AUTOMATIONS})
    assert await async_setup_component(hass, "script", {"script": SCRIPTS})
    await hass.async_block_till_done()

    result = await _ws(hass, hass_ws_client, type="hauswacht/automations/list")
    items = {i["name"]: i for i in result["items"]}
    assert set(items) == {"Haustür abschließen", "Bei Hauswacht-Ereignis", "Urlaub scharf"}
    lock = items["Haustür abschließen"]
    assert lock["entities"] == [PANEL]
    assert lock["profiles"] == ["Abwesend", "Gibtsnicht"]
    assert lock["unknown_profiles"] == ["Gibtsnicht"]
    assert lock["edit_id"] == "tuer_abschliessen"
    assert lock["on"] is True
    assert items["Bei Hauswacht-Ereignis"]["event"] is True
    script = items["Urlaub scharf"]
    assert script["kind"] == "script"
    assert script["edit_id"] == "urlaub_scharf"
    assert script["unknown_profiles"] == ["Ferien"]

    check = await _ws(hass, hass_ws_client, type="hauswacht/advisor/check", language="de")
    codes = [(f["code"], f["key"]) for f in check["findings"]]
    assert ("automation_profile_unknown", "automation.haustur_abschliessen:Gibtsnicht") in codes
    # Skripte sind „off“, solange sie nicht laufen – werden trotzdem geprüft
    assert ("automation_profile_unknown", "script.urlaub_scharf:Ferien") in codes


async def test_profile_rename_warns_before_saving(hass: HomeAssistant, hass_ws_client: Any) -> None:
    await setup_entry(hass, make_entry())
    assert await async_setup_component(hass, "automation", {"automation": AUTOMATIONS[:1]})
    await hass.async_block_till_done()
    settings = await _ws(hass, hass_ws_client, type="hauswacht/settings/get")
    away = next(p for p in settings["profile_edit"]["profiles"] if p["name"] == "Abwesend")
    form = {**away, "name": "Weg"}
    check = await _ws(
        hass,
        hass_ws_client,
        type="hauswacht/advisor/check",
        action="profile_save",
        data=form,
        language="de",
    )
    renamed = [f for f in check["findings"] if f["code"] == "automation_profile_renamed"]
    assert renamed
    assert renamed[0]["profile"] == away["id"]
    # gespeichert wurde nichts
    assert (
        hass.config_entries.async_entries("hauswacht")[0].options["profiles"][away["id"]]["name"]
        == "Abwesend"
    )
