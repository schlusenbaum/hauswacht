"""Laufzeitschicht – Bedienung: scharf, unscharf, Alarm beenden, Codes, Push-Knopf.

Teil von :class:`~.runtime.HauswachtRuntime` (aufgeteilt in Optimierung Punkt 5).
"""

from __future__ import annotations

import secrets
import time
from collections.abc import Mapping
from datetime import timedelta
from typing import Any

from homeassistant.core import callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    ISSUE_PIN_COVERAGE,
    ISSUE_PIN_MASTER_ONLY,
    MASTER_USER_ID,
    OPT_DURESS_NOTIFY,
    PUSH_ACTION_PREFIX,
    PUSH_ARM_FORCE_PREFIX,
    PUSH_ARM_NOW_PREFIX,
    PUSH_ARM_RETRY_PREFIX,
    PUSH_ARM_TAG,
    PUSH_CODE_TAG,
    PUSH_PASSAGE_PREFIX,
    PUSH_TAG,
)
from .core.always_active import (
    parse_arm_on_close,
)
from .core.areas import parse_areas
from .core.code_guard import (
    CodeGuardState,
    current_failures,
    register_failure,
    register_success,
    remaining_lock,
)
from .core.controls import looks_like_card, normalize_tag
from .core.notify_events import NotifyEvent
from .core.profiles import (
    auto_enabled,
    find_profile,
    profile_enabled,
)
from .core.reactions import (
    invalid_code_message,
    parse_reaction,
)
from .core.rules import (
    build_engine,
    profile_rule_ids,
)
from .core.sensors import (
    sensor_role,
)
from .core.speech import profile_speakers
from .core.state_machine import (
    AlarmState,
    ArmRequested,
    ConfirmationRequired,
    DisarmRequested,
    Effect,
    SensorRole,
)
from .core.texts import tr
from .core.users import (
    Action,
    Identity,
    User,
    allowed_in,
    disabled_tag,
    find_by_ha_user,
    identity_label,
    match_pin,
    match_tag,
    people_without_pin,
    tag_credential,
)
from .core.users import label as users_label
from .names import display_name
from .runtime_common import _LOGGER, PENDING_ARM_SECONDS, REMINDER_ARM_SECONDS


class ControlsMixin:
    """Bedienung: scharf, unscharf, Alarm beenden, Codes, Push-Knopf „Unscharf schalten“."""

    # --- Bedienung ---------------------------------------------------------

    @callback
    def arm(
        self, profile_ref: str, *, confirmed: bool = False, changed_by: str | None = None
    ) -> None:
        """Schaltet ein Profil scharf (Profil-ID oder Name)."""
        tester = self.main.siren_tester
        if tester is not None and tester.running is not None:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="siren_test_running"
            )
        profile_id = find_profile(self.options, profile_ref)
        profile = self.profiles.get(profile_id) if profile_id else None
        if profile_id is None or profile is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_profile",
                translation_placeholders={"profile": profile_ref},
            )
        if not profile_enabled(self.options, profile_id):
            # Profil aus (ADR 0023): lässt sich nicht scharf schalten
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="profile_disabled",
                translation_placeholders={"profile": self.profile_name(profile_id)},
            )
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
        if not sensors and not engine.watched():
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="profile_has_no_sensors",
                translation_placeholders={"profile": self.profile_name(profile_id)},
            )
        if self.ctx.state is AlarmState.DISARMED:
            self.single_sensors = sensors
            self.armed_sensors = sensors | engine.watched()
            self._engine = engine
            closing = parse_arm_on_close(self.entry.options, profile_id)
            # „Scharf beim Schließen der Tür“ gehört zur Automatik (ADR 0023)
            closes = closing.enabled and auto_enabled(self.entry.options, profile_id)
            self._exit_doors = closing.doors if closes else frozenset()
            self._exit_settle = closing.settle
        previous = self.changed_by
        self.changed_by = changed_by
        effects = self._dispatch(
            ArmRequested(
                profile=profile,
                # Ausgangstüren dürfen beim Scharfschalten offen sein (Scharf durch Schließen)
                readiness=self.readiness_for(
                    self.single_sensors - self._exit_doors,
                    tilt_allowed=self.tilt_allowed(profile_id),
                ),
                confirmed=confirmed,
            )
        )
        try:
            self._raise_for_rejection(effects)
        except ServiceValidationError as err:
            self.changed_by = previous
            self._notify_arm_failed(profile_id, effects, err, changed_by)
            raise
        if self._arm_pushed:
            self.notifier.clear(self._arm_pushed, PUSH_ARM_TAG)
            self._arm_pushed.clear()

    def _notify_arm_failed(
        self,
        profile_id: str,
        effects: tuple[Effect, ...],
        err: ServiceValidationError,
        changed_by: str | None,
    ) -> None:
        """Push "Scharfschalten gescheitert" mit "Trotzdem scharf" / "Erneut versuchen"."""
        can_confirm = any(isinstance(e, ConfirmationRequired) for e in effects)
        token = secrets.token_hex(8)
        self._pending_arms[token] = (profile_id, time.monotonic() + PENDING_ARM_SECONDS)
        actions = []
        if can_confirm:
            actions.append(
                {
                    "action": f"{PUSH_ARM_FORCE_PREFIX}{token}",
                    "title": tr(self.lang, "btn_arm_anyway"),
                    "authenticationRequired": True,
                }
            )
        actions.append(
            {
                "action": f"{PUSH_ARM_RETRY_PREFIX}{token}",
                "title": tr(self.lang, "btn_retry"),
                "authenticationRequired": True,
            }
        )
        by = tr(self.lang, "by_paren", who=changed_by) if changed_by else ""
        sent = self.notifier.notify(
            NotifyEvent.ARM_FAILED,
            tr(self.lang, "arm_failed_title"),
            tr(self.lang, "arm_failed", profile=self.profile_name(profile_id), by=by, reason=err),
            values={"profil": self.profile_name(profile_id), "wer": changed_by, "grund": str(err)},
            data={"tag": PUSH_ARM_TAG, "actions": actions},
            test_mode=self.ctx.test_mode,
        )
        self._arm_pushed.update(sent)

    @callback
    def send_arm_reminder(self, profile_id: str, message: str) -> None:
        """Erinnerung mit Knopf "Jetzt scharf schalten"."""
        token = secrets.token_hex(8)
        self._pending_arms[token] = (profile_id, time.monotonic() + REMINDER_ARM_SECONDS)
        sent = self.notifier.notify(
            NotifyEvent.REMINDER,
            tr(self.lang, "reminder_title"),
            message,
            values={"profil": self.profile_name(profile_id)},
            data={
                "tag": PUSH_ARM_TAG,
                "actions": [
                    {
                        "action": f"{PUSH_ARM_NOW_PREFIX}{token}",
                        "title": tr(
                            self.lang, "btn_arm_now", profile=self.profile_name(profile_id)
                        ),
                        "authenticationRequired": True,
                    }
                ],
            },
            test_mode=self.ctx.test_mode,
        )
        self._arm_pushed.update(sent)

    async def async_check_code(self, code: str | None, action: Action) -> str | None:
        """Prüft den PIN (mit Schutz gegen Durchprobieren) und liefert, wer es war.

        Ohne PINs: None. Bedrohungs-PIN: gilt als gültig, löst heimlich einen Notruf aus.
        """
        if not self.has_codes:
            return None
        identity = await self.async_identify(code, action)
        if not identity.duress:
            self.check_allowed(identity.users, action)
        return identity_label(identity, self.lang)

    def check_allowed(self, users: tuple[User, ...], action: Action) -> None:
        """Darf mindestens einer dieser Benutzer die Aktion in diesem Bereich?"""
        if not self.permits(users, action):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="action_not_allowed",
                translation_placeholders={"user": users_label(users, self.lang)},
            )

    async def async_identify(
        self, code: str | None, action: Action, source: str | None = None
    ) -> Identity:
        """Ausweis prüfen: RFID-Karte oder PIN, mit gemeinsamem Schutz gegen Durchprobieren.

        Ungültig -> ServiceValidationError (``invalid_code`` oder ``code_locked``).
        """
        now = time.monotonic()
        locked = remaining_lock(self.main._code_guard, now)
        if locked:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="code_locked",
                translation_placeholders={"seconds": str(locked)},
            )
        timestamp = dt_util.utcnow().timestamp()
        card = match_tag(code, self.users, timestamp)
        if card.users:
            self.main._code_guard = register_success(self.main._code_guard)
            self.main.note_used(f"card:{normalize_tag(code)}")
            return Identity(
                kind="card", users=card.users, credential=tag_credential(code, card.users)
            )
        # PBKDF2 ist absichtlich langsam: im Hintergrund, damit Home Assistant nicht hängt
        match = await self.hass.async_add_executor_job(match_pin, code, self.users, timestamp)
        if match.duress:
            self.main._code_guard = register_success(self.main._code_guard)
            for user in match.duress:
                self.main.note_used(f"pin:{user.user_id}")
            self._send_duress_alert(users_label(match.duress, self.lang), action)
            return Identity(kind="pin", users=match.duress, duress=True)
        if match.users:
            self.main._code_guard = register_success(self.main._code_guard)
            for user in match.users:
                self.main.note_used(f"pin:{user.user_id}")
            return Identity(kind="pin", users=match.users)
        blocked = match.blocked + card.blocked
        if blocked:
            self.notifier.send_system(
                tr(self.lang, "blocked_credential_title"),
                tr(self.lang, "blocked_credential", who=users_label(blocked, self.lang)),
            )
        disabled = disabled_tag(code, self.users)
        if disabled is not None:
            owner, card_name = disabled
            self.notifier.send_system(
                tr(self.lang, "card_disabled_title"),
                tr(
                    self.lang,
                    "card_disabled",
                    card=card_name or normalize_tag(code),
                    who=owner.name,
                    where=source or "–",
                ),
            )
        if looks_like_card(code) and not blocked and disabled is None:
            # Unbekannte Karte (z. B. zum Anlernen): kann kein PIN sein und ist nicht zu erraten,
            # zählt daher nicht als Fehleingabe.
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="invalid_code")
        result = register_failure(self.main._code_guard, now)
        self.main._code_guard = result.state
        self.main._notify()
        failures = result.state.failures
        self.fire_event(
            {"type": "InvalidCode", "failures": failures, "lock_seconds": result.lock_seconds},
        )
        if result.warn:
            # Gleicher tag: jede neue Warnung ersetzt die vorige auf dem Handy
            sent = self.notifier.send_system(
                *invalid_code_message(failures, result.lock_seconds, self.lang),
                data={"tag": PUSH_CODE_TAG},
            )
            self.main._code_pushed.update(sent)
        if result.lock_seconds:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="code_locked",
                translation_placeholders={"seconds": str(result.lock_seconds)},
            )
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="invalid_code")

    def code_guard_info(self) -> dict[str, Any]:
        """Falscheingaben und Sperre (gemeinsam für alle Bereiche) für die Anzeige."""
        guard = self.main._code_guard
        left = remaining_lock(guard, time.monotonic())
        return {
            "code_failures": current_failures(guard, time.monotonic()),
            "code_locked_until": (dt_util.utcnow() + timedelta(seconds=left)).isoformat()
            if left
            else None,
        }

    def reset_code_guard(self, by: str | None) -> None:
        """Falscheingabezähler und Sperre zurücksetzen (nur Administratoren)."""
        failures = current_failures(self.main._code_guard, time.monotonic())
        self.main._code_guard = CodeGuardState()
        self.fire_event(
            {"type": "CodeLockReset", "by": by, "failures": failures, **self.all_areas_event()}
        )
        # Wer zurückgesetzt hat, steht im Logbuch – im Log nie ein Name (ADR 0020)
        _LOGGER.info("Falscheingaben zurückgesetzt (%s Fehlversuche)", failures)
        if self.main._code_pushed:
            self.notifier.clear(self.main._code_pushed, PUSH_CODE_TAG)
            self.main._code_pushed.clear()
        for area in self.main.areas.values():
            area._notify()

    def permits(self, users: tuple[User, ...], action: Action) -> bool:
        """Darf mindestens einer dieser Benutzer die Aktion in diesem Bereich?"""
        return allowed_in(users, action, self.area_id)

    @property
    def area_name(self) -> str:
        return parse_areas(self.entry.options)[self.area_id].name

    async def async_user_label(self, user_id: str | None) -> str | None:
        """Name für Logbuch und Nachricht: zugeordneter Benutzer, sonst Home-Assistant-Konto."""
        linked = find_by_ha_user(self.users, user_id)
        if linked is not None:
            return linked.name
        user = await self.hass.auth.async_get_user(user_id) if user_id else None
        return user.name if user is not None else None

    async def async_actor_for_user(self, user_id: str | None, action: Action) -> str | None:
        """Wer bedient ohne PIN (Dashboard-Knopf, Push)? Verknüpfter Benutzer mit Rechten,
        sonst der Name des Home-Assistant-Kontos (dann ist alles erlaubt, wie bisher)."""
        linked = find_by_ha_user(self.users, user_id)
        if linked is not None:
            if not linked.valid_at(dt_util.utcnow().timestamp()) or not linked.may_in(
                action, self.area_id
            ):
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="action_not_allowed",
                    translation_placeholders={"user": linked.name},
                )
            return linked.name
        user = await self.hass.auth.async_get_user(user_id) if user_id else None
        return user.name if user is not None else None

    async def async_authorize(
        self, *, code: str | None, user_id: str | None, action: Action, require_code: bool
    ) -> str | None:
        """PIN prüfen, wenn nötig – sonst über das Home-Assistant-Konto zuordnen."""
        if require_code and self.has_codes:
            return await self.async_check_code(code, action)
        return await self.async_actor_for_user(user_id, action)

    async def _async_check_pin_coverage(self) -> None:
        """Reparatur-Hinweis, wenn es PINs gibt, aber Personen ohne PIN."""
        missing = people_without_pin(self.users, ignore=[MASTER_USER_ID])
        # Mit Master-PIN können sie trotzdem unscharf schalten – nur eben mit dem Master-PIN
        master = any(u.user_id == MASTER_USER_ID and u.pin is not None for u in self.users)
        if missing:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                ISSUE_PIN_COVERAGE,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=ISSUE_PIN_MASTER_ONLY if master else ISSUE_PIN_COVERAGE,
                translation_placeholders={
                    "people": ", ".join(missing),
                    "buttons": tr(self.lang, "on" if self.buttons_without_pin else "off"),
                },
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_PIN_COVERAGE)

    def _send_duress_alert(self, actor: str, action: Action) -> None:
        """Heimlicher Notruf: nur Push an die eigens festgelegten Empfänger, sonst nichts
        Sichtbares (kein Logbuch-Text, keine Benachrichtigung in Home Assistant)."""
        targets = [t for t in self.entry.options.get(OPT_DURESS_NOTIFY, []) if isinstance(t, str)]
        what = tr(
            self.lang,
            {
                Action.ARM: "duress_arm",
                Action.DISARM: "duress_disarm",
                Action.END_ALARM: "duress_end_alarm",
                Action.PASSAGE: "duress_passage",
            }[action],
        )
        self.notifier.send_duress(
            targets,
            tr(self.lang, "duress_title"),
            tr(self.lang, "duress", who=actor, what=what),
            test_mode=self.ctx.test_mode,
        )

    def _action_for_disarm(self) -> Action:
        if self.ctx.state in (AlarmState.TRIGGERED, AlarmState.ALARM_HOLD):
            return Action.END_ALARM
        return Action.DISARM

    async def async_disarm(self, code: str | None, user_id: str | None = None) -> None:
        """Unscharf schalten; während eines Alarms nur den Alarm beenden (bleibt scharf)."""
        actor = await self.async_authorize(
            code=code, user_id=user_id, action=self._action_for_disarm(), require_code=True
        )
        self.disarm_trusted(changed_by=actor)

    @callback
    def disarm_trusted(self, changed_by: str | None = None) -> None:
        """Wie ``async_disarm`` ohne PIN – für eigene Automatik und bereits Geprüftes."""
        tester = self.main.siren_tester
        if tester is not None and tester.running is not None:
            tester.stop()  # Unscharf schalten bricht einen Sirenentest ab
        self.changed_by = changed_by
        self._dispatch(self._disarm_request())

    @callback
    def disarm_now(self, changed_by: str | None = None) -> None:
        """Sofort unscharf, auch während eines Alarms (erst Alarm beenden, dann unscharf)."""
        self.changed_by = changed_by
        if self.ctx.state in (AlarmState.TRIGGERED, AlarmState.ALARM_HOLD):
            self._dispatch(self._disarm_request())
        self._dispatch(DisarmRequested(code_valid=True))

    @callback
    def end_alarm(self, changed_by: str | None = None) -> None:
        """Nur den Alarm beenden; außerhalb eines Alarms passiert nichts."""
        if self.ctx.state in (AlarmState.TRIGGERED, AlarmState.ALARM_HOLD):
            self.changed_by = changed_by
            self._dispatch(self._disarm_request())

    def _disarm_request(self) -> DisarmRequested:
        open_now = (
            self._readiness().open_sensors
            if self.ctx.state in (AlarmState.TRIGGERED, AlarmState.ALARM_HOLD)
            else frozenset()
        )
        return DisarmRequested(code_valid=True, open_sensors=open_now)

    # --- Push-Knopf "Unscharf schalten" --------------------------------------

    def entry_doors(self) -> frozenset[str]:
        """Alle konfigurierten Sensoren mit der Rolle "Eingang" (für die Heimkehr-Beobachtung)."""
        doors: set[str] = set()
        for entity_id in self.candidates:
            state = self.hass.states.get(entity_id)
            device_class = state.attributes.get("device_class") if state else None
            if sensor_role(entity_id, device_class, self.role_overrides) is SensorRole.ENTRY:
                doors.add(entity_id)
        return frozenset(doors)

    def _push_actions(self, title: str | None = None) -> dict[str, Any]:
        title = title or tr(self.lang, "btn_disarm")
        if not self.push_disarm or self._session is None:
            return {"tag": PUSH_TAG}
        actions = [
            {
                "action": f"{PUSH_ACTION_PREFIX}{self._session}",
                "title": title,
                # iOS: nur mit entsperrtem Gerät (Face ID / Code)
                "authenticationRequired": True,
            }
        ]
        if self.ctx.state is AlarmState.PENDING and self.passage_ready:
            # Durchgang (ADR 0013): reinlassen statt unscharf – das Profil bleibt scharf
            actions.append(
                {
                    "action": f"{PUSH_PASSAGE_PREFIX}{self._session}",
                    "title": tr(self.lang, "btn_passage"),
                    "authenticationRequired": True,
                }
            )
        return {"tag": PUSH_TAG, "actions": actions}

    def _alarm_targets(self) -> tuple[str, ...]:
        if self.ctx.profile is None:
            return ()
        return parse_reaction(self.entry.options, self.ctx.profile.profile_id).notify

    def _profile_speakers(self, profile_id: str | None = None) -> tuple[str, ...]:
        if profile_id is None and self.ctx.profile is not None:
            profile_id = self.ctx.profile.profile_id
        return profile_speakers(self.entry.options, profile_id)

    @callback
    def _send_alarm_push(
        self, title: str, message: str, values: Mapping[str, Any] | None = None
    ) -> None:
        sent = self.notifier.notify(
            NotifyEvent.ENTRY,
            title,
            message,
            values=values,
            profile_targets=self._alarm_targets(),
            profile_speakers=self._profile_speakers(),
            data=self._push_actions(),
            test_mode=self.ctx.test_mode,
        )
        self._pushed_targets.update(sent)

    @callback
    def _on_entry_delay(self) -> None:
        if self.ctx.profile is None:
            return
        # Ausgangserkennung (ADR 0014): automatischer Durchgang oder stille Wartezeit?
        mode = self.exit.begin()
        if mode == "passage" and self.ctx.trigger_sensor is not None:
            door = self.ctx.trigger_sensor
            # erst nach dieser Zustandsänderung umschalten (die Maschine arbeitet noch)
            self.hass.loop.call_soon(self._exit_auto_passage, door)
            return
        if mode == "wait":
            self._send_exit_push()
            return
        sensor = self.ctx.trigger_sensor or ""
        seconds, _near = self._entry_seconds(self.ctx.profile.entry_delay)
        self._send_alarm_push(
            tr(self.lang, "entry_title"),
            tr(
                self.lang,
                "entry",
                sensor=display_name(self.hass, sensor),
                seconds=seconds,
                profile=self.profile_name(self.ctx.profile.profile_id),
            ),
            {
                "melder": display_name(self.hass, sensor),
                "sekunden": seconds,
                "profil": self.profile_name(self.ctx.profile.profile_id),
            },
        )
