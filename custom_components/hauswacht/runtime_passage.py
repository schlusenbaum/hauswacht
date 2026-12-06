"""Laufzeitschicht – Durchgang (ADR 0013): raus und wieder rein, ohne Alarm.

Teil von :class:`~.runtime.HauswachtRuntime` (aufgeteilt in Optimierung Punkt 5).
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from homeassistant.core import Event as HaEventAny
from homeassistant.core import callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.event import (
    async_call_later,
)
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    PUSH_ACTION_PREFIX,
    PUSH_ARM_FORCE_PREFIX,
    PUSH_ARM_NOW_PREFIX,
    PUSH_ARM_RETRY_PREFIX,
    PUSH_EXIT_ALARM_PREFIX,
    PUSH_EXIT_LET_PREFIX,
    PUSH_PASSAGE_END_PREFIX,
    PUSH_PASSAGE_PREFIX,
    PUSH_PASSAGE_TAG,
    PUSH_TAG,
)
from .core.exit_detection import parse_exit
from .core.notify_events import NotifyEvent
from .core.passage import (
    CLOSES_FOR_RETURN,
    Direction,
    OutDoors,
    OutEnd,
    PassageConfig,
    out_candidates,
    parse_passage,
    path_sensors,
)
from .core.sensors import (
    UNAVAILABLE_STATES,
)
from .core.state_machine import (
    AlarmNow,
    AlarmState,
    PassageEnd,
    PassageIn,
    PassageOut,
)
from .core.texts import tr
from .core.users import (
    Action,
)
from .names import display_name
from .runtime_common import _LOGGER, PassageOutRun


class PassageMixin:
    """Durchgang (ADR 0013): raus und wieder rein, ohne Alarm."""

    # --- Durchgang (ADR 0013) ---------------------------------------------------

    def passage_config(self) -> PassageConfig:
        """Durchgang-Einstellungen des scharfen Profils (unscharf: aus)."""
        profile = self.ctx.profile
        return parse_passage(self.entry.options, profile.profile_id if profile else None)

    @property
    def passage_ready(self) -> bool:
        """Durchgang gerade möglich? (Profil erlaubt ihn; scharf oder Eingangsverzögerung)"""
        return self.ctx.state in (AlarmState.ARMED, AlarmState.PENDING) and (
            self.passage_config().enabled
        )

    @callback
    def passage(self, changed_by: str | None, *, by_return: bool = False) -> Direction:
        """Durchgang öffnen – in der Eingangsverzögerung reinkommen, sonst rausgehen.

        Der Ausweis ist schon geprüft (Keypad, Aktion). Nicht möglich -> ServiceValidationError.
        ``by_return``: „Bei Rückkehr: reinlassen“ (ADR 0015) – gilt auch, wenn der Durchgang für
        Keypad und Co. nicht eingeschaltet ist; die Einstellungen (Weg, Nachlauf) gelten trotzdem.
        """
        ready = self.passage_ready or (
            by_return and self.ctx.state in (AlarmState.ARMED, AlarmState.PENDING)
        )
        if not ready:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="passage_not_possible"
            )
        config = self.passage_config()
        by = changed_by or ""
        if self.ctx.state is AlarmState.PENDING:
            self._passage_in(config, by, self.ctx.trigger_sensor)
            return Direction.IN
        self._passage_out_start(config, by)
        return Direction.OUT

    def _active(self, entity_id: str) -> bool:
        """Gerade offen bzw. in Bewegung?"""
        return self._effective_state(entity_id) not in (None, "off", *UNAVAILABLE_STATES)

    def _passage_in(self, config: PassageConfig, by: str, door: str | None) -> None:
        if door is not None and not self._active(door):
            door = None  # schon wieder zu: nichts zu überbrücken
        path = path_sensors(config, self.armed_sensors, self.ctx.bypassed)
        self.changed_by = by or self.changed_by
        _LOGGER.warning("Durchgang reinkommen (Tür %s)", door)
        self._dispatch(PassageIn(door=door, path=path, by=by))
        if door is not None:
            self._passage_in_doors[door] = path
            self._passage_later(
                f"guard:{door}", config.duration * 60, lambda: self._passage_door_guard(door)
            )
        elif path:
            self._passage_later(
                "path:-", config.path_after, lambda: self._passage_end_sensors(path)
            )
        door_name = display_name(self.hass, door) if door else "–"
        message = tr(self.lang, "passage_in", who=by, door=door_name, profile=self._profile_label())
        sent = self._passage_notify(message, {"wer": by, "melder": door_name}, tag=PUSH_TAG)
        # Ersetzt die Nachricht zur Eingangsverzögerung (gleicher tag), sonst wegräumen
        if stale := self._pushed_targets - set(sent):
            self.notifier.clear(stale, PUSH_TAG)
        self._pushed_targets = set(sent)
        self._notify()  # Anzeige erst jetzt vollständig (Tür eingetragen)

    def _passage_out_start(self, config: PassageConfig, by: str) -> None:
        doors = out_candidates(self.entry_doors(), self.ctx.bypassed, self.armed_sensors)
        path = path_sensors(config, self.armed_sensors, self.ctx.bypassed)
        if not doors and not path:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="passage_no_doors"
            )
        self._passage_out_end(warn=False)  # ein neuer Ausgang ersetzt einen laufenden
        _LOGGER.warning("Durchgang rausgehen (%s Min.)", config.duration)
        self.changed_by = by or self.changed_by
        self._dispatch(
            PassageOut(doors=doors, path=path, first_only=config.out_doors is OutDoors.FIRST, by=by)
        )
        self._passage_out = PassageOutRun(
            until=dt_util.utcnow().timestamp() + config.duration * 60,
            by=by,
            end=config.out_end,
            sensors=set(path),
        )
        self._passage_later("out", config.duration * 60, self._passage_out_end)
        message = tr(
            self.lang,
            "passage_out",
            who=by,
            minutes=config.duration,
            profile=self._profile_label(),
        )
        self._passage_notify(
            message, {"wer": by}, tag=PUSH_PASSAGE_TAG, actions=self._passage_end_action()
        )
        self._notify()  # Anzeige erst jetzt vollständig (Ende eingetragen)

    def _passage_end_action(self) -> list[dict[str, Any]]:
        """Push-Knopf „Durchgang beenden“ (0.72): Tür sofort wieder überwachen. Macht die Anlage
        nur strenger – jeder Empfänger darf ihn drücken."""
        if self._session is None:
            return []
        return [
            {
                "action": f"{PUSH_PASSAGE_END_PREFIX}{self._session}",
                "title": tr(self.lang, "btn_passage_end"),
            }
        ]

    def _passage_door_used(self, door: str) -> None:
        if self._passage_out is not None:
            self._passage_out.doors.add(door)
            self._passage_out.sensors.add(door)

    def _passage_door_closed(self, door: str) -> None:
        """Rausgehen: Tür wieder zu. Mit Ende "zurück": beim zweiten Mal (raus + zurück) aus."""
        run = self._passage_out
        if run is None or door not in run.doors:
            return
        run.closes += 1
        if run.end is OutEnd.RETURNED and run.closes >= CLOSES_FOR_RETURN:
            self._passage_out_end()

    @callback
    def _passage_out_end(self, warn: bool = True) -> None:
        """Rausgehen vorbei: Wegmelder und Tür wieder überwachen – offene erst, wenn sie zu
        sind (mit Warnung)."""
        if self._exit_passage_door is not None:
            self.exit.end()
        self._exit_passage_door = None
        run, self._passage_out = self._passage_out, None
        self._cancel_passage_timer("out")
        if run is None:
            return
        active = frozenset(s for s in run.sensors if self._active(s))
        self._dispatch(PassageEnd(sensors=frozenset(run.sensors), still_active=active))
        open_doors = sorted(active & run.doors)
        if warn and open_doors:
            self._passage_warn(open_doors)
        elif self._passage_pushed:
            self.notifier.clear(self._passage_pushed, PUSH_PASSAGE_TAG)
            self._passage_pushed.clear()

    @callback
    def _passage_door_guard(self, door: str) -> None:
        """Reinkommen: Tür nach der Durchgangszeit noch offen -> Warnung, Wegmelder enden."""
        self._passage_timers.pop(f"guard:{door}", None)
        if door not in self._passage_in_doors or self.ctx.state is AlarmState.DISARMED:
            return
        self._passage_end_sensors(self._passage_in_doors[door])
        self._passage_warn([door])

    @callback
    def _passage_end_sensors(self, sensors: frozenset[str]) -> None:
        if not sensors or self.ctx.state is AlarmState.DISARMED:
            return
        active = frozenset(s for s in sensors if self._active(s))
        self._dispatch(PassageEnd(sensors=sensors, still_active=active, close_doors=False))

    def _passage_restored(self, sensors: frozenset[str]) -> None:
        """Reinkommen: Tür wieder zu -> Wegmelder nach der Nachlaufzeit wieder überwachen."""
        for door in sensors & self._passage_in_doors.keys():
            path = self._passage_in_doors.pop(door)
            self._cancel_passage_timer(f"guard:{door}")
            if path:
                after = self.passage_config().path_after
                self._passage_later(
                    f"path:{door}", after, lambda p=path: self._passage_end_sensors(p)
                )

    def _passage_warn(self, doors: list[str]) -> None:
        names = ", ".join(display_name(self.hass, d) for d in doors)
        _LOGGER.warning("Nach dem Durchgang noch offen, nicht überwacht: %s", names)
        self.fire_event({"type": "PassageDoorOpen", "doors": doors})
        message = tr(self.lang, "passage_open", door=names, profile=self._profile_label())
        self._passage_notify(message, {"melder": names}, tag=PUSH_PASSAGE_TAG)

    def _passage_notify(
        self,
        message: str,
        values: dict[str, Any],
        *,
        tag: str,
        actions: list[dict[str, Any]] | None = None,
    ) -> list[str]:
        data: dict[str, Any] = {"tag": tag}
        if actions:
            data["actions"] = actions
        sent = self.notifier.notify(
            NotifyEvent.PASSAGE,
            tr(self.lang, "passage_title"),
            message,
            values={"profil": self._profile_label(), **values},
            data=data,
            test_mode=self.ctx.test_mode,
        )
        if tag == PUSH_PASSAGE_TAG:
            if stale := self._passage_pushed - set(sent):
                self.notifier.clear(stale, PUSH_PASSAGE_TAG)
            self._passage_pushed = set(sent)
        return sent

    def _profile_label(self) -> str:
        return self.profile_name(self.ctx.profile.profile_id) if self.ctx.profile else ""

    def _passage_later(self, key: str, seconds: float, action: Callable[[], None]) -> None:
        self._cancel_passage_timer(key)

        @callback
        def _fire(_now: Any) -> None:
            self._passage_timers.pop(key, None)
            action()

        self._passage_timers[key] = async_call_later(self.hass, seconds, _fire)

    def _cancel_passage_timer(self, key: str) -> None:
        if (timer := self._passage_timers.pop(key, None)) is not None:
            timer()

    def _passage_reset(self) -> None:
        """Unscharf oder Entladen: jeder Durchgang endet (Überbrückungen leert die Maschine)."""
        for timer in self._passage_timers.values():
            timer()
        self._passage_timers.clear()
        self._passage_in_doors.clear()
        self._passage_out = None
        if self._passage_pushed:
            self.notifier.clear(self._passage_pushed, PUSH_PASSAGE_TAG)
            self._passage_pushed.clear()

    def passage_info(self) -> dict[str, Any] | None:
        """Für Anzeige und Attribute: laufender Durchgang (sonst None)."""
        run = self._passage_out
        if run is None and not self._passage_in_doors and not self.ctx.passage:
            return None
        return {
            "direction": Direction.OUT.value if run is not None else Direction.IN.value,
            "until": dt_util.utc_from_timestamp(run.until).isoformat() if run else None,
            "by": run.by if run else self.changed_by,
            "doors": sorted(run.doors if run else self._passage_in_doors.keys()),
            "doors_allowed": sorted(self.ctx.passage_doors),
            "sensors": sorted(self.ctx.passage),
        }

    async def _on_push_action(self, event: HaEventAny[Any]) -> None:
        action = event.data.get("action")
        if not isinstance(action, str):
            return
        for prefix in (PUSH_ARM_FORCE_PREFIX, PUSH_ARM_RETRY_PREFIX, PUSH_ARM_NOW_PREFIX):
            if action.startswith(prefix):
                await self._on_push_arm(prefix, action[len(prefix) :], event.context.user_id)
                return
        if action.startswith((PUSH_EXIT_ALARM_PREFIX, PUSH_EXIT_LET_PREFIX)):
            await self._on_push_exit(action, event.context.user_id)
            return
        if action.startswith(PUSH_PASSAGE_END_PREFIX):
            self._on_push_passage_end(action)
            return
        if action.startswith(PUSH_PASSAGE_PREFIX) and self.push_disarm:
            await self._on_push_passage(action, event.context.user_id)
            return
        if not action.startswith(PUSH_ACTION_PREFIX) or not self.push_disarm:
            return
        if self._session is None or action != f"{PUSH_ACTION_PREFIX}{self._session}":
            _LOGGER.warning(
                "Veralteter Push-Knopf ignoriert (gehört zu einer früheren Scharfschaltung)"
            )
            return
        user_id = event.context.user_id
        user = await self.hass.auth.async_get_user(user_id) if user_id else None
        if user is None or not user.is_active or user.system_generated:
            _LOGGER.warning("Push-Knopf ohne gültigen Home-Assistant-Benutzer ignoriert")
            return
        if self.ctx.state is AlarmState.DISARMED:
            return
        targets = self._alarm_targets()
        try:
            actor = await self.async_actor_for_user(user.id, self._action_for_disarm())
        except ServiceValidationError:
            self.notifier.send(
                targets,
                tr(self.lang, "push_denied_title"),
                tr(self.lang, "push_denied", who=user.name),
                test_mode=self.ctx.test_mode,
            )
            return
        _LOGGER.warning("Push-Knopf durch %s (Zustand %s)", actor, self.ctx.state.value)
        # Die Rückmeldung "unscharf geschaltet von …" verschickt _notify_state_change
        self._via_push = (actor, targets)
        try:
            self.disarm_trusted(changed_by=actor)
        finally:
            self._via_push = None

    async def _on_push_passage(self, action: str, user_id: str | None) -> None:
        """Push-Knopf "Reinlassen" (Durchgang, ADR 0013): bleibt scharf, Tür frei bis zu."""
        if self._session is None or action != f"{PUSH_PASSAGE_PREFIX}{self._session}":
            _LOGGER.warning("Veralteter Push-Knopf „Reinlassen“ ignoriert")
            return
        user = await self.hass.auth.async_get_user(user_id) if user_id else None
        if user is None or not user.is_active or user.system_generated:
            _LOGGER.warning("Push-Knopf ohne gültigen Home-Assistant-Benutzer ignoriert")
            return
        if self.ctx.state is not AlarmState.PENDING or not self.passage_ready:
            return  # Eingangsverzögerung vorbei (Alarm) oder schon unscharf
        try:
            actor = await self.async_actor_for_user(user.id, Action.PASSAGE)
        except ServiceValidationError:
            self.notifier.send(
                self._alarm_targets(),
                tr(self.lang, "push_denied_title"),
                tr(self.lang, "push_denied", who=user.name),
                test_mode=self.ctx.test_mode,
            )
            return
        _LOGGER.warning("Push-Knopf „Reinlassen“ durch %s", actor)
        self.passage(actor or user.name)

    @callback
    def _on_push_passage_end(self, action: str) -> None:
        """Push-Knopf „Durchgang beenden“ (0.72): Tür und Weg sofort wieder überwachen."""
        if self._session is None or action != f"{PUSH_PASSAGE_END_PREFIX}{self._session}":
            _LOGGER.warning("Veralteter Push-Knopf „Durchgang beenden“ ignoriert")
            return
        if self._passage_out is None:
            return  # schon vorbei
        _LOGGER.warning("Durchgang per Push-Knopf beendet")
        self._passage_out_end()

    async def _on_push_exit(self, action: str, user_id: str | None) -> None:
        """Push-Knöpfe der Ausgangserkennung (ADR 0014): „Alarm jetzt“ und „Durchlassen“."""
        if self._session is None or action not in (
            f"{PUSH_EXIT_ALARM_PREFIX}{self._session}",
            f"{PUSH_EXIT_LET_PREFIX}{self._session}",
        ):
            _LOGGER.warning("Veralteter Push-Knopf der Ausgangserkennung ignoriert")
            return
        auto = self.ctx.state is AlarmState.ARMED and self._exit_passage_door is not None
        if self.ctx.state is not AlarmState.PENDING and not auto:
            return  # Wartezeit oder Durchgang schon vorbei
        if action.startswith(PUSH_EXIT_ALARM_PREFIX):
            # Alarm jetzt: jeder Empfänger darf auslösen – das macht die Anlage nur strenger
            _LOGGER.warning("Ausgangserkennung: Alarm jetzt per Push")
            self.exit_alarm_now()
            return
        user = await self.hass.auth.async_get_user(user_id) if user_id else None
        if user is None or not user.is_active or user.system_generated:
            _LOGGER.warning("Push-Knopf ohne gültigen Home-Assistant-Benutzer ignoriert")
            return
        try:
            actor = await self.async_actor_for_user(user.id, Action.PASSAGE)
        except ServiceValidationError:
            self.notifier.send(
                self._alarm_targets(),
                tr(self.lang, "push_denied_title"),
                tr(self.lang, "push_denied", who=user.name),
                test_mode=self.ctx.test_mode,
            )
            return
        _LOGGER.warning("Ausgangserkennung: Durchlassen per Push")
        door = self.exit.watch.door if self.exit.watch else self.ctx.trigger_sensor
        self.exit.end()
        self.exit_let_out(door, actor or user.name, None)

    @callback
    def exit_alarm_now(self) -> None:
        """„Alarm jetzt“: sofort auslösen – in der stillen Wartezeit oder im automatischen
        Durchgang der Ausgangserkennung. Macht die Anlage nur strenger."""
        door = self._exit_passage_door or self.ctx.trigger_sensor or "alarm_now"
        if self.ctx.state is AlarmState.PENDING:
            self.exit.end()
        elif not (self.ctx.state is AlarmState.ARMED and self._exit_passage_door):
            return
        if self._exit_passage_door:
            self._passage_out_end(warn=False)
            self._exit_passage_door = None
        self._dispatch(AlarmNow(sensor_key=door))

    @callback
    def exit_passage_left(self, who: str, person: str) -> None:
        """Automatischer Durchgang: jemand ist wirklich weg – Durchgang sofort beenden."""
        if self._exit_passage_door is None:
            return
        door = self._exit_passage_door
        self._passage_out_end(warn=True)
        self.fire_event(
            {
                "type": "ExitDetected",
                "profile_id": self.ctx.profile.profile_id if self.ctx.profile else None,
                "door": door,
                "person": person,
            }
        )
        self.notifier.send_to_alarm_recipients(
            tr(self.lang, "exit_title"),
            tr(
                self.lang,
                "exit_passage_left",
                who=who,
                door=display_name(self.hass, door),
                profile=self._profile_label(),
            ),
            profile_targets=self._alarm_targets(),
            data={"tag": PUSH_TAG},
            test_mode=self.ctx.test_mode,
        )
        self._notify()

    @callback
    def _exit_auto_passage(self, door: str) -> None:
        """Melder im Haus meldete vor dem Öffnen: wie die Durchgang-Taste „rausgehen“ – die Tür
        ist für die Durchgangszeit frei (raus und wieder rein), das Profil bleibt scharf."""
        if self.ctx.state is not AlarmState.PENDING:
            return
        config = self.passage_config()
        label = tr(self.lang, "exit_label")
        path = path_sensors(config, self.armed_sensors, self.ctx.bypassed)
        self._passage_out_end(warn=False)
        self._dispatch(PassageIn(door=None, path=frozenset(), by=label))
        self._dispatch(PassageOut(doors=frozenset({door}), path=path, first_only=True, by=label))
        run = PassageOutRun(
            until=dt_util.utcnow().timestamp() + config.duration * 60,
            by=label,
            end=config.out_end,
            sensors=set(path),
        )
        run.doors.add(door)
        self._passage_out = run
        self._passage_later("out", config.duration * 60, self._passage_out_end)
        self._exit_passage_door = door
        self.exit.watch_passage(door, run.until)
        _LOGGER.info("Ausgangserkennung: automatischer Durchgang (%s Min.)", config.duration)
        self._send_exit_push(auto_minutes=config.duration)
        self._notify()

    @callback
    def exit_let_out(self, door: str | None, who: str, person: str | None) -> None:
        """Jemand ist rausgegangen (oder durchgelassen): bleibt scharf, Tür frei bis zu."""
        if self.ctx.state is not AlarmState.PENDING:
            return
        if door is not None and not self._active(door):
            door = None  # schon wieder zu: nichts zu überbrücken
        self._dispatch(PassageIn(door=door, path=frozenset(), by=who))
        if door is not None:
            self._passage_in_doors[door] = frozenset()
            self._passage_later(
                f"guard:{door}",
                self.passage_config().duration * 60,
                lambda: self._passage_door_guard(door),
            )
        door_name = display_name(self.hass, door) if door else "–"
        key = "exit_left" if person is not None else "exit_let"
        self.fire_event(
            {
                "type": "ExitDetected" if person is not None else "ExitLetThrough",
                "profile_id": self.ctx.profile.profile_id if self.ctx.profile else None,
                "door": door,
                "person": person,
            }
        )
        sent = self.notifier.send_to_alarm_recipients(
            tr(self.lang, "exit_title"),
            tr(self.lang, key, who=who, door=door_name, profile=self._profile_label()),
            profile_targets=self._alarm_targets(),
            data={"tag": PUSH_TAG},
            test_mode=self.ctx.test_mode,
        )
        self._pushed_targets = set(sent)
        self._notify()

    @callback
    def _send_exit_push(self, auto_minutes: int | None = None) -> None:
        """Sofort an alle Alarm-Empfänger: Tür offen – Alarm jetzt oder durchlassen?

        ``auto_minutes``: automatischer Durchgang (Melder im Haus) – dann nur „Alarm jetzt“.
        """
        door = self.ctx.trigger_sensor or ""
        config = parse_exit(self.options, self.ctx.profile.profile_id if self.ctx.profile else None)
        actions = []
        if self._session is not None:
            actions.append(
                {
                    "action": f"{PUSH_EXIT_ALARM_PREFIX}{self._session}",
                    "title": tr(self.lang, "btn_exit_alarm"),
                }
            )
            if auto_minutes is not None:
                actions.extend(self._passage_end_action())  # 0.72
            if self.push_disarm and auto_minutes is None:
                actions.append(
                    {
                        "action": f"{PUSH_EXIT_LET_PREFIX}{self._session}",
                        "title": tr(self.lang, "btn_exit_let"),
                        "authenticationRequired": True,
                    }
                )
        sent = self.notifier.send_to_alarm_recipients(
            tr(self.lang, "exit_title"),
            tr(
                self.lang,
                "exit_auto" if auto_minutes is not None else "exit_start",
                door=display_name(self.hass, door),
                profile=self._profile_label(),
                minutes=auto_minutes if auto_minutes is not None else config.wait,
            ),
            profile_targets=self._alarm_targets(),
            data={"tag": PUSH_TAG, "actions": actions},
            test_mode=self.ctx.test_mode,
        )
        self._pushed_targets.update(sent)

    async def _on_push_arm(self, prefix: str, token: str, user_id: str | None) -> None:
        """Push-Knöpfe "Trotzdem scharf", "Erneut versuchen", "Jetzt scharf"."""
        pending = self._pending_arms.pop(token, None)
        if pending is None or pending[1] < time.monotonic():
            _LOGGER.warning("Veralteter Push-Knopf zum Scharfschalten ignoriert")
            return
        user = await self.hass.auth.async_get_user(user_id) if user_id else None
        if user is None or not user.is_active or user.system_generated:
            _LOGGER.warning("Push-Knopf ohne gültigen Home-Assistant-Benutzer ignoriert")
            return
        if self.ctx.state is not AlarmState.DISARMED:
            return
        profile_id = pending[0]
        try:
            actor = await self.async_actor_for_user(user.id, Action.ARM)
            # Scheitert es erneut, kommt eine neue Nachricht mit neuen Knöpfen
            self.arm(profile_id, confirmed=prefix == PUSH_ARM_FORCE_PREFIX, changed_by=actor)
        except ServiceValidationError as err:
            _LOGGER.info("Scharfschalten per Push-Knopf nicht möglich: %s", err)
