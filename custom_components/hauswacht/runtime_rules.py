"""Laufzeitschicht – Auslöseregeln („Tür, dann Keller“).

Teil von :class:`~.runtime.HauswachtRuntime` (aufgeteilt in Optimierung Punkt 5).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from homeassistant.core import callback
from homeassistant.helpers.event import (
    async_call_later,
)
from homeassistant.util import dt as dt_util

from .core.conditions import all_met as conditions_met
from .core.confirmation import FREQUENT_COUNT
from .core.notify_events import NotifyEvent
from .core.rules import (
    STRICTNESS,
    Progress,
    Rule,
    RuleResult,
    build_engine,
    describe_rule,
)
from .core.state_machine import (
    AlarmState,
    SensorRole,
    SensorTriggered,
)
from .core.texts import quoted, tr
from .names import display_name
from .runtime_common import _LOGGER


class RulesMixin:
    """Auslöseregeln („Tür, dann Keller“)."""

    # --- Regeln ("Tür, dann Keller") ----------------------------------------

    def _all_rule_sensors(self) -> frozenset[str]:
        return build_engine(self.rules.values(), self.zones, self._labels).watched()

    def rule_names(self, entity_id: str) -> list[str]:
        """Regeln des scharfen Profils, in denen der Melder vorkommt."""
        return [
            rule.name
            for rule in self._engine.rules
            if any(entity_id in m for m in self._engine.members.get(rule.rule_id, []))
        ]

    @callback
    def _sensor_triggered(self, entity_id: str, role: SensorRole) -> None:
        """Allein auslösende Melder direkt weiter, Regelmelder über die Regeln."""
        if entity_id in self.always_sensors and role is not SensorRole.TAMPER_24H:
            self._always_triggered(entity_id)
            return
        if role is SensorRole.TAMPER_24H or entity_id in self.single_sensors:
            self._dispatch(SensorTriggered(sensor_key=entity_id, role=role))
        if role is SensorRole.TAMPER_24H or entity_id not in self._engine.watched():
            return
        if entity_id in self.ctx.passage:
            return  # Durchgang: Weg und Tür zählen auch für Regeln nicht
        if self.ctx.state not in (AlarmState.ARMED, AlarmState.PENDING, AlarmState.ALARM_HOLD):
            return
        now = dt_util.utcnow().timestamp()
        recorded = self._engine.record(entity_id, now)
        fired = [r for r in recorded if self._conditions_met(r)]
        for rule in recorded:
            if rule not in fired:
                _LOGGER.info("Regel %s erfüllt, Bedingungen aber nicht – kein Alarm", rule.name)
                self.fire_event(
                    {"type": "RuleConditionsNotMet", "rule": rule.rule_id, "sensor_key": entity_id},
                )
        if not fired:
            self.fire_event({"type": "RuleStep", "sensor_key": entity_id})
            self._update_partials(now)
            return
        # Bei mehreren erfüllten Regeln gilt das strengere Ergebnis
        rule = max(fired, key=lambda r: STRICTNESS[r.result])
        if rule.result is RuleResult.NOTIFY:
            self.fire_event(
                {
                    "type": "RuleFired",
                    "rule": rule.rule_id,
                    "name": rule.name,
                    "sensor_key": entity_id,
                },
            )
            self.notifier.notify(
                NotifyEvent.RULE_NOTIFY,
                tr(self.lang, "rule_notify_title"),
                tr(
                    self.lang,
                    "rule_notify",
                    rule=quoted(self.lang, rule.name),
                    sensor=display_name(self.hass, entity_id),
                ),
                values={"regel": rule.name, "melder": display_name(self.hass, entity_id)},
                test_mode=self.ctx.test_mode,
            )
            self._reset_rules()
            self._notify()
            return
        self._fired_rule = rule.name
        _LOGGER.warning("Regel erfüllt: %s (durch %s)", rule.name, entity_id)
        self.fire_event(
            {"type": "RuleFired", "rule": rule.rule_id, "name": rule.name, "sensor_key": entity_id},
        )
        self._reset_rules(keep_fired=True)
        result_role = (
            SensorRole.ENTRY if rule.result is RuleResult.ENTRY_DELAY else SensorRole.INSTANT
        )
        self._dispatch(SensorTriggered(sensor_key=entity_id, role=result_role))

    def _conditions_met(self, rule: Rule) -> bool:
        """Bedingungen der Regel; nicht auswertbar = erfüllt (sichere Seite)."""

        def get(entity_id: str) -> tuple[str, Mapping[str, Any]] | None:
            state = self.hass.states.get(entity_id)
            return (state.state, state.attributes) if state else None

        return conditions_met(rule.conditions, get, dt_util.now())

    @callback
    def _update_partials(self, now: float) -> None:
        """Teilweise erfüllte Regeln verfolgen; abgelaufene ggf. melden."""
        current = self._engine.progress(now)
        for rule_id, old in self._partials.items():
            if rule_id not in current:
                self._on_rule_expired(old, now)
        self._partials = current
        if self._partial_timer is not None:
            self._partial_timer()
            self._partial_timer = None
        if current:
            delay = max(0.0, min(p.deadline for p in current.values()) - now) + 0.01

            @callback
            def _check(_now: datetime) -> None:
                self._partial_timer = None
                self._update_partials(dt_util.utcnow().timestamp())

            self._partial_timer = async_call_later(self.hass, delay, _check)
        self._notify()

    @callback
    def _on_rule_expired(self, progress: Progress, now: float) -> None:
        rule = self.rules.get(progress.rule_id)
        name = rule.name if rule else progress.rule_id
        first = display_name(self.hass, progress.first_sensor)
        _LOGGER.info("Regel %s nur teilweise erfüllt (%s)", name, progress.first_sensor)
        self.fire_event(
            {"type": "RuleExpired", "rule": progress.rule_id, "sensor_key": progress.first_sensor},
        )
        self.notifier.notify(
            NotifyEvent.UNCONFIRMED,
            tr(self.lang, "unconfirmed_title"),
            tr(
                self.lang,
                "unconfirmed",
                rule=quoted(self.lang, name),
                done=progress.done,
                total=progress.total,
                sensor=first,
            ),
            values={"regel": name, "melder": first},
            test_mode=self.ctx.test_mode,
        )
        if self._lone.record(progress.first_sensor, now):
            self.notifier.notify(
                NotifyEvent.UNCONFIRMED_FREQUENT,
                tr(self.lang, "lone_title"),
                tr(self.lang, "lone", sensor=first, count=FREQUENT_COUNT),
                values={"melder": first},
                test_mode=self.ctx.test_mode,
            )

    @callback
    def _reset_rules(self, *, keep_fired: bool = False) -> None:
        """Verlauf und Teilfortschritte verwerfen (ohne "unbestätigt"-Meldung)."""
        self._engine.reset()
        self._partials = {}
        if self._partial_timer is not None:
            self._partial_timer()
            self._partial_timer = None
        if not keep_fired:
            self._fired_rule = None

    def _blocked_until(self, rule: Rule) -> str | None:
        until = self._engine.blocked_until(rule, dt_util.utcnow().timestamp())
        return dt_util.utc_from_timestamp(until).isoformat() if until else None

    def rules_overview(self) -> list[dict[str, Any]]:
        """Regeln der scharfen Profile aller Bereiche mit Fortschritt (für die Testkarte)."""
        if self.main is not self:
            return self.main.rules_overview()
        multiple = len(self.areas) > 1
        rows: list[dict[str, Any]] = []
        for area in self.areas.values():
            for row in area._own_rules_overview():
                row["area"] = area.area_name if multiple else None
                rows.append(row)
        return rows

    def _own_rules_overview(self) -> list[dict[str, Any]]:
        rows = []
        for rule in self._engine.rules:
            progress = self._partials.get(rule.rule_id)
            rows.append(
                {
                    "name": rule.name,
                    "steps": len(rule.steps),
                    "done": progress.done if progress else 0,
                    "deadline": dt_util.utc_from_timestamp(progress.deadline).isoformat()
                    if progress
                    else None,
                    "result": rule.result.value,
                    "blocked_until": self._blocked_until(rule),
                    "text": describe_rule(
                        rule,
                        lambda e: display_name(self.hass, e),
                        lambda z: self.zones[z].name if z in self.zones else z,
                        "de" if (self.hass.config.language or "").startswith("de") else "en",
                    ),
                }
            )
        return rows
