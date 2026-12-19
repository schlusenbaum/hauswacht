"""Entscheidungen der Profil-Automatik – rein, ohne Home Assistant (ADR 0017).

Bis 0.63 standen diese Regeln in ``automation_runner.py`` zwischen den Abonnements von Home
Assistant. Seit 0.64 stehen sie hier, damit der Echtbetrieb und die Szenario-Vorschau
**dieselben** Funktionen aufrufen – eine zweite Kopie der Regeln liefe sonst auseinander.

Die Maschine bekommt Ereignisse (Anwesenheit neu bewertet, Tür auf, Bestätigungsfenster abgelaufen,
Annäherung) mit der Uhrzeit und dem Zustand der Alarmanlage und liefert **Aktionen** zurück. Sie
schaltet selbst nichts; der Runner (Echtbetrieb) bzw. die Simulation führt die Aktionen aus:

- ``Arm`` / ``Disarm`` – die Automatik möchte scharf bzw. unscharf schalten. Ob das geht
  (Gastmodus, schon scharf, laufender Alarm …), prüft der Ausführende mit ``arm_allowed`` und
  ``disarm_allowed`` erst im Moment des Schaltens.
- ``LetIn`` – „Bei Rückkehr: Reinlassen“: die Tür ist frei, das Profil bleibt scharf.
- ``StartTimer`` / ``CancelTimer`` – Bestätigungsfenster von „alle weg“ (ADR 0022; bis 0.66
  Wartezeit).
- ``Note`` – ein Ereignis für Logbuch und Automationen (``AutoArmScheduled`` …).
- ``REFRESH`` – Anzeige (Testkarte, Einstellungsseite) neu zeichnen.

Regeln (ADR 0015): „Bei Rückkehr“ je Profil mit eigener Personenliste. Türbeleg und Reinlassen
verlangen eine Rückkehr (vorher sicher weg, jetzt zuhause) UND das Öffnen einer Eingangstür
innerhalb des Zeitfensters – beides, während das Profil scharf ist oder die Eingangsverzögerung
läuft. Ein Alarm wird nie beendet.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from .approach import within
from .automation import AutoConfig, all_away_values, door_proof_ok
from .returning import MAX_MIN_AWAY, RETURN_ALWAYS, RETURN_AUTO_ONLY, ReturnConfig
from .state_machine import AlarmState

REASON_TIME = "Uhrzeit"
REASON_AWAY = "alle weg"
REASON_ARRIVAL = "Rückkehr"
REASON_ARRIVAL_DOOR = "Rückkehr mit Türbeleg"
REASON_ARRIVAL_ALWAYS = "Rückkehr"
REASON_RESTART = "Neustart"
REASON_SCHEDULE = "Zeitplan"

# Türbeleg und Reinlassen wirken, solange das Profil scharf ist oder die Eingangsverzögerung läuft
PROOF_STATES = (AlarmState.ARMED, AlarmState.PENDING)
# Testmodus: eine simulierte Abwesenheit gilt sofort als lang genug (höchste Rückkehr-Mindestzeit)
MIN_AWAY_FOR_PASSAGE = MAX_MIN_AWAY * 60


@dataclass(frozen=True)
class AlarmView:
    """Was die Automatik von der Alarmanlage wissen muss (Moment des Ereignisses)."""

    profile_id: str | None
    state: AlarmState


@dataclass(frozen=True)
class Arm:
    profile_id: str
    reason: str


@dataclass(frozen=True)
class Disarm:
    profile_id: str
    reason: str
    only_if_auto: bool = False
    allow_entry: bool = False


@dataclass(frozen=True)
class LetIn:
    profile_id: str
    person: str


@dataclass(frozen=True)
class StartTimer:
    profile_id: str
    seconds: int


@dataclass(frozen=True)
class CancelTimer:
    profile_id: str


@dataclass(frozen=True)
class Note:
    kind: str
    profile_id: str
    data: Mapping[str, Any] = field(default_factory=dict)


class _Refresh:
    def __repr__(self) -> str:
        return "REFRESH"


REFRESH = _Refresh()
Action = Arm | Disarm | LetIn | StartTimer | CancelTimer | Note | _Refresh


def arm_allowed(state: AlarmState, guest: bool) -> str | None:
    """Darf die Automatik jetzt scharf schalten? ``None`` = ja, sonst der Grund.

    Nie über ein anderes (oder dasselbe) scharfe Profil hinweg; im Gastmodus nie (Gäste sind im
    Haus, aber nicht geortet).
    """
    if state is not AlarmState.DISARMED:
        return "not_disarmed"
    if guest:
        return "guest_mode"
    return None


def disarm_allowed(
    alarm: AlarmView,
    profile_id: str,
    *,
    allow_entry: bool,
) -> bool:
    """Darf die Automatik dieses Profil jetzt unscharf schalten?

    Nur das Profil, das gerade scharf ist. Ein laufender Alarm wird nie automatisch beendet; die
    Eingangsverzögerung nur mit ``allow_entry`` (Türbeleg, „auch nach Scharfschalten von Hand“).
    """
    if alarm.profile_id != profile_id:
        return False
    allowed = (
        (AlarmState.ARMED, AlarmState.PENDING)
        if allow_entry
        else (AlarmState.ARMED, AlarmState.ARMING)
    )
    return alarm.state in allowed


class AutomationEngine:
    """Zustand und Entscheidungen von „alle weg“, „Bei Rückkehr“, Türbeleg und Annäherung."""

    def __init__(self) -> None:
        self.configs: dict[str, AutoConfig] = {}
        self.returns: dict[str, ReturnConfig] = {}
        self.direct: set[str] = set()  # ohne Beleg: kein Bestätigungsfenster (ADR 0022)
        self.auto_armed_by: str | None = None
        self.home: dict[str, bool | None] = {}  # Person -> zuletzt bekannte Anwesenheit
        self.away_since: dict[str, float] = {}  # Person -> seit wann sicher weg
        self.away_due: dict[str, float] = {}  # Profil -> bis wann das Bestätigungsfenster läuft
        self.away_done: set[str] = (
            set()
        )  # Profile: „alle weg“ schon entschieden (bis wer heimkommt)
        # Profile: alle weg, aber ein anderes Profil war scharf – nach dessen automatischem Ende
        # neu prüfen (ADR 0022, Nachtrag 0.68). Unscharf von Hand löscht das: bewusst unscharf.
        self.away_blocked: set[str] = set()
        # Profile: alle weg, aber außerhalb von „Nur in dieser Zeit“ (Nachtrag 0.75) – beim Beginn
        # des Fensters neu prüfen; nur für den Hinweis „wartet“ (einmal je Weggehen)
        self.away_outside: set[str] = set()
        self._closed: set[str] = set()  # gerade außerhalb von „Nur in dieser Zeit“
        # Gespeichert vor Neustart/Neuladen (ADR 0022, Nachtrag 0.68): seit wann sicher weg
        self.restored_since: dict[str, float] = {}
        self.arrival_at: dict[str, float] = {}  # Profil -> letzte Rückkehr (Türbeleg)
        self.door_at: dict[str, float] = {}  # Profil -> letzte Türöffnung (Türbeleg)
        self.phone_arrival: dict[str, tuple[float, str]] = {}  # Profil -> (Zeit, Person)
        self.phone_door_at: dict[str, float] = {}  # Profil -> letzte Türöffnung (Reinlassen)
        self.approach_at: dict[str, float] = {}  # Person -> letzte Annäherung (Richtung)

    # --- Einrichten ------------------------------------------------------------

    def configure(
        self,
        configs: Mapping[str, AutoConfig],
        returns: Mapping[str, ReturnConfig],
        direct: Iterable[str] = (),
    ) -> None:
        """``direct``: wer ohne Beleg entscheidet („Home Assistant entscheidet“, eigener Auslöser
        für „alle weg“) – die Mindestdauer ist dort die Bestätigung, ein Fenster gibt es nicht."""
        self.configs = dict(configs)
        self.returns = dict(returns)
        self.direct = set(direct)

    @property
    def persons(self) -> set[str]:
        """Alle Personen aus „alle weg“ und „Bei Rückkehr“."""
        persons: set[str] = set()
        for cfg in self.configs.values():
            persons.update(cfg.away_sources)
        for back in self.returns.values():
            persons.update(back.persons)
        return persons

    def restore(
        self,
        since: Mapping[str, float],
        done: Iterable[str],
        blocked: Iterable[str],
        now: float,
    ) -> None:
        """Vor ``begin``: den gespeicherten Stand übernehmen (Neustart, Neuladen – Nachtrag 0.68).

        ``since``: seit wann eine Person sicher weg war – gilt, solange sie seitdem nicht als
        zuhause galt. ``done``/``blocked``: „alle weg“ für diesmal erledigt bzw. wartet auf das
        Ende eines anderen Profils.
        """
        self.restored_since = {p: min(t, now) for p, t in since.items()}
        self.away_done |= {pid for pid in done if pid in self.configs}
        self.away_blocked |= {pid for pid in blocked if pid in self.configs}

    def begin(self, current: Mapping[str, bool | None], now: float) -> None:
        """Start: aktuelle Anwesenheit übernehmen. Wer schon weg ist, zählt seit der gespeicherten
        Zeit als weg (sonst ab jetzt)."""
        self.home = dict(current)
        self.away_since = {
            p: self.restored_since.pop(p, now) for p, home in self.home.items() if home is False
        }
        for person, home in self.home.items():
            if home is True and person in self.restored_since:
                # Vor dem Neustart sicher weg, jetzt zuhause (0.70.1): Rückkehr während des
                # Neustarts – beim ersten Bewerten als Rückkehr zählen, nicht verschlucken
                self.home[person] = None
        # Ist inzwischen jemand zuhause, gilt „erledigt“ nicht mehr
        for pid in list(self.away_done):
            cfg = self.configs.get(pid)
            if cfg is None or any(current.get(p) is True for p in cfg.away_sources):
                self.away_done.discard(pid)
                self.away_blocked.discard(pid)

    def stop(self) -> None:
        self.away_due.clear()
        self.away_done.clear()
        self.away_outside.clear()

    def release_blocked(self) -> set[str]:
        """Ein Profil endet automatisch (Uhrzeit, Zeitplan): wer wegen ihm warten musste, darf
        neu entscheiden. Zurück kommen diese Profile (danach neu bewerten)."""
        released = set(self.away_blocked)
        self.away_done -= released
        self.away_blocked.clear()
        return released

    def on_disarmed(self) -> None:
        self.away_blocked.clear()
        self.auto_armed_by = None
        self.arrival_at.clear()
        self.door_at.clear()
        self.phone_arrival.clear()
        self.phone_door_at.clear()

    # --- Ereignisse -----------------------------------------------------------

    def note_approach(self, person: str, now: float) -> None:
        """Richtung „nähert sich“ – verlängert die Eingangsverzögerung (ADR 0015)."""
        self.approach_at[person] = now

    def forget_approach(self, person: str) -> None:
        self.approach_at.pop(person, None)

    def presence(
        self,
        current: Mapping[str, bool | None],
        now: float,
        alarm: AlarmView,
        first_left: Mapping[str, float | None] | None = None,
        closed: Iterable[str] = (),
    ) -> list[Action]:
        """Anwesenheit neu bewertet: Rückkehr erkennen, „alle weg“ planen oder abbrechen.

        ``current``: Bewertung jeder Person (zuhause, sicher weg, unbekannt) in diesem Moment.
        ``closed``: Profile, die gerade außerhalb von „Nur in dieser Zeit“ sind (Nachtrag 0.75).
        """
        actions: list[Action] = []
        arrived: dict[str, float] = {}  # Heimgekehrt -> wie lange sicher weg (Sekunden)
        for person in list(self.home):
            new = current.get(person)
            if self.home[person] is False and new is True:
                arrived[person] = max(0.0, now - self.away_since.get(person, now))
            elif self.home[person] is None and new is True and person in self.restored_since:
                # Nach einem Neustart erst „unklar“ (oder schon zuhause), vorher sicher weg
                arrived[person] = max(0.0, now - self.restored_since[person])
            if new is False and self.home[person] is not False:
                # Nach einem Neustart: die gespeicherte Zeit, wenn sie seitdem nicht zuhause war
                self.away_since[person] = self.restored_since.pop(person, now)
            elif new is True:
                self.restored_since.pop(person, None)
            if new is not None:
                self.home[person] = new
        actions += self._returned(now, arrived, alarm)
        first = first_left or {}
        self._closed = set(closed)
        for pid in self.configs:
            actions += self._away_profile(pid, current, first, now=now, alarm=alarm)
        return actions

    def _away_profile(
        self,
        pid: str,
        current: Mapping[str, bool | None],
        first: Mapping[str, float | None],
        *,
        now: float,
        alarm: AlarmView,
    ) -> list[Action]:
        """„Scharf, wenn alle weg“ eines Profils mit Bestätigungsfenster (ADR 0022).

        Außerhalb von „Nur in dieser Zeit“ (Nachtrag 0.75) wird nicht scharf geschaltet und auch
        nichts als erledigt vermerkt: Beginnt das Fenster, während noch alle weg sind, entscheidet
        Hauswacht dann (mit denselben Zeiten wie jetzt).
        """
        actions: list[Action] = []
        cfg = self.configs[pid]
        if not cfg.away_sources:
            return actions
        window = cfg.away_delay * 60
        values = [current.get(p) for p in cfg.away_sources]
        proof = self._needs_proof(cfg)
        if all_away_values(values):
            # Bestätigungsfenster (ADR 0022): das erste „weg“ der letzten Person, die einen Beleg
            # braucht, öffnet es; ist sie im Fenster bestätigt weg, sofort scharf – sonst ist es
            # verfallen. „Home Assistant entscheidet“ hat kein Fenster (Mindestdauer bestätigt).
            # Nur solange unscharf, und nur einmal, bis wieder jemand zuhause ist.
            if self.away_due.pop(pid, None) is not None:
                actions.append(CancelTimer(pid))
            if pid in self.away_done:
                return actions
            if alarm.state is not AlarmState.DISARMED:
                if alarm.profile_id != pid:
                    # Ein anderes Profil ist scharf (z. B. „Nacht“): warten, bis es endet
                    self.away_blocked.add(pid)
                    actions.append(Note("AutoArmWaiting", pid, {"other": alarm.profile_id}))
                self.away_done.add(pid)
                return actions
            if pid in self._closed:
                return actions + self._outside(pid)
            self.away_done.add(pid)
            if not proof:
                actions.append(Arm(pid, REASON_AWAY))
                return actions
            # Gemessen bis zur Bestätigung der Letzten mit Beleg – wer danach noch per Mindestdauer
            # („Home Assistant entscheidet“) kam, verlängert nichts
            start = max(self._left_at(p, first, now) for p in proof)
            confirmed = max(self.away_since.get(p, now) for p in proof)
            if confirmed - start <= window:
                actions.append(
                    Note("AutoArmConfirmed", pid, {"seconds": round(max(0, confirmed - start))})
                )
                actions.append(Arm(pid, REASON_AWAY))
            else:
                actions.append(Note("AutoArmExpired", pid, {"minutes": cfg.away_delay}))
            return actions
        if any(current.get(p) is True for p in cfg.away_sources):
            self.away_done.discard(pid)  # jemand zuhause: beim nächsten Weggehen neu
            self.away_blocked.discard(pid)
            self.away_outside.discard(pid)
        until = self._window_until(cfg, current, first, window)
        if until is not None and alarm.state is AlarmState.DISARMED and pid not in self.away_done:
            if until > now:
                if self.away_due.get(pid) != until:
                    if pid in self.away_due:
                        actions.append(CancelTimer(pid))
                    else:
                        actions.append(Note("AutoArmScheduled", pid, {"minutes": cfg.away_delay}))
                    self.away_due[pid] = until
                    actions.append(StartTimer(pid, max(1, round(until - now))))
                return actions
            # Fenster vorbei, die letzte Person ist noch nicht bestätigt: verfallen
            if self.away_due.pop(pid, None) is not None:
                actions.append(CancelTimer(pid))
            self.away_done.add(pid)
            actions.append(Note("AutoArmExpired", pid, {"minutes": cfg.away_delay}))
            return actions
        if self.away_due.pop(pid, None) is not None:
            actions.append(CancelTimer(pid))
            if not all(current.get(p) is False for p in proof):
                # Abgebrochen – nicht, wenn alle mit Beleg bestätigt sind und nur noch die
                # Mindestdauer von „Home Assistant entscheidet“ läuft
                actions.append(Note("AutoArmCancelled", pid))
        return actions

    def _outside(self, pid: str) -> list[Action]:
        """Alle weg, aber außerhalb von „Nur in dieser Zeit“: warten, Hinweis nur einmal."""
        if pid in self.away_outside:
            return []
        self.away_outside.add(pid)
        return [Note("AutoArmOutsideTime", pid)]

    def _needs_proof(self, cfg: AutoConfig) -> list[str]:
        """Wer bei „alle weg“ einen Beleg braucht – nur für sie gilt das Bestätigungsfenster."""
        return [p for p in cfg.away_sources if p not in self.direct]

    def _left_at(self, person: str, first: Mapping[str, float | None], now: float) -> float:
        """Erstes „weg“ der Person (Beginn des Fensters); ohne Angabe seit wann sicher weg."""
        value = first.get(person)
        if value is not None:
            return value
        return self.away_since.get(person, now)

    def _window_until(
        self,
        cfg: AutoConfig,
        current: Mapping[str, bool | None],
        first: Mapping[str, float | None],
        window: float,
    ) -> float | None:
        """Läuft gerade ein Bestätigungsfenster? Bis wann – sonst None (nur Anzeige und Ablauf).

        Offen ist es, wenn alle übrigen Personen schon weg sind und die noch fehlenden nicht mehr
        als zuhause gelten und ein erstes „weg“ haben (z. B. WLAN weg, Beleg fehlt noch). Das
        Fenster beginnt beim ersten „weg“-Signal – auch wenn das vor dem Ende von „zuhause“ war.
        """
        pending = [p for p in cfg.away_sources if current.get(p) is not False]
        if not pending or any(current.get(p) is True for p in pending):
            return None  # noch jemand zuhause: kein Fenster
        proof = self._needs_proof(cfg)
        waiting = [p for p in pending if p in proof]
        if not waiting:
            return None  # nur noch „Home Assistant entscheidet“ offen: Mindestdauer, kein Fenster
        starts = [first.get(p) for p in waiting]
        if any(t is None for t in starts):
            return None
        done = [self._left_at(p, first, float("-inf")) for p in proof if p not in waiting]
        return max([t for t in starts if t is not None] + done) + window

    def away_elapsed(self, profile_id: str, values: Iterable[bool | None]) -> list[Action]:
        """Bestätigungsfenster abgelaufen, ohne dass alle bestätigt weg sind: verfallen."""
        self.away_due.pop(profile_id, None)
        cfg = self.configs.get(profile_id)
        if cfg is None or all_away_values(values) or profile_id in self.away_done:
            return []
        self.away_done.add(profile_id)
        return [Note("AutoArmExpired", profile_id, {"minutes": cfg.away_delay})]

    def door_opened(self, entity_id: str, now: float, alarm: AlarmView) -> list[Action]:
        """Eine Eingangstür ging auf – NACHDEM die Alarmanlage darauf reagiert hat.

        So zählt eine Tür, die sofort Alarm auslöst, nie als Beleg.
        """
        actions: list[Action] = []
        for pid, back in self.returns.items():
            if not self.proof_active(pid, alarm):
                continue
            if back.lets_in:
                self.phone_door_at[pid] = now
                actions += self._check_phone(pid, back, alarm)
            elif back.door_proof:
                self.door_at[pid] = now
                actions.append(Note("DoorNoted", pid, {"door": entity_id}))
                actions += self._check_door_proof(pid, back)
        actions.append(REFRESH)
        return actions

    # --- Abfragen --------------------------------------------------------------

    @staticmethod
    def proof_active(profile_id: str, alarm: AlarmView) -> bool:
        return alarm.profile_id == profile_id and alarm.state in PROOF_STATES

    def entry_extension(
        self,
        profile_id: str | None,
        now: float,
        distances: Mapping[str, float | None] | None = None,
    ) -> tuple[int, list[str]]:
        """Eingangsverzögerung nach Annäherung (Sekunden) und wer sich genähert hat.

        ``(0, [])``, wenn nichts verlängert wird: Profil ohne „Bei Rückkehr“ mit Tür, ohne
        eingestellte Verlängerung, oder niemand aus der Liste hat sich in der Gültigkeit genähert.

        ``distances`` (Meter, ADR 0028): eine Annäherung zählt nur, wenn die Person jetzt
        höchstens ``approach_max`` weit weg ist – ohne bekannte Entfernung nie. ``None`` nur in
        der Vorschau (dort kommt die Person gerade heim).
        """
        back = self.returns.get(profile_id or "")
        if back is None or not back.extends:
            return 0, []
        valid = back.approach_valid * 60

        def close(person: str) -> bool:
            if distances is None:
                return back.approach_max > 0
            return within(distances.get(person), back.approach_max)

        near = [
            p
            for p in back.persons
            if (at := self.approach_at.get(p)) is not None and now - at <= valid and close(p)
        ]
        return (back.approach_delay, near) if near else (0, [])

    def return_report(self, profile_id: str, now: float, alarm: AlarmView) -> dict[str, Any]:
        """„Bei Rückkehr“: was ist schon da, worauf wird gewartet (nur solange scharf)."""
        back = self.returns[profile_id]
        window = back.window * 60

        def until(at: float | None) -> float | None:
            return at + window if at is not None and now - at <= window else None

        arrival = self.arrival_at.get(profile_id)
        door = self.door_at.get(profile_id)
        if back.lets_in:
            phone = self.phone_arrival.get(profile_id)
            arrival = phone[0] if phone else None
            door = self.phone_door_at.get(profile_id)
        active = self.proof_active(profile_id, alarm)
        return {
            "mode": back.mode,
            "active": active,
            "arrival_until": until(arrival) if active else None,
            "door_until": until(door) if active else None,
        }

    # --- intern ----------------------------------------------------------------

    def _returned(self, now: float, arrived: Mapping[str, float], alarm: AlarmView) -> list[Action]:
        """„Bei Rückkehr“: jemand aus der Liste eines Profils ist heimgekommen.

        ``arrived``: wer heimgekommen ist und wie lange (Sekunden) er vorher sicher weg war.
        """
        actions: list[Action] = []
        for pid, back in self.returns.items():
            coming = [p for p in arrived if p in back.persons]
            if not coming:
                continue
            # Rückkehr-Mindestzeit (ADR 0022, Nachtrag 0.68): nur nach echter Abwesenheit
            long_away = [p for p in coming if arrived[p] >= back.min_away * 60]
            if back.mode == RETURN_AUTO_ONLY:
                actions.append(Disarm(pid, REASON_ARRIVAL, only_if_auto=True))
            elif back.mode == RETURN_ALWAYS:
                # Ohne Tür – nur nach echter Abwesenheit (Rückkehr-Mindestzeit)
                if long_away:
                    actions.append(Disarm(pid, REASON_ARRIVAL_ALWAYS, allow_entry=True))
                elif alarm.profile_id == pid and alarm.state is not AlarmState.DISARMED:
                    actions.append(self._too_short(pid, coming, arrived, back))
            elif back.door_proof and self.proof_active(pid, alarm):
                self.arrival_at[pid] = now
                actions.append(Note("ArrivalNoted", pid, {"persons": coming}))
                actions += self._check_door_proof(pid, back)
                actions.append(REFRESH)
            elif back.lets_in and self.proof_active(pid, alarm):
                far = long_away
                if not far:
                    actions.append(self._too_short(pid, coming, arrived, back))
                if far:
                    self.phone_arrival[pid] = (now, far[0])
                    actions.append(Note("PhoneArrivalNoted", pid, {"persons": far}))
                    actions += self._check_phone(pid, back, alarm)
                    actions.append(REFRESH)
        return actions

    @staticmethod
    def _too_short(
        pid: str, coming: list[str], arrived: Mapping[str, float], back: ReturnConfig
    ) -> Note:
        """Zurück, aber nicht lange genug weg – nichts geschaltet (Hinweis für Testkarte)."""
        longest = max(arrived[p] for p in coming)
        return Note(
            "ReturnTooShort",
            pid,
            {"persons": coming, "minutes": int(longest // 60), "need": back.min_away},
        )

    def _check_phone(self, profile_id: str, back: ReturnConfig, alarm: AlarmView) -> list[Action]:
        """Handy-Reinlassen: Heimkehr und Türöffnung passen zusammen -> reinlassen.

        Das Handy darf sich bis zu ``window`` Minuten vor dem Öffnen melden oder danach,
        solange die Eingangsverzögerung läuft. Eine Heimkehr lässt einmal rein.
        """
        arrival = self.phone_arrival.get(profile_id)
        door_at = self.phone_door_at.get(profile_id)
        if arrival is None or door_at is None:
            return []
        if alarm.state is not AlarmState.PENDING:
            return []  # nur in der Eingangsverzögerung (ein Alarm wird nie beendet)
        arrived_at, person = arrival
        if arrived_at < door_at - back.window * 60:
            return []  # Heimkehr zu lange vor dem Öffnen
        self.phone_arrival.pop(profile_id, None)
        self.phone_door_at.pop(profile_id, None)
        return [LetIn(profile_id, person)]

    def _check_door_proof(self, profile_id: str, back: ReturnConfig) -> list[Action]:
        if door_proof_ok(
            self.arrival_at.get(profile_id), self.door_at.get(profile_id), back.window
        ):
            self.arrival_at.pop(profile_id, None)
            self.door_at.pop(profile_id, None)
            return [Disarm(profile_id, REASON_ARRIVAL_DOOR, allow_entry=True)]
        return []
