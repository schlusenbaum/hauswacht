"""Laufzeitschicht: verbindet die reine Zustandsmaschine mit Home Assistant.

Aufgaben:
- Ereignisse an die Zustandsmaschine geben (immer im Event-Loop, dadurch seriell).
- Effekte ausführen: Timer, Speicherung, HA-Ereignisse, Hinweise.
- Neustartverhalten: Anlage startet immer unscharf (ADR 0004).

In 0.2.0 werden Alarmreaktionen nur als Ereignis und Hinweis gemeldet.
Sirenen und Benachrichtigungen folgen mit 0.5.0 über den Siren Executor.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Mapping
from datetime import datetime, timedelta
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.core import Event as HaEvent
from homeassistant.core import Event as HaEventAny
from homeassistant.helpers.event import (
    EventStateChangedData,
    async_call_later,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .automation_runner import AutomationRunner
from .const import (
    DOMAIN,
    NOTIFICATION_ALARM,
    NOTIFICATION_FAULT,
    NOTIFICATION_RESTART,
    OPT_BUTTONS_WITHOUT_PIN,
    OPT_CARD_PIN_UNLINKED,
    OPT_CODE_ARM_REQUIRED,
    OPT_END_ALARM_WITHOUT_PIN,
    OPT_INFRASTRUCTURE,
    OPT_PUSH_DISARM,
    PUSH_STATE_TAG,
    PUSH_TAG,
    STORAGE_VERSION,
)
from .controls import ControlManager
from .core.always_active import (
    ALWAYS_PROFILE_ID,
    ALWAYS_PROFILE_NAME,
    always_runtime,
    parse_always_active,
    parse_arm_on_close,
)
from .core.areas import MAIN_AREA, area_options, parse_areas
from .core.changes import options_revision
from .core.changes.sensors import forget_sensor, stored_sensor_ids
from .core.code_guard import (
    CodeGuardState,
)
from .core.confirmation import LoneTriggerCounter
from .core.debug_log import describe
from .core.infrastructure import SystemReport, faulty_indicators, system_report
from .core.notify_events import NotifyEvent
from .core.profiles import (
    build_profiles,
    profile_behaviour,
    profile_info,
    stale_after_seconds,
    stale_overrides_seconds,
)
from .core.reactions import (
    fault_message,
    parse_reaction,
    restart_message,
    sensor_lost_message,
    tamper_message,
)
from .core.restart import (
    saved_state,
)
from .core.rules import (
    Progress,
    Rule,
    RuleEngine,
    parse_rules,
)
from .core.sensor_types import (
    SensorType,
    excluded_sensors,
    role_overrides,
    sensor_type,
)
from .core.sensors import (
    UNAVAILABLE_STATES,
    became_unavailable,
    evaluate_readiness,
    is_trigger,
    parse_zones,
    resolve_zone,
    resolve_zones,
    sensor_role,
)
from .core.state_machine import (
    ActivateReaction,
    AlarmAcknowledged,
    AlarmContext,
    AlarmState,
    AlwaysActiveTriggered,
    ArmingAborted,
    BypassedSensorOpened,
    BypassUntilClosed,
    CancelTimer,
    ConfirmationRequired,
    Effect,
    EntryDelayElapsed,
    Event,
    ExitDelayElapsed,
    PassageDoorUsed,
    PassageEnded,
    PassageGranted,
    ReactionTimeElapsed,
    Rejected,
    RestartedDisarmed,
    SensorClosed,
    SensorRole,
    SensorsRestored,
    StartTimer,
    StateChanged,
    StopReaction,
    TamperDetected,
    TimerKind,
    step,
)
from .core.texts import by as by_text
from .core.texts import lang_of, quoted, tr
from .core.tilt import TILTED, effective_types, parse_tilt_sources
from .core.users import (
    Action,
    has_codes,
    parse_users,
)
from .core.vibration import (
    VibrationCounter,
    parse_vibration_sources,
)
from .errors import ArmRefused
from .exit_detector import ExitDetector
from .homecoming_observer import HomecomingObserver
from .names import display_name
from .notifier import Notifier
from .reminder import ReminderRunner
from .review import IssueReporter
from .runtime_alarm import AlarmMixin
from .runtime_common import (
    _LOGGER,
    LOST_SETTLE_SECONDS,
    PassageOutRun,
    device_class_of,
    effect_payload,
    lost_tag,
)
from .runtime_controls import ControlsMixin
from .runtime_guest import GuestMixin
from .runtime_notify import NotifyMixin
from .runtime_passage import PassageMixin
from .runtime_position import PositionMixin
from .runtime_profile_settings import ProfileSettingsMixin
from .runtime_restart import RestartMixin
from .runtime_rules import RulesMixin
from .runtime_simulation import SimulationMixin
from .silence_observer import SilenceObserver
from .siren_executor import SirenExecutor
from .siren_test import SirenTester

type HauswachtConfigEntry = ConfigEntry[HauswachtRuntime]


class HauswachtRuntime(
    ProfileSettingsMixin,
    RestartMixin,
    ControlsMixin,
    PassageMixin,
    GuestMixin,
    PositionMixin,
    RulesMixin,
    SimulationMixin,
    NotifyMixin,
    AlarmMixin,
):
    """Hält den Zustand einer Hauswacht-Instanz und führt Effekte aus."""

    def __init__(  # noqa: PLR0915
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        area_id: str = MAIN_AREA,
        main: HauswachtRuntime | None = None,
    ) -> None:
        self.hass = hass
        self.entry = entry
        # Bereiche: jeder Bereich hat eine eigene Runtime; der Hauptbereich hält die übrigen
        self.area_id = area_id
        self.main: HauswachtRuntime = main or self
        self.areas: dict[str, HauswachtRuntime] = {area_id: self} if main is None else {}
        # Geräte-ID des Hauswacht-Geräts (vom Setup gesetzt; Bereichsgeräte hängen darunter)
        self.device_id: str | None = None
        self.options: dict[str, Any] = area_options(entry.options, area_id)
        self.ctx = AlarmContext()
        self.profiles = build_profiles(self.options)
        # Sirenen-Belegung über alle Bereiche: Sirene -> Bereiche, die sie gerade nutzen
        self.siren_owners: dict[str, set[str]] = self.main.siren_owners if main else {}
        self.sirens = SirenExecutor(hass, entry.options, owner=area_id, owners=self.siren_owners)
        self.sirens.on_change = self._save_soon
        self.sirens.fire_event = self.fire_event
        self.sirens.test_mode_now = lambda: self.ctx.test_mode
        self._unsub_siren_check: CALLBACK_TYPE | None = None
        self._unsub_resume: CALLBACK_TYPE | None = None
        # Gastmodus: keine automatische Scharfschaltung (None = aus; GUEST_UNTIL_OFF = bis aus)
        self.guest_until: float | None = None
        # Letzter Alarm (0.73.1): gesetzt beim Alarmbeginn, bleibt nach „Alarm beenden“ und
        # erneutem Scharfschalten, gelöscht erst beim Unscharfschalten. Gespeichert.
        self.last_alarm_at: float | None = None
        self._resuming = False
        self._unsub_guest: CALLBACK_TYPE | None = None
        # Wann Karten ("card:<ID>") und PINs ("pin:<Benutzer>") zuletzt geschaltet haben
        # (nur im Hauptbereich gepflegt; gespeichert, nicht in den Einstellungen)
        self.last_used: dict[str, float] = {}
        # Code-Entitäten der Keypads, die Hauswacht schon einmal deaktiviert hat (nur einmal)
        self.code_entities_hidden: list[str] = []
        # Sirenentest: nur im Hauptbereich (gilt für alle Bereiche)
        self.siren_tester: SirenTester | None = SirenTester(hass, self) if main is None else None
        # Bedienteile (Keypads, NFC, RFID): nur im Hauptbereich, bedienen je nach Einstellung
        self.controls: ControlManager | None = ControlManager(hass, self) if main is None else None
        # Funkstille-Beobachtung: ebenfalls nur im Hauptbereich (beobachtet alle Bereiche)
        self.silence: SilenceObserver | None = SilenceObserver(hass, self) if main is None else None
        self.reviewer: IssueReporter | None = IssueReporter(hass, self) if main is None else None
        self._code_guard = CodeGuardState()
        self._selected_profile: str | None = None
        self._edit_profile: str | None = None
        self.automation = AutomationRunner(self)
        self.exit = ExitDetector(self)  # Ausgangserkennung (ADR 0014)
        self._entry_token: int | None = None
        self._exit_passage_door: str | None = None  # automatischer Durchgang läuft (ADR 0014)
        areas = parse_areas(entry.options)
        self.notifier = Notifier(
            hass, entry.options, label=areas[area_id].name if len(areas) > 1 else None
        )
        self.notifier.fire_event = self.fire_event
        self.reminder = ReminderRunner(self)
        self.zones = parse_zones(entry.options)
        # Melder mit Kippstellung (ADR 0010): drei Stellungen, Bewertung je Profil
        # Stand der Einstellungen, mit dem dieser Lauf gestartet ist (Einstellungsseite)
        self.loaded_revision = options_revision(entry.options)
        self.tilt_sources = parse_tilt_sources(entry.options)
        # Erschütterungsstärke als Zahl und Fehlalarmschutz je Meldergruppe (ADR 0010 Teil B)
        self.vibration_sources = parse_vibration_sources(entry.options)
        self._vibration = VibrationCounter()
        self._unsub_reported: CALLBACK_TYPE | None = None
        self._bypass_position: dict[str, str | None] = {}
        self.sensor_types = effective_types(entry.options)
        self.role_overrides = role_overrides(self.sensor_types)
        self.stale_after = stale_after_seconds(entry.options)
        # Eigene Funkstille-Grenzen je Melder (None = nie prüfen)
        self.stale_overrides = stale_overrides_seconds(entry.options)
        # Funknetz/Gateways überwacht nur der Hauptbereich (sonst doppelte Meldungen)
        self.infrastructure: frozenset[str] = frozenset(
            str(e)
            for e in entry.options.get(OPT_INFRASTRUCTURE, [])
            if isinstance(e, str) and main is None
        )
        self._infra_faulty: frozenset[str] = frozenset()
        # Simulierte Sensorzustände (nur Testmodus, nur für Hauswacht, nie in Home Assistant)
        self._simulated: dict[str, str] = self.main._simulated if main else {}
        # Simulierte Anwesenheit je Person (nur Testmodus, nur für Hauswacht – ADR 0016)
        self._presence_sim: dict[str, str] = self.main._presence_sim if main else {}
        # Regeln ("Tür, dann Keller"): Sammlung, Auswertung für das scharfe Profil
        self.rules: dict[str, Rule] = parse_rules(self.options)
        self._engine = RuleEngine()
        self._partials: dict[str, Progress] = {}
        self._partial_timer: CALLBACK_TYPE | None = None
        self._fired_rule: str | None = None
        self._lone = LoneTriggerCounter()
        # Allein auslösende Melder des scharfen Profils (Teilmenge von armed_sensors)
        self.single_sensors: frozenset[str] = frozenset()
        # Immer aktive Melder (auch unscharf)
        self.always = parse_always_active(self.options)
        self.always_sensors: frozenset[str] = frozenset()
        self.technical_sensors: frozenset[str] = frozenset()
        # Scharf durch Schließen der Tür (für die laufende Scharfschaltung)
        self._exit_doors: frozenset[str] = frozenset()
        self._exit_settle = 5
        self._settle_timer: CALLBACK_TYPE | None = None
        self._speech_repeat: CALLBACK_TYPE | None = None
        self.delay_ends_at: datetime | None = None
        self.armed_sensors: frozenset[str] = frozenset()
        self.candidates: frozenset[str] = frozenset()
        self._labels: dict[str, frozenset[str]] = {}
        self._last_seen_entity: dict[str, str] = {}
        self._timer_cancel: CALLBACK_TYPE | None = None
        self._unsub_states: CALLBACK_TYPE | None = None
        self._unsub_registry: CALLBACK_TYPE | None = None
        self._unsub_missing_sensors: CALLBACK_TYPE | None = None
        # Gelöschte Melder, deren Eintrag erst nach dem Unscharfschalten entfernt wird
        self._pending_forgotten: set[str] = set()
        self._subscribed: frozenset[str] = frozenset()
        self._listeners: list[Callable[[], None]] = []
        store_key = f"{DOMAIN}.{entry.entry_id}"
        if area_id != MAIN_AREA:
            store_key += f".{area_id}"
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, store_key)
        # Nach dem Wiederherstellen: Startphase (keine Ausfallmeldungen, offene Melder überbrücken)
        self._grace_until: float | None = None
        self._unsub_grace: CALLBACK_TYPE | None = None
        # "Nach Neustart scharf": eigener Timer (Warten auf den Start, dann ARM_AFTER_START)
        self._unsub_restart_arm: CALLBACK_TYPE | None = None
        self._startup_open: frozenset[str] = frozenset()
        # Push-Knopf "Unscharf schalten": gilt nur für die laufende Scharfschaltung
        self.push_disarm = bool(entry.options.get(OPT_PUSH_DISARM, False))
        self._session: str | None = None
        self._pushed_targets: set[str] = set()
        self._unsub_push: CALLBACK_TYPE | None = None
        # Wer zuletzt bedient hat (Benutzer, gemeinsamer PIN, HA-Konto oder "Automatik")
        self.changed_by: str | None = None
        # Push-Knöpfe zum Scharfschalten: Kennung -> (Profil, gültig bis)
        self._pending_arms: dict[str, tuple[str, float]] = {}
        self._arm_pushed: set[str] = set()
        # Wer die letzte Scharf-/Unscharf-Nachricht bekommen hat (zum Ersetzen und Wegräumen)
        self._state_pushed: set[str] = set()
        # Wer Warnungen zu falschen PINs bekommen hat (beim Zurücksetzen wegräumen)
        self._code_pushed: set[str] = set()
        # Unscharf über den Push-Knopf: wer es war (die Rückmeldung ersetzt die Scharf-Nachricht)
        self._via_push: tuple[str, tuple[str, ...]] | None = None
        # Automatik schaltet: Grund für die eine Scharf-/Unscharf-Nachricht (statt zwei)
        self._auto_arm_reason: str | None = None
        self._auto_disarm_reason: tuple[str, str] | None = None  # (Profil, Grund)
        # Ausgefallene Melder: eine Nachricht je Melder, weg, sobald er sich wieder meldet
        self._lost_pushed: dict[str, set[str]] = {}
        self._lost_timers: dict[str, CALLBACK_TYPE] = {}
        # Durchgang (ADR 0013): reinkommen (Tür -> Wegmelder), rausgehen, Zeiten, Nachrichten
        self._passage_in_doors: dict[str, frozenset[str]] = {}
        self._passage_out: PassageOutRun | None = None
        self._passage_timers: dict[str, CALLBACK_TYPE] = {}
        self._passage_pushed: set[str] = set()
        self.users = parse_users(entry.options)
        self.homecoming = HomecomingObserver(
            hass, entry.entry_id, dict(self.options), self.entry_doors, self._notify
        )

    # --- Konfiguration -----------------------------------------------------

    @property
    def has_codes(self) -> bool:
        """Gibt es mindestens einen PIN (Hauptbenutzer oder Benutzer)?"""
        return has_codes(self.users)

    @property
    def end_alarm_needs_code(self) -> bool:
        """Braucht "Alarm beenden" einen PIN? Nur mit PIN und ohne die Ausnahme-Option."""
        return self.has_codes and not bool(self.entry.options.get(OPT_END_ALARM_WITHOUT_PIN, False))

    @property
    def buttons_without_pin(self) -> bool:
        return bool(self.entry.options.get(OPT_BUTTONS_WITHOUT_PIN, False))

    def button_blocked(self, action: Action) -> bool:
        """Kann ein Dashboard-Knopf (ohne PIN-Abfrage) diese Aktion nicht ausführen?"""
        if self.buttons_without_pin:
            return False
        if action is Action.ARM:
            return self.code_arm_required
        if action is Action.END_ALARM:
            return self.end_alarm_needs_code
        return self.has_codes

    @property
    def code_arm_required(self) -> bool:
        return self.has_codes and bool(self.entry.options.get(OPT_CODE_ARM_REQUIRED, False))

    @property
    def card_unlinked_pin(self) -> bool:
        """Alarmkarte: Konten ohne Hauswacht-Benutzer brauchen einen PIN (Standard an)."""
        return bool(self.entry.options.get(OPT_CARD_PIN_UNLINKED, True))

    # --- Lebenszyklus ------------------------------------------------------

    # --- Profile ----------------------------------------------------------

    @property
    def lang(self) -> str:
        """Sprache der Benachrichtigungen: wie Home Assistant (Deutsch oder Englisch)."""
        return lang_of(self.hass.config.language)

    def profile_name(self, profile_id: str | None) -> str:
        if profile_id is None:
            return "-"
        if profile_id == ALWAYS_PROFILE_ID:
            return ALWAYS_PROFILE_NAME
        return profile_info(self.entry.options, profile_id).name

    @property
    def selected_profile(self) -> str | None:
        """Profil der Auswahlliste: das aktive Profil, sonst die Auswahl, sonst das erste."""
        if self.ctx.profile is not None:
            return self.ctx.profile.profile_id
        if self._selected_profile in self.profiles:
            return self._selected_profile
        return next(iter(self.profiles), None)

    # --- Interna -----------------------------------------------------------

    # --- Sensoren ----------------------------------------------------------

    def profile_sensors(self, profile_id: str) -> frozenset[str]:
        """Melder, die im Profil einzeln auslösen: Gruppen ohne Technik-Melder und Ausnahmen."""
        zone_ids = profile_behaviour(self.entry.options, profile_id).zones
        sensors = resolve_zones(zone_ids, self.zones, self._labels)
        return sensors - self.technical_sensors - excluded_sensors(self.entry.options, profile_id)

    def type_of(self, entity_id: str) -> SensorType:
        return sensor_type(entity_id, device_class_of(self.hass, entity_id), self.sensor_types)

    def zone_members(self) -> dict[str, list[str]]:
        return {zone.name: sorted(resolve_zone(zone, self._labels)) for zone in self.zones.values()}

    # --- Infrastruktur und Systemstatus -------------------------------------

    def _infrastructure_classes(self) -> dict[str, str | None]:
        classes: dict[str, str | None] = {}
        for entity_id in self.infrastructure:
            state = self.hass.states.get(entity_id)
            classes[entity_id] = state.attributes.get("device_class") if state else None
        return classes

    def _infrastructure_states(self) -> dict[str, str | None]:
        states: dict[str, str | None] = {}
        for entity_id in self.infrastructure:
            state = self.hass.states.get(entity_id)
            states[entity_id] = state.state if state else None
        return states

    def faulty_infrastructure(self) -> frozenset[str]:
        return faulty_indicators(self._infrastructure_states(), self._infrastructure_classes())

    def system_report(self) -> SystemReport:
        sensors = evaluate_readiness(
            self.candidates,
            self.snapshots(self.candidates),
            now=dt_util.utcnow().timestamp(),
            stale_after=self.stale_after,
            stale_overrides=self.stale_overrides,
        )
        return system_report(
            self._infrastructure_states(),
            sensors.unavailable_sensors,
            self._infrastructure_classes(),
        )

    @callback
    def _check_infrastructure(self) -> None:
        faulty = self.faulty_infrastructure()
        if faulty == self._infra_faulty:
            return
        new_faults = faulty - self._infra_faulty
        recovered = self._infra_faulty - faulty
        self._infra_faulty = faulty
        armed = self.ctx.state is not AlarmState.DISARMED
        for entity_id in sorted(new_faults):
            _LOGGER.warning("Infrastruktur gestört: %s", entity_id)
            self.fire_event(
                {
                    "type": "InfrastructureFault",
                    "indicator": entity_id,
                    "armed": armed,
                    **self.all_areas_event(),
                },
            )
        for entity_id in sorted(recovered):
            _LOGGER.info("Infrastruktur wieder verfügbar: %s", entity_id)
            self.fire_event(
                {
                    "type": "InfrastructureRecovered",
                    "indicator": entity_id,
                    "armed": armed,
                    **self.all_areas_event(),
                },
            )
        if faulty and armed and new_faults:
            self.notifier.notify(
                NotifyEvent.FAULT, *fault_message(faulty, self.lang), test_mode=self.ctx.test_mode
            )
            title, message = fault_message(faulty, self.lang)
            persistent_notification.async_create(
                self.hass,
                message,
                title=title,
                notification_id=NOTIFICATION_FAULT,
            )
        elif not faulty:
            persistent_notification.async_dismiss(self.hass, NOTIFICATION_FAULT)

    # --- Immer aktive Melder --------------------------------------------------

    @callback
    def _always_triggered(self, entity_id: str) -> None:
        """Unscharf: Benachrichtigung (oder Alarm mit eigener Sirene), scharf: sofort Alarm."""
        name = display_name(self.hass, entity_id)
        self.fire_event({"type": "AlwaysActiveTriggered", "sensor_key": entity_id})
        # Technik-Melder: auch scharf nie Einbruchalarm, nur die Reaktion "immer aktiv"
        technical_only = entity_id in self.technical_sensors and not self.always.sirens_enabled
        if technical_only or (
            self.ctx.state is AlarmState.DISARMED and not self.always.sirens_enabled
        ):
            prefix = "[TEST] " if self.ctx.test_mode else ""
            message = tr(self.lang, "always", sensor=name)
            self.notifier.notify(
                NotifyEvent.ALWAYS_ACTIVE,
                tr(self.lang, "always_title"),
                message,
                values={"melder": name},
                test_mode=self.ctx.test_mode,
            )
            persistent_notification.async_create(
                self.hass,
                prefix + message,
                title=tr(self.lang, "always_title"),
                notification_id=f"{NOTIFICATION_ALARM}_always",
            )
            self._notify()
            return
        self._dispatch(
            AlwaysActiveTriggered(sensor_key=entity_id, profile=always_runtime(self.always))
        )

    @callback
    def panic(self, key: str, name: str) -> None:
        """Notruf-Taste mit Alarm: sofortiger Alarm (unscharf mit der Reaktion "immer aktiv",
        scharf mit der des aktiven Profils). Sirenen nur über den Guard."""
        self.fire_event({"type": "Panic", "control": name})
        self._dispatch(AlwaysActiveTriggered(sensor_key=key, profile=always_runtime(self.always)))

    # --- Scharf durch Schließen der Tür -------------------------------------

    def _all_exit_doors(self) -> frozenset[str]:
        doors: set[str] = set()
        for profile_id in self.profiles:
            closing = parse_arm_on_close(self.entry.options, profile_id)
            if closing.enabled:
                doors |= closing.doors
        return frozenset(doors)

    @callback
    def _on_exit_door(self, new_state: str | None) -> None:
        """Ausgangstür während der Ausgangsverzögerung: zu -> nach Beruhigungszeit scharf."""
        self._cancel_settle()
        if new_state != "off":
            return

        @callback
        def _settled(_now: datetime) -> None:
            self._settle_timer = None
            if self.ctx.state is not AlarmState.ARMING:
                return
            states = self.snapshots(self._exit_doors)
            if any(s.state == "on" for s in states.values()):
                return
            _LOGGER.info("Ausgangstür geschlossen – Ausgangsverzögerung endet vorzeitig")
            self.fire_event({"type": "ArmedByClosingDoor"})
            self._cancel_timer()
            self._dispatch(
                ExitDelayElapsed(token=self.ctx.timer_token, readiness=self._readiness())
            )

        self._settle_timer = async_call_later(self.hass, self._exit_settle, _settled)

    @callback
    def _cancel_settle(self) -> None:
        if self._settle_timer is not None:
            self._settle_timer()
            self._settle_timer = None

    @callback
    def _on_registry_updated(self, event: HaEvent[Any]) -> None:
        # Die Menge der GERADE überwachten Sensoren bleibt bis zum Unscharfschalten fest
        # (armed_sensors). Neu gelabelte Sensoren zählen ab der nächsten Scharfschaltung.
        self._refresh_sensors()
        if self.main is not self or event.data.get("action") != "remove":
            return
        entity_id = event.data.get("entity_id")
        if isinstance(entity_id, str):
            self._forget_deleted_sensor(entity_id)

    @callback
    def _forget_deleted_sensor(self, entity_id: str) -> None:
        """Gelöschten Melder aus den Einstellungen nehmen, sobald alle Bereiche unscharf sind."""
        if forget_sensor(self.entry.options, entity_id) is None:
            return
        self._pending_forgotten.add(entity_id)
        self._apply_forgotten_sensors()

    @callback
    def _forget_missing_sensors(self, _hass: HomeAssistant) -> None:
        """Nach dem Start Melder vergessen, die es in Home Assistant nicht mehr gibt.

        Erst dann: vorher fehlen Zustand und Registereintrag auch bei Meldern, die noch laden.
        Ein vorhandener, nur nicht verfügbarer Melder bleibt eingetragen.
        """
        from homeassistant.helpers import entity_registry as er  # noqa: PLC0415

        registry = er.async_get(self.hass)
        for entity_id in stored_sensor_ids(self.entry.options):
            if registry.async_get(entity_id) is None and self.hass.states.get(entity_id) is None:
                self._pending_forgotten.add(entity_id)
        self._apply_forgotten_sensors()

    @callback
    def _apply_forgotten_sensors(self) -> None:
        if self.main is not self or not self._pending_forgotten or not self.all_disarmed:
            return
        from homeassistant.helpers import entity_registry as er  # noqa: PLC0415

        registry = er.async_get(self.hass)
        options: Mapping[str, Any] = self.entry.options
        changed = False
        for entity_id in sorted(self._pending_forgotten):
            if registry.async_get(entity_id) is not None:
                continue
            forgotten = forget_sensor(options, entity_id)
            if forgotten is not None:
                options = forgotten
                changed = True
        self._pending_forgotten.clear()
        if changed:
            self.hass.config_entries.async_update_entry(self.entry, options=dict(options))

    @callback
    def _on_sensor_state(self, event: HaEvent[EventStateChangedData]) -> None:
        entity_id = event.data["entity_id"]
        if entity_id in self.infrastructure:
            self._check_infrastructure()
        if entity_id not in self.candidates and entity_id not in self.armed_sensors:
            self._notify()  # Infrastruktur oder "Zuletzt gesehen"-Sensor
            return
        if self.simulated(entity_id) is not None:
            self._notify()  # simulierter Zustand hat Vorrang; der echte wird nur angezeigt
            return
        old = event.data["old_state"]
        new = event.data["new_state"]
        device_class = new.attributes.get("device_class") if new else None
        old_position = self.read_position(entity_id, old)
        new_position = self.read_position(entity_id, new)
        if (
            entity_id in self.vibration_sources
            and old_position == new_position == "on"
            and old is not None
            and new is not None
            and old.state != new.state
        ):
            old_position = "off"  # neue Zahl über der Schwelle = neue Erschütterung
        self._handle_sensor_change(entity_id, old_position, new_position, device_class)

    @callback
    def _handle_sensor_change(
        self,
        entity_id: str,
        old_state: str | None,
        new_state: str | None,
        device_class: str | None,
    ) -> None:
        """Zustandswechsel eines Sensors bewerten – echt oder simuliert.

        ``old_state``/``new_state`` sind Stellungen (on, off, tilted …); bewertet werden sie
        hier im aktiven Profil (gekippt erlaubt oder nicht).
        """
        role = sensor_role(entity_id, device_class, self.role_overrides)
        armed = self.ctx.state is not AlarmState.DISARMED
        if (
            armed
            and entity_id in self.ctx.bypassed
            and old_state == TILTED
            and new_state == "on"
            and self._bypass_position.get(entity_id) == TILTED
        ):
            # Gekippt überbrückt, jetzt ganz geöffnet: neuer Vorgang (ADR 0010)
            self._dispatch(BypassedSensorOpened(sensor_key=entity_id, role=role))
            return
        old_state, new_state = self._judged(old_state), self._judged(new_state)
        if (entity_id in self._lost_pushed or entity_id in self._lost_timers) and new_state not in (
            None,
            *UNAVAILABLE_STATES,
        ):
            self._on_sensor_back(entity_id)
        if self.ctx.state is AlarmState.ARMING and entity_id in self._exit_doors:
            self._on_exit_door(new_state)

        relevant = (
            (role is SensorRole.TAMPER_24H and self._tamper_mine(entity_id))
            or entity_id in self.always_sensors
            or (armed and entity_id in self.armed_sensors)
        )
        if _LOGGER.isEnabledFor(logging.DEBUG):
            _LOGGER.debug(
                "Bereich %s: Melder %s %s → %s (%s, %s)",
                self.area_id,
                entity_id,
                old_state,
                new_state,
                role.value,
                self._sensor_verdict(entity_id, armed, relevant, old_state, new_state),
            )
        if (
            armed
            and self._in_startup_grace()
            and entity_id in self.armed_sensors
            and new_state == "on"
            and (old_state is None or old_state in UNAVAILABLE_STATES)
            and role is not SensorRole.ENTRY
            and entity_id not in self.ctx.bypassed
            and not self.is_vibration(entity_id)
        ):
            # Nach dem Wiederherstellen erstmals gemeldet und offen: Fenster oder Bewegung
            # bis zum Schließen überbrücken statt nachts Sirenenalarm – Eingangstüren starten
            # dagegen die Eingangsverzögerung (z. B. wer gerade heimkam).
            self._dispatch(BypassUntilClosed(sensors=frozenset({entity_id})))
            self._startup_open |= {entity_id}
            self._notify()
            return
        if relevant and is_trigger(old_state, new_state):
            if self.is_vibration(entity_id) and not self._vibration_counts(entity_id):
                return
            self._sensor_triggered(entity_id, role)
            return
        if (
            armed
            and entity_id in self.armed_sensors
            and became_unavailable(old_state, new_state)
            and not self._in_startup_grace()  # beim Hochfahren normal; gemeldet wird danach
        ):
            self._on_sensor_lost(entity_id)
        if (
            self._passage_out is not None
            and entity_id in self._passage_out.doors
            and new_state == "off"
            and old_state not in (None, "off", *UNAVAILABLE_STATES)
        ):
            self._passage_door_closed(entity_id)
        if entity_id in self.ctx.bypassed_until_closed and new_state == "off":
            self._dispatch(SensorClosed(sensor_key=entity_id))
            return
        self._notify()

    def _sensor_verdict(
        self,
        entity_id: str,
        armed: bool,
        relevant: bool,
        old_state: str | None,
        new_state: str | None,
    ) -> str:
        """Kurzer Grund für das Debug-Log: Warum zählt dieser Wechsel – oder nicht?"""
        if entity_id in self.ctx.bypassed or entity_id in self.ctx.bypassed_until_closed:
            return "überbrückt"
        if not relevant:
            if not armed:
                return "unscharf, nicht immer aktiv"
            profile = self.ctx.profile.profile_id if self.ctx.profile else "-"
            return f"im Profil {profile} nicht überwacht"
        if not is_trigger(old_state, new_state):
            return "überwacht, aber kein auslösender Wechsel"
        return "überwacht, löst aus"

    @callback
    def _vibration_counts(self, entity_id: str) -> bool:
        """Fehlalarmschutz: True, wenn genug Erschütterungen im Zeitfenster zusammenkamen."""
        rule = self.vibration_rule_of(entity_id)
        reached, count = self._vibration.record(entity_id, time.monotonic(), rule)
        if not reached:
            _LOGGER.info(
                "Erschütterung %s: %s von %s in %s s", entity_id, count, rule.count, rule.window
            )
            self.fire_event(
                {
                    "type": "VibrationCounted",
                    "sensor_key": entity_id,
                    "count": count,
                    "needed": rule.count,
                    "window": rule.window,
                }
            )
            self._notify()
        return reached

    @callback
    def _is_vibration_report(self, event_data: Mapping[str, Any]) -> bool:
        """Nur Meldungen der Erschütterungsstärken (Home Assistant verlangt den Filter)."""
        return event_data.get("entity_id") in self.vibration_sources

    @callback
    def _on_vibration_reported(self, event: HaEventAny[Any]) -> None:
        """Erschütterungsstärke: auch eine gleich gebliebene Zahl über der Schwelle ist eine
        neue Meldung (Home Assistant meldet sie als ``state_reported``)."""
        entity_id = event.data.get("entity_id")
        if entity_id not in self.vibration_sources or self.simulated(entity_id) is not None:
            return
        if entity_id not in self.candidates and entity_id not in self.armed_sensors:
            return
        new = event.data.get("new_state")
        if self.read_position(entity_id, new) != "on":
            return
        self._handle_sensor_change(
            entity_id, "off", "on", new.attributes.get("device_class") if new else None
        )

    @callback
    def _on_sensor_lost(self, entity_id: str) -> None:
        _LOGGER.warning("Überwachter Sensor nicht mehr verfügbar: %s", entity_id)
        self.fire_event({"type": "SensorUnavailable", "sensor_key": entity_id})
        title, message = sensor_lost_message(display_name(self.hass, entity_id), self.lang)
        # Push erst nach kurzer Wartezeit: fällt gleichzeitig z. B. Zigbee2MQTT aus, meldet
        # das die Störungsnachricht – nicht zusätzlich jeder einzelne Melder
        if entity_id not in self._lost_pushed and entity_id not in self._lost_timers:

            @callback
            def _send(_now: Any) -> None:
                self._lost_timers.pop(entity_id, None)
                self._push_sensor_lost(entity_id, title, message)

            self._lost_timers[entity_id] = async_call_later(self.hass, LOST_SETTLE_SECONDS, _send)
        persistent_notification.async_create(
            self.hass,
            message + tr(self.lang, "sensor_lost_armed"),
            title=title,
            notification_id=f"{NOTIFICATION_ALARM}_{entity_id}",
        )

    def _push_sensor_lost(self, entity_id: str, title: str, message: str) -> None:
        if self._effective_state(entity_id) not in (None, *UNAVAILABLE_STATES):
            return  # schon wieder da
        if self.main.faulty_infrastructure():
            return  # die Störungsnachricht nennt die Ursache
        sent = self.notifier.notify(
            NotifyEvent.FAULT,
            title,
            message,
            data={"tag": lost_tag(entity_id)},
            test_mode=self.ctx.test_mode,
        )
        if sent:
            self._lost_pushed[entity_id] = set(sent)

    def _on_sensor_back(self, entity_id: str) -> None:
        """Ausgefallener Melder meldet sich wieder: seine Ausfall-Nachricht verschwindet."""
        if (timer := self._lost_timers.pop(entity_id, None)) is not None:
            timer()
        if (targets := self._lost_pushed.pop(entity_id, None)) is not None:
            self.notifier.clear(targets, lost_tag(entity_id))
        persistent_notification.async_dismiss(self.hass, f"{NOTIFICATION_ALARM}_{entity_id}")

    def _cancel_lost_timers(self) -> None:
        for timer in self._lost_timers.values():
            timer()
        self._lost_timers.clear()

    def _rejection_placeholders(
        self, open_sensors: frozenset[str], unavailable: frozenset[str]
    ) -> dict[str, str]:
        """Klartext für Meldungen: Namen mit Raum, gestörte Infrastruktur getrennt."""
        faulty = unavailable & self.main.infrastructure

        tilted = self.tilted_sensors(open_sensors)

        def names(ids: frozenset[str]) -> str:
            return (
                ", ".join(
                    sorted(
                        display_name(self.hass, e)
                        + (tr(self.lang, "tilted_suffix") if e in tilted else "")
                        for e in ids
                    )
                )
                or "-"
            )

        return {
            "open": names(open_sensors),
            "unavailable": names(unavailable - faulty),
            "faulty": names(faulty),
        }

    def _raise_for_rejection(self, effects: tuple[Effect, ...]) -> None:
        for effect in effects:
            if isinstance(effect, Rejected):
                raise ArmRefused(
                    open_sensors=self._blocker_names(
                        effect.open_sensors | effect.unavailable_sensors
                    ),
                    confirmable=False,
                    translation_domain=DOMAIN,
                    translation_key=f"rejected_{effect.reason}",
                    translation_placeholders=self._rejection_placeholders(
                        effect.open_sensors, effect.unavailable_sensors
                    ),
                )
            if isinstance(effect, ConfirmationRequired):
                raise ArmRefused(
                    open_sensors=self._blocker_names(
                        effect.open_sensors | effect.unavailable_sensors
                    ),
                    confirmable=True,
                    translation_domain=DOMAIN,
                    translation_key="confirmation_required",
                    translation_placeholders=self._rejection_placeholders(
                        effect.open_sensors, effect.unavailable_sensors
                    ),
                )

    def _blocker_names(self, entity_ids: frozenset[str]) -> tuple[str, ...]:
        """Melder, die das Scharfschalten verhindern – als Namen (für Keypads)."""
        return tuple(sorted(display_name(self.hass, e) for e in entity_ids))

    @callback
    def _dispatch(self, event: Event) -> tuple[Effect, ...]:
        old_ctx = self.ctx
        self.ctx, effects = step(self.ctx, event, time.monotonic())
        if _LOGGER.isEnabledFor(logging.DEBUG):
            # Eingang → Wirkungen (ADR 0020): ohne Namen, Codes und Nachrichtentexte
            _LOGGER.debug(
                "Bereich %s: %s → %s",
                self.area_id,
                describe(event),
                ", ".join(describe(e) for e in effects) or "keine Wirkung",
            )
        # Stellung beim Überbrücken merken (gekippt überbrückt -> ganz offen löst aus)
        for entity_id in self.ctx.bypassed - old_ctx.bypassed:
            if entity_id in self.tilt_sources:
                self._bypass_position[entity_id] = self._raw(entity_id)
        for entity_id in old_ctx.bypassed - self.ctx.bypassed:
            self._bypass_position.pop(entity_id, None)
        for effect in effects:
            self._apply(effect)
        if self.ctx.state is not AlarmState.ARMING:
            self._cancel_settle()
        if self.ctx.state is AlarmState.DISARMED:
            self._vibration.reset()
            self.sirens.reset()
            self._reset_rules()
            self._engine = RuleEngine()
            self._exit_doors = frozenset()
            self._passage_reset()
            self.automation.on_disarmed()
            if self.armed_sensors:
                self.armed_sensors = frozenset()
                self.single_sensors = frozenset()
                self._refresh_sensors()
        if (
            old_ctx.state,
            old_ctx.profile,
            old_ctx.test_mode,
            old_ctx.bypassed,
            old_ctx.bypassed_until_closed,
            old_ctx.trigger_sensor,
            old_ctx.passage,
        ) != (
            self.ctx.state,
            self.ctx.profile,
            self.ctx.test_mode,
            self.ctx.bypassed,
            self.ctx.bypassed_until_closed,
            self.ctx.trigger_sensor,
            self.ctx.passage,
        ):
            self._store.async_delay_save(self._storage_data, 0)
        self._notify()
        return effects

    @callback
    def _notify(self) -> None:
        if self.main._pending_forgotten and self.main.all_disarmed:
            self.main._apply_forgotten_sensors()
        for listener in list(self._listeners):
            listener()

    def _storage_data(self) -> dict[str, Any]:
        armed = self.ctx.state is not AlarmState.DISARMED and self.ctx.profile is not None
        return {
            "armed_profile": self.ctx.profile.profile_id if armed and self.ctx.profile else None,
            "restore": saved_state(
                profile_id=self.ctx.profile.profile_id if armed and self.ctx.profile else None,
                state=self.ctx.state.value,
                # Ein Durchgang endet beim Neustart (ADR 0013)
                bypassed=self.ctx.bypassed - self.ctx.passage,
                bypassed_until_closed=self.ctx.bypassed_until_closed,
                accepted_unavailable=self.ctx.accepted_unavailable,
                trigger_sensor=self.ctx.trigger_sensor,
                auto_armed_by=self.automation.auto_armed_by,
            ),
            "test_mode": self.ctx.test_mode,
            "sirens": self.sirens.snapshot(),
            "last_used": self.last_used,
            "guest_until": self.guest_until,
            "last_alarm_at": self.last_alarm_at,
            "code_entities_hidden": self.code_entities_hidden,
            "selected_profile": self._selected_profile,
            "edit_profile": self._edit_profile,
            # Hinweis bei Widerspruch: Rückblick der letzten 14 Tage (ADR 0022, ohne Orte)
            "presence_conflicts": self.automation.conflicts.dump(),
            # Seit wann weg, „alle weg“ erledigt (ADR 0022, Nachtrag 0.68 – ohne Orte)
            "presence_memory": self.automation.memory(),
        }

    @callback
    def _apply(self, effect: Effect) -> None:
        self.fire_event(effect_payload(effect))

        match effect:
            case StartTimer():
                self._start_timer(effect)
            case CancelTimer():
                self._cancel_timer()
            case StateChanged():
                if effect.new is not AlarmState.TRIGGERED:
                    self._cancel_speech_repeat()
                self._observe_entry(effect)
                _LOGGER.info(
                    "Zustand %s -> %s (%s)", effect.old.value, effect.new.value, effect.cause
                )
                self._note_session(effect)
                if (
                    effect.old is AlarmState.PENDING and effect.new is not AlarmState.PENDING
                ) or effect.new in (AlarmState.DISARMED, AlarmState.TRIGGERED):
                    self.exit.end()
                if effect.new is AlarmState.PENDING:
                    self._on_entry_delay()
                if effect.new is AlarmState.DISARMED and self._pushed_targets:
                    self.notifier.clear(self._pushed_targets, PUSH_TAG)
                    self._pushed_targets.clear()
                self._notify_state_change(effect)
            case ActivateReaction():
                self._on_alarm(effect)
            case StopReaction():
                _LOGGER.info("Alarmreaktion beendet (Profil %s)", effect.profile_id)
                self.sirens.stop(test_mode=effect.test_mode)
            case TamperDetected():
                self.notifier.notify(
                    NotifyEvent.FAULT,
                    *tamper_message(effect.sensor_key, self.lang),
                    test_mode=self.ctx.test_mode,
                )
            case RestartedDisarmed():
                title, message = restart_message(
                    self.profile_name(effect.previous_profile_id), self.lang
                )
                self.notifier.send_system(title, message)
                persistent_notification.async_create(
                    self.hass,
                    message,
                    title=title,
                    notification_id=NOTIFICATION_RESTART,
                )
            case AlarmAcknowledged():
                self._reset_rules()
                self._on_acknowledged(effect)
            case SensorsRestored():
                _LOGGER.info("Wieder überwacht: %s", sorted(effect.sensors))
                self._passage_restored(effect.sensors)
            case PassageDoorUsed():
                self._passage_door_used(effect.door)
            case PassageEnded():
                _LOGGER.info(
                    "Durchgang beendet: wieder überwacht %s, offen %s",
                    sorted(effect.restored),
                    sorted(effect.still_open),
                )
            case PassageGranted():
                pass
            case ArmingAborted():
                _LOGGER.warning(
                    "Scharfschaltung abgebrochen: offen=%s, nicht verfügbar=%s",
                    sorted(effect.open_sensors),
                    sorted(effect.unavailable_sensors),
                )
            case _:
                pass

    @callback
    def open_rule_sensors(self) -> dict[str, list[str]]:
        """Offene Melder, die im scharfen Profil nur in Regeln vorkommen -> Regelnamen.

        Sie können eine Regel erst wieder beginnen, wenn sie zu und wieder auf gehen.
        """
        only_rules = self.armed_sensors - self.single_sensors
        snapshots = self.snapshots(only_rules)
        return {
            entity_id: self.rule_names(entity_id)
            for entity_id in sorted(only_rules)
            if snapshots[entity_id].state == "on"
        }

    def _arm_gaps(self) -> tuple[list[str], list[str]]:
        """Was beim Scharfschalten NICHT überwacht wird: (Zeilen für die Nachricht, offene Melder).

        - offene Melder, die überbrückt wurden ("trotzdem scharf" oder automatisch),
        - ausgefallene Melder, die in Kauf genommen wurden (wieder überwacht, sobald sie sich
          melden),
        - offene Melder, die nur in Auslöseregeln vorkommen (Regel erst nach Schließen).
        """
        lang = self.lang
        open_rules = {
            e: names for e, names in self.open_rule_sensors().items() if e not in self.ctx.bypassed
        }
        bypassed = sorted(self.ctx.bypassed)
        unavailable = sorted(self.ctx.accepted_unavailable)

        def name(entity_id: str) -> str:
            return display_name(self.hass, entity_id)

        lines = [tr(lang, "arm_gap_bypassed", sensor=name(e)) for e in bypassed]
        lines += [tr(lang, "arm_gap_unavailable", sensor=name(e)) for e in unavailable]
        lines += [
            tr(
                lang,
                "arm_gap_rule",
                sensor=name(entity_id),
                rules=", ".join(quoted(lang, n) for n in names),
            )
            for entity_id, names in open_rules.items()
        ]
        if lines:
            self.fire_event(
                {
                    "type": "ArmedWithGaps",
                    "bypassed": bypassed,
                    "unavailable": unavailable,
                    "rule_sensors": list(open_rules),
                }
            )
        if open_rules:
            self.fire_event({"type": "OpenRuleSensors", "sensors": list(open_rules)})
        return lines, [name(e) for e in [*bypassed, *open_rules]]

    @property
    def _state_tag(self) -> str:
        return f"{PUSH_STATE_TAG}_{self.area_id}"

    @callback
    def auto_disarm(self, profile_id: str, reason: str) -> None:
        """Automatik schaltet unscharf: der Grund steht in der einen Unscharf-Nachricht."""
        self._auto_disarm_reason = (profile_id, reason)
        try:
            self.disarm_trusted(changed_by=tr(self.lang, "automation_actor"))
        finally:
            self._auto_disarm_reason = None

    @callback
    def _on_acknowledged(self, effect: AlarmAcknowledged) -> None:
        name = self.profile_name(effect.profile_id)
        lang = self.lang
        message = tr(lang, "alarm_ended_armed", by=by_text(lang, self.changed_by), profile=name)
        if effect.bypassed_until_closed:
            names = ", ".join(
                display_name(self.hass, s) for s in sorted(effect.bypassed_until_closed)
            )
            message += tr(lang, "alarm_ended_bypassed", sensors=names)
        # Ins Log nur, was passiert ist – wer quittiert hat, steht im Logbuch (ADR 0020)
        _LOGGER.warning(
            "Alarm quittiert (Profil %s), bleibt scharf; bis zum Schließen nicht überwacht: %s",
            effect.profile_id,
            sorted(effect.bypassed_until_closed) or "-",
        )
        targets = parse_reaction(self.entry.options, effect.profile_id).notify
        # Ersetzt die Alarm-Nachricht (gleicher tag) und verschwindet beim Unscharfschalten
        sent = set(
            self.notifier.notify(
                NotifyEvent.ALARM_ENDED,
                tr(lang, "alarm_ended_title"),
                message,
                profile_targets=targets,
                profile_speakers=self._profile_speakers(effect.profile_id),
                values={"wer": self.changed_by, "profil": name},
                data={"tag": PUSH_TAG},
                test_mode=self.ctx.test_mode,
            )
        )
        if stale := self._pushed_targets - sent:
            self.notifier.clear(stale, PUSH_TAG)
        self._pushed_targets = sent
        persistent_notification.async_dismiss(self.hass, NOTIFICATION_ALARM)

    def _entry_seconds(self, seconds: int) -> tuple[int, list[str]]:
        """Eingangsverzögerung – länger, wenn sich vorher jemand aus „Bei Rückkehr“ genähert hat.

        Nur verlängern, nie kürzen (ADR 0015). Rückgabe: Sekunden und wer sich genähert hat.
        """
        profile = self.ctx.profile
        extra, near = self.automation.entry_extension(
            profile.profile_id if profile else None, dt_util.utcnow().timestamp()
        )
        return (extra, near) if extra > seconds else (seconds, [])

    @callback
    def _start_timer(self, effect: StartTimer) -> None:
        self._cancel_timer()
        seconds = effect.seconds
        if effect.kind is TimerKind.ENTRY_DELAY:
            self._entry_token = effect.token
            seconds, near = self._entry_seconds(seconds)
            # Ausgangserkennung (ADR 0014): stille Wartezeit statt Eingangsverzögerung
            if self.exit.active:
                seconds = max(seconds, self.exit.seconds)
            if near:
                self.fire_event(
                    {
                        "type": "EntryDelayExtended",
                        "profile_id": self.ctx.profile.profile_id if self.ctx.profile else None,
                        "seconds": seconds,
                        "normal": effect.seconds,
                        "persons": near,
                    }
                )
        self.delay_ends_at = dt_util.utcnow() + timedelta(seconds=seconds)

        @callback
        def _elapsed(_now: datetime) -> None:
            self._timer_cancel = None
            self.delay_ends_at = None
            self._dispatch(self._timer_event(effect.kind, effect.token))

        self._timer_cancel = async_call_later(self.hass, seconds, _elapsed)

    def _timer_event(self, kind: TimerKind, token: int) -> Event:
        if kind is TimerKind.EXIT_DELAY:
            return ExitDelayElapsed(token=token, readiness=self._readiness())
        if kind is TimerKind.ENTRY_DELAY:
            return EntryDelayElapsed(token=token)
        return ReactionTimeElapsed(token=token)

    @callback
    def _cancel_timer(self) -> None:
        if self._timer_cancel is not None:
            self._timer_cancel()
            self._timer_cancel = None
        self.delay_ends_at = None
