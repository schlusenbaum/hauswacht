"""Laufzeitschicht – Alarm: Reaktion auslösen, quittieren, Ansagen wiederholen.

Teil von :class:`~.runtime.HauswachtRuntime` (aufgeteilt in Optimierung Punkt 5).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta

from homeassistant.components import persistent_notification
from homeassistant.core import callback
from homeassistant.helpers.event import (
    async_track_time_interval,
)

from .const import (
    NOTIFICATION_ALARM,
)
from .core.always_active import (
    ALWAYS_PROFILE_ID,
    always_reaction_options,
    always_runtime,
)
from .core.notify_events import NotifyEvent
from .core.reactions import (
    alarm_message,
    parse_reaction,
)
from .core.speech import parse_speech
from .core.state_machine import (
    ActivateReaction,
    AlarmState,
    StateChanged,
)
from .core.texts import tr
from .names import display_name
from .runtime_common import _LOGGER


class AlarmMixin:
    """Alarm: Reaktion auslösen, quittieren, Ansagen wiederholen."""

    @callback
    def _on_alarm(self, effect: ActivateReaction) -> None:
        prefix = "TESTALARM" if effect.test_mode else "ALARM"
        _LOGGER.warning(
            "%s ausgelöst durch %s (Profil %s, Zyklus %s)",
            prefix,
            effect.sensor_key,
            effect.profile_id,
            effect.cycle,
        )
        if effect.profile_id == ALWAYS_PROFILE_ID:
            reaction = parse_reaction(
                always_reaction_options(self.entry.options), ALWAYS_PROFILE_ID
            )
            profile = always_runtime(self.always)
        else:
            reaction = parse_reaction(self.entry.options, effect.profile_id)
            profile = self.profiles[effect.profile_id]
        decision = self.sirens.activate(
            reaction.siren_targets,
            reaction.tone,
            reaction.volume,
            profile.reaction_time,
            test_mode=effect.test_mode,
        )
        lang = self.lang
        title, message = alarm_message(
            self.profile_name(effect.profile_id),
            display_name(self.hass, effect.sensor_key)
            + (tr(lang, "vibration_suffix") if self.is_vibration(effect.sensor_key) else ""),
            test_mode=effect.test_mode,
            lang=lang,
        )
        if decision.commands:
            message += tr(
                lang, "alarm_sirens", sirens=", ".join(c.entity_id for c in decision.commands)
            )
        if decision.blocked:
            reasons = sorted({b.reason.value for b in decision.blocked})
            message += tr(lang, "alarm_sirens_blocked", reasons=", ".join(reasons))
        alarm_values = {
            "melder": display_name(self.hass, effect.sensor_key),
            "profil": self.profile_name(effect.profile_id),
            "regel": self._fired_rule or "",
        }
        if self._fired_rule:
            message += tr(lang, "alarm_rule", rule=self._fired_rule)
            self._fired_rule = None
        if reaction.silent:
            message += tr(lang, "alarm_silent")
        sent = self.notifier.notify(
            NotifyEvent.ALARM,
            title,
            message,
            profile_targets=reaction.notify,
            profile_speakers=self._profile_speakers(effect.profile_id),
            values=alarm_values,
            test_mode=effect.test_mode,
            data=self._push_actions(tr(lang, "btn_end_alarm")),
            # Stiller Alarm: nichts ansagen (sonst hört es der Eindringling)
            speak=not reaction.silent,
        )
        if not reaction.silent:
            self._start_speech_repeat(
                effect.profile_id,
                self.notifier.fill_values(message, alarm_values),
                test_mode=effect.test_mode,
            )
        self._pushed_targets.update(sent)
        persistent_notification.async_create(
            self.hass, message, title=title, notification_id=NOTIFICATION_ALARM
        )

    @callback
    def _start_speech_repeat(
        self, profile_id: str, values: Mapping[str, str], *, test_mode: bool
    ) -> None:
        """Alarm-Durchsage alle N Sekunden wiederholen, solange der Alarm läuft."""
        self._cancel_speech_repeat()
        seconds = parse_speech(self.entry.options).repeat
        if not seconds:
            return
        speakers = self._profile_speakers(profile_id)

        @callback
        def _again(_now: datetime) -> None:
            if self.ctx.state is not AlarmState.TRIGGERED:
                self._cancel_speech_repeat()
                return
            self.notifier.speak(
                NotifyEvent.ALARM, values, profile_speakers=speakers, test_mode=test_mode
            )

        self._speech_repeat = async_track_time_interval(
            self.hass, _again, timedelta(seconds=seconds)
        )

    @callback
    def _observe_entry(self, effect: StateChanged) -> None:
        """Heimkehr-Beobachtung: Zeit von "Tür auf" bis "unscharf" messen (schaltet nichts)."""
        if effect.new is AlarmState.PENDING and effect.old is not AlarmState.PENDING:
            sensor = self.ctx.trigger_sensor
            if sensor and self.simulated(sensor) is not None:
                return  # simulierte Tür (Testkarte) – keine echte Messung (0.75)
            profile = self.ctx.profile
            self.homecoming.entry_started(
                self.ctx.trigger_sensor, profile.entry_delay if profile else 0
            )
        elif effect.old is AlarmState.PENDING and effect.new is not AlarmState.PENDING:
            self.homecoming.entry_finished(
                in_time=effect.new is AlarmState.DISARMED,
                passage=effect.new is AlarmState.ARMED,  # Durchgang: bleibt scharf
            )

    @callback
    def _cancel_speech_repeat(self) -> None:
        if self._speech_repeat is not None:
            self._speech_repeat()
            self._speech_repeat = None
