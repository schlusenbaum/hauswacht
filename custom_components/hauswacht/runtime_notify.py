"""Laufzeitschicht – Benachrichtigungen zum Zustand (scharf, unscharf, Erinnerungen).

Teil von :class:`~.runtime.HauswachtRuntime` (aufgeteilt in Optimierung Punkt 5).
"""

from __future__ import annotations

from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.core import callback

from .const import (
    NOTIFICATION_ARM_HINT,
)
from .core.notify_events import NotifyEvent
from .core.notify_events import enabled as notify_enabled
from .core.reactions import (
    auto_armed_message,
    auto_disarmed_message,
)
from .core.state_machine import (
    AlarmState,
    StateChanged,
)
from .core.texts import by as by_text
from .core.texts import tr


class NotifyMixin:
    """Benachrichtigungen zum Zustand (scharf, unscharf, Erinnerungen)."""

    def _state_push(
        self, event: NotifyEvent, title: str, message: str, values: dict[str, Any]
    ) -> None:
        """Scharf-/Unscharf-Nachricht: ersetzt die vorige auf dem Handy (gleicher ``tag``),
        bei Empfängern, die diesmal nichts bekommen, wird die alte weggeräumt."""
        self._state_replace(
            self.notifier.notify(
                event,
                title,
                message,
                values=values,
                data={"tag": self._state_tag},
                test_mode=self.ctx.test_mode,
            )
        )

    def _state_replace(self, sent: list[str]) -> None:
        """Neue Scharf-/Unscharf-Nachricht verschickt: bei den übrigen die alte wegräumen."""
        now = set(sent)
        if stale := self._state_pushed - now:
            self.notifier.clear(stale, self._state_tag)
        self._state_pushed = now

    def _clear_state_push(self) -> None:
        if self._state_pushed:
            self.notifier.clear(self._state_pushed, self._state_tag)
            self._state_pushed = set()

    def _notify_armed(self) -> None:
        """Eine Nachricht beim Scharfschalten.

        "Scharf geschaltet" an: diese Nachricht, ergänzt um die Lücken. Sonst – nur wenn es
        Lücken gibt – der "Hinweis beim Scharfschalten". Nie beide.
        """
        if self.ctx.profile is None:
            return
        lang = self.lang
        profile = self.profile_name(self.ctx.profile.profile_id)
        by = by_text(lang, self.changed_by)
        lines, open_names = self._arm_gaps()
        gaps = "; ".join(lines)
        values: dict[str, Any] = {"profil": profile, "wer": self.changed_by}
        if lines:
            values |= {"offen": ", ".join(open_names), "grund": gaps}
        reason, self._auto_arm_reason = self._auto_arm_reason, None
        tail = f" {tr(lang, 'arm_gaps_tail', items=gaps)}" if lines else ""
        if notify_enabled(self.entry.options, NotifyEvent.ARMED, push_disarm=self.push_disarm):
            message = (
                tr(lang, "auto_armed", profile=profile, reason=reason)
                if reason is not None
                else tr(lang, "armed", profile=profile, by=by)
            )
            self._state_push(NotifyEvent.ARMED, tr(lang, "armed_title"), message + tail, values)
        elif reason is not None and self._automation_notify_on():
            # Nur die Automatik-Nachricht (mit den Lücken), nicht zusätzlich den Hinweis
            title, message = auto_armed_message(profile, reason, lang)
            self._state_push(
                NotifyEvent.AUTOMATION,
                title,
                message + tail,
                {"profil": profile, "grund": reason},
            )
        elif lines:
            message = tr(lang, "arm_gaps", profile=profile, by=by, items=gaps)
            self._state_push(NotifyEvent.ARM_HINT, tr(lang, "arm_hint_title"), message, values)
        else:
            self._clear_state_push()  # alte Unscharf-Nachricht weg
        if lines:
            persistent_notification.async_create(
                self.hass,
                tr(lang, "arm_gaps", profile=profile, by=by, items=gaps),
                title=tr(lang, "arm_hint_short_title"),
                notification_id=NOTIFICATION_ARM_HINT,
            )

    def _notify_state_change(self, effect: StateChanged) -> None:
        """Ereignisse "Scharf geschaltet" und "Unscharf geschaltet" (standardmäßig aus)."""
        lang = self.lang
        by = by_text(lang, self.changed_by)
        if (
            effect.new is AlarmState.ARMED
            and effect.old in (AlarmState.ARMING, AlarmState.DISARMED)
            and self.ctx.profile is not None
        ):
            self._notify_armed()
        if effect.new is AlarmState.DISARMED:
            persistent_notification.async_dismiss(self.hass, NOTIFICATION_ARM_HINT)
        if effect.cause == "always_alarm_ended":
            self.notifier.notify(
                NotifyEvent.ALARM_ENDED,
                tr(lang, "alarm_ended_title"),
                tr(lang, "alarm_ended_disarmed", by=by),
                values={"wer": self.changed_by},
                test_mode=self.ctx.test_mode,
            )
        if effect.new is AlarmState.DISARMED and effect.old is not AlarmState.DISARMED:
            self._notify_disarmed(by)

    def _automation_notify_on(self) -> bool:
        return notify_enabled(
            self.entry.options, NotifyEvent.AUTOMATION, push_disarm=self.push_disarm
        )

    def _notify_disarmed(self, by: str) -> None:
        """Eine Nachricht beim Unscharfschalten – sie ersetzt die Scharf-Nachricht; wer keine
        Unscharf-Nachricht bekommt, bei dem verschwindet die alte einfach."""
        lang = self.lang
        self._auto_arm_reason = None
        reason, self._auto_disarm_reason = self._auto_disarm_reason, None
        if self._via_push is not None:
            # Push-Knopf: Rückmeldung an die Alarm-Empfänger, ersetzt die Scharf-Nachricht
            actor, targets = self._via_push
            self._state_replace(
                self.notifier.send(
                    targets,
                    tr(lang, "disarmed_title"),
                    tr(lang, "push_disarmed", who=actor),
                    test_mode=self.ctx.test_mode,
                    data={"tag": self._state_tag},
                )
            )
            return
        profile = self.profile_name(reason[0]) if reason is not None else ""
        if notify_enabled(self.entry.options, NotifyEvent.DISARMED, push_disarm=self.push_disarm):
            message = (
                tr(lang, "auto_disarmed", profile=profile, reason=reason[1])
                if reason is not None
                else tr(lang, "disarmed", by=by)
            )
            self._state_push(
                NotifyEvent.DISARMED,
                tr(lang, "disarmed_title"),
                message,
                {"wer": self.changed_by},
            )
        elif reason is not None and self._automation_notify_on():
            title, message = auto_disarmed_message(profile, reason[1], lang)
            self._state_push(
                NotifyEvent.AUTOMATION, title, message, {"profil": profile, "grund": reason[1]}
            )
        else:
            self._clear_state_push()

    @callback
    def auto_arm(self, profile_id: str, reason: str) -> None:
        """Automatik schaltet scharf: der Grund steht dann in der einen Scharf-Nachricht."""
        self._auto_arm_reason = reason
        try:
            self.arm(profile_id, changed_by=tr(self.lang, "automation_actor"))
        finally:
            if self.ctx.state is AlarmState.DISARMED:
                self._auto_arm_reason = None  # gescheitert
