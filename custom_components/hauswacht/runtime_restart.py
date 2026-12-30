"""Laufzeitschicht – Verhalten nach einem Neustart von Home Assistant.

Teil von :class:`~.runtime.HauswachtRuntime` (aufgeteilt in Optimierung Punkt 5).
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import (
    async_call_later,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from .automation_runner import REASON_RESTART
from .const import (
    EVENT_AREA_ALL,
    EVENT_HAUSWACHT,
    NOTIFICATION_RESTART,
)
from .core.always_active import (
    always_runtime,
)
from .core.notify_events import NotifyEvent
from .core.reactions import (
    parse_reaction,
)
from .core.restart import (
    ARM_AFTER_START,
    STARTUP_GRACE,
    RestartPlan,
    continue_alarm,
)
from .core.rules import (
    build_engine,
    profile_rule_ids,
)
from .core.sensors import (
    UNAVAILABLE_STATES,
)
from .core.siren_guard import BlockReason
from .core.state_machine import (
    AlarmState,
    AlwaysActiveTriggered,
    BypassUntilClosed,
    Rejected,
    RestoreRequested,
)
from .core.texts import tr
from .core.tilt import POSITION_NAMES
from .names import display_name
from .runtime_common import _LOGGER


class RestartMixin:
    """Verhalten nach einem Neustart von Home Assistant."""

    # --- Verhalten nach Neustart -----------------------------------------------

    @callback
    def _restore(self, plan: RestartPlan) -> None:
        """Zustand von vor dem Neustart wiederherstellen (ohne Prüfung, ohne Ausgangszeit)."""
        profile_id = plan.profile_id
        profile = self.profiles.get(profile_id) if profile_id else None
        if profile_id is None or profile is None:
            return
        sensors = self.profile_sensors(profile_id)
        engine = build_engine(
            [
                self.rules[r]
                for r in profile_rule_ids(self.entry.options, profile_id)
                if r in self.rules
            ],
            self.zones,
            self._labels,
        )
        self.single_sensors = sensors
        self.armed_sensors = sensors | engine.watched()
        self._engine = engine
        self._exit_doors = frozenset()
        self.changed_by = tr(self.lang, "restart_actor")
        known = self.armed_sensors
        effects = self._dispatch(
            RestoreRequested(
                profile=profile,
                bypassed=plan.bypassed & known,
                bypassed_until_closed=plan.bypassed_until_closed & known,
                accepted_unavailable=plan.accepted_unavailable & known,
                entry_delay=plan.entry_delay,
                trigger_sensor=plan.trigger_sensor,
            )
        )
        if any(isinstance(e, Rejected) for e in effects):
            return
        self.automation.auto_armed_by = plan.auto_armed_by
        # Melder, die jetzt schon offen sind, aber nicht überbrückt waren: bis zum Schließen
        # überbrücken (ob sie vorher offen waren oder während des Neustarts geöffnet wurden,
        # lässt sich nicht unterscheiden) – gemeldet am Ende der Startphase.
        bypassed = self.ctx.bypassed | self.ctx.bypassed_until_closed
        open_now = frozenset(
            e
            for e in self.armed_sensors - bypassed
            if self._effective_state(e) == "on" and not self.is_vibration(e)
        )
        if open_now:
            self._dispatch(BypassUntilClosed(sensors=open_now))
            self._startup_open |= open_now
        self._grace_until = time.monotonic() + STARTUP_GRACE
        resume = plan.alarm_in_reaction and continue_alarm(self.entry.options)
        self._send_restored(profile_id, plan, resume=resume)
        self._unsub_grace = async_at_started(self.hass, self._start_grace_timer)
        if resume:
            sensor = plan.trigger_sensor

            @callback
            def _resume(_hass: HomeAssistant) -> None:
                self._resume_alarm(sensor)

            self._unsub_resume = async_at_started(self.hass, _resume)

    @callback
    def _resume_alarm(self, sensor: str | None) -> None:
        """Alarm von vor dem Neustart erneut auslösen (Einstellung "Laufenden Alarm
        fortsetzen"). Wie ein neuer Alarm: Reaktion des aktiven Profils, Sirenen nur über den
        Guard (Brandsperre, Testmodus, Freigabe)."""
        self._unsub_resume = None
        if self.ctx.state is not AlarmState.ARMED:
            return  # inzwischen unscharf oder schon ein neuer Alarm
        _LOGGER.warning("Alarm von vor dem Neustart wird fortgesetzt")
        self._resuming = True  # derselbe Alarm: „letzter Alarm“ behält seine Zeit
        try:
            self._dispatch(
                AlwaysActiveTriggered(
                    sensor_key=sensor or "restart", profile=always_runtime(self.always)
                )
            )
        finally:
            self._resuming = False

    @callback
    def _start_grace_timer(self, _hass: HomeAssistant) -> None:
        self._grace_until = time.monotonic() + STARTUP_GRACE
        self._unsub_grace = async_call_later(self.hass, STARTUP_GRACE, self._grace_ended)

    @callback
    def _grace_ended(self, _now: Any = None) -> None:
        """Ende der Startphase: Melder melden, die noch fehlen oder offen vorgefunden wurden."""
        self._grace_until = None
        self._unsub_grace = None
        if self.ctx.state is AlarmState.DISARMED:
            self._startup_open = frozenset()
            return
        for entity_id in sorted(self.armed_sensors):
            if self._effective_state(entity_id) in (None, *UNAVAILABLE_STATES):
                self._on_sensor_lost(entity_id)
        still_open = frozenset(e for e in self._startup_open if e in self.ctx.bypassed_until_closed)
        self._startup_open = frozenset()
        if still_open:
            names = ", ".join(sorted(display_name(self.hass, e) for e in still_open))
            title = tr(self.lang, "restored_open_title")
            message = tr(self.lang, "restored_open", sensors=names)
            self.notifier.send_system(title, message)
            persistent_notification.async_create(
                self.hass, message, title=title, notification_id=f"{NOTIFICATION_RESTART}_open"
            )

    def _in_startup_grace(self) -> bool:
        return self._grace_until is not None and time.monotonic() < self._grace_until

    def _send_restored(self, profile_id: str, plan: RestartPlan, *, resume: bool) -> None:
        name = self.profile_name(profile_id)
        message = tr(self.lang, "restored", profile=name)
        if plan.entry_delay:
            message += tr(self.lang, "restored_entry")
        title = tr(self.lang, "restored_title")
        if plan.alarm_was_active:
            sensor = display_name(self.hass, plan.trigger_sensor) if plan.trigger_sensor else "-"
            message += tr(
                self.lang, "restored_alarm_resumed" if resume else "restored_alarm", sensor=sensor
            )
            # Wie ein Alarm an die Alarm-Empfänger (durchbricht "Nicht stören"), nicht nur als
            # System-Nachricht – ein Alarm in der Nacht soll nicht im Neustart untergehen.
            # Beim Fortsetzen meldet der neue Alarm selbst; hier nur der Hinweis.
            if not resume:
                self.notifier.notify(
                    NotifyEvent.ALARM,
                    tr(self.lang, "restored_alarm_title"),
                    message,
                    profile_targets=parse_reaction(self.entry.options, profile_id).notify,
                    values={"melder": sensor, "profil": name, "regel": ""},
                    test_mode=self.ctx.test_mode,
                    data=self._push_actions(),
                    speak=False,
                )
            else:
                self.notifier.send_system(title, message)
        else:
            self.notifier.send_system(title, message)
        persistent_notification.async_create(
            self.hass, message, title=title, notification_id=NOTIFICATION_RESTART
        )
        self.fire_event(
            {
                "type": "RestoredAfterRestart",
                "area": self.area_id,
                "profile_id": profile_id,
                "entry_delay": plan.entry_delay,
                "alarm_was_active": plan.alarm_was_active,
            },
        )

    @property
    def event_area(self) -> dict[str, Any]:
        """Bereich für jedes hauswacht_event (Feld ``area`` und ``area_name``)."""
        return {"area": self.area_id, "area_name": self.area_name}

    def all_areas_event(self) -> dict[str, Any]:
        """Bereich für Ereignisse der ganzen Anlage (Funknetz, Sirenentest, Bedienteile für
        alle Bereiche)."""
        return {"area": EVENT_AREA_ALL, "area_name": tr(self.lang, "event_all_areas")}

    @callback
    def fire_event(self, data: Mapping[str, Any]) -> None:
        """hauswacht_event auslösen – immer mit Bereich. Ein ``area`` in ``data`` hat Vorrang."""
        payload = {**self.event_area, **data}
        key = payload.get("sensor_key")
        if isinstance(key, str) and key in self.tilt_sources and "position" not in payload:
            payload["position"] = POSITION_NAMES.get(self._raw(key), self._raw(key))
        self.hass.bus.async_fire(EVENT_HAUSWACHT, payload)

    @callback
    def note_used(self, key: str) -> None:
        """Karte bzw. PIN hat gerade erfolgreich geschaltet (für "zuletzt benutzt")."""
        self.last_used[key] = dt_util.utcnow().timestamp()
        self._save_soon()

    async def async_save_now(self) -> None:
        await self._store.async_save(self._storage_data())

    @callback
    def _save_soon(self) -> None:
        self._store.async_delay_save(self._storage_data, 0)

    @callback
    def _stop_restored_sirens(self, _hass: HomeAssistant) -> None:
        """Nach dem Hochfahren: Sirenen ausschalten, die Hauswacht vor dem Neustart eingeschaltet
        hatte (z. B. Schalter ohne eigene Laufzeit) – nach der Startphase noch einmal, falls eine
        Sirene erst dann wieder erreichbar ist."""
        decision = self.sirens.stop_restored(test_mode=self.ctx.test_mode)
        sent = [c.entity_id for c in decision.commands]
        held = [b.device_key for b in decision.blocked if b.reason is BlockReason.FIRE_LOCK]
        if sent:
            names = ", ".join(display_name(self.hass, e) for e in sent)
            self.notifier.send_system(
                tr(self.lang, "sirens_restart_off_title"),
                tr(self.lang, "sirens_restart_off", sirens=names),
            )
        if held:
            names = ", ".join(display_name(self.hass, e) for e in held)
            self.notifier.send_system(
                tr(self.lang, "sirens_restart_off_title"),
                tr(self.lang, "sirens_restart_fire", sirens=names),
            )

        @callback
        def _again(_now: Any) -> None:
            self._unsub_siren_check = None
            self.sirens.stop_restored(test_mode=self.ctx.test_mode, only_on=True)

        self._unsub_siren_check = async_call_later(self.hass, STARTUP_GRACE, _again)

    @callback
    def _schedule_restart_arm(self, profile_id: str) -> None:
        """Einstellung "scharf": normal scharf schalten, kurz nachdem alles hochgefahren ist."""

        @callback
        def _later(_hass: HomeAssistant) -> None:
            self._unsub_restart_arm = async_call_later(self.hass, ARM_AFTER_START, _arm)

        @callback
        def _arm(_now: Any) -> None:
            self._unsub_restart_arm = None
            self.automation.auto_arm(profile_id, REASON_RESTART)

        # Läuft Home Assistant schon, ruft async_at_started _later sofort auf – dann steht der
        # Timer bereits in _unsub_restart_arm und darf nicht überschrieben werden.
        waiting = async_at_started(self.hass, _later)
        if self._unsub_restart_arm is None:
            self._unsub_restart_arm = waiting

    @callback
    def async_stop(self) -> None:
        """Beim Entladen: Timer und Abos stoppen. Der gespeicherte Zustand bleibt erhalten."""
        if self._unsub_grace is not None:
            self._unsub_grace()
            self._unsub_grace = None
        if self._unsub_restart_arm is not None:
            self._unsub_restart_arm()
            self._unsub_restart_arm = None
        if self._unsub_siren_check is not None:
            self._unsub_siren_check()
            self._unsub_siren_check = None
        if self._unsub_resume is not None:
            self._unsub_resume()
            self._unsub_resume = None
        if self._unsub_guest is not None:
            self._unsub_guest()
            self._unsub_guest = None
        self._cancel_timer()
        self._cancel_settle()
        self._cancel_speech_repeat()
        self._cancel_lost_timers()
        self._passage_reset()
        self._reset_rules()
        self.automation.stop()
        self.exit.stop()
        self.reminder.stop()
        if self.siren_tester is not None:
            self.siren_tester.async_stop()
        if self.silence is not None:
            self.silence.async_stop()
        if self.reviewer is not None:
            self.reviewer.async_stop()
        if self.controls is not None:
            self.controls.async_stop()
        self.sirens.cancel_retry()
        self.homecoming.async_stop()
        if self._unsub_push is not None:
            self._unsub_push()
            self._unsub_push = None
        for unsub in (
            self._unsub_states,
            self._unsub_registry,
            self._unsub_reported,
            self._unsub_missing_sensors,
        ):
            if unsub is not None:
                unsub()
        self._unsub_states = self._unsub_registry = self._unsub_reported = None
        self._unsub_missing_sensors = None
        self._listeners.clear()

    @callback
    def add_listener(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        self._listeners.append(listener)

        @callback
        def remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return remove
