"""Ortung auffrischen, wenn eine Eingangstür aufgeht (ADR 0027).

Die Entscheidung, was aufgefrischt wird, steht in ``core/presence_refresh.py``. Hier:

- Handys der Companion-App finden (Plattform ``mobile_app``) und ihren Benachrichtigungsdienst,
- abgefragte Entitäten einmal aktualisieren (wie die Aktion „Entität aktualisieren“ – liest nur,
  schaltet nichts),
- stille Nachrichten an die Handys schicken.

Fehler werden nur protokolliert – die Alarmanlage reagiert unabhängig davon.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_component import async_update_entity
from homeassistant.util import slugify

from .core.presence_refresh import Plan, Source

_LOGGER = logging.getLogger(__name__)

NOTIFY_DOMAIN = "notify"


def sources(hass: HomeAssistant, entity_ids: Iterable[str]) -> list[Source]:
    """Signale mit ihrem Handy-Dienst (Companion-App), wenn es einen gibt."""
    entities = er.async_get(hass)
    devices = dr.async_get(hass)
    found: list[Source] = []
    for entity_id in entity_ids:
        entry = entities.async_get(entity_id)
        app: str | None = None
        apple = False
        if entry is not None and entry.platform == "mobile_app" and entry.device_id:
            device = devices.async_get(entry.device_id)
            if device is not None and device.name:
                service = f"mobile_app_{slugify(device.name)}"
                if hass.services.has_service(NOTIFY_DOMAIN, service):
                    app = service
                    apple = (device.manufacturer or "").casefold() == "apple"
        found.append(Source(entity_id, app, apple))
    return found


async def run(hass: HomeAssistant, plan: Plan) -> None:
    for entity_id in plan.update:
        if hass.states.get(entity_id) is None:
            continue
        try:
            await async_update_entity(hass, entity_id)
        except Exception:
            _LOGGER.debug("Hauswacht: %s ließ sich nicht aktualisieren", entity_id)
    for service, message in plan.notify:
        try:
            await hass.services.async_call(
                NOTIFY_DOMAIN, service, {"message": message}, blocking=False
            )
        except Exception:
            _LOGGER.debug("Hauswacht: Auffrischen an %s nicht gesendet", service)
