"""Integrationstests: jedes Handy nur einmal unter den Empfängern (App-Dienst statt App-Entität)."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.hauswacht.notify_targets import (
    canonical_targets,
    notify_choices,
)

from .conftest import make_entry, setup_entry

ENTITY = "notify.pixel_7"
SERVICE = "mobile_app_pixel_7_ben"


def _phone(hass: HomeAssistant) -> list:
    app = MockConfigEntry(domain="mobile_app", data={"device_name": "Pixel 7 Ben"})
    app.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        "notify", "mobile_app", "phone1", config_entry=app, suggested_object_id="pixel_7"
    )
    hass.states.async_set(ENTITY, "unknown", {"friendly_name": "Pixel 7 Ben"})
    return async_mock_service(hass, "notify", SERVICE)


async def test_phone_listed_once_with_its_name(hass: HomeAssistant) -> None:
    _phone(hass)
    choices = notify_choices(hass)
    phone = [c for c in choices if "Pixel" in c["name"]]
    assert phone == [{"id": SERVICE, "name": "Pixel 7 Ben", "kind": "app"}]
    assert canonical_targets(hass, [ENTITY, SERVICE]) == [SERVICE]


async def test_old_entity_target_goes_through_app_service(hass: HomeAssistant) -> None:
    push = _phone(hass)
    entry = make_entry({"notify_system": [ENTITY]})
    await setup_entry(hass, entry)
    await hass.async_block_till_done()
    # Einmalig umgestellt: gleiches Handy, aber über den Dienst (Knöpfe, Aufräumen)
    assert entry.options["notify_system"] == [SERVICE]
    runtime = entry.runtime_data
    runtime.notifier.send_system("Titel", "Text")
    await hass.async_block_till_done()
    assert push


async def test_telegram_entity_is_sent_as_plain_text(hass: HomeAssistant) -> None:
    """0.75: Telegram mit „MarkdownV2“ scheiterte an „-“ im Text – Hauswacht sendet Klartext."""
    bot = MockConfigEntry(domain="telegram_bot", data={})
    bot.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        "notify", "telegram_bot", "chat1", config_entry=bot, suggested_object_id="familie"
    )
    hass.states.async_set("notify.familie", "unknown")
    telegram = async_mock_service(hass, "telegram_bot", "send_message")
    plain = async_mock_service(hass, "notify", "send_message")
    entry = make_entry({"notify_system": ["notify.familie"]})
    await setup_entry(hass, entry)
    entry.runtime_data.notifier.send_system("Hauswacht", "Tür offen – bitte prüfen (Flur).")
    await hass.async_block_till_done()
    assert plain == []
    assert [c.data for c in telegram] == [
        {
            "entity_id": "notify.familie",
            "title": "Hauswacht",
            "message": "Tür offen – bitte prüfen (Flur).",
            "parse_mode": "plain_text",
        }
    ]


async def test_other_notify_entity_unchanged(hass: HomeAssistant) -> None:
    hass.states.async_set("notify.mail", "unknown")
    plain = async_mock_service(hass, "notify", "send_message")
    entry = make_entry({"notify_system": ["notify.mail"]})
    await setup_entry(hass, entry)
    entry.runtime_data.notifier.send_system("Hauswacht", "Text")
    await hass.async_block_till_done()
    assert [c.data for c in plain] == [
        {"entity_id": "notify.mail", "title": "Hauswacht", "message": "Text"}
    ]


def _old_mail_service(hass: HomeAssistant) -> list:
    """E-Mail (SMTP) mit altem Dienst ``notify.home_assistant`` UND neuer Entität (#210)."""
    from types import SimpleNamespace  # noqa: PLC0415

    from homeassistant.components.notify.legacy import NOTIFY_SERVICES  # noqa: PLC0415

    mail = MockConfigEntry(domain="smtp", data={})
    mail.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        "notify", "smtp", "rcpt1", config_entry=mail, suggested_object_id="e_mail_ben"
    )
    hass.states.async_set("notify.e_mail_ben", "unknown", {"friendly_name": "E-Mail Ben"})
    hass.data.setdefault(NOTIFY_SERVICES, {})["smtp"] = [
        SimpleNamespace(_service_name="home_assistant", registered_targets={})
    ]
    return async_mock_service(hass, "notify", "home_assistant")


async def test_deprecated_service_is_hidden_and_replaced(hass: HomeAssistant) -> None:
    """0.75.2 (#210): Der alte E-Mail-Dienst steht nicht mehr zur Wahl; früher gewählt, geht die
    Nachricht über die Entität – Home Assistant meldet dann keine veraltete Aktion."""
    old = _old_mail_service(hass)
    ids = [c["id"] for c in notify_choices(hass)]
    assert "home_assistant" not in ids
    assert "notify.e_mail_ben" in ids
    plain = async_mock_service(hass, "notify", "send_message")
    entry = make_entry({"notify_system": ["home_assistant"]})
    await setup_entry(hass, entry)
    await hass.async_block_till_done()
    assert entry.options["notify_system"] == ["notify.e_mail_ben"]
    entry.runtime_data.notifier.send_system("Hauswacht", "Text")
    await hass.async_block_till_done()
    assert old == []
    assert [c.data["entity_id"] for c in plain] == ["notify.e_mail_ben"]
