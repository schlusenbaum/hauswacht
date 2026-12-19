"""Heimkehr-Beobachtung: zeichnet Türöffnungen und Ankünfte auf – und SCHALTET NICHTS.

Dieses Modul darf keine Dienste aufrufen und die Zustandsmaschine nicht berühren (statischer
Test). Es liest nur Zustände, speichert Zeitpunkte und erstellt auf Wunsch einen Bericht.
Die Auswertung selbst steckt in core/homecoming.py.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    EventStateChangedData,
    EventStateReportedData,
    HomeAssistant,
    callback,
)
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_state_report_event,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    OPT_HOMECOMING_PERSONS,
    OPT_HOMECOMING_SIGNALS,
    OPT_HOMECOMING_SSIDS,
)
from .core.automation import parse_automation
from .core.away_proof import AwayTracker, parse_proof_settings
from .core.departure import (
    Departure,
    DepartureVerdict,
    advice_text,
    departure_csv_rows,
    departure_lines,
    departure_stats,
    judge_departures,
    wait_advice,
)
from .core.exit_check import (
    CHECK_WINDOW,
    exit_check_lines,
    exit_check_stats,
    exit_check_text,
    note_life_sign,
    parse_checks,
)
from .core.homecoming import (
    APPROACH_WINDOW,
    DIRECTION_AWAY,
    DIRECTION_HOME,
    DIRECTION_NEUTRAL,
    EARLIEST,
    Arrival,
    DoorOpening,
    EntryTiming,
    PresenceState,
    SourceStats,
    csv_rows,
    describe,
    direction_hint,
    door_proof_advice,
    door_proof_lines,
    doors_without_arrival,
    entry_stats,
    evaluate,
    judge,
    measure_days,
    measuring,
    presence,
    prune,
    report_markdown,
    to_csv,
    track,
)
from .core.profiles import profile_ids
from .core.returning import parse_return
from .core.texts import DE, lang_of, tr
from .names import display_name, plain_name
from .presence_proof import person_fixes

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
# Ab 0.69 (ADR 0025): Personen ergeben sich aus den Einstellungen – einmal sauber neu anfangen
MEASURE_FORMAT = 2
NOTIFICATION_REPORT = "hauswacht_homecoming_report"
RECENT = 10


def measured_persons(options: Mapping[str, Any]) -> tuple[str, ...]:
    """Personen der Anwesenheit und der Automatik („alle weg“, „Bei Rückkehr“)."""
    found = [p for p in options.get(OPT_HOMECOMING_PERSONS, []) if isinstance(p, str)]
    for pid in profile_ids(options):
        found.extend(parse_automation(options, pid).away_persons)
        found.extend(parse_return(options, pid).persons)
    return tuple(dict.fromkeys(p for p in found if p.startswith("person.")))


class HomecomingObserver:
    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        options: dict[str, Any],
        doors: Callable[[], frozenset[str]],
        on_change: Callable[[], None],
    ) -> None:
        self.hass = hass
        # „Messwerte sammeln“ (ADR 0025): gemessen wird für die Personen der Anwesenheit und der
        # Automatik – keine eigene Liste mehr
        self.enabled = measuring(options)
        self.max_age = measure_days(options) * 86400.0
        self.persons: tuple[str, ...] = measured_persons(options)
        raw_signals = options.get(OPT_HOMECOMING_SIGNALS, {})
        self.signals: dict[str, tuple[str, ...]] = {
            str(person): tuple(e for e in entities if isinstance(e, str))
            for person, entities in (raw_signals.items() if isinstance(raw_signals, dict) else [])
            if isinstance(entities, list)
        }
        self.ssids: frozenset[str] = frozenset(
            s.strip() for s in options.get(OPT_HOMECOMING_SSIDS, []) if isinstance(s, str) and s
        )
        self._door_provider = doors
        self._on_change = on_change
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}.homecoming"
        )
        self.doors: list[dict[str, Any]] = []
        self.arrivals: list[dict[str, Any]] = []
        self.departures: list[dict[str, Any]] = []
        # Ausgangserkennung vorbereiten: Lebenszeichen rund um jede Türöffnung (0.63.1)
        self.exit_checks: list[dict[str, Any]] = []
        # Auswertung nur einmal je Änderung berechnen (Attribute, Messungen, Bericht)
        self._rev = 0
        self._cache: dict[str, tuple[Any, Any]] = {}
        self.since: float | None = None
        self.departure_since: float | None = None  # Beginn der Messung "Weggehen"
        self.doors_since: float | None = None  # seit wann Türöffnungen bekannt sind
        self.entries: list[dict[str, Any]] = []
        self._entry_open: dict[str, Any] | None = None
        # Kombination fürs Weggehen: nur echte Anwesenheits-Signale, ohne Richtung (ADR 0014)
        self._present: dict[str, bool | None] = {}
        # „weg“ nur mit Beleg – wie die Automatik (ADR 0015)
        self.proof = AwayTracker(parse_proof_settings(options))
        self._absent_since: dict[str, float] = {}  # Person: seit wann "alle Signale" weg
        self._direction_state: dict[str, str | None] = {}  # Richtung: aktueller Wert
        self._directions: set[str] = set()
        self._door_entities: frozenset[str] = frozenset()
        self._owners: dict[str, tuple[str, ...]] = {}  # Quelle -> Personen
        self._presence: dict[str, PresenceState] = {}
        self._unsub: CALLBACK_TYPE | None = None
        self._unsub_report: CALLBACK_TYPE | None = None

    # --- Lebenszyklus --------------------------------------------------------

    async def async_start(self) -> None:
        if not self.enabled:
            # Ausgeschaltet: keine Messwerte behalten (ADR 0025)
            await self._store.async_remove()
            return
        stored = await self._store.async_load() or {}
        if stored and stored.get("format") != MEASURE_FORMAT:
            stored = {}  # sauberer Neuanfang mit 0.69
        self.doors = list(stored.get("doors", []))
        self.arrivals = list(stored.get("arrivals", []))
        self.departures = list(stored.get("departures", []))
        self.exit_checks = list(stored.get("exit_checks", []))
        self.entries = list(stored.get("entries", []))
        self.since = stored.get("since")
        self.departure_since = stored.get("departure_since")
        self.doors_since = stored.get("doors_since", self.since)
        if not self.enabled:
            return
        now = dt_util.utcnow().timestamp()
        if self.since is None:
            self.since = now
        if self.doors_since is None:
            self.doors_since = self.since
        if self.departure_since is None:
            # Weggehen wird erst seit 0.60 gemessen – ältere Beobachtungstage zählen nicht
            self.departure_since = now
            self._store.async_delay_save(self._data, 10)
        self.refresh()

    @callback
    def async_stop(self) -> None:
        if self._unsub is not None:
            self._unsub()
            self._unsub = None
        if self._unsub_report is not None:
            self._unsub_report()
            self._unsub_report = None

    @callback
    def refresh(self) -> None:
        """Türen und Ortungsquellen neu ermitteln und abonnieren."""
        if not self.enabled:
            return
        owners: dict[str, list[str]] = {}
        for person in self.persons:
            owners.setdefault(person, []).append(person)
            state = self.hass.states.get(person)
            trackers = state.attributes.get("device_trackers", []) if state else []
            for tracker in trackers if isinstance(trackers, list) else []:
                if isinstance(tracker, str):
                    owners.setdefault(tracker, []).append(person)
            for signal in self.signals.get(person, ()):
                owners.setdefault(signal, []).append(person)
        new_owners = {k: tuple(v) for k, v in owners.items()}
        doors = self._door_provider()
        if new_owners == self._owners and doors == self._door_entities and self._unsub:
            return
        self._owners = new_owners
        self._door_entities = doors
        for source in self._owners:
            if source not in self._presence:
                self._presence[source] = self._initial_presence(source)
        for person in self.persons:
            if person not in self._present:
                self._present[person] = self._person_present(person)
                if self._present[person] is False:
                    self._absent_since[person] = self._initial_absent(person)
        self.async_stop()
        wanted = sorted(set(self._owners) | doors)
        if wanted:
            self._unsub = async_track_state_change_event(self.hass, wanted, self._on_state)
        # Gleichbleibendes „zuhause“ (z. B. Ping bei jeder Abfrage) ist auch ein Lebenszeichen
        signals = sorted(s for s in self._owners if not s.startswith("person."))
        if signals:
            self._unsub_report = async_track_state_report_event(self.hass, signals, self._on_report)

    def _initial_presence(self, source: str) -> PresenceState:
        state = self.hass.states.get(source)
        if state is None:
            return PresenceState()
        self._note_direction(source, state.state)
        if source in self._directions:
            self._direction_state[source] = state.state
        initial, _ = track(PresenceState(), state.state, state.last_changed.timestamp(), self.ssids)
        return initial

    def _note_direction(self, source: str, state: str | None) -> None:
        """Richtungs-Sensoren (Nähe) bekommen ein größeres Zeitfenster."""
        if state in DIRECTION_HOME | DIRECTION_AWAY | DIRECTION_NEUTRAL:
            self._directions.add(source)

    def _initial_absent(self, person: str) -> float:
        """Beim Start schon weg: "weg seit" = spätester Abschied der Quellen (ohne Richtung)."""
        since = [
            state.away_since
            for source in self._person_sources(person)
            if source not in self._directions
            and (state := self._presence.get(source)) is not None
            and state.away_since
        ]
        return max(since) if since else dt_util.utcnow().timestamp()

    def _person_sources(self, person: str) -> list[str]:
        return [s for s, persons in self._owners.items() if person in persons]

    def _person_present(self, person: str) -> bool | None:
        """Kombination "alle Signale" – zählt wie die Profil-Automatik.

        Richtung (Nähe, Places) nur mit "angekommen" (zuhause) oder "entfernt sich" (weg);
        "nähert sich" und "steht" werden übergangen (``direction_hint``), genau wie in der
        Automatik. Zuhause, sobald ein Signal zuhause meldet; weg, sobald mindestens eines "weg"
        meldet und keines "zuhause" (schweigende Signale zählen als weg).
        „Weg“ zählt nur mit Beleg (Tür und Ortung außerhalb oder frische, genaue Ortung außerhalb,
        ADR 0015) – sonst unbekannt, wie in der Automatik.

        Daraus entstehen Weggehen, Rückkehr und das "frühestes Signal" der Heimkehr – so misst
        die Beobachtung genau das, worauf "Unscharf mit Türbeleg" und der Durchgang reagieren.
        """
        values: list[bool | None] = []
        sources = self._person_sources(person)
        for source in sources:
            if source in self._directions:
                raw = self._direction_state.get(source)
                if not direction_hint(raw):
                    values.append(presence(raw, self.ssids))
            else:
                values.append(self._presence.get(source, PresenceState()).home)
        raw: bool | None = None
        if any(v is True for v in values):
            raw = True
        elif any(v is False for v in values):
            raw = False
        signals = tuple(s for s in sources if s != person)
        fixes = (
            person_fixes(
                self.hass,
                person,
                signals,
                self.proof.settings.accuracy,
                self.proof.settings.geofence,
            )
            if raw is False
            else []
        )
        return self.proof.judge(person, raw, fixes, dt_util.utcnow().timestamp())

    def _track_leaving(self, person: str, now: float) -> bool:
        """Weggehen und Rückkehr der Kombination "alle Signale" mitschreiben."""
        before = self._present.get(person)
        present = self._person_present(person)
        if present is None or present == before:
            return False
        self._present[person] = present
        source = person + EARLIEST
        if before is True and present is False:
            self.departures.append({"at": now, "person": person, "source": source})
            self._absent_since[person] = now
            return True
        changed = False
        if present is True:
            for record in reversed(self.departures):
                if record["source"] == source:
                    if record.get("back") is None:
                        record["back"] = now
                        changed = True
                    break
            left = self._absent_since.pop(person, None)
            if before is False and left is not None:
                self.arrivals.append(
                    {
                        "at": now,
                        "person": person,
                        "source": source,
                        "away": now - left,
                    }
                )
                changed = True
        return changed

    # --- Aufzeichnung --------------------------------------------------------

    @callback
    def _on_state(self, event: Event[EventStateChangedData]) -> None:
        entity_id = event.data["entity_id"]
        old = event.data["old_state"]
        new = event.data["new_state"]
        now = dt_util.utcnow().timestamp()
        changed = False
        opened = new is not None and new.state == "on" and (old is None or old.state == "off")
        if entity_id in self._door_entities and opened:
            self.doors.append({"at": now, "sensor": entity_id})
            self.proof.note_door(now)
            self.exit_checks.append(self._exit_snapshot(entity_id, now))
            changed = True
        if new is not None and entity_id in self._owners and not opened:
            changed = self._life_sign(entity_id, new.state, now) or changed
        if entity_id in self._owners and new is not None:
            trackers_changed = (
                old is not None
                and entity_id.startswith("person.")
                and old.attributes.get("device_trackers") != new.attributes.get("device_trackers")
            )
            if trackers_changed:
                self.hass.loop.call_soon(self.refresh)
            self._note_direction(entity_id, new.state)
            prev = self._presence.get(entity_id, PresenceState())
            state, away = track(prev, new.state, now, self.ssids)
            self._presence[entity_id] = state
            if entity_id in self._directions:
                self._direction_state[entity_id] = new.state
            if away is not None:
                for person in self._owners[entity_id]:
                    self.arrivals.append(
                        {"at": now, "person": person, "source": entity_id, "away": away}
                    )
                changed = True
            if prev.home is True and state.home is False:
                for person in self._owners[entity_id]:
                    self.departures.append({"at": now, "person": person, "source": entity_id})
                    self.proof.note_signal_left(person, now)  # „Tür + Signal“ (unsicher)
                changed = True
            for person in self._owners[entity_id]:
                changed = self._track_leaving(person, now) or changed
        if changed:
            self.doors = prune(self.doors, now, self.max_age)
            self.arrivals = prune(self.arrivals, now, self.max_age)
            self.departures = prune(self.departures, now, self.max_age)
            self.exit_checks = prune(self.exit_checks, now, self.max_age)
            self._store.async_delay_save(self._data, 10)
            self._rev += 1
            self._on_change()

    # --- Ausgangserkennung vorbereiten (ADR 0014, 0.63.1) ---------------------

    def _life_sources(self, person: str) -> list[str]:
        """Signale, deren „zuhause“ ein Lebenszeichen ist – ohne Person und Richtung."""
        return [
            s for s in self._person_sources(person) if s != person and s not in self._directions
        ]

    def _exit_snapshot(self, door: str, now: float) -> dict[str, Any]:
        """Beim Öffnen: Wie alt ist das letzte Lebenszeichen jeder Person?"""
        persons: dict[str, dict[str, float | None]] = {}
        for person in self.persons:
            ages = [
                now - state.last_reported.timestamp()
                for source in self._life_sources(person)
                if (state := self.hass.states.get(source)) is not None
                and presence(state.state, self.ssids) is True
            ]
            persons[person] = {
                "age": round(max(0.0, min(ages)), 1) if ages else None,
                "confirm": None,
                "last": None,
            }
        return {"at": now, "sensor": door, "persons": persons}

    def _life_sign(self, entity_id: str, state: str, now: float) -> bool:
        """Ein Signal meldet „zuhause“: als Lebenszeichen nach offenen Türöffnungen eintragen.

        True nur beim ERSTEN Lebenszeichen je Türöffnung und Person – spätere verschieben nur
        „zuletzt“ und lösen keine Aktualisierung der Anzeige aus.
        """
        if entity_id.startswith("person.") or entity_id in self._directions:
            return False
        if presence(state, self.ssids) is not True:
            return False
        first = False
        dirty = False
        for record in reversed(self.exit_checks):
            if now - float(record["at"]) > CHECK_WINDOW:
                break
            for person in self._owners.get(entity_id, ()):
                entry = record.get("persons", {}).get(person)
                if entry is None:
                    continue
                was = entry.get("confirm")
                if note_life_sign(record, person, now):
                    dirty = True
                    first = first or was is None
        if dirty and not first:
            self._store.async_delay_save(self._data, 30)
        return first

    @callback
    def _on_report(self, event: Event[EventStateReportedData]) -> None:
        """Gleicher Zustand erneut gemeldet (z. B. Ping antwortet weiter)."""
        new = event.data["new_state"]
        if new is None:
            return
        now = dt_util.utcnow().timestamp()
        if self._life_sign(event.data["entity_id"], new.state, now):
            self._store.async_delay_save(self._data, 10)
            self._rev += 1
            self._on_change()

    def exit_stats(self) -> dict[str, dict[str, Any]]:
        """Kennzahlen für die Ausgangserkennung je Person (nur abgeschlossene Messungen)."""
        now = dt_util.utcnow().timestamp()
        key = (self._rev, self.departure_since, int(now // 60))

        def compute() -> dict[str, dict[str, Any]]:
            return exit_check_stats(parse_checks(self.exit_checks), self.departure_verdicts(), now)

        return self._cached("exit", key, compute)  # type: ignore[no-any-return]

    @callback
    def reset(self, part: str = "all") -> None:
        """Messungen löschen und neu beginnen (Einstellungsseite).

        ``part``: ``all`` (alles), ``departure`` (nur Weggehen) oder ``arrival`` (nur Heimkommen:
        die Heimkehr-Auswertung beginnt neu; die Heimkehrten bleiben intern gespeichert, weil das
        Weggehen mit ihnen erkennt, wann jemand zurück war). Der aktuelle Anwesenheitsstand
        bleibt erhalten, damit das nächste Kommen und Gehen sofort wieder zählt.
        """
        now = dt_util.utcnow().timestamp()
        if part == "arrival":
            self.since = now
        if part in ("departure", "all"):
            self.departures = []
            self.exit_checks = []
            self.departure_since = now
        if part == "all":
            self.doors_since = now
            self.doors = []
            self.arrivals = []
            self.entries = []
            self._entry_open = None
            self.since = now
        self._store.async_delay_save(self._data, 1)
        self._rev += 1
        self._on_change()

    # --- Einzelne Messwerte nicht mitzählen (0.67) --------------------------------

    def samples(self, limit: int = 50) -> dict[str, Any]:
        """Einzelwerte zum Prüfen: Heimkehrten (Tür → erstes Signal) je Person und Eingänge.

        ``id`` ist ``<Art>|<Zeit>|<Person oder Tür>``; ``ignored`` heißt „zählt nicht mit“.
        """
        start = float(self.since or 0.0)
        flagged = {
            (float(a["at"]), str(a["source"])): bool(a.get("ignored"))
            for a in self.arrivals
            if float(a["at"]) >= start
        }
        arrivals = [
            Arrival(float(a["at"]), str(a["person"]), str(a["source"]), float(a["away"]))
            for a in self.arrivals
            if float(a["at"]) >= start and str(a["source"]).endswith(EARLIEST)
        ]
        _arr, doors = self._parsed()
        persons: dict[str, list[dict[str, Any]]] = {}
        for verdict in judge(
            arrivals, doors, windows=self._windows(arrivals), leaving=self._leaving()
        ):
            arrival = verdict.arrival
            persons.setdefault(arrival.person, []).append(
                {
                    "id": f"arrival|{arrival.at}|{arrival.source}",
                    "at": arrival.at,
                    "delay": None if verdict.delay is None else round(verdict.delay),
                    "ignored": flagged.get((arrival.at, arrival.source), False),
                }
            )
        entries = [
            {
                "id": f"entry|{float(e['at'])}|{e['door']}",
                "at": float(e["at"]),
                "door": str(e["door"]),
                "seconds": float(e["seconds"]),
                "in_time": bool(e["in_time"]),
                "ignored": bool(e.get("ignored")),
            }
            for e in self.entries
        ]
        return {
            "arrivals": {p: items[-limit:] for p, items in persons.items()},
            "entries": entries[-limit:],
        }

    def set_ignored(self, sample_id: str, ignored: bool) -> bool:
        """Einen Einzelwert (nicht) mitzählen. ``False``, wenn es ihn nicht gibt."""
        kind, _, rest = sample_id.partition("|")
        at_text, _, key = rest.partition("|")
        try:
            at = float(at_text)
        except ValueError:
            return False
        items = self.arrivals if kind == "arrival" else self.entries if kind == "entry" else None
        field = "source" if kind == "arrival" else "door"
        if items is None:
            return False
        for item in items:
            if float(item["at"]) == at and str(item[field]) == key:
                if ignored:
                    item["ignored"] = True
                else:
                    item.pop("ignored", None)
                self._store.async_delay_save(self._data, 1)
                self._rev += 1
                self._on_change()
                return True
        return False

    def _data(self) -> dict[str, Any]:
        return {
            "format": MEASURE_FORMAT,
            "doors": self.doors,
            "arrivals": self.arrivals,
            "departures": self.departures,
            "exit_checks": self.exit_checks,
            "since": self.since,
            "departure_since": self.departure_since,
            "doors_since": self.doors_since,
            "entries": self.entries,
        }

    # --- Eingangsverzögerung: Tür auf bis unscharf ----------------------------

    @callback
    def entry_started(self, door: str | None, delay: int) -> None:
        """Eingangsverzögerung läuft (von der Laufzeit gemeldet)."""
        if not self.enabled:
            return
        self._entry_open = {
            "at": dt_util.utcnow().timestamp(),
            "door": door or "?",
            "delay": int(delay),
        }

    @callback
    def entry_finished(self, *, in_time: bool, passage: bool = False) -> None:
        """Eingangsverzögerung beendet: unscharf (rechtzeitig), Alarm (zu spät) oder per
        Durchgang reingelassen (bleibt scharf; zählt in der Auswertung nicht mit)."""
        started, self._entry_open = self._entry_open, None
        if started is None or not self.enabled:
            return
        now = dt_util.utcnow().timestamp()
        self.entries.append(
            {
                **started,
                "seconds": round(now - float(started["at"]), 1),
                "in_time": in_time,
                "passage": passage,
            }
        )
        self.entries = prune(self.entries, now, self.max_age)
        self._store.async_delay_save(self._data, 10)
        self._rev += 1
        self._on_change()

    def entry_timings(self) -> list[EntryTiming]:
        return [
            EntryTiming(
                at=float(e["at"]),
                door=str(e["door"]),
                seconds=float(e["seconds"]),
                in_time=bool(e["in_time"]),
                delay=int(e.get("delay", 0)),
                passage=bool(e.get("passage", False)),
            )
            for e in self.entries
            if not e.get("ignored")  # „nicht mitzählen“ (0.67)
        ]

    # --- Auswertung ----------------------------------------------------------

    def _parsed(self, *, everything: bool = False) -> tuple[list[Arrival], list[DoorOpening]]:
        """Heimkehrten und Türöffnungen.

        Für die Heimkehr-Auswertung nur ab ``since`` (nach "Heimkommen zurücksetzen" bleiben
        ältere Heimkehrten gespeichert, weil das Weggehen mit ihnen die Rückkehr erkennt).
        ``everything``: alles Gespeicherte (für die Messung "Weggehen").

        Zwischengespeichert bis zur nächsten Änderung: Der Heimkehr-Sensor fragt das bei jeder
        Aktualisierung mehrfach ab (0.75: sonst über eine halbe Sekunde auf dem Raspberry Pi).
        """
        key = (self._rev, self.since)
        return self._cached(  # type: ignore[no-any-return]
            "parsed_all" if everything else "parsed", key, lambda: self._parse(everything)
        )

    def _parse(self, everything: bool) -> tuple[list[Arrival], list[DoorOpening]]:
        start = 0.0 if everything or self.since is None else float(self.since)
        arrivals = [
            Arrival(
                at=float(a["at"]),
                person=str(a["person"]),
                source=str(a["source"]),
                away_seconds=float(a["away"]),
            )
            for a in self.arrivals
            if float(a["at"]) >= start and (everything or not a.get("ignored"))
        ]
        doors = [
            DoorOpening(at=float(d["at"]), sensor=str(d["sensor"]))
            for d in self.doors
            if float(d["at"]) >= start
        ]
        return arrivals, doors

    def _departure_names(self, names: dict[str, str]) -> dict[str, str]:
        """Beim Weggehen heißt die Kombination "alle Signale" statt "frühestes Signal"."""
        result = dict(names)
        for person in self.persons:
            result[person + EARLIEST] = tr(
                self.lang, "dep_all", person=plain_name(self.hass, person)
            )
        return result

    def _cached(self, name: str, key: Any, compute: Callable[[], Any]) -> Any:
        hit = self._cache.get(name)
        if hit is not None and hit[0] == key:
            return hit[1]
        value = compute()
        self._cache[name] = (key, value)
        return value

    def departure_verdicts(self) -> list[DepartureVerdict]:
        # Offene Pausen zählen bis "jetzt" – deshalb höchstens eine Minute alt
        now = int(dt_util.utcnow().timestamp() // 60)
        key = (self._rev, self.since, self.departure_since, self.doors_since, now)
        return self._cached("departures", key, self._departure_verdicts)  # type: ignore[no-any-return]

    def _departure_verdicts(self) -> list[DepartureVerdict]:
        arrivals, doors = self._parsed(everything=True)
        departures = [
            Departure(
                at=float(d["at"]),
                person=str(d["person"]),
                source=str(d["source"]),
                back=float(d["back"]) if d.get("back") is not None else None,
            )
            for d in self.departures
        ]
        return judge_departures(
            departures, arrivals, doors, dt_util.utcnow().timestamp(), self.doors_since
        )

    def _leaving(self) -> dict[float, frozenset[str]]:
        """Türen, durch die jemand gegangen ist (Türzeit → Personen) – aus „alle Signale“.

        Solch eine Tür zählt nicht als Heimkehr-Beleg einer anderen Person, wenn deren Signal
        erst danach kommt (0.75): Sonst galt z. B. die Tür, durch die Christian rausging, als
        Heimkehr von Finja ein paar Minuten später.
        """

        def compute() -> dict[float, frozenset[str]]:
            found: dict[float, set[str]] = {}
            for verdict in self.departure_verdicts():
                if verdict.door is not None and verdict.departure.source.endswith(EARLIEST):
                    found.setdefault(verdict.door.at, set()).add(verdict.departure.person)
            return {at: frozenset(people) for at, people in found.items()}

        key = (self._rev, self.since, self.departure_since, self.doors_since)
        return self._cached("leaving", key, compute)  # type: ignore[no-any-return]

    def whatif_data(self) -> tuple[list[DepartureVerdict], list[DoorOpening]]:
        """Weggehen-Bewertungen und Türöffnungen für „Was wäre wenn“ (ADR 0021)."""
        _arrivals, doors = self._parsed(everything=True)
        return self.departure_verdicts(), doors

    def departure_advice(self) -> dict[str, dict[str, Any]]:
        """Je Person: Empfehlung für "Rausgehen ohne PIN erkennen" (ADR 0014)."""
        return wait_advice(self.departure_verdicts(), self.departure_days())

    @property
    def lang(self) -> str:
        return lang_of(self.hass.config.language)

    def _when(self, at: float, *, seconds: bool = False, year: bool = True) -> str:
        local = dt_util.as_local(dt_util.utc_from_timestamp(at))
        if self.lang == DE:
            fmt = "%d.%m.%Y %H:%M" if year else "%d.%m. %H:%M"
        else:
            fmt = "%Y-%m-%d %H:%M" if year else "%m-%d %H:%M"
        return local.strftime(fmt + (":%S" if seconds else ""))

    def names(self) -> dict[str, str]:
        # Namen können sich ändern (Umbenennen) – höchstens eine Minute alt
        key = (self._rev, self.since, self.lang, int(dt_util.utcnow().timestamp() // 60))
        return self._cached("names", key, self._names)  # type: ignore[no-any-return]

    def _names(self) -> dict[str, str]:
        names: dict[str, str] = {}
        arrivals, doors = self._parsed()
        lang = self.lang
        # Jede Quelle nur einmal nachschlagen (vorher je Eintrag: Tausende Abfragen)
        seen = {(a.person, a.source) for a in arrivals} | {
            (str(d["person"]), str(d["source"])) for d in self.departures
        }
        for owner, source in sorted(seen):
            person = plain_name(self.hass, owner)
            if source == owner:
                names[source] = tr(lang, "hc_overall", person=person)
            elif source.endswith(EARLIEST):
                names[source] = tr(lang, "hc_earliest", person=person)
            else:
                names[source] = f"{person} – {plain_name(self.hass, source)}"
        for sensor in {door.sensor for door in doors}:
            names[sensor] = display_name(self.hass, sensor)
        return names

    def _windows(self, arrivals: list[Arrival]) -> dict[str, int]:
        return {
            a.source: APPROACH_WINDOW
            for a in arrivals
            if a.source in self._directions or a.source.endswith(EARLIEST)
        }

    def stats(self) -> dict[str, SourceStats]:
        def compute() -> dict[str, SourceStats]:
            arrivals, doors = self._parsed()
            return evaluate(
                arrivals, doors, windows=self._windows(arrivals), leaving=self._leaving()
            )

        key = (self._rev, self.since)
        return self._cached("stats", key, compute)  # type: ignore[no-any-return]

    def departure_days(self) -> float:
        """Tage, seit das Weggehen gemessen wird (für die Mindestdauer der Empfehlung)."""
        if self.departure_since is None:
            return 0.0
        return max(0.0, (dt_util.utcnow().timestamp() - self.departure_since) / 86400)

    def days(self) -> float:
        if self.since is None:
            return 0.0
        return max(0.0, (dt_util.utcnow().timestamp() - self.since) / 86400)

    def recent(self) -> list[str]:
        names = self.names()
        verdicts = self._overall_verdicts()[-RECENT:]
        return [
            f"{self._when(v.arrival.at, year=False)} " + describe(v, names, self.lang)
            for v in reversed(verdicts)
        ]

    def attributes(self) -> dict[str, Any]:
        """Attribute des Heimkehr-Sensors – neu berechnet nur nach einer Änderung oder
        spätestens nach einer Minute (Tage, offene Pausen hängen von „jetzt“ ab)."""
        now = int(dt_util.utcnow().timestamp() // 60)
        key = (self._rev, self.since, self.departure_since, self.enabled, self.lang, now)
        return self._cached("attributes", key, self._attributes)  # type: ignore[no-any-return]

    def _attributes(self) -> dict[str, Any]:
        names = self.names()
        return {
            "enabled": self.enabled,
            "days": round(self.days(), 1),
            "door_openings": len(self._parsed()[1]),
            "sources": {names.get(k, k): v.as_dict() for k, v in sorted(self.stats().items())},
            "recent": self.recent(),
            "entry_times": {
                display_name(self.hass, door): values
                for door, values in entry_stats(self.entry_timings()).items()
            },
            "door_proof": {
                plain_name(self.hass, person): values
                for person, values in door_proof_advice(self.stats()).items()
            },
            "departure": {
                self._departure_names(names).get(k, k): v.as_dict()
                for k, v in sorted(departure_stats(self.departure_verdicts()).items())
            },
            "departure_days": round(self.departure_days(), 1),
            "leaving_advice": {
                plain_name(self.hass, person): values
                for person, values in self.departure_advice().items()
            },
            "exit_checks": {
                plain_name(self.hass, person): values
                for person, values in self.exit_stats().items()
            },
        }

    def approach_advice(self) -> dict[str, dict[str, int | None]]:
        """Je Person: Empfehlungen für „Annäherung verlängert die Eingangsverzögerung“.

        ``entry_delay``: nötige Eingangsverzögerung (längste Zeit Tür auf → zuhause, plus Puffer)
        ``approach_minutes``: längste Zeit „nähert sich“ → Tür, plus 5 Minuten (Gültigkeit)
        """
        if not self.enabled:
            return {}
        stats = self.stats()
        proof = door_proof_advice(stats)
        result: dict[str, dict[str, int | None]] = {}
        for person in self.persons:
            leads = [
                -d
                for source in self._person_sources(person)
                if source in self._directions and (entry := stats.get(source)) is not None
                for d in entry.delays
                if d < 0
            ]
            result[person] = {
                "entry_delay": proof.get(person, {}).get("recommended_entry_delay"),
                "approach_minutes": int(-(-max(leads) // 60)) + 5 if leads else None,
            }
        return result

    def _longest_signal_left(self, person: str, left: Mapping[str, Any]) -> int | None:
        """Längste Zeit „Tür auf“ → ein einzelnes Signal „weg“ (Sekunden), ohne Richtung."""
        delays = [
            max(stats.delays)
            for source in self._person_sources(person)
            if source not in self._directions
            and (stats := left.get(source)) is not None
            and stats.delays
        ]
        return round(max(delays)) if delays else None

    def measurements(self) -> dict[str, Any]:
        """Kurzfassung aller Messungen für die Einstellungsseite."""
        stats = self.stats()
        left = departure_stats(self.departure_verdicts())
        advice = self.departure_advice()
        lang = self.lang
        persons = []
        for person in self.persons:
            home = stats.get(person + EARLIEST)
            out = left.get(person + EARLIEST)
            values = advice.get(person)
            name = plain_name(self.hass, person)
            exits = self.exit_stats().get(person)
            persons.append(
                {
                    "id": person,
                    "name": name,
                    "arrivals": home.arrivals if home else 0,
                    "arrivals_with_door": home.with_door if home else 0,
                    "left": out.with_door if out else 0,
                    "longest_left": round(max(out.delays)) if out and out.delays else None,
                    # Einzelne Signale (ohne Richtung): für „Tür + Signal“ (Nachtrag 0.61)
                    "longest_signal_left": self._longest_signal_left(person, left),
                    "pauses": len(out.pauses) if out else 0,
                    "longest_pause": (round(max(out.pauses) / 60) if out and out.pauses else None),
                    "status": values["status"] if values else "few",
                    "advice": (
                        advice_text(values, name, lang)
                        if values
                        else tr(lang, "dep_status_none", name=name)
                    ),
                    # Vorbereitung Ausgangserkennung (0.63.1)
                    "exit": exits,
                    "exit_text": exit_check_text(exits, name, lang) if exits else [],
                }
            )
        return {
            "since": self._when(self.since) if self.since else None,
            "days": round(self.days(), 1),
            "departure_since": self._when(self.departure_since) if self.departure_since else None,
            "departure_days": round(self.departure_days(), 1),
            "doors": len(self._parsed()[1]),
            "persons": persons,
            "entries": [
                {
                    "door": display_name(self.hass, door),
                    "count": values["entries"],
                    "longest": values["max_seconds"],
                    "recommended": values["recommended_entry_delay"],
                }
                for door, values in entry_stats(self.entry_timings()).items()
            ],
        }

    def summary(self) -> int | None:
        if not self.enabled:
            return None
        return len(self._overall_verdicts())

    def _overall_verdicts(self) -> list[Any]:
        """Heimkehrten „gesamt“ je Person mit Tür – für Zähler und „zuletzt“."""

        def compute() -> list[Any]:
            arrivals, doors = self._parsed()
            return judge(
                [a for a in arrivals if a.source == a.person], doors, leaving=self._leaving()
            )

        return self._cached("overall", (self._rev, self.since), compute)  # type: ignore[no-any-return]

    def report_text(self) -> str:
        """Bericht als Markdown (Benachrichtigung und Download)."""
        lang = self.lang
        arrivals, doors = self._parsed()
        overall = frozenset(a.source for a in arrivals if a.source == a.person)
        text = report_markdown(
            self.stats(),
            self.names(),
            door_only=doors_without_arrival(arrivals, doors, sources=overall),
            days=self.days(),
            lang=lang,
        )
        timings = entry_stats(self.entry_timings())
        if timings:
            lines = [
                "\n\n" + tr(lang, "hc_entry_heading") + "\n",
                tr(lang, "hc_entry_cols"),
                "|---|---|---|---|---|---|---|",
            ]
            for door, v in timings.items():
                lines.append(
                    f"| {display_name(self.hass, door)} | {v['entries']} | "
                    f"{v['in_time']} | {v['too_late']} | "
                    f"{v['median_seconds'] if v['median_seconds'] is not None else '–'} s | "
                    f"{v['max_seconds'] if v['max_seconds'] is not None else '–'} s | "
                    f"{v['recommended_entry_delay'] or '–'} s |"
                )
            text += "\n".join(lines)
        proof = door_proof_lines(
            door_proof_advice(self.stats()),
            {p: plain_name(self.hass, p) for p in self.persons},
            lang,
        )
        if proof:
            text += "\n\n" + "\n".join(proof)
        verdicts = self.departure_verdicts()
        names = self.names()
        names.update({p: plain_name(self.hass, p) for p in self.persons})
        leaving = departure_lines(
            departure_stats(verdicts),
            wait_advice(verdicts, self.departure_days()),
            self._departure_names(names),
            lang,
        )
        if leaving:
            text += "\n\n" + "\n".join(leaving)
        exits = exit_check_lines(
            self.exit_stats(), {p: plain_name(self.hass, p) for p in self.persons}, lang
        )
        if exits:
            text += "\n\n" + "\n".join(exits)
        if not self.enabled:
            text = tr(lang, "hc_off") + "\n\n" + text
        return text

    def export(self) -> dict[str, str]:
        """Bericht (Markdown) und alle Einzelwerte (CSV) zum Herunterladen."""
        now = dt_util.now()
        lang = self.lang
        arrivals, doors = self._parsed()
        names = self.names()
        timings = self.entry_timings()
        for timing in timings:
            names.setdefault(timing.door, display_name(self.hass, timing.door))
        recent = self.recent()
        markdown = (
            f"# {tr(lang, 'hc_heading')}\n\n"
            f"{tr(lang, 'hc_created')}: {self._when(now.timestamp())}\n\n"
            + self.report_text()
            + (
                f"\n\n## {tr(lang, 'hc_recent')}\n\n" + "\n".join(f"- {line}" for line in recent)
                if recent
                else ""
            )
            + "\n"
        )

        def local(at: float) -> str:
            return self._when(at, seconds=True)

        rows = csv_rows(
            judge(arrivals, doors, windows=self._windows(arrivals), leaving=self._leaving()),
            timings,
            names,
            local,
            lang,
            extra=departure_csv_rows(
                self.departure_verdicts(), self._departure_names(names), local, lang
            ),
        )
        return {
            "filename": f"{tr(lang, 'hc_filename')}-{now:%Y-%m-%d}",
            "markdown": markdown,
            # Deutsches Excel erwartet Semikolon, englisches Komma
            "csv": to_csv(rows, delimiter=";" if lang == DE else ","),
        }

    @callback
    def create_report(self) -> None:
        text = self.report_text() + "\n\n" + tr(self.lang, "hc_download")
        persistent_notification.async_create(
            self.hass,
            text,
            title=tr(self.lang, "hc_title"),
            notification_id=NOTIFICATION_REPORT,
        )
