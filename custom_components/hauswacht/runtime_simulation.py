"""Laufzeitschicht – Simulation (nur Testmodus) und Anwesenheit simulieren und anzeigen (ADR 0016).

Teil von :class:`~.runtime.HauswachtRuntime` (aufgeteilt in Optimierung Punkt 5).
"""

from __future__ import annotations

from typing import Any

from homeassistant.const import EVENT_STATE_REPORTED
from homeassistant.core import callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.event import (
    async_track_state_change_event,
)

from .const import (
    DOMAIN,
)
from .core.away_proof import SIM_REAL, SIM_VALUES
from .core.sensor_types import (
    MONITORED_DOMAINS,
    SensorType,
    domain_of,
)
from .core.sensors import (
    all_configured_sensors,
    resolve_zones,
    sensor_role,
)
from .core.state_machine import (
    AlarmState,
    Readiness,
    SensorRole,
)
from .core.texts import tr
from .core.tilt import TILTED
from .names import display_name
from .runtime_common import _LOGGER, SIMULATION_REAL, SIMULATION_VALUES, entities_by_label


class SimulationMixin:
    """Simulation (nur Testmodus) und Anwesenheit simulieren und anzeigen (ADR 0016)."""

    # --- Simulation (nur Testmodus) -----------------------------------------

    def _effective_state(self, entity_id: str) -> str | None:
        """Zustand für Hauswacht: simuliert (Testmodus) oder echt, vereinheitlicht."""
        return self._judged(self._raw(entity_id))

    def simulated(self, entity_id: str) -> str | None:
        """Simulierter Zustand – nur im Testmodus wirksam."""
        if not self.ctx.test_mode:
            return None
        return self._simulated.get(entity_id)

    def _all_known(self) -> frozenset[str]:
        """Sensoren aller Bereiche (für Simulation und Testkarte)."""
        known: set[str] = set()
        for area in self.main.areas.values():
            known |= area.candidates | area.armed_sensors
            known |= area.exit.all_inside()  # Melder im Haus (Ausgangserkennung, ADR 0014)
        return frozenset(known)

    def _require_simulation(self, entity_id: str) -> None:
        if not self.ctx.test_mode:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="simulation_requires_test_mode"
            )
        if entity_id not in self._all_known():
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_sensor",
                translation_placeholders={"sensor": entity_id},
            )

    @callback
    def simulate_state(self, entity_id: str, value: str) -> None:
        """Sensorzustand für Hauswacht simulieren ("on", "off", "unavailable") oder mit
        "real" auf den echten Wert zurücksetzen. Das Gerät und sein Zustand in Home
        Assistant bleiben unverändert; andere Automationen merken nichts davon."""
        if self.main is not self:
            self.main.simulate_state(entity_id, value)
            return
        if value not in SIMULATION_VALUES:
            raise ServiceValidationError(f"Unbekannter Zustand: {value}")
        self._require_simulation(entity_id)
        real = self.hass.states.get(entity_id)
        real_state = self.read_position(entity_id, real)
        if value == TILTED and entity_id not in self.tilt_sources:
            raise ServiceValidationError(f"{entity_id} hat keine Kippstellung")
        old = self._simulated.get(entity_id, real_state)
        if value == SIMULATION_REAL:
            self._simulated.pop(entity_id, None)
            new = real_state
        else:
            self._simulated[entity_id] = value
            new = value
        self.fire_event(
            {"type": "SensorSimulated", "sensor_key": entity_id, "state": value},
        )
        device_class = real.attributes.get("device_class") if real else None
        for area in self.areas.values():
            if old != new and entity_id in area.candidates | area.armed_sensors:
                area._handle_sensor_change(entity_id, old, new, device_class)
            else:
                area._notify()
        if new == "on":
            # Melder im Haus der Ausgangserkennung (ADR 0014): simuliert wie echt
            for area in self.areas.values():
                area.exit.note_inside(entity_id)
        if old == "off" and new == "on":
            # Simulierte Eingangstür zählt wie die echte: „Bei Rückkehr“, Beleg für „weg“,
            # Durchgang (ADR 0016) – sonst ließe sich das im Testmodus nicht ausprobieren
            for area in self.areas.values():
                area.automation.door_seen(entity_id)

    @callback
    def simulate_reset(self) -> None:
        """Alle simulierten Zustände auf die echten Werte zurücksetzen."""
        if self.main is not self:
            self.main.simulate_reset()
            return
        if not self.ctx.test_mode:
            self._simulated.clear()
            for area in self.areas.values():
                area._notify()
            return
        for entity_id in list(self._simulated):
            self.simulate_state(entity_id, SIMULATION_REAL)

    # --- Anwesenheit simulieren und anzeigen (ADR 0016) ---------------------

    def presence_simulated(self, person: str) -> str | None:
        """Simulierte Anwesenheit – nur im Testmodus wirksam."""
        if not self.main.ctx.test_mode:
            return None
        return self._presence_sim.get(person)

    def presence_persons(self) -> list[str]:
        """Personen aus den Profil-Automatiken aller Bereiche."""
        return list(
            dict.fromkeys(
                p for a in self.main.areas.values() for p in a.automation.presence_persons
            )
        )

    @callback
    def simulate_presence(self, person: str, value: str) -> None:
        """Anwesenheit einer Person für Hauswacht simulieren (Testmodus) oder mit "real"
        zurücksetzen. Die Person in Home Assistant bleibt unverändert; andere Automationen und
        die Heimkehr-Beobachtung merken nichts davon."""
        if self.main is not self:
            self.main.simulate_presence(person, value)
            return
        if value not in SIM_VALUES:
            raise ServiceValidationError(f"Unbekannter Zustand: {value}")
        if not self.ctx.test_mode:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="simulation_requires_test_mode"
            )
        if person not in self.presence_persons():
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_presence_person",
                translation_placeholders={"person": person},
            )
        if value == SIM_REAL:
            self._presence_sim.pop(person, None)
        else:
            self._presence_sim[person] = value
        self.fire_event({"type": "PresenceSimulated", "person": person, "state": value})
        for area in self.areas.values():
            area.automation.presence_simulated_changed(person, value)
            area._notify()
        if self not in self.areas.values():
            self._notify()

    @callback
    def skip_wait(self) -> None:
        """Testmodus: laufende „alle weg“-Bestätigungsfenster sofort verfallen lassen."""
        if self.main is not self:
            self.main.skip_wait()
            return
        if not self.ctx.test_mode:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="simulation_requires_test_mode"
            )
        for area in self.areas.values():
            area.automation.skip_wait()
            area._notify()
        if self not in self.areas.values():
            self._notify()

    def presence_overview(self) -> dict[str, Any]:
        """Anwesenheit aller Personen mit Grund und je Profil, was „alle weg“ macht."""
        persons: dict[str, dict[str, Any]] = {}
        profiles: list[dict[str, Any]] = []
        for area in self.main.areas.values():
            report = area.automation.presence_report()
            for person, row in report["persons"].items():
                persons.setdefault(person, row)
            for row in report["profiles"]:
                profiles.append(
                    {
                        **row,
                        "name": area.profile_name(row["profile"]),
                        "other_armed": (
                            area.profile_name(row["other_armed"]) if row["other_armed"] else None
                        ),
                        "waiting": [display_name(self.hass, p) for p in row["waiting"]],
                    }
                )
        for person, row in persons.items():
            row["name"] = display_name(self.hass, person)
            by = row["reason"].get("by")
            if by:
                if row["reason"].get("kind") == "unclear":
                    # Mit dem echten Zustand: „unknown“, „unavailable“ oder gar nicht vorhanden
                    names = [f"{display_name(self.hass, e)} ({self._raw_state(e)})" for e in by]
                else:
                    names = [display_name(self.hass, e) for e in by]
                row["reason"] = {**row["reason"], "by": names}
        return {
            "persons": persons,
            "profiles": profiles,
            "test_mode": self.main.ctx.test_mode,
            "decisions": self.automation_decisions(10),
        }

    def automation_decisions(self, limit: int = 50) -> list[dict[str, Any]]:
        """Letzte Entscheidungen der Automatik aller Bereiche, neueste zuerst – mit Namen."""
        rows: list[dict[str, Any]] = []
        for area in self.main.areas.values():
            for row in area.automation.decisions:
                item = dict(row)
                item["profile_name"] = area.profile_name(row["profile"])
                if isinstance(row.get("other"), str):
                    item["other_name"] = area.profile_name(row["other"])
                if isinstance(row.get("persons"), list):
                    item["person_names"] = [display_name(self.hass, p) for p in row["persons"]]
                rows.append(item)
        rows.sort(key=lambda r: r["at"], reverse=True)
        return rows[:limit]

    def _raw_state(self, entity_id: str) -> str:
        state = self.hass.states.get(entity_id)
        return state.state if state is not None else tr(self.lang, "entity_missing")

    def simulation_overview(self) -> list[dict[str, Any]]:
        """Alle Hauswacht-Sensoren mit echtem und simuliertem Zustand (für die Testkarte)."""
        rows: list[dict[str, Any]] = []
        areas = list(self.main.areas.values())
        # Melder im Haus des gewählten bzw. scharfen Profils je Bereich (Ausgangserkennung)
        inside_now = {e: a for a in areas for e in a.exit.inside_of(a.selected_profile)}
        for entity_id in self._all_known():
            only_inside = all(entity_id not in (a.candidates | a.armed_sensors) for a in areas)
            if only_inside and entity_id not in inside_now:
                continue  # gehört zu einem anderen Profil – dynamisch je Auswahl
            state = self.hass.states.get(entity_id)
            device_class = state.attributes.get("device_class") if state else None
            # Status aus dem Bereich, der mit dem Melder gerade am meisten tut
            owner = next(
                (
                    a
                    for a in areas
                    if a._sensor_status(entity_id, device_class)
                    not in ("disarmed", "not_monitored")
                ),
                self.main,
            )
            status = owner._sensor_status(entity_id, device_class)
            if only_inside:
                status = "exit_inside"
            idle = status in ("disarmed", "not_monitored")
            rows.append(
                {
                    "entity_id": entity_id,
                    "name": display_name(self.hass, entity_id),
                    "device_class": device_class,
                    "role": sensor_role(entity_id, device_class, self.role_overrides).value,
                    "real": self.read_position(entity_id, state),
                    "tilt": entity_id in self.tilt_sources,
                    "raw": state.state if state else None,
                    "kind": domain_of(entity_id),
                    "type": self.type_of(entity_id).value,
                    "simulated": self.simulated(entity_id),
                    "status": status,
                    "rules": owner.rule_names(entity_id),
                    # Melder im Haus für „Rausgehen ohne PIN erkennen“ im gewählten Profil
                    "exit_inside": entity_id in inside_now,
                    "area": owner.area_name if len(areas) > 1 and not idle else None,
                }
            )
        return sorted(rows, key=lambda r: str(r["name"]).casefold())

    def _sensor_status(self, entity_id: str, device_class: str | None) -> str:
        """Was Hauswacht gerade mit dem Sensor macht (Anzeige in der Testkarte)."""
        ctx = self.ctx
        armed = ctx.state is not AlarmState.DISARMED and ctx.profile is not None
        role = sensor_role(entity_id, device_class, self.role_overrides)
        if role is SensorRole.TAMPER_24H:
            if armed and ctx.profile is not None and ctx.profile.tamper_triggers_alarm:
                return "tamper_alarm"
            return "tamper_message"
        if entity_id in self.always_sensors:
            return "always_active"
        if not armed:
            return "disarmed"
        if entity_id in ctx.bypassed_until_closed:
            return "bypassed_until_closed"
        if entity_id in ctx.bypassed:
            return "bypassed"
        if entity_id in self.single_sensors:
            return "monitored"
        if entity_id in self._engine.watched():
            return "in_rule"
        return "not_monitored"

    @property
    def simulated_count(self) -> int:
        return len(self._simulated) if self.main.ctx.test_mode else 0

    @callback
    def simulate_trigger(self, entity_id: str) -> None:
        """Simuliert das Auslösen eines konfigurierten Sensors. Nur im Testmodus erlaubt."""
        if self.main is not self:
            self.main.simulate_trigger(entity_id)
            return
        self._require_simulation(entity_id)
        for area in self.areas.values():
            area._simulate_trigger(entity_id)
        for area in self.areas.values():
            area.automation.door_seen(entity_id)  # kurz auslösen = Tür ging auf

    @callback
    def _simulate_trigger(self, entity_id: str) -> None:
        state = self.hass.states.get(entity_id)
        device_class = state.attributes.get("device_class") if state else None
        role = sensor_role(entity_id, device_class, self.role_overrides)
        self.fire_event({"type": "SensorSimulated", "sensor_key": entity_id})
        armed = self.ctx.state is not AlarmState.DISARMED
        if (role is SensorRole.TAMPER_24H and self._tamper_mine(entity_id)) or (
            armed and entity_id in self.armed_sensors
        ):
            self._sensor_triggered(entity_id, role)

    def _tamper_mine(self, entity_id: str) -> bool:
        """Manipulation meldet genau ein Bereich: der scharfe, der den Melder überwacht –
        sonst der Hauptbereich (keine doppelten Meldungen bei mehreren Bereichen)."""
        claimed = [
            a
            for a in self.main.areas.values()
            if a.ctx.state is not AlarmState.DISARMED and entity_id in a.armed_sensors
        ]
        if claimed:
            return self in claimed[:1]
        return self.main is self

    def _readiness(self) -> Readiness:
        # Melder, die nur in Regeln vorkommen, blockieren das Scharfschalten nicht
        return self.readiness_for(self.single_sensors)

    @callback
    def _refresh_sensors(self) -> None:
        """Labels neu einlesen und Zustandsabos auf alle konfigurierten Sensoren setzen."""
        self._labels = entities_by_label(self.hass)
        # Technik-Melder (Wasser, Gas, Frost …) aus allen Gruppen sind immer aktiv
        self.technical_sensors = frozenset(
            e
            for e in all_configured_sensors(self.zones, self._labels)
            if self.type_of(e) is SensorType.TECHNICAL
        )
        self.always_sensors = (
            frozenset(self.always.sensors)
            | resolve_zones(self.always.zones, self.zones, self._labels)
            | self.technical_sensors
        )
        configured = (
            all_configured_sensors(self.zones, self._labels)
            | self._all_rule_sensors()
            | self.always_sensors
            | self._all_exit_doors()
        )
        # Nur Melder mit offen/zu (z. B. Messwerte aus 0.24 in alten Auslöseregeln ignorieren)
        self.candidates = frozenset(
            e
            for e in configured
            if domain_of(e) in MONITORED_DOMAINS
            or e in self.tilt_sources
            or e in self.vibration_sources
        )
        if ignored := sorted(configured - self.candidates):
            _LOGGER.warning(
                "Hauswacht ignoriert Entitäten ohne offen/zu (Auslöseregeln prüfen): %s",
                ", ".join(ignored),
            )
        self._last_seen_entity = self._find_last_seen_entities(self.candidates | self.armed_sensors)
        # Gerade scharf überwachte Sensoren bleiben abonniert, auch wenn ihr Label
        # inzwischen entfernt wurde – sonst würden sie unbemerkt nicht mehr überwacht.
        # Die "Zuletzt gesehen"-Sensoren werden mit abonniert, damit die Anzeige aktuell bleibt.
        wanted = (
            self.candidates
            | self.armed_sensors
            | self.infrastructure
            | frozenset(self._last_seen_entity.values())
        )
        self.homecoming.refresh()
        self.automation.refresh_doors()
        if self.vibration_sources and self._unsub_reported is None:
            self._unsub_reported = self.hass.bus.async_listen(
                EVENT_STATE_REPORTED,
                self._on_vibration_reported,
                event_filter=self._is_vibration_report,
            )
        if wanted == self._subscribed and self._unsub_states is not None:
            return
        if self._unsub_states is not None:
            self._unsub_states()
            self._unsub_states = None
        self._subscribed = wanted
        if wanted:
            self._unsub_states = async_track_state_change_event(
                self.hass, sorted(wanted), self._on_sensor_state
            )
        self._notify()
