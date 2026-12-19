"""Heimkehr-Beobachtung: Auswertung, ob eine Heimkehr-Automatik bei euch zuverlässig wäre.

Rein und ohne Home Assistant. Die Beobachtung SCHALTET NICHTS: Sie sammelt nur Türöffnungen
und Ankünfte (pro Person und pro Ortungsquelle) und rechnet aus, was eine Automatik getan
hätte. So lässt sich vor jeder echten Automatik mit echten Daten entscheiden.

Ortungsquellen sind die Geräte-Tracker der Person und – ab 0.27 – zusätzliche Signale je
Person: Binärsensoren (an = zuhause), WLAN-Sensoren der Companion App (verbunden mit einem der
Heim-WLANs = zuhause) und die Richtung aus der Integration "Nähe" (nähert sich/angekommen =
zuhause, entfernt sich = weg). Je Person gibt es außerdem die Kombination "frühestes Signal"
(irgendeine Quelle meldet zuhause).

Bewertet wird pro Ankunft:

- **mit Tür:** Innerhalb des Zeitfensters wurde eine Eingangstür geöffnet. Die Verzögerung
  ist "Ankunft erkannt" minus "Tür geöffnet" (negativ = vor dem Öffnen erkannt).
  Ist sie größer als die Eingangsverzögerung, hätte es einen FEHLALARM gegeben.
- **ohne Tür:** Keine Türöffnung im Zeitfenster – meist eine Falschmeldung der Ortung.
  Eine Automatik, die Ankunft UND Tür verlangt, ignoriert sie. Fiele sie zufällig mit einer
  fremden Türöffnung zusammen, wäre das ein falsches Unscharf.
"""

from __future__ import annotations

import csv
import io
import statistics
from bisect import bisect_left, bisect_right
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from .texts import DE, tr

HOME = "home"
IGNORED_STATES = frozenset({"unknown", "unavailable", ""})

DEFAULT_WINDOW = 300  # s: Tür und Ankunft gehören zusammen, wenn so nah beieinander
DEFAULT_MIN_AWAY = 300  # s: kürzere "Weg"-Phasen zählen nicht als Heimkehr
CANDIDATE_DELAYS: tuple[int, ...] = (30, 45, 60, 90, 120, 180)
MAX_AGE = 60 * 86400  # s: ältere Daten werden verworfen (bis 0.68 fest)
MAX_RECORDS = 5000

# Messwerte (ADR 0025): Schalter und Aufbewahrung
OPT_MEASURE = "measure_enabled"
OPT_MEASURE_DAYS = "measure_days"
MEASURE_DAYS = (14, 30, 60, 90)
DEFAULT_MEASURE_DAYS = 30


def measuring(options: Mapping[str, Any]) -> bool:
    """„Messwerte sammeln“ an? Ältere Installationen: wie „Heimkehr beobachten“."""
    value = options.get(OPT_MEASURE, options.get("homecoming_observe", False))
    return bool(value)


def measure_days(options: Mapping[str, Any]) -> int:
    value = options.get(OPT_MEASURE_DAYS)
    return value if value in MEASURE_DAYS else DEFAULT_MEASURE_DAYS


# Richtung: Integration "Nähe" (towards, arrived, away_from, stationary) und die
# Zusatz-Integration "Places" (towards home, away from home, stationary)
DIRECTION_HOME = frozenset({"towards", "arrived", "towards home"})
DIRECTION_AWAY = frozenset({"away_from", "away from home"})
DIRECTION_NEUTRAL = frozenset({"stationary"})
# Nur Hinweis, kein Beleg für "zuhause": wer sich nähert, ist noch nicht da
DIRECTION_HINT = frozenset({"towards", "towards home"})
APPROACH_WINDOW = 900  # s: Annäherung kommt oft Minuten vor der Tür
EARLIEST = "#frühestes"  # Kennung der Kombination je Person: "<person>#frühestes"


def presence(state: str | None, ssids: frozenset[str] = frozenset()) -> bool | None:
    """True = zuhause, False = weg, None = unbekannt (zählt weder noch).

    - Tracker/Person: ``home`` = zuhause, alles andere (``not_home``, andere Zone) = weg
    - Binärsensor: ``on`` = zuhause, ``off`` = weg
    - Richtung (Nähe, Places): nähert sich/angekommen = zuhause, entfernt sich = weg,
      steht = unbekannt
    - WLAN-Sensor: Name eines Heim-WLANs = zuhause, sonst weg
    """
    if state is None or state in IGNORED_STATES or state in DIRECTION_NEUTRAL:
        return None
    if state in (HOME, "on") or state in DIRECTION_HOME:
        return True
    if state in ("off", "not_home") or state in DIRECTION_AWAY:
        return False
    return state in ssids


@dataclass(frozen=True)
class DoorOpening:
    at: float
    sensor: str


@dataclass(frozen=True)
class Arrival:
    at: float
    person: str
    source: str  # Personen-Entität (gesamt) oder einzelne Ortungsquelle
    away_seconds: float


@dataclass
class SourceStats:
    arrivals: int = 0
    with_door: int = 0
    without_door: int = 0
    delays: list[float] = field(default_factory=list)
    delay_times: list[float] = field(default_factory=list)  # Zeitpunkt je Wert (Heimkehr)

    def on_time(self, entry_delay: int) -> int:
        return sum(1 for d in self.delays if d <= entry_delay)

    def false_alarms(self, entry_delay: int) -> int:
        return self.with_door - self.on_time(entry_delay)

    def as_dict(self) -> dict[str, Any]:
        after = [d for d in self.delays if d > 0]
        return {
            "arrivals": self.arrivals,
            "with_door": self.with_door,
            "without_door": self.without_door,
            "median_delay": round(statistics.median(self.delays)) if self.delays else None,
            "max_delay": round(max(self.delays)) if self.delays else None,
            "detected_after_door": len(after),
            "false_alarms_at": {str(d): self.false_alarms(d) for d in CANDIDATE_DELAYS},
        }


@dataclass(frozen=True)
class Verdict:
    arrival: Arrival
    door: DoorOpening | None
    delay: float | None  # s nach der Türöffnung; None ohne Tür


DIRECTION_OPTIONS = frozenset({"away_from", "towards", "arrived", "stationary"})


def is_direction(state: str | None, attributes: Mapping[str, Any]) -> bool:
    """Ist das Signal ein Richtungssensor (Nähe/Proximity, Places)? – auch wenn er „unknown“ ist."""
    options = attributes.get("options")
    if isinstance(options, list | tuple) and DIRECTION_OPTIONS & {str(o) for o in options}:
        return True
    return state is not None and (
        state in DIRECTION_HOME or state in DIRECTION_AWAY or state in DIRECTION_NEUTRAL
    )


def direction_hint(state: str | None) -> bool:
    """Richtung "nähert sich" oder "steht": für die Profil-Automatik kein Beleg.

    Richtungs-Sensoren (Nähe, Places) zählen dort nur mit "angekommen" (zuhause) oder
    "entfernt sich" (weg). "Nähert sich" und "steht" werden übergangen – sie machen niemanden
    zuhause und halten "alle weg" nicht auf.
    """
    return state in DIRECTION_HINT or state in DIRECTION_NEUTRAL


def nearest_door(
    arrival: Arrival, doors: Sequence[DoorOpening], window: int = DEFAULT_WINDOW
) -> DoorOpening | None:
    best: DoorOpening | None = None
    for door in doors:
        diff = abs(arrival.at - door.at)
        if diff <= window and (best is None or diff < abs(arrival.at - best.at)):
            best = door
    return best


class DoorIndex:
    """Türöffnungen nach Zeit sortiert – schnelles Nachschlagen statt "jede mit jeder".

    Bei Wochen voller Daten (Tausende Einträge) dauerte der Vergleich jeder Ankunft mit jeder
    Tür sonst Sekunden – und das bei jeder Signaländerung im Ereignis-Takt von Home Assistant.
    """

    def __init__(self, doors: Iterable[DoorOpening]) -> None:
        self.doors = sorted(doors, key=lambda d: d.at)
        self.times = [d.at for d in self.doors]

    def nearest(
        self,
        at: float,
        window: float,
        accept: Callable[[DoorOpening], bool] | None = None,
    ) -> DoorOpening | None:
        """Nächste Tür im Fenster; bei gleichem Abstand die frühere (wie ``nearest_door``).

        ``accept``: nur Türen, die passen (0.75: nicht vor dem Weggehen, nicht die Tür, durch
        die gerade jemand anderes gegangen ist) – die nächste passende gewinnt.
        """
        if accept is not None:
            return self._nearest_accepted(at, window, accept)
        i = bisect_left(self.times, at)
        best: DoorOpening | None = None
        for j in (i - 1, i):
            if 0 <= j < len(self.doors):
                door = self.doors[j]
                diff = abs(at - door.at)
                if diff <= window and (best is None or diff < abs(at - best.at)):
                    best = door
        # Gleich weit entfernte frühere Türen mit demselben Zeitpunkt: die erste nehmen
        if best is not None:
            k = bisect_left(self.times, best.at)
            best = self.doors[k]
        return best

    def _nearest_accepted(
        self, at: float, window: float, accept: Callable[[DoorOpening], bool]
    ) -> DoorOpening | None:
        lo = bisect_left(self.times, at - window)
        hi = bisect_right(self.times, at + window)
        best: DoorOpening | None = None
        for door in self.doors[lo:hi]:  # nach Zeit sortiert: bei Gleichstand die frühere
            if accept(door) and (best is None or abs(at - door.at) < abs(at - best.at)):
                best = door
        return best

    def latest_between(self, start: float, end: float) -> DoorOpening | None:
        """Späteste Tür mit ``start <= at <= end``."""
        i = bisect_right(self.times, end) - 1
        if i >= 0 and self.times[i] >= start:
            return self.doors[i]
        return None

    def any_within(self, at: float, window: float) -> bool:
        i = bisect_left(self.times, at - window)
        return i < len(self.times) and self.times[i] <= at + window


def judge(  # noqa: PLR0913
    arrivals: Iterable[Arrival],
    doors: Sequence[DoorOpening],
    *,
    min_away: int = DEFAULT_MIN_AWAY,
    window: int = DEFAULT_WINDOW,
    windows: Mapping[str, int] | None = None,
    leaving: Mapping[float, frozenset[str]] | None = None,
) -> list[Verdict]:
    """Jede Heimkehr mit der nächsten passenden Tür verbinden.

    Passend (0.75, Messwerte waren sonst aufgebläht): Die Tür ging **nach** dem Weggehen der
    Person auf – sonst wäre es z. B. die Tür, durch die jemand anderes kam, während das Handy nur
    kurz „weg“ war. Und eine Tür **vor** dem Signal zählt nicht, wenn gerade jemand anderes
    durch sie gegangen ist (``leaving``: Türzeit → Personen, die dabei gingen).
    """
    verdicts: list[Verdict] = []
    index = DoorIndex(doors)
    gone = leaving or {}
    for arrival in arrivals:
        if arrival.away_seconds < min_away:
            continue

        def accept(door: DoorOpening, arrival: Arrival = arrival) -> bool:
            if door.at <= arrival.at - arrival.away_seconds:
                return False  # vor dem Weggehen
            others = gone.get(door.at, frozenset()) - {arrival.person}
            return not (others and door.at <= arrival.at)

        door = index.nearest(arrival.at, (windows or {}).get(arrival.source, window), accept=accept)
        delay = arrival.at - door.at if door else None
        verdicts.append(Verdict(arrival=arrival, door=door, delay=delay))
    return verdicts


def evaluate(  # noqa: PLR0913
    arrivals: Iterable[Arrival],
    doors: Sequence[DoorOpening],
    *,
    min_away: int = DEFAULT_MIN_AWAY,
    window: int = DEFAULT_WINDOW,
    windows: Mapping[str, int] | None = None,
    leaving: Mapping[float, frozenset[str]] | None = None,
) -> dict[str, SourceStats]:
    """Statistik pro Ortungsquelle (Schlüssel = ``source``)."""
    stats: dict[str, SourceStats] = {}
    for verdict in judge(
        arrivals, doors, min_away=min_away, window=window, windows=windows, leaving=leaving
    ):
        entry = stats.setdefault(verdict.arrival.source, SourceStats())
        entry.arrivals += 1
        if verdict.delay is None:
            entry.without_door += 1
        else:
            entry.with_door += 1
            entry.delays.append(verdict.delay)
            entry.delay_times.append(verdict.arrival.at)
    return stats


def doors_without_arrival(
    arrivals: Sequence[Arrival],
    doors: Iterable[DoorOpening],
    *,
    window: int = DEFAULT_WINDOW,
    sources: frozenset[str] | None = None,
) -> int:
    """Türöffnungen ohne Ankunft (Hinausgehen, Besuch, Lüften …) – nur zur Einordnung."""
    relevant = DoorIndex(
        DoorOpening(at=a.at, sensor="") for a in arrivals if sources is None or a.source in sources
    )
    return sum(1 for door in doors if not relevant.any_within(door.at, window))


def describe(verdict: Verdict, name: Mapping[str, str], lang: str = DE) -> str:
    """Kurzer Text, was eine Heimkehr-Automatik getan hätte."""
    who = name.get(verdict.arrival.source, verdict.arrival.source)
    if verdict.delay is None or verdict.door is None:
        return tr(lang, "hc_no_door", who=who)
    door = name.get(verdict.door.sensor, verdict.door.sensor)
    if verdict.delay <= 0:
        return tr(lang, "hc_before", who=who, seconds=f"{-verdict.delay:.0f}", door=door)
    ok = [d for d in CANDIDATE_DELAYS if verdict.delay <= d]
    hint = tr(lang, "hc_enough_from", seconds=ok[0]) if ok else tr(lang, "hc_too_late")
    return tr(lang, "hc_after", who=who, seconds=f"{verdict.delay:.0f}", door=door, hint=hint)


def prune(
    records: list[dict[str, Any]], now: float, max_age: float = MAX_AGE
) -> list[dict[str, Any]]:
    """Alte Einträge verwerfen und die Menge begrenzen."""
    fresh = [r for r in records if now - float(r.get("at", 0)) <= max_age]
    return fresh[-MAX_RECORDS:]


def report_markdown(
    stats: Mapping[str, SourceStats],
    names: Mapping[str, str],
    *,
    door_only: int,
    days: float,
    lang: str = DE,
) -> str:
    """Bericht als Markdown-Tabelle (für eine Benachrichtigung in Home Assistant)."""
    if not stats:
        return tr(lang, "hc_none")
    columns = [
        tr(lang, "hc_col_source"),
        tr(lang, "hc_col_arrivals"),
        tr(lang, "hc_col_with_door"),
        tr(lang, "hc_col_without_door"),
        tr(lang, "hc_col_delay"),
        *(tr(lang, "hc_col_false", seconds=d) for d in CANDIDATE_DELAYS),
    ]
    rows = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    for source in sorted(stats, key=lambda s: names.get(s, s)):
        s = stats[source]
        median = f"{statistics.median(s.delays):.0f} s" if s.delays else "–"
        cells = [
            names.get(source, source),
            str(s.arrivals),
            str(s.with_door),
            str(s.without_door),
            median,
            *(str(s.false_alarms(d)) for d in CANDIDATE_DELAYS),
        ]
        rows.append("| " + " | ".join(cells) + " |")
    return (
        tr(lang, "hc_summary", days=f"{days:.1f}", door_only=door_only)
        + "\n\n"
        + "\n".join(rows)
        + "\n\n"
        + tr(lang, "hc_legend")
    )


@dataclass(frozen=True)
class PresenceState:
    home: bool | None = None
    away_since: float | None = None


def track(
    prev: PresenceState, state: str | None, now: float, ssids: frozenset[str] = frozenset()
) -> tuple[PresenceState, float | None]:
    """Neuer Anwesenheitszustand; zweiter Wert = Dauer der Abwesenheit bei einer Heimkehr.

    Unbekannte Zustände ändern nichts. Eine Heimkehr zählt nur, wenn vorher eine Abwesenheit
    mit bekanntem Beginn beobachtet wurde.
    """
    value = presence(state, ssids)
    return track_value(prev, value, now)


def track_value(
    prev: PresenceState, value: bool | None, now: float
) -> tuple[PresenceState, float | None]:
    """Wie ``track``, mit bereits bewertetem Zustand (für Kombinationen)."""
    if value is None or value == prev.home:
        return prev, None
    if value:
        away = now - prev.away_since if prev.home is False and prev.away_since else None
        return PresenceState(home=True), away
    return PresenceState(home=False, away_since=now), None


# --- Zeit von "Tür auf" bis "unscharf" -------------------------------------------------


@dataclass(frozen=True)
class EntryTiming:
    """Eine Eingangsverzögerung: wie lange bis zum Unscharfschalten (oder Alarm)."""

    at: float
    door: str
    seconds: float
    in_time: bool  # False = Zeit abgelaufen, Alarm
    delay: int  # eingestellte Eingangsverzögerung
    passage: bool = False  # per Durchgang reingelassen (bleibt scharf) – zählt nicht mit


def recommended_entry_delay(longest: float) -> int:
    """Längste gemessene Zeit plus Puffer (25 %, mindestens 5 s), auf 5 s aufgerundet."""
    padded = longest + max(5.0, longest * 0.25)
    return int(-(-padded // 5) * 5)


def entry_stats(timings: Sequence[EntryTiming]) -> dict[str, dict[str, Any]]:
    """Je Tür: Anzahl, rechtzeitig, zu spät, typische und längste Zeit, Empfehlung."""
    by_door: dict[str, list[EntryTiming]] = {}
    for timing in timings:
        if timing.passage:
            continue  # Durchgang: niemand musste unscharf schalten
        by_door.setdefault(timing.door, []).append(timing)
    result: dict[str, dict[str, Any]] = {}
    for door, items in by_door.items():
        done = [t.seconds for t in items if t.in_time]
        slowest = max((t for t in items if t.in_time), key=lambda t: t.seconds, default=None)
        result[door] = {
            "max_at": slowest.at if slowest else None,  # wann der größte Wert war (0.75)
            "entries": len(items),
            "in_time": len(done),
            "too_late": len(items) - len(done),
            "median_seconds": round(statistics.median(done)) if done else None,
            "max_seconds": round(max(done)) if done else None,
            "recommended_entry_delay": recommended_entry_delay(max(done)) if done else None,
        }
    return result


def door_proof_advice(stats: Mapping[str, SourceStats]) -> dict[str, dict[str, int]]:
    """Je Person: welche Eingangsverzögerung "Unscharf mit Türbeleg" bräuchte.

    Grundlage ist die Kombination "frühestes Signal" (frühester Zeitpunkt einer echten Heimkehr,
    eine Richtung "nähert sich" kurz davor eingeschlossen). Kommt die Erkennung erst nach dem
    Öffnen der Tür, muss die Eingangsverzögerung so lange reichen. Heimkehrten ohne Tür würden
    ignoriert.
    """
    advice: dict[str, dict[str, int]] = {}
    for source, entry in stats.items():
        if not source.endswith(EARLIEST) or not entry.delays:
            continue
        late = max(0.0, *entry.delays)
        worst = max(range(len(entry.delays)), key=lambda i: entry.delays[i])
        advice[source[: -len(EARLIEST)]] = {
            "with_door": entry.with_door,
            "without_door": entry.without_door,
            "longest_after_door": round(late),
            "recommended_entry_delay": recommended_entry_delay(late),
            # Wann der größte Wert war – zum Nachsehen und ggf. „nicht mitzählen“ (0.75)
            "longest_at": round(entry.delay_times[worst]) if entry.delay_times else 0,
        }
    return advice


def door_proof_lines(
    advice: Mapping[str, Mapping[str, int]], names: Mapping[str, str], lang: str = DE
) -> list[str]:
    """Abschnitt für den Bericht (leer, wenn es noch keine Heimkehr mit Tür gibt)."""
    if not advice:
        return []
    lines = [tr(lang, "hc_proof_heading"), ""]
    for person in sorted(advice, key=lambda p: names.get(p, p)):
        v = advice[person]
        lines.append(
            tr(
                lang,
                "hc_proof_line",
                person=names.get(person, person),
                seconds=v["recommended_entry_delay"],
                late=v["longest_after_door"],
                count=v["with_door"],
                phantom=v["without_door"],
            )
        )
    return lines


CSV_COLUMNS = (
    "hc_csv_kind",
    "hc_csv_time",
    "hc_csv_who",
    "hc_csv_door",
    "hc_csv_seconds",
    "hc_csv_away",
    "hc_csv_result",
)


def csv_header(lang: str = DE) -> tuple[str, ...]:
    return tuple(tr(lang, key) for key in CSV_COLUMNS)


def csv_rows(  # noqa: PLR0913
    verdicts: Iterable[Verdict],
    timings: Iterable[EntryTiming],
    names: Mapping[str, str],
    local: Callable[[float], str],
    lang: str = DE,
    *,
    extra: Iterable[tuple[float, tuple[str, ...]]] = (),
) -> list[tuple[str, ...]]:
    """Alle Heimkehrten und Eingänge als Tabelle (älteste zuerst), zum Herunterladen.

    ``local`` formatiert einen Zeitstempel (UTC-Sekunden) als Ortszeit. ``extra`` sind weitere
    Zeilen (Zeitpunkt, Zellen), z. B. aus der Beobachtung "Weggehen".
    """
    rows: list[tuple[float, tuple[str, ...]]] = list(extra)
    for v in verdicts:
        door = names.get(v.door.sensor, v.door.sensor) if v.door else ""
        delay = f"{v.delay:.0f}" if v.delay is not None else ""
        result = describe(v, names, lang).split(": ", 1)[-1]
        rows.append(
            (
                v.arrival.at,
                (
                    tr(lang, "hc_csv_arrival"),
                    local(v.arrival.at),
                    names.get(v.arrival.source, v.arrival.source),
                    door,
                    delay,
                    f"{v.arrival.away_seconds / 60:.0f}",
                    result,
                ),
            )
        )
    for t in timings:
        key = (
            "hc_entry_passage"
            if t.passage
            else "hc_entry_in_time"
            if t.in_time
            else "hc_entry_too_late"
        )
        result = tr(lang, key, delay=t.delay)
        rows.append(
            (
                t.at,
                (
                    tr(lang, "hc_csv_entry"),
                    local(t.at),
                    "",
                    names.get(t.door, t.door),
                    f"{t.seconds:.0f}",
                    "",
                    result,
                ),
            )
        )
    return [csv_header(lang), *(row for _at, row in sorted(rows, key=lambda r: r[0]))]


def to_csv(rows: Iterable[Sequence[str]], delimiter: str = ";") -> str:
    """CSV für Excel & Co.: UTF-8 mit BOM; Semikolon (deutsch) bzw. Komma (englisch)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=delimiter, lineterminator="\r\n")
    writer.writerows(rows)
    return "﻿" + buffer.getvalue()
