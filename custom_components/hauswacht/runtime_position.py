"""Laufzeitschicht – Stellung von Fenstern und Türen: offen, zu, gekippt.

Teil von :class:`~.runtime.HauswachtRuntime` (aufgeteilt in Optimierung Punkt 5).
"""

from __future__ import annotations

from homeassistant.core import State, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .core.profiles import (
    profile_behaviour,
)
from .core.sensor_types import (
    SensorType,
    normalize,
)
from .core.sensors import (
    SensorSnapshot,
    evaluate_readiness,
    is_last_seen_entity,
    resolve_zone,
)
from .core.state_machine import (
    Readiness,
)
from .core.tilt import TILTED, judge
from .core.tilt import position as tilt_position
from .core.vibration import (
    VibrationRule,
    rule_for_zone_id,
)
from .core.vibration import position as vibration_position


class PositionMixin:
    """Stellung von Fenstern und Türen: offen, zu, gekippt."""

    # --- Stellung (offen / zu / gekippt) -------------------------------------

    def read_position(self, entity_id: str, state: State | None) -> str | None:
        """Echte Stellung aus dem Home-Assistant-Zustand: on, off, tilted, unavailable …"""
        strength_source = self.vibration_sources.get(entity_id)
        if strength_source is not None:
            return vibration_position(strength_source, state.state if state else None)
        source = self.tilt_sources.get(entity_id)
        if source is not None:
            return tilt_position(
                source, state.state if state else None, state.attributes if state else None
            )
        return normalize(entity_id, state.state if state else None)

    def _raw(self, entity_id: str) -> str | None:
        """Stellung für Hauswacht: simuliert (Testmodus) oder echt – noch nicht bewertet."""
        simulated = self.simulated(entity_id)
        if simulated is not None:
            return simulated
        return self.read_position(entity_id, self.hass.states.get(entity_id))

    def tilt_allowed(self, profile_id: str | None = None) -> bool:
        """Erlaubt das Profil gekippte Fenster? Ohne Angabe: aktives bzw. ausgewähltes Profil."""
        pid = profile_id or self.selected_profile
        return bool(pid) and profile_behaviour(self.entry.options, pid).tilt_allowed

    def _judged(self, raw: str | None, tilt_allowed: bool | None = None) -> str | None:
        allowed = self.tilt_allowed() if tilt_allowed is None else tilt_allowed
        return judge(raw, tilt_allowed=allowed)

    def tilted_sensors(self, entity_ids: frozenset[str] | None = None) -> frozenset[str]:
        """Melder, die gerade gekippt sind."""
        ids = self.candidates if entity_ids is None else entity_ids
        return frozenset(e for e in ids if e in self.tilt_sources and self._raw(e) == TILTED)

    def snapshots(
        self, entity_ids: frozenset[str], *, tilt_allowed: bool | None = None
    ) -> dict[str, SensorSnapshot]:
        result: dict[str, SensorSnapshot] = {}
        now = dt_util.utcnow().timestamp()
        allowed = self.tilt_allowed() if tilt_allowed is None else tilt_allowed
        for entity_id in entity_ids:
            state = self.hass.states.get(entity_id)
            if (simulated := self.simulated(entity_id)) is not None:
                result[entity_id] = SensorSnapshot(
                    entity_id=entity_id,
                    state=judge(simulated, tilt_allowed=allowed),
                    device_class=state.attributes.get("device_class") if state else None,
                    last_reported=now,
                    last_seen=None,
                )
                continue
            result[entity_id] = SensorSnapshot(
                entity_id=entity_id,
                state=judge(self.read_position(entity_id, state), tilt_allowed=allowed),
                device_class=state.attributes.get("device_class") if state else None,
                last_reported=state.last_reported.timestamp() if state else None,
                last_seen=self._last_seen(entity_id),
            )
        return result

    def _last_seen(self, entity_id: str) -> float | None:
        """Gerätseitiger "Zuletzt gesehen"-Zeitpunkt, falls das Gerät einen solchen Sensor hat."""
        companion = self._last_seen_entity.get(entity_id)
        state = self.hass.states.get(companion) if companion else None
        if state is None:
            return None
        parsed = dt_util.parse_datetime(state.state)
        return parsed.timestamp() if parsed is not None else None

    def last_contacts(self) -> dict[str, str | None]:
        """Letzter Kontakt je konfiguriertem Sensor (für Anzeige und Auswertung)."""
        contacts: dict[str, str | None] = {}
        for entity_id, snapshot in self.snapshots(self.candidates).items():
            contact = snapshot.last_contact
            contacts[entity_id] = (
                dt_util.utc_from_timestamp(contact).isoformat() if contact is not None else None
            )
        return dict(sorted(contacts.items()))

    @callback
    def _find_last_seen_entities(self, entity_ids: frozenset[str]) -> dict[str, str]:
        registry = er.async_get(self.hass)
        found: dict[str, str] = {}
        for entity_id in entity_ids:
            entry = registry.async_get(entity_id)
            if entry is None or entry.device_id is None:
                continue
            for sibling in er.async_entries_for_device(registry, entry.device_id):
                if is_last_seen_entity(
                    entity_id=sibling.entity_id,
                    unique_id=sibling.unique_id,
                    device_class=sibling.device_class or sibling.original_device_class,
                    original_name=sibling.original_name,
                    translation_key=sibling.translation_key,
                ):
                    found[entity_id] = sibling.entity_id
                    break
        return found

    def readiness_for(
        self, entity_ids: frozenset[str], *, tilt_allowed: bool | None = None
    ) -> Readiness:
        """Bereitschaft der Sensoren. Gestörte Infrastruktur zählt als "nicht verfügbar"."""
        readiness = evaluate_readiness(
            entity_ids,
            self.snapshots(entity_ids, tilt_allowed=tilt_allowed),
            now=dt_util.utcnow().timestamp(),
            stale_after=self.stale_after,
            stale_overrides=self.stale_overrides,
        )
        # Erschütterung ist ein Vorgang, kein offener Zustand: blockiert das Scharfschalten nie
        open_sensors = frozenset(e for e in readiness.open_sensors if not self.is_vibration(e))
        faulty = self.faulty_infrastructure()
        return Readiness(
            open_sensors=open_sensors,
            unavailable_sensors=readiness.unavailable_sensors | faulty,
            settling=frozenset(e for e in open_sensors if self.type_of(e) is SensorType.MOTION),
        )

    def is_vibration(self, entity_id: str) -> bool:
        return self.type_of(entity_id) is SensorType.VIBRATION

    def vibration_rule_of(self, entity_id: str) -> VibrationRule:
        """Fehlalarmschutz aus der Meldergruppe des Melders (ohne Gruppe: 1 Meldung)."""
        for zone in self.zones.values():
            if entity_id in resolve_zone(zone, self._labels):
                return rule_for_zone_id(self.entry.options, zone.zone_id)
        return VibrationRule()
