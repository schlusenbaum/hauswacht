"""Laufzeitschicht – Profil-Einstellungen im Dashboard (Auswahl- und Zahlen-Entitäten je Profil).

Teil von :class:`~.runtime.HauswachtRuntime` (aufgeteilt in Optimierung Punkt 5).
"""

from __future__ import annotations

import secrets
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from homeassistant.core import callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    PUSH_ACTION_EVENT,
)
from .core.profile_settings import SettingError
from .core.profile_settings import write as write_setting
from .core.profiles import (
    find_profile,
    profile_infos,
    set_profile_flag,
)
from .core.restart import (
    RestartKind,
    RestartPlan,
    plan_restart,
    restart_behavior,
    restart_profile,
)
from .core.state_machine import (
    AlarmState,
    Startup,
    StateChanged,
)
from .runtime_common import _LOGGER, GUEST_UNTIL_OFF


class ProfileSettingsMixin:
    """Profil-Einstellungen im Dashboard (Auswahl- und Zahlen-Entitäten je Profil)."""

    # --- Profil-Einstellungen im Dashboard -------------------------------------

    @property
    def is_disarmed(self) -> bool:
        return self.ctx.state is AlarmState.DISARMED

    @property
    def all_disarmed(self) -> bool:
        """Sind alle Bereiche unscharf?"""
        return all(area.is_disarmed for area in self.main.areas.values())

    def _all_profile_ids(self) -> list[str]:
        """Alle Alarmprofile, über alle Bereiche (für "Profil bearbeiten")."""
        return [info.profile_id for info in profile_infos(self.entry.options)]

    @property
    def edit_profile(self) -> str | None:
        """Profil, dessen Einstellungen die Einstellungs-Entitäten zeigen und ändern."""
        ids = self._all_profile_ids()
        if self._edit_profile in ids:
            return self._edit_profile
        return next(iter(ids), None)

    @callback
    def select_edit_profile(self, profile_ref: str) -> None:
        profile_id = next(
            (
                pid
                for pid in self._all_profile_ids()
                if pid == profile_ref or self.profile_name(pid) == profile_ref
            ),
            None,
        )
        if profile_id is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_profile",
                translation_placeholders={"profile": profile_ref},
            )
        self._edit_profile = profile_id
        self._store.async_delay_save(self._storage_data, 0)
        self._notify()

    def _load_choices(self, data: Mapping[str, Any]) -> None:
        """Gewähltes Profil (Karte) und zuletzt bearbeitetes Profil (Einstellungen)."""
        selected = data.get("selected_profile")
        self._selected_profile = selected if isinstance(selected, str) else None
        edit = data.get("edit_profile")
        self._edit_profile = edit if isinstance(edit, str) else None

    def _load_last_alarm(self, raw: Any, plan: RestartPlan | None = None) -> None:
        """Beim Start: gespeicherten letzten Alarm lesen – bzw. (mit ``plan``) verwerfen, wenn
        die Anlage nach dem Neustart unscharf ist (eingestellt oder schon vorher)."""
        if plan is None:
            if isinstance(raw, (int, float)) and not isinstance(raw, bool):
                self.last_alarm_at = float(raw)
        elif self.ctx.state is AlarmState.DISARMED and plan.kind is not RestartKind.ARM:
            self.last_alarm_at = None

    @callback
    def _note_session(self, effect: StateChanged) -> None:
        """Scharfschaltung (Push-Knöpfe gelten nur für sie) und letzter Alarm."""
        if effect.old is AlarmState.DISARMED:
            self._session = secrets.token_hex(8)
        if effect.new is AlarmState.DISARMED:
            self._session = None
        self._note_last_alarm(effect)

    @callback
    def _note_last_alarm(self, effect: StateChanged) -> None:
        """Letzter Alarm (0.73.1): neuer Alarm setzt die Zeit, nur Unscharf löscht sie."""
        alarm = (AlarmState.TRIGGERED, AlarmState.ALARM_HOLD)
        if effect.new is AlarmState.TRIGGERED and effect.old not in alarm:
            if self._resuming and self.last_alarm_at is not None:
                return  # fortgesetzter Alarm von vor dem Neustart
            self.last_alarm_at = dt_util.utcnow().timestamp()
        elif effect.new is AlarmState.DISARMED and self.last_alarm_at is not None:
            self.last_alarm_at = None
        else:
            return
        self._store.async_delay_save(self._storage_data, 0)

    @property
    def last_alarm(self) -> datetime | None:
        if self.last_alarm_at is None:
            return None
        return dt_util.utc_from_timestamp(self.last_alarm_at)

    @callback
    def save_soon(self) -> None:
        """Gespeicherten Stand bald schreiben (z. B. Rückblick „Widerspruch“)."""
        self._store.async_delay_save(self._storage_data, 30)

    async def async_set_profile_flag(self, profile_id: str, key: str, value: bool) -> None:
        """Profil an/aus bzw. Automatik an/aus (ADR 0023) – speichert und lädt neu."""
        main = self.main
        armed = any(
            area.ctx.profile is not None
            and area.ctx.profile.profile_id == profile_id
            and area.ctx.state is not AlarmState.DISARMED
            for area in main.areas.values()
        )
        try:
            options = set_profile_flag(main.entry.options, profile_id, key, value, armed=armed)
        except ValueError as err:
            code = str(err)
            known = code in ("profile_armed", "last_profile")
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key=code if known else "invalid_setting",
                translation_placeholders={
                    "profile": main.profile_name(profile_id),
                    "setting": key,
                },
            ) from err
        _LOGGER.info("Profil %s: %s = %s", profile_id, key, value)
        await main._store.async_save(main._storage_data())
        self.hass.config_entries.async_update_entry(main.entry, options=options)

    async def async_set_profile_setting(self, key: str, value: Any) -> None:
        """Eine Einstellung des bearbeiteten Profils ändern – nur im unscharfen Zustand."""
        if not self.all_disarmed:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="settings_require_disarmed"
            )
        profile_id = self.edit_profile
        if profile_id is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_profiles")
        try:
            options = write_setting(self.entry.options, profile_id, key, value)
        except (SettingError, TypeError, ValueError) as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_setting",
                translation_placeholders={"setting": key},
            ) from err
        _LOGGER.info(
            "Profil %s: %s = %s",
            self.profile_name(profile_id),
            key,
            options["profiles"][profile_id][key],
        )
        # Auswahl sichern, bevor das Neuladen nach der Optionsänderung startet
        await self._store.async_save(self._storage_data())
        self.hass.config_entries.async_update_entry(self.entry, options=options)

    @callback
    def select_profile(self, profile_ref: str) -> None:
        if self.ctx.state is not AlarmState.DISARMED:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="select_requires_disarmed"
            )
        profile_id = find_profile(self.options, profile_ref)
        if profile_id is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_profile",
                translation_placeholders={"profile": profile_ref},
            )
        self._selected_profile = profile_id
        self._store.async_delay_save(self._storage_data, 0)
        self._notify()

    @callback
    def arm_selected(self, *, confirmed: bool = False, changed_by: str | None = None) -> None:
        profile_id = self.selected_profile
        if profile_id is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_profiles")
        self.arm(profile_id, confirmed=confirmed, changed_by=changed_by)

    async def async_start(self) -> None:
        data = await self._store.async_load() or {}
        self.automation.conflicts.load(data.get("presence_conflicts"))
        self.automation.load_memory(data.get("presence_memory"))
        self._load_choices(data)
        previous = data.get("armed_profile")
        self._load_last_alarm(data.get("last_alarm_at"))
        # Erster Start in diesem Lauf von Home Assistant oder nur neu geladen?
        started: set[str] = self.hass.data.setdefault(f"{DOMAIN}_started", set())
        start_key = f"{self.entry.entry_id}:{self.area_id}"
        reload = start_key in started
        started.add(start_key)
        plan = plan_restart(
            restart_behavior(self.entry.options),
            saved=data.get("restore") if isinstance(data.get("restore"), dict) else None,
            previous_profile=previous if isinstance(previous, str) else None,
            fixed_profile=restart_profile(self.entry.options, self.area_id),
            known_profiles=set(self.profiles),
            reload=reload,
        )
        self._dispatch(
            Startup(
                previous_profile_id=plan.report_disarmed,
                test_mode=bool(data.get("test_mode", False)),
            )
        )
        self._refresh_sensors()
        if plan.kind is RestartKind.RESTORE:
            self._restore(plan)
        elif plan.kind is RestartKind.ARM and plan.profile_id is not None:
            self._schedule_restart_arm(plan.profile_id)
        self._load_last_alarm(None, plan)
        # Eigene Sirenen, die vor dem Neustart an waren, nach dem Hochfahren ausschalten
        hidden = data.get("code_entities_hidden")
        if isinstance(hidden, list):
            self.code_entities_hidden = [h for h in hidden if isinstance(h, str)]
        guest = data.get("guest_until")
        if isinstance(guest, (int, float)) and (
            guest == GUEST_UNTIL_OFF or guest > dt_util.utcnow().timestamp()
        ):
            self.guest_until = float(guest)
            self._schedule_guest_end()
        stored_used = data.get("last_used")
        if isinstance(stored_used, dict):
            self.last_used = {
                str(k): float(v) for k, v in stored_used.items() if isinstance(v, (int, float))
            }
        if self.sirens.restore(data.get("sirens")):
            self._unsub_siren_check = async_at_started(self.hass, self._stop_restored_sirens)
        # Sofort speichern, damit ein erneuter Absturz nicht doppelt meldet.
        await self._store.async_save(self._storage_data())
        self._infra_faulty = self.faulty_infrastructure()
        self.automation.start()
        self.exit.start()
        self.reminder.start()
        if self.siren_tester is not None:
            await self.siren_tester.async_start()
        if self.silence is not None:
            await self.silence.async_start()
        if self.reviewer is not None:
            self.reviewer.async_start()
        if self.controls is not None:
            await self.controls.async_start()
        self._unsub_registry = self.hass.bus.async_listen(
            er.EVENT_ENTITY_REGISTRY_UPDATED, self._on_registry_updated
        )
        if self.main is self:
            self._unsub_missing_sensors = async_at_started(self.hass, self._forget_missing_sensors)
        self._unsub_push = self.hass.bus.async_listen(PUSH_ACTION_EVENT, self._on_push_action)
        await self.homecoming.async_start()
        if self.main is self:
            await self._async_check_pin_coverage()
