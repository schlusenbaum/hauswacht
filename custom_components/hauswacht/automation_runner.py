"""Führt die Automatik der Profile aus: Uhrzeiten und Anwesenheit.

Die Regeln selbst stehen im Kern: ``core/automation.py`` (Uhrzeiten, Zeitplan, Kombination der
Signale) und ``core/automation_engine.py`` („alle weg“, „Bei Rückkehr“, Türbeleg, Annäherung –
seit 0.64, ADR 0017, dieselben Funktionen nutzt die Szenario-Vorschau). Hier werden nur die
Auslöser von Home Assistant abonniert, die Anwesenheit aus den Zuständen bewertet und die
Aktionen der Maschine ausgeführt.

Anwesenheit je Person = Personen-Entität plus die zusätzlichen Signale aus
"Anwesenheit & Heimkehr". „Bei Rückkehr“ (ADR 0015) je Profil mit eigener Personenliste:
unscharf (nur wenn automatisch scharf, mit Türbeleg oder immer) oder reinlassen (Durchgang).
Türbeleg und Reinlassen verlangen eine Rückkehr (vorher sicher weg, jetzt zuhause) UND das
Öffnen einer Eingangstür innerhalb des Zeitfensters – beides, während das Profil scharf ist oder
die Eingangsverzögerung läuft. Ein Alarm wird nie beendet.
"""

from __future__ import annotations

import logging
from collections import deque
from datetime import datetime, time
from functools import partial
from typing import TYPE_CHECKING, Any

from homeassistant.core import CALLBACK_TYPE, Event, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import (
    EventStateChangedData,
    async_call_later,
    async_track_state_change_event,
    async_track_time_change,
)
from homeassistant.util import dt as dt_util

from .approach_distance import distance as approach_distance
from .approach_distance import manual_sensors
from .const import OPT_HOMECOMING_SIGNALS, OPT_HOMECOMING_SSIDS
from .core.approach import NOISE_WINDOW, noisy
from .core.automation import (
    AutoConfig,
    away_time_open,
    combine,
    disarm_due,
    entity_away_value,
    is_active_day,
    parse_automation,
    person_value,
    schedule_action,
)
from .core.automation_engine import (
    MIN_AWAY_FOR_PASSAGE,
    REASON_ARRIVAL,
    REASON_ARRIVAL_DOOR,
    REASON_AWAY,
    REASON_RESTART,
    REASON_SCHEDULE,
    REASON_TIME,
    REFRESH,
    Action,
    AlarmView,
    Arm,
    AutomationEngine,
    CancelTimer,
    Disarm,
    LetIn,
    Note,
    StartTimer,
    arm_allowed,
    disarm_allowed,
)
from .core.away_proof import (
    SIM_APPROACHING,
    SIM_AWAY,
    SIM_AWAY_NO_PROOF,
    SIM_HOME,
    SIM_REAL,
    AwayTracker,
    parse_proof_settings,
)
from .core.conflicts import (
    HW_AWAY,
    Conflict,
    ConflictWatch,
    conflict_minutes,
    conflict_notify,
    direction_of,
)
from .core.debug_log import describe
from .core.homecoming import DIRECTION_HINT as DIRECTION_APPROACH
from .core.homecoming import direction_hint, is_direction, presence
from .core.notify_events import NotifyEvent
from .core.presence_refresh import due, person_entities, refresh_enabled
from .core.presence_refresh import plan as refresh_plan
from .core.presence_rules import (
    DEFAULT_RULES,
    MODE_HA,
    MODE_ONE,
    Signal,
    ha_value,
    parse_presence_rules,
)
from .core.profiles import auto_enabled, profile_ids
from .core.returning import (
    DEFAULT_APPROACH_MAX,
    RETURN_AUTO_ONLY,
    RETURN_OFF,
    ReturnConfig,
    parse_return,
)
from .core.state_machine import AlarmState
from .core.texts import tr
from .names import display_name
from .presence_proof import frozen_locations, ha_raw, locatable, person_fixes
from .presence_refresh import run as refresh_run
from .presence_refresh import sources as refresh_sources

if TYPE_CHECKING:
    from .runtime import HauswachtRuntime

_LOGGER = logging.getLogger(__name__)

__all__ = [  # die Gründe nutzen auch Runtime und Tests
    "REASON_RESTART",
    "REASON_TIME",
    "AutomationRunner",
]


# Letzte Entscheidungen der Automatik (ADR 0022, Nachtrag 0.68): Taten und Nicht-Taten, ohne Orte
DECISION_KINDS = frozenset(
    {
        "AutoArmed",
        "AutoArmSkipped",
        "AutoArmFailed",
        "AutoDisarmed",
        "AutoDisarmSkipped",
        "AutoArmScheduled",
        "AutoArmConfirmed",
        "AutoArmExpired",
        "AutoArmCancelled",
        "AutoArmWaiting",
        "AutoArmOutsideTime",
        "AutoArmRecheck",
        "ReturnTooShort",
    }
)
DECISION_FIELDS = ("reason", "persons", "minutes", "need", "other", "seconds", "guest_mode")
MAX_DECISIONS = 50


def _decision(raw: Any) -> dict[str, Any] | None:
    """Eine gespeicherte Entscheidung prüfen – nur bekannte Arten und Felder."""
    if not isinstance(raw, dict):
        return None
    at, kind = raw.get("at"), raw.get("type")
    if not isinstance(at, (int, float)) or isinstance(at, bool) or kind not in DECISION_KINDS:
        return None
    return {
        "at": float(at),
        "type": kind,
        "profile": str(raw.get("profile") or ""),
        "test": raw.get("test") is True,
        **{k: raw[k] for k in DECISION_FIELDS if k in raw},
    }


class AutomationRunner:
    def __init__(self, runtime: HauswachtRuntime) -> None:
        self.runtime = runtime
        self.hass = runtime.hass
        # Entscheidungen (rein, ADR 0017): „alle weg“, „Bei Rückkehr“, Türbeleg, Annäherung
        self.engine = AutomationEngine()
        self._unsubs: list[CALLBACK_TYPE] = []
        self._away_timers: dict[str, CALLBACK_TYPE] = {}
        self._recheck: CALLBACK_TYPE | None = None  # Mindestdauer „weg“ (ADR 0022)
        self.conflicts = ConflictWatch()  # Hinweis bei Widerspruch (ADR 0022)
        self._recheck_due = float("inf")
        self._shown: tuple[Any, ...] = ()  # zuletzt angezeigter Stand (Anwesenheit)
        self.signals: dict[str, tuple[str, ...]] = {}
        self.ssids: frozenset[str] = frozenset()
        self._doors: frozenset[str] = frozenset()
        self._unsub_doors: CALLBACK_TYPE | None = None
        self._refreshed: dict[str, float] = {}  # zuletzt aufgefrischt je Person (ADR 0027)
        self._approach_noise: dict[str, list[float]] = {}  # „nähert sich“ weit weg (ADR 0028)
        # „weg“ nur mit Beleg (ADR 0015): Türöffnungen und belegte Abwesenheit je Person
        self.proof = AwayTracker()
        self._owners: dict[str, tuple[str, ...]] = {}  # Signal -> Personen (Tür + Signal)
        # Gedächtnis über Neustart und Neuladen (ADR 0022, Nachtrag 0.68): seit wann weg,
        # „alle weg“ erledigt/wartet. Nur Entitäts-IDs, Profil-IDs und Zeitpunkte.
        self._memory: dict[str, Any] = {}
        self._started = False
        self._memory_sig: tuple[Any, ...] = ()
        # Letzte Entscheidungen, neueste zuerst (Testkarte, Diagnose-Download)
        self.decisions: deque[dict[str, Any]] = deque(maxlen=MAX_DECISIONS)

    # --- Zugriff auf die Maschine ----------------------------------------------

    @property
    def configs(self) -> dict[str, AutoConfig]:
        return self.engine.configs

    @property
    def returns(self) -> dict[str, ReturnConfig]:
        """„Bei Rückkehr“ je Profil (ADR 0015), nur Profile mit Auswahl und Personen."""
        return self.engine.returns

    @property
    def auto_armed_by(self) -> str | None:
        return self.engine.auto_armed_by

    @auto_armed_by.setter
    def auto_armed_by(self, value: str | None) -> None:
        self.engine.auto_armed_by = value

    @property
    def _home(self) -> dict[str, bool | None]:
        return self.engine.home

    def _alarm(self) -> AlarmView:
        ctx = self.runtime.ctx
        return AlarmView(ctx.profile.profile_id if ctx.profile else None, ctx.state)

    # --- Lebenszyklus --------------------------------------------------------

    @callback
    def start(self) -> None:
        options = self.runtime.options
        self.proof.settings = parse_proof_settings(options)
        self.proof.rules = parse_presence_rules(options)  # Ankommen/Weggehen je Person (ADR 0021)
        configs = {
            pid: cfg
            for pid in profile_ids(options)
            if auto_enabled(options, pid) and (cfg := parse_automation(options, pid)).enabled
        }
        returns = {
            pid: back
            for pid in profile_ids(options)
            if auto_enabled(options, pid) and (back := parse_return(options, pid)).active
        }
        # Ohne Beleg (Mindestdauer statt Bestätigungsfenster): „Home Assistant entscheidet“ und
        # der eigene Auslöser für „alle weg“ (ADR 0022)
        direct = {p for p, rule in self.proof.rules.items() if rule.mode == MODE_HA}
        direct |= {cfg.away_entity for cfg in configs.values() if cfg.away_entity}
        self.engine.configure(configs, returns, direct)
        raw = options.get(OPT_HOMECOMING_SIGNALS, {})
        self.signals = {
            str(person): tuple(e for e in entities if isinstance(e, str))
            for person, entities in (raw.items() if isinstance(raw, dict) else [])
            if isinstance(entities, list)
        }
        self.ssids = frozenset(
            s.strip() for s in options.get(OPT_HOMECOMING_SSIDS, []) if isinstance(s, str) and s
        )
        for pid, cfg in self.configs.items():
            if cfg.arm_time:
                self._unsubs.append(
                    async_track_time_change(
                        self.hass,
                        partial(self._on_time, pid, "arm"),
                        hour=cfg.arm_time.hour,
                        minute=cfg.arm_time.minute,
                        second=cfg.arm_time.second,
                    )
                )
            if cfg.disarm_time:
                self._unsubs.append(
                    async_track_time_change(
                        self.hass,
                        partial(self._on_time, pid, "disarm"),
                        hour=cfg.disarm_time.hour,
                        minute=cfg.disarm_time.minute,
                        second=cfg.disarm_time.second,
                    )
                )
            # „Nur in dieser Zeit“ (Nachtrag 0.75): beim Beginn des Fensters „alle weg“ neu prüfen
            if cfg.away_sources and (cfg.away_from or cfg.away_days) and not cfg.away_schedule:
                start = cfg.away_from or time(0, 0)
                self._unsubs.append(
                    async_track_time_change(
                        self.hass,
                        self._on_away_open,
                        hour=start.hour,
                        minute=start.minute,
                        second=start.second,
                    )
                )
        persons = self.engine.persons
        schedules = sorted(
            {cfg.schedule for cfg in self.configs.values() if cfg.schedule}
            | {cfg.away_schedule for cfg in self.configs.values() if cfg.away_schedule}
        )
        if schedules:
            self._unsubs.append(
                async_track_state_change_event(self.hass, schedules, self._on_schedule)
            )
        if persons:
            owners: dict[str, list[str]] = {}
            for person in persons:
                sources = [person, *self.signals.get(person, ())]
                rule = self.proof.rules.get(person)
                if rule is not None and rule.trigger is not None:
                    sources.append(rule.trigger)  # eigener Auslöser der Person
                state = self.hass.states.get(person)
                trackers = state.attributes.get("device_trackers", []) if state else []
                if isinstance(trackers, list):  # Ortungen der Person (Frische, Beleg)
                    sources.extend(t for t in trackers if isinstance(t, str))
                for source in dict.fromkeys(sources):
                    owners.setdefault(source, []).append(person)
            self._owners = {k: tuple(v) for k, v in owners.items()}
            watched = set(self._owners)
            # Wer beim Start schon weg ist, zählt seit der gespeicherten Zeit als weg (sonst ab
            # jetzt); die Mindestdauer läuft weiter statt neu (Nachtrag 0.68)
            now = dt_util.utcnow().timestamp()
            self._restore_memory(persons, now)
            self.engine.begin({p: self.person_home(p) for p in persons}, now)
            self._unsubs.append(
                async_track_state_change_event(self.hass, sorted(watched), self._on_person)
            )
        self.refresh_doors()
        self._started = True
        if persons:
            # Gleich nach dem Start einmal bewerten: Sind alle schon (lange genug) weg, wird
            # scharf geschaltet – außer „erledigt“ ist gespeichert (z. B. Unscharf von Hand)
            self.hass.loop.call_soon(self._evaluate_now)

    @callback
    def _evaluate_now(self) -> None:
        if self._started:
            self._evaluate(dt_util.utcnow().timestamp())

    # --- Gedächtnis über Neustart und Neuladen (Nachtrag 0.68) -----------------

    def load_memory(self, raw: Any) -> None:
        """Gespeicherten Stand lesen (vor ``start``) – auch die letzten Entscheidungen (0.70.1)."""
        self._memory = raw if isinstance(raw, dict) else {}
        saved = self._memory.get("decisions")
        if isinstance(saved, list) and not self.decisions:
            self.decisions.extend(d for d in map(_decision, saved) if d is not None)

    def memory(self) -> dict[str, Any]:
        """Stand zum Speichern – ohne Orte, nur Entitäts-IDs, Profil-IDs und Zeitpunkte."""
        if not self._started:
            return self._memory
        engine = self.engine
        return {
            "away_since": {
                p: round(t, 1) for p, t in engine.away_since.items() if engine.home.get(p) is False
            },
            "ha_since": {k: round(v, 1) for k, v in self.proof.ha_since().items()},
            "away_done": sorted(engine.away_done),
            "away_blocked": sorted(engine.away_blocked),
            "decisions": list(self.decisions),
        }

    def _restore_memory(self, persons: set[str], now: float) -> None:
        mem = self._memory

        def times(key: str) -> dict[str, float]:
            raw = mem.get(key)
            if not isinstance(raw, dict):
                return {}
            return {
                str(k): float(v)
                for k, v in raw.items()
                if isinstance(v, (int, float)) and not isinstance(v, bool)
            }

        def ids(key: str) -> list[str]:
            raw = mem.get(key)
            return [str(v) for v in raw if isinstance(v, str)] if isinstance(raw, list) else []

        seeded = times("ha_since")
        for key, since in seeded.items():
            self.proof.seed_ha_since(key, min(since, now))
        # Ohne gespeicherte Zeit: letzte Änderung der Entität in Home Assistant
        sources: dict[str, str] = {e: e for e in self._away_entities()}
        for person in persons:
            rule = self.proof.rules.get(person)
            if rule is not None and rule.trigger is not None:
                sources[person] = rule.trigger
        for key, entity_id in sources.items():
            state = self.hass.states.get(entity_id)
            if key in seeded or state is None:
                continue
            rule = self.proof.rules.get(key)
            changed = state.last_updated if rule is not None and rule.trigger_attr else None
            self.proof.seed_ha_since(key, min((changed or state.last_changed).timestamp(), now))
        self.engine.restore(times("away_since"), ids("away_done"), ids("away_blocked"), now)

    @callback
    def _memory_changed(self) -> None:
        """Speichern, wenn sich etwas geändert hat (nicht bei jeder Bewertung)."""
        mem = self.memory()
        sig = (
            tuple(sorted(mem["away_since"].items())),
            tuple(sorted(mem["ha_since"].items())),
            tuple(mem["away_done"]),
            tuple(mem["away_blocked"]),
        )
        if sig != self._memory_sig:
            self._memory_sig = sig
            self.runtime.save_soon()

    @callback
    def refresh_doors(self) -> None:
        """Eingangstüren abonnieren: Beleg für „weg“ und „Bei Rückkehr“ mit Tür."""
        doors = (
            self.runtime.entry_doors()
            if self._home or any(back.with_door for back in self.returns.values())
            else frozenset()
        )
        if doors == self._doors and (self._unsub_doors is not None or not doors):
            return
        self._doors = doors
        if self._unsub_doors is not None:
            self._unsub_doors()
            self._unsub_doors = None
        if doors:
            self._unsub_doors = async_track_state_change_event(
                self.hass, sorted(doors), self._on_door
            )

    @callback
    def stop(self) -> None:
        if self._started:
            self._memory = self.memory()  # für einen Neustart der Automatik (Einstellungen)
        self._started = False
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        if self._unsub_doors is not None:
            self._unsub_doors()
            self._unsub_doors = None
        self._doors = frozenset()
        self.engine.stop()
        for cancel in self._away_timers.values():
            cancel()
        self._away_timers.clear()
        if self._recheck is not None:
            self._recheck()
            self._recheck = None
            self._recheck_due = float("inf")

    @callback
    def on_disarmed(self) -> None:
        self.engine.on_disarmed()
        if self._started:
            self._memory_changed()

    # --- Uhrzeiten -----------------------------------------------------------

    @callback
    def _on_time(self, profile_id: str, action: str, _now: datetime) -> None:
        cfg = self.configs.get(profile_id)
        if cfg is None:
            return
        today = dt_util.now().weekday()
        if action == "arm":
            if is_active_day(cfg, today):
                self.auto_arm(profile_id, REASON_TIME)
        elif disarm_due(cfg, today):
            self.auto_disarm(profile_id, REASON_TIME)

    # --- Zeitplan (Helfer) ------------------------------------------------------

    @callback
    def _on_schedule(self, event: Event[EventStateChangedData]) -> None:
        entity_id = event.data["entity_id"]
        old, new = event.data["old_state"], event.data["new_state"]
        next_event = new.attributes.get("next_event") if new else None
        seconds = None
        if isinstance(next_event, datetime):
            seconds = (next_event - dt_util.now()).total_seconds()
        elif isinstance(next_event, str) and (parsed := dt_util.parse_datetime(next_event)):
            seconds = (parsed - dt_util.now()).total_seconds()
        opened = new is not None and new.state == "on" and (old is None or old.state != "on")
        # „Nur in dieser Zeit“ per Zeitplan (Nachtrag 0.75): Fenster beginnt – neu prüfen
        if opened and any(cfg.away_schedule == entity_id for cfg in self.configs.values()):
            self._evaluate_now()
        action = schedule_action(old.state if old else None, new.state if new else None, seconds)
        if action is None:
            return
        for profile_id, cfg in self.configs.items():
            if cfg.schedule != entity_id:
                continue
            if action == "arm":
                self.auto_arm(profile_id, REASON_SCHEDULE)
            else:
                self.auto_disarm(profile_id, REASON_SCHEDULE)

    @callback
    def _on_away_open(self, _now: datetime) -> None:
        """Ein Fenster „Nur in dieser Zeit“ beginnt: sind schon alle weg, jetzt scharf."""
        self._evaluate_now()

    def _away_closed(self) -> set[str]:
        """Profile, deren „alle weg“ gerade nicht scharf schalten darf (Nachtrag 0.75)."""
        now = dt_util.now()
        closed: set[str] = set()
        for pid, cfg in self.configs.items():
            if not cfg.away_limited:
                continue
            schedule = self._state(cfg.away_schedule) if cfg.away_schedule else None
            if not away_time_open(cfg, now, schedule):
                closed.add(pid)
        return closed

    # --- Anwesenheit ----------------------------------------------------------

    def _since(self, entity_id: str) -> float:
        """Seit wann das Signal seinen Zustand hat (für Ankommen nach dem Weggehen, ADR 0021)."""
        state = self.hass.states.get(entity_id)
        return state.last_changed.timestamp() if state is not None else 0.0

    def _state(self, entity_id: str) -> str | None:
        state = self.hass.states.get(entity_id)
        return state.state if state else None

    def person_home(self, person: str) -> bool | None:
        """Person zuhause (True), sicher weg (False) oder unbekannt (None) – aus allen Signalen.

        Richtung "nähert sich"/"steht" zählt nicht (siehe ``direction_hint``). „Weg“ gilt nur mit
        Beleg – Tür und Ortung außerhalb oder eine frische, genaue Ortung außerhalb (ADR 0015);
        sonst ist die Person unbekannt. Im Testmodus kann die Anwesenheit simuliert sein
        (ADR 0016).
        """
        return self._assess(person)[0]

    def _assess(self, person: str, now: float | None = None) -> tuple[bool | None, dict[str, Any]]:
        """Bewertung einer Person mit Grund (für die Anzeige in Testkarte und Einstellungen)."""
        if now is None:
            now = dt_util.utcnow().timestamp()
        away_state = self._away_entities().get(person)
        if away_state is not None:
            # Eigener Auslöser für „alle weg“ (ADR 0018): die Entität entscheidet, kein Beleg –
            # „weg“ muss die Mindestdauer stabil sein (ADR 0022)
            value = entity_away_value(self._state(person), away_state)
            why: dict[str, Any] = {"kind": "entity", "state": self._state(person)}
            return self._judge_entity(person, value, self._away_entity_min(person), now, why)
        simulated = self.runtime.presence_simulated(person)
        if simulated is not None:
            if simulated == SIM_HOME:
                return self.proof.judge(person, True, [], now), {"kind": "simulated"}
            if simulated == SIM_AWAY_NO_PROOF:
                return self.proof.judge(person, None, [], now), {"kind": "simulated"}
            if not self.proof.proven(person):
                self.proof.mark_proven(person, "simulated", now)
            return False, {"kind": "simulated"}
        rule = self.proof.rules.get(person)
        if rule is not None and rule.trigger is not None:
            # „Home Assistant entscheidet“ (ADR 0022): die Entität allein, ohne Beleg
            raw = ha_raw(self.hass, rule)
            why = {
                "kind": "entity",
                "entity": rule.trigger,
                "state": raw if isinstance(raw, str) or raw is None else str(raw),
            }
            return self._judge_entity(person, ha_value(raw, rule), rule.trigger_min, now, why)
        signals = self.signals.get(person, ())
        values = {person: person_value(self._state(person))}
        own = rule or DEFAULT_RULES
        for signal in signals:
            state = self._state(signal)
            if direction_hint(state):
                continue
            value = presence(state, self.ssids)
            obj = self.hass.states.get(signal)
            if (
                value is not True
                and obj is not None
                and is_direction(obj.state, obj.attributes)
                and not own.leaves(signal, direction=True)
            ):
                continue  # Richtungssensor: standardmäßig nur fürs Ankommen (ADR 0022)
            values[signal] = value
        combined = combine(list(values.values()))
        rules_set = person in self.proof.rules
        fixes = (
            person_fixes(
                self.hass,
                person,
                signals,
                self.proof.settings.accuracy,
                self.proof.settings.geofence,
            )
            if combined is False or (rules_set and False in values.values())
            else []
        )
        result = self.proof.judge_signals(
            person,
            [Signal(e, v, self._since(e)) for e, v in values.items()],
            fixes,
            now,
        )
        if result is True:
            return True, {"kind": "home", "by": [e for e, v in values.items() if v is True]}
        if result is False:
            kind = self.proof.kind(person)
            return False, {
                "kind": "away",
                "proof": kind[0] if kind else None,
                "at": kind[1] if kind else None,
            }
        if combined is False or (rules_set and False in values.values()):
            # Was fehlt? (ADR 0018: „Warum nicht scharf?“)
            settings = self.proof.settings
            return None, {
                "kind": "no_proof",
                "located": locatable(self.hass, person, signals, settings.geofence),
                "weak": person in settings.weak,
                "door_at": self.proof.last_door(),
                "left_at": self.proof.last_left(person),
                "window": settings.window,
                "weak_window": settings.weak_window,
            }
        return None, {"kind": "unclear", "by": [e for e, v in values.items() if v is None]}

    def _away_entities(self) -> dict[str, str]:
        """Eigene Auslöser für „alle weg“: Entität -> Zustand, der „alle weg“ heißt."""
        return {
            cfg.away_entity: cfg.away_entity_state
            for cfg in self.configs.values()
            if cfg.away_entity
        }

    def _judge_entity(
        self, key: str, value: bool | None, minimum: float, now: float, why: dict[str, Any]
    ) -> tuple[bool | None, dict[str, Any]]:
        """Eine Entität entscheidet (ADR 0022) – „weg“ erst nach der Mindestdauer."""
        result = self.proof.judge_trigger(key, value, now, minimum)
        if result is None and value is False:
            until = self.proof.waiting_until(key, minimum)
            why = {**why, "kind": "waiting", "until": until}
            if until is not None:
                self._recheck_at(until)
        return result, why

    def _away_entity_min(self, entity_id: str) -> int:
        """Mindestdauer des eigenen Auslösers (kürzeste, wenn mehrere Profile ihn nutzen)."""
        found = [c.away_entity_min for c in self.configs.values() if c.away_entity == entity_id]
        return min(found) if found else 0

    def unlocatable(self) -> list[str]:
        """Personen der Automatik ohne Ortung und ohne „Tür + Signal“ – nie weg (Hinweis).

        Ohne Ortung erkennbar sind auch „eines reicht“, „Home Assistant entscheidet“ und ein
        eigener Auslöser – wie im Check-up (0.75.1: vorher meldete die Übersicht diese Personen).
        """
        return [
            p
            for p in self._home
            if p not in self.proof.settings.weak
            and p not in self._away_entities()
            and self.proof.rules.get(p, DEFAULT_RULES).mode not in (MODE_ONE, MODE_HA)
            and self.proof.rules.get(p, DEFAULT_RULES).trigger is None
            and not locatable(self.hass, p, self.signals.get(p, ()), self.proof.settings.geofence)
        ]

    # --- Anwesenheit testen und anzeigen (ADR 0016) ---------------------------

    @property
    def presence_persons(self) -> list[str]:
        """Personen aus den Profil-Automatiken dieses Bereichs (ohne eigene Auslöser)."""
        return [p for p in self._home if p not in self._away_entities()]

    @callback
    def presence_simulated_changed(self, person: str, value: str) -> None:
        """Simulation hat sich geändert (nur Testmodus): neu bewerten."""
        if person not in self._home:
            return
        now = dt_util.utcnow().timestamp()
        if value in (SIM_REAL, SIM_HOME):
            self.proof.forget(person)  # simulierter Beleg zählt nicht weiter
        if value == SIM_APPROACHING:
            self.engine.note_approach(person, now)
        elif value != SIM_HOME:
            # Weg/Echt: eine (simulierte) Annäherung von vorhin gilt nicht mehr.
            # Bei „Zuhause“ bleibt sie, damit „Bei Rückkehr“ sie wie im Echtbetrieb sieht.
            self.engine.forget_approach(person)
        self._evaluate(now)
        if value in (SIM_AWAY, SIM_APPROACHING):
            # Im Test gilt eine simulierte Abwesenheit sofort als lang genug (5 Minuten)
            self.engine.away_since[person] = now - MIN_AWAY_FOR_PASSAGE

    @callback
    def skip_wait(self) -> list[str]:
        """„Bestätigungsfenster beenden“ (Testmodus): laufende Bestätigungsfenster jetzt beenden
        (seit 0.67, ADR 0022 – das Fenster verfällt, wenn noch nicht alle bestätigt weg sind)."""
        done = list(self._away_timers)
        for pid in done:
            cancel = self._away_timers.get(pid)
            if cancel is not None:
                cancel()
            self._away_elapsed(pid, dt_util.utcnow())
        return done

    def presence_report(self) -> dict[str, Any]:
        """Je Person Zustand und Grund, je Profil was „alle weg“ gerade macht."""
        now = dt_util.utcnow().timestamp()
        persons: dict[str, dict[str, Any]] = {}
        for person in self._home:
            value, reason = self._assess(person)
            approach = self.engine.approach_at.get(person)
            if value is True:
                approach = None  # zuhause angekommen: „nähert sich“ ist vorbei
            persons[person] = {
                "state": "home" if value is True else "away" if value is False else "unknown",
                "reason": reason,
                "simulated": self.runtime.presence_simulated(person),
                "approach_at": approach if approach and now - approach <= 3600 else None,
                "conflict": self._conflict_report(person, reason),
            }
        ctx = self.runtime.ctx
        armed = (
            ctx.profile.profile_id if ctx.profile and ctx.state is not AlarmState.DISARMED else None
        )
        profiles = []
        for pid in dict.fromkeys([*self.configs, *self.returns]):
            cfg = self.configs.get(pid)
            back = self.returns.get(pid)
            away = list(cfg.away_sources) if cfg else []
            if not away and back is None:
                continue
            waiting = [p for p in away if persons.get(p, {}).get("state") != "away"]
            profiles.append(
                {
                    "profile": pid,
                    "away_persons": bool(away),
                    "waiting": waiting,
                    "due": self.engine.away_due.get(pid),
                    "armed": armed == pid,
                    "auto": armed == pid and self.auto_armed_by == pid,
                    "other_armed": armed if armed not in (None, pid) else None,
                    "state": ctx.state.value if armed == pid else None,
                    "return": self.engine.return_report(pid, now, self._alarm()) if back else None,
                }
            )
        return {"persons": persons, "profiles": profiles}

    def _conflict_report(self, person: str, why: dict[str, Any]) -> dict[str, Any] | None:
        conflict = self.conflicts.shown(person)
        if conflict is None:
            return None
        return {
            "direction": conflict.direction,
            "since": conflict.since,
            "text": self.conflict_text(person, conflict.direction, why),
        }

    def _signal_value(self, entity_id: str, state: str | None) -> bool | None:
        if entity_id.startswith("person."):
            return person_value(state)
        return None if direction_hint(state) else presence(state, self.ssids)

    @callback
    def _on_person(self, event: Event[EventStateChangedData]) -> None:
        now = dt_util.utcnow().timestamp()
        # „Tür + Signal“: ein Signal wechselt von „da“ auf „weg“ (Nachtrag 0.61, ADR 0015)
        entity_id = event.data["entity_id"]
        old, new_state = event.data["old_state"], event.data["new_state"]
        if (
            old is not None
            and new_state is not None
            and self._signal_value(entity_id, old.state) is True
            and self._signal_value(entity_id, new_state.state) is False
        ):
            for owner in self._owners.get(entity_id, ()):
                self.proof.note_signal_left(owner, now, entity_id)
        elif (
            old is not None
            and new_state is not None
            and self._signal_value(entity_id, old.state) is False
            and self._signal_value(entity_id, new_state.state) is True
        ):
            for owner in self._owners.get(entity_id, ()):
                self.proof.note_signal_back(owner)
        # Annäherung (Richtung „nähert sich“) – verlängert die Eingangsverzögerung (ADR 0015)
        if new_state is not None and new_state.state in DIRECTION_APPROACH:
            for owner in self._owners.get(entity_id, ()):
                self.engine.note_approach(owner, now)
                self._note_noise(owner, now)
        self._evaluate(now)

    # --- Hinweis bei Widerspruch (ADR 0022) ---------------------------------------

    @callback
    def _check_conflicts(
        self,
        assessed: dict[str, tuple[bool | None, dict[str, Any]]],
        now: float,
        alarm: AlarmView,
    ) -> None:
        """Sagt Home Assistant etwas anderes als Hauswacht – und das zu lange? Dann melden."""
        options = self.runtime.options
        threshold = conflict_minutes(options) * 60
        disarmed = alarm.state is AlarmState.DISARMED
        # Die Folge hängt vom Profilzustand ab: „alle weg“ kann nur unscharf scharf schalten;
        # „Bei Rückkehr“ wirkt nur im aktiven Profil während Scharf-/Eingangsverzögerung.
        away_relevant = (
            {p for cfg in self.configs.values() if not cfg.away_entity for p in cfg.away_persons}
            if disarmed
            else set()
        )
        active_profile = alarm.profile_id
        return_relevant = {
            person
            for pid, back in self.returns.items()
            if pid == active_profile
            and back.mode != RETURN_OFF
            and alarm.state in (AlarmState.ARMED, AlarmState.PENDING)
            and (back.mode != RETURN_AUTO_ONLY or self.auto_armed_by == pid)
            for person in back.persons
        }
        relevant = away_relevant | return_relevant
        before = len(self.conflicts.history)
        for person, (judged, why) in assessed.items():
            rule = self.proof.rules.get(person, DEFAULT_RULES)
            if (
                not person.startswith("person.")
                or rule.mode == MODE_HA
                or self.runtime.presence_simulated(person) is not None
            ):
                self.conflicts.update(person, None, "", now, relevant=False)
                continue
            direction = direction_of(person_value(self._state(person)), judged, rule.mode)
            self.conflicts.update(
                person,
                direction,
                self._reason_kind(person, why),
                now,
                relevant=person in relevant,
            )
        for conflict in self.conflicts.due(threshold, now):
            self._report_conflict(conflict, assessed.get(conflict.person, (None, {}))[1])
        if len(self.conflicts.history) != before:
            self.runtime.save_soon()
        upcoming = self.conflicts.next_due(threshold)
        if upcoming is not None:
            self._recheck_at(upcoming)

    def _reason_kind(self, person: str, why: dict[str, Any]) -> str:
        kind = str(why.get("kind") or "")
        if kind == "no_proof" and frozen_locations(self.hass, person, self.signals.get(person, ())):
            return "frozen"
        return kind

    def conflict_text(self, person: str, direction: str, why: dict[str, Any]) -> str:
        """Ein Satz mit Grund und Tipp (für Nachricht und Anzeige), ohne Orte."""
        lang = self.runtime.lang
        name = display_name(self.hass, person)
        minutes = conflict_minutes(self.runtime.options)
        if direction == HW_AWAY:
            return tr(lang, "conflict_hw_away", name=name, minutes=minutes)
        kind = self._reason_kind(person, why)
        names = ", ".join(
            f"„{display_name(self.hass, e)}“ ({self._state(e) or tr(lang, 'entity_missing')})"
            for e in why.get("by") or []
        )
        reason = (
            tr(lang, f"conflict_reason_{kind}", names=names)
            if kind
            in (
                "home",
                "unclear",
                "no_proof",
                "frozen",
            )
            else tr(lang, "conflict_reason_other")
        )
        return tr(lang, "conflict_ha_away", name=name, minutes=minutes, reason=reason)

    @callback
    def _report_conflict(self, conflict: Conflict, why: dict[str, Any]) -> None:
        runtime = self.runtime
        text = self.conflict_text(conflict.person, conflict.direction, why)
        self._event(
            "PresenceConflict",
            "",
            person=conflict.person,
            direction=conflict.direction,
            reason=conflict.reason,
            minutes=conflict_minutes(runtime.options),
        )
        if conflict.direction == HW_AWAY or conflict_notify(runtime.options):
            runtime.notifier.notify(
                NotifyEvent.SYSTEM,
                tr(runtime.lang, "conflict_title"),
                text,
                values={"person": display_name(self.hass, conflict.person)},
                test_mode=runtime.ctx.test_mode,
            )

    def _first_left(self, person: str) -> float | None:
        """Erstes „weg“ der Person für das Bestätigungsfenster (Simulation: wann simuliert)."""
        if self.runtime.presence_simulated(person) is not None:
            kind = self.proof.kind(person)
            return kind[1] if kind else self.proof.first_left(person)
        return self.proof.first_left(person)

    @callback
    def _recheck_at(self, when: float) -> None:
        """Mindestdauer „weg“ (ADR 0022): zu diesem Zeitpunkt noch einmal bewerten."""
        if self._recheck is not None and self._recheck_due <= when:
            return
        if self._recheck is not None:
            self._recheck()
        delay = max(0.0, when - dt_util.utcnow().timestamp()) + 0.05
        self._recheck_due = when

        @callback
        def _fire(_now: datetime) -> None:
            self._recheck = None
            self._recheck_due = float("inf")
            # mindestens der geplante Zeitpunkt – auch wenn die Uhr (Tests) nicht mitläuft
            self._evaluate(max(dt_util.utcnow().timestamp(), when))

        self._recheck = async_call_later(self.hass, delay, _fire)

    @callback
    def _evaluate(self, now: float) -> None:
        """Anwesenheit neu bewerten: Rückkehr erkennen, „alle weg“ planen oder abbrechen."""
        assessed = {person: self._assess(person, now) for person in list(self._home)}
        current = {person: result for person, (result, _why) in assessed.items()}
        first = {person: self._first_left(person) for person in current}
        alarm = self._alarm()
        self._check_conflicts(assessed, now, alarm)
        self._run(self.engine.presence(current, now, alarm, first, self._away_closed()))
        self._memory_changed()
        shown = tuple(sorted(p for p in self.conflicts.active if self.conflicts.shown(p)))
        # Anzeige (Testkarte, Einstellungsseite) nur bei einer Änderung auffrischen
        signature = (tuple(sorted(current.items())), tuple(sorted(self.engine.away_due)), shown)
        if signature != self._shown:
            self._shown = signature
            if _LOGGER.isEnabledFor(logging.DEBUG):
                # Anwesenheit mit Grund (ADR 0020) – nur bei einer Änderung, nur Entitäts-IDs
                for person, (result, why) in sorted(assessed.items()):
                    _LOGGER.debug(
                        "Bereich %s: Anwesenheit %s = %s %s",
                        self.runtime.area_id,
                        person,
                        {True: "zuhause", False: "weg", None: "unklar"}[result],
                        # „by“ sind hier Entitäts-IDs der Signale, keine Namen
                        describe({**why, "signals": why.get("by")}),
                    )
                _LOGGER.debug(
                    "Bereich %s: „alle weg“ geplant für %s",
                    self.runtime.area_id,
                    sorted(self.engine.away_due) or "-",
                )
            self._refresh_display()

    def _refresh_display(self) -> None:
        """Testkarte und Einstellungsseite neu zeichnen lassen."""
        self.runtime._notify()
        # Die Testkarte liest den Stand am Hauptbereich – auch ihn auffrischen
        main = getattr(self.runtime, "main", self.runtime)
        if main is not self.runtime:
            main._notify()

    @callback
    def _run(self, actions: list[Action]) -> None:
        """Aktionen der Maschine der Reihe nach ausführen."""
        for action in actions:
            if action is not REFRESH:
                _LOGGER.debug("Bereich %s: Automatik %s", self.runtime.area_id, describe(action))
            if isinstance(action, Disarm):
                self.auto_disarm(
                    action.profile_id,
                    action.reason,
                    only_if_auto=action.only_if_auto,
                    allow_entry=action.allow_entry,
                )
            elif isinstance(action, Arm):
                self.auto_arm(action.profile_id, action.reason)
            elif isinstance(action, LetIn):
                self._let_in(action.person)
            elif isinstance(action, StartTimer):
                self._away_timers[action.profile_id] = async_call_later(
                    self.hass, action.seconds, partial(self._away_elapsed, action.profile_id)
                )
            elif isinstance(action, CancelTimer):
                cancel = self._away_timers.pop(action.profile_id, None)
                if cancel is not None:
                    cancel()
            elif isinstance(action, Note):
                self._event(action.kind, action.profile_id, **action.data)
                if action.kind == "AutoArmExpired":
                    self._notify_expired(action.profile_id, action.data.get("minutes"))
            elif action is REFRESH:
                self._refresh_display()

    @callback
    def _notify_expired(self, profile_id: str, minutes: Any) -> None:
        """Bestätigungsfenster verfallen (ADR 0022): alle weg, aber nicht rechtzeitig bestätigt."""
        runtime = self.runtime
        name = runtime.profile_name(profile_id)
        runtime.notifier.notify(
            NotifyEvent.AUTOMATION,
            tr(runtime.lang, "window_expired_title"),
            tr(runtime.lang, "window_expired", profile=name, minutes=minutes),
            values={"profil": name},
            test_mode=runtime.ctx.test_mode,
        )

    @callback
    def _away_elapsed(self, profile_id: str, _now: datetime) -> None:
        self._away_timers.pop(profile_id, None)
        # Erst neu bewerten (z. B. endet die Mindestdauer genau jetzt) – dann erst verfallen lassen
        due = self.engine.away_due.get(profile_id)
        self._evaluate(max(dt_util.utcnow().timestamp(), due or 0.0))
        if profile_id not in self.engine.away_due:
            return  # inzwischen entschieden (scharf) oder abgebrochen
        cancel = self._away_timers.pop(profile_id, None)
        if cancel is not None:
            cancel()
        cfg = self.configs.get(profile_id)
        values = [self.person_home(p) for p in cfg.away_sources] if cfg is not None else []
        self._run(self.engine.away_elapsed(profile_id, values))

    # --- Annäherung verlängert die Eingangsverzögerung (ADR 0015) -----------------

    def entry_extension(self, profile_id: str | None, now: float) -> tuple[int, list[str]]:
        """Eingangsverzögerung nach Annäherung (Sekunden) und wer sich genähert hat – nur wer
        jetzt nah genug ist (ADR 0028)."""
        back = self.engine.returns.get(profile_id or "")
        persons = back.persons if back is not None else ()
        return self.engine.entry_extension(
            profile_id, now, {p: self.person_distance(p) for p in persons}
        )

    def person_distance(self, person: str) -> float | None:
        """Entfernung von zuhause in Metern (ADR 0028), ``None`` wenn unbekannt."""
        return approach_distance(
            self.hass, person, self.signals.get(person, ()), manual_sensors(self.runtime.options)
        )

    def approach_noise(self) -> dict[str, int]:
        """Wie oft „nähert sich“ in 24 h, während die Person weit weg war (Check-up)."""
        now = dt_util.utcnow().timestamp()
        return {p: len(times) for p, times in self._approach_noise.items() if noisy(times, now)}

    def _note_noise(self, person: str, now: float) -> None:
        """„Nähert sich“, aber weiter weg als jede Höchstentfernung: zählt fürs Flattern."""
        limits = [b.approach_max for b in self.engine.returns.values() if person in b.persons]
        far = max(limits, default=DEFAULT_APPROACH_MAX)
        dist = self.person_distance(person)
        if dist is None or dist <= far:
            return
        times = [t for t in self._approach_noise.get(person, []) if now - t <= NOISE_WINDOW]
        self._approach_noise[person] = [*times, now]

    # --- Türbeleg -------------------------------------------------------------

    @callback
    def _on_door(self, event: Event[EventStateChangedData]) -> None:
        old = event.data["old_state"]
        new = event.data["new_state"]
        if new is None or new.state != "on" or (old is not None and old.state != "off"):
            return
        self.door_seen(event.data["entity_id"])

    @callback
    def door_seen(self, entity_id: str) -> None:
        """Eine Eingangstür ging auf – echt oder im Testmodus simuliert (ADR 0016)."""
        if entity_id not in self._doors:
            return
        now = dt_util.utcnow().timestamp()
        self.proof.note_door(now)  # Beleg für „weg“
        self._refresh_presence(now)  # Ortung auffrischen (ADR 0027)
        # Erst die Alarmanlage reagieren lassen (Eingangsverzögerung oder Sofortalarm),
        # dann prüfen – so zählt eine Tür, die sofort Alarm auslöst, nie als Beleg.
        self.hass.loop.call_soon(self._door_opened, entity_id)

    @callback
    def _refresh_presence(self, now: float) -> None:
        """Tür auf: Ortung, WLAN und Ping der beobachteten Personen frisch abfragen (ADR 0027)."""
        if not refresh_enabled(self.runtime.options):
            return
        persons = set(self.engine.home)
        for back in self.returns.values():
            persons.update(back.persons)
        persons_due = due(sorted(persons), self._refreshed, now)
        if not persons_due:
            return
        entity_ids: list[str] = []
        for person in persons_due:
            self._refreshed[person] = now
            state = self.hass.states.get(person)
            trackers = state.attributes.get("device_trackers", []) if state is not None else []
            rule = self.proof.rules.get(person)
            entity_ids += person_entities(
                [t for t in trackers if isinstance(t, str)],
                rule.trigger if rule is not None else None,
                self.signals.get(person, ()),
            )
        work = refresh_plan(refresh_sources(self.hass, entity_ids))
        if work:
            self.runtime.entry.async_create_background_task(
                self.hass, refresh_run(self.hass, work), "hauswacht_presence_refresh"
            )

    @callback
    def _door_opened(self, entity_id: str) -> None:
        now = dt_util.utcnow().timestamp()
        self._run(self.engine.door_opened(entity_id, now, self._alarm()))

    @callback
    def _let_in(self, person: str) -> None:
        """„Bei Rückkehr: Reinlassen“ – Handy und Tür passen zusammen (Durchgang, ADR 0013)."""
        state = self.hass.states.get(person)
        name = state.name if state is not None else person
        by = tr(self.runtime.lang, "passage_by_phone", who=name)
        try:
            self.runtime.passage(by, by_return=True)
        except HomeAssistantError as err:
            _LOGGER.warning("Handy-Reinlassen nicht möglich: %s", err)

    # --- Aktionen -------------------------------------------------------------

    @callback
    def auto_arm(self, profile_id: str, reason: str) -> None:
        runtime = self.runtime
        name = runtime.profile_name(profile_id)
        refused = arm_allowed(runtime.ctx.state, runtime.guest_active)
        if refused == "not_disarmed":
            # Nie über ein anderes (oder dasselbe) scharfe Profil hinweg umschalten
            self._event("AutoArmSkipped", profile_id, reason=reason)
            return
        if refused == "guest_mode":
            # Gastmodus: Gäste sind im Haus, aber nicht geortet -> nicht automatisch scharf
            self._event("AutoArmSkipped", profile_id, reason=reason, guest_mode=True)
            runtime.notifier.notify(
                NotifyEvent.AUTOMATION,
                tr(runtime.lang, "guest_title"),
                tr(runtime.lang, "guest_skipped", profile=name),
                values={"profil": name, "grund": reason},
                test_mode=runtime.ctx.test_mode,
            )
            return
        try:
            # Die Nachricht "automatisch scharf" verschickt die Runtime – als eine Nachricht
            # zusammen mit "Scharf geschaltet" (und den Lücken), nicht als zweite
            runtime.auto_arm(profile_id, self._reason(reason))
        except HomeAssistantError as err:
            details = str(err) or type(err).__name__
            _LOGGER.warning("Automatisches Scharfschalten von %s fehlgeschlagen: %s", name, details)
            # Die Nachricht "nicht scharf geschaltet" (mit Knöpfen) verschickt runtime.arm()
            self._event("AutoArmFailed", profile_id, reason=reason, details=details)
            return
        self.auto_armed_by = profile_id
        self._event("AutoArmed", profile_id, reason=reason)

    @callback
    def auto_disarm(
        self,
        profile_id: str,
        reason: str,
        *,
        only_if_auto: bool = False,
        allow_entry: bool = False,
    ) -> None:
        runtime = self.runtime
        alarm = self._alarm()
        if alarm.profile_id != profile_id:
            return
        # Ein laufender Alarm wird nie automatisch beendet. Die Eingangsverzögerung nur mit
        # Türbeleg (Rückkehr und Tür) – sonst auch sie nicht.
        if not disarm_allowed(alarm, profile_id, allow_entry=allow_entry):
            self._event("AutoDisarmSkipped", profile_id, reason=reason)
            return
        if only_if_auto and self.auto_armed_by != profile_id:
            return
        # Endet ein Profil von selbst (Uhrzeit, Zeitplan), darf „alle weg“ eines anderen Profils
        # neu entscheiden (ADR 0022, Nachtrag 0.68). Unscharf von Hand bleibt unscharf.
        released = (
            self.engine.release_blocked() if reason in (REASON_TIME, REASON_SCHEDULE) else set()
        )
        runtime.auto_disarm(profile_id, self._reason(reason))
        self._event("AutoDisarmed", profile_id, reason=reason)
        if released:
            self.hass.loop.call_soon(self._recheck_released, released)

    @callback
    def _recheck_released(self, released: set[str]) -> None:
        """Nach dem automatischen Ende eines Profils: „alle weg“ der wartenden Profile prüfen."""
        for pid in sorted(released):
            self._event("AutoArmRecheck", pid)
        self._evaluate(dt_util.utcnow().timestamp())

    def _reason(self, reason: str) -> str:
        """Grund für den Nachrichtentext in der Sprache von Home Assistant."""
        key = {
            REASON_TIME: "reason_time",
            REASON_AWAY: "reason_away",
            REASON_ARRIVAL: "reason_arrival",
            REASON_ARRIVAL_DOOR: "reason_arrival_door",
            REASON_RESTART: "reason_restart",
            REASON_SCHEDULE: "reason_schedule",
        }
        return tr(self.runtime.lang, key[reason]) if reason in key else reason

    @callback
    def _event(self, kind: str, profile_id: str, **data: Any) -> None:
        if kind in DECISION_KINDS:
            self.decisions.appendleft(
                {
                    "at": round(dt_util.utcnow().timestamp(), 1),
                    "type": kind,
                    "profile": profile_id,
                    "test": self.runtime.ctx.test_mode,
                    **{k: v for k, v in data.items() if k in DECISION_FIELDS},
                }
            )
            self.runtime.save_soon()  # übersteht einen Neustart (0.70.1)
        _LOGGER.debug(
            "Bereich %s: %s (Profil %s) %s", self.runtime.area_id, kind, profile_id, describe(data)
        )
        self.runtime.fire_event({"type": kind, "profile_id": profile_id, **data})
