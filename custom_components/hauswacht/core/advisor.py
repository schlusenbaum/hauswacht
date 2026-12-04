"""Gemeinsame Prüfung der Einstellungen (ADR 0017) – rein, ohne Home Assistant.

Der Assistent schaut die Einstellungen an und sagt, was **nicht zusammenpasst**: Einstellungen,
die nie greifen, sich widersprechen oder laut Messung zu knapp sind. Dieselbe Prüfung läuft an
drei Stellen:

1. live in den Seitenblättern (Profil, Anwesenheit) – schon **vor** dem Speichern, nur Hinweis;
2. in den Prüfhinweisen (nur Befunde der Stufe „Fehler“);
3. im Check-up des Reiters „Assistent“ (ab 0.64.0b3).

Ein Befund::

    {"code": "...", "key": "...", "level": "error" | "warning" | "tip", "profile": id | None,
     "text": "...", "why": "...", "fixes": [Fix, ...]}

- ``text``: was nicht passt, in einem Satz
- ``why``: warum das wichtig ist – mit Messwert, wenn es einen gibt
- ``fixes``: Vorschläge. Ein Vorschlag ändert genau **einen** Wert::

      {"label": "...", "profile": id | None, "path": "entry_delay", "op": "set" | "add" | "remove",
       "value": ..., "weakens": bool}

  ``profile`` = None heißt: allgemeine Einstellung (System). ``weakens`` = der Vorschlag macht
  die Anlage an einer Stelle nachgiebiger (z. B. längere Eingangsverzögerung) – das muss
  ausdrücklich bestätigt werden.

Die Prüfung schaltet nichts und ändert nichts. Was Home Assistant weiß (wer geortet werden kann,
Messwerte der Heimkehr-Beobachtung, Eingangstüren je Profil), kommt als :class:`Facts` herein.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from .automation import MAX_AWAY_DELAY, parse_automation
from .automation_usage import unknown_profiles
from .away_proof import parse_proof_settings
from .exit_detection import parse_exit
from .homecoming import measuring
from .notify_events import NotifyEvent, enabled
from .presence_rules import (
    MODE_ALL,
    MODE_HA,
    OPT_DEFAULT_WAY,
    default_values,
    leaves_by_door,
    parse_presence_rules,
    triggered,
)
from .profiles import profile_ids, profile_info, profile_infos, profile_settings
from .returning import MAX_APPROACH_DELAY, RETURN_AUTO_ONLY, parse_return

ERROR = "error"
WARNING = "warning"
TIP = "tip"
LEVELS = (ERROR, WARNING, TIP)

# So viele Messungen braucht eine Empfehlung, bevor der Assistent sich darauf beruft
MIN_SAMPLES = 3

OP_SET = "set"
OP_ADD = "add"
OP_REMOVE = "remove"


@dataclass(frozen=True)
class Measured:
    """Ein Messwert: nötige Sekunden (mit Puffer), längste Messung und Anzahl Messungen."""

    seconds: int
    longest: int
    count: int


@dataclass(frozen=True)
class Facts:
    """Was nur Home Assistant weiß – für die Prüfung vorab eingesammelt."""

    # Personen mit einer Ortung (Koordinaten) – ohne den unsicheren Beleg „Tür + Signal“
    located: frozenset[str] = frozenset()
    # Personen mit Geofence- oder Vorlagen-Tracker (ADR 0022: „Home Assistant entscheidet“)
    geofenced: frozenset[str] = frozenset()
    # Personen mit einem Richtungs-Signal („nähert sich“, z. B. Nähe/Proximity)
    direction: frozenset[str] = frozenset()
    # Personen ohne bekannte Entfernung – eine Annäherung zählt für sie nie (ADR 0028)
    no_distance: frozenset[str] = frozenset()
    # Person -> wie oft „nähert sich“ weit weg von zuhause in 24 h (Sensor flattert, ADR 0028)
    approach_noise: Mapping[str, int] = field(default_factory=dict)

    def approaches(self, person: str) -> bool:
        """Kann bei dieser Person eine Annäherung zählen? (Richtung und Entfernung)"""
        return person in self.direction and person not in self.no_distance

    # Eingangstüren (Typ Tür) je Profil
    entry_doors: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    # Fenster (Typ Fenster) je Profil – für die Szenario-Vorschau
    windows: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    # Gemessen: nötige Eingangsverzögerung je Tür (Tür auf → unscharf, mit Puffer)
    entry_needed: Mapping[str, Measured] = field(default_factory=dict)
    # Gemessen: nötige Eingangsverzögerung je Person für „Unscharf mit Türbeleg“
    proof_needed: Mapping[str, Measured] = field(default_factory=dict)
    # Eingefrorene Ortungen je Person: Entität -> seit wie vielen Sekunden (0.64.0b5)
    frozen: Mapping[str, Mapping[str, float]] = field(default_factory=dict)
    # Anzeigenamen (Personen, Türen, Ortungen)
    names: Mapping[str, str] = field(default_factory=dict)
    # Widersprüche Home Assistant/Hauswacht der letzten 14 Tage (ADR 0022), aus ``summary``
    conflicts: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    conflict_minutes: int = 10
    # Gemessen: so viele Minuten braucht das Weggehen je Person (Tür -> alle Signale „weg“)
    leave_needed: Mapping[str, int] = field(default_factory=dict)
    # „Home Assistant entscheidet“ mit an/aus-Entität, die seit über 10 Minuten der Person in
    # Home Assistant widerspricht – Werte vermutlich verdreht (Nachtrag 0.68).
    # Person -> (ob „Werte umkehren“ gerade an ist, Zustand der Entität „on“/„off“)
    inverted: Mapping[str, tuple[bool, str]] = field(default_factory=dict)
    # Personen der Automatik (für „kein Weg gewählt“, Nachtrag 0.68)
    persons: tuple[str, ...] = ()

    def name(self, entity_id: str) -> str:
        return self.names.get(entity_id, entity_id)


# --- Texte ------------------------------------------------------------------------------------

TEXTS: Mapping[str, Mapping[str, Mapping[str, str]]] = {
    "window_short": {
        "de": {
            "text": "Profil {profile_name}: Das Bestätigungsfenster ({minutes} min) ist kürzer, "
            "als das Weggehen gemessen dauert – {persons}. Dann wird oft nicht scharf geschaltet.",
            "why": "Bei „Erweitert“ muss die Bestätigung (z. B. die Ortung draußen) "
            "innerhalb des Fensters nach dem ersten „weg“ kommen. Die Heimkehr-Beobachtung hat "
            "gemessen, wie lange es beim Weggehen dauert, bis alle Signale „weg“ sagen. Ist das "
            "Fenster kürzer, verfällt es, bevor die Person bestätigt ist. Alternative: für die "
            "Person „Einfach“ wählen – dann gibt es kein Fenster.",
        },
        "en": {
            "text": "Profile {profile_name}: the confirmation window ({minutes} min) is shorter "
            "than leaving takes as measured – {persons}. Then it often does not arm.",
            "why": "With “Advanced” the confirmation (e.g. the location outside) must "
            "come within the window after the first “away”. The homecoming observation measured "
            "how long it takes when leaving until all signals say “away”. If the window is "
            "shorter, it expires before the person is confirmed. Alternative: choose “Home "
            "Assistant decides” for the person – then there is no window.",
        },
    },
    "away_never": {
        "de": {
            "text": "Profil {profile_name}: {person} kann nie als weg erkannt werden – "
            "„Scharf, wenn alle weg“ schaltet dieses Profil nie.",
            "why": "Für {person} gibt es keine Ortung mit Koordinaten, und der unsichere Beleg "
            "„Tür + Signal“ ist für {person} aus. Ohne Beleg gilt niemand als weg – ein "
            "schlafendes Handy soll niemanden abwesend machen.",
        },
        "en": {
            "text": "Profile {profile_name}: {person} can never be detected as away – "
            "“arm when all away” never arms this profile.",
            "why": "There is no location with coordinates for {person}, and the uncertain proof "
            "“door + signal” is off for {person}. Without proof nobody counts as away – a "
            "sleeping phone must not make anyone absent.",
        },
    },
    "away_entity": {
        "de": {
            "text": "Profil {profile_name}: „Scharf, wenn alle weg“ folgt der Entität „{entity}“ "
            "– Hauswacht prüft dabei nicht selbst, ob wirklich alle weg sind.",
            "why": "Zeigt „{entity}“ den Zustand „{state}“, schaltet Hauswacht sofort "
            "scharf – egal, was Handys und Ortungen sagen. Ist jemand zuhause und die Entität "
            "irrt sich, gibt es einen Fehlalarm. Die Prüfung mit Beleg (ein schlafendes Handy "
            "macht niemanden abwesend) gilt hier nicht.",
        },
        "en": {
            "text": "Profile {profile_name}: “arm when all away” follows the entity “{entity}” – "
            "Hauswacht does not check itself whether everyone is really away.",
            "why": "When “{entity}” shows the state “{state}”, Hauswacht arms at once "
            "– whatever phones and locations say. If someone is home and the entity is "
            "wrong, there is a false alarm. The check with proof (a sleeping phone makes nobody "
            "absent) does not apply here.",
        },
    },
    "return_never": {
        "de": {
            "text": "Profil {profile_name}: „Bei Rückkehr“ greift für {person} nie.",
            "why": "Für {person} gibt es keine Ortung mit Koordinaten, und „Tür + Signal“ ist "
            "aus. {person} gilt deshalb nie als weg – und wer nie weg war, kommt auch nie heim.",
        },
        "en": {
            "text": "Profile {profile_name}: “On return” never applies to {person}.",
            "why": "There is no location with coordinates for {person}, and “door + signal” is "
            "off. {person} therefore never counts as away – and who was never away never "
            "comes home.",
        },
    },
    "auto_only_without_automation": {
        "de": {
            "text": "Profil {profile_name}: „Unscharf, nur wenn automatisch scharf“ greift nie.",
            "why": "Das Profil hat keine Automatik (keine Uhrzeit, kein Zeitplan, kein „Scharf, "
            "wenn alle weg“). Es wird also nie automatisch scharf – und damit bei Rückkehr nie "
            "unscharf.",
        },
        "en": {
            "text": "Profile {profile_name}: “disarm only if armed automatically” never applies.",
            "why": "The profile has no automation (no time, no schedule, no “arm when all "
            "away”). It is never armed automatically – so it is never disarmed on return.",
        },
    },
    "return_without_door": {
        "de": {
            "text": "Profil {profile_name}: „{mode}“ braucht eine Eingangstür – "
            "das Profil hat keine.",
            "why": "Diese Auswahl wartet auf das Öffnen einer Eingangstür (Melder vom Typ Tür in "
            "den Meldergruppen des Profils). Ohne Tür passiert bei Rückkehr nichts.",
        },
        "en": {
            "text": "Profile {profile_name}: “{mode}” needs an entry door – the profile has none.",
            "why": "This option waits for an entry door to open (a sensor of type door in the "
            "profile's sensor groups). Without a door nothing happens on return.",
        },
    },
    "entry_too_short": {
        "de": {
            "text": "Profil {profile_name}: Eingangsverzögerung {delay} s ist kürzer als gemessen "
            "nötig ({needed} s).",
            "why": "An der Tür {door} hat das Unscharfschalten bis zu {longest} s gedauert "
            "({count} Messungen). Mit Puffer sind das {needed} s. Ist die Zeit zu knapp, gibt es "
            "Fehlalarme beim Heimkommen.",
        },
        "en": {
            "text": "Profile {profile_name}: entry delay {delay} s is shorter than measured "
            "({needed} s).",
            "why": "At the door {door} disarming took up to {longest} s ({count} "
            "measurements). With a buffer that is {needed} s. If the time is too short, coming "
            "home causes false alarms.",
        },
    },
    "proof_too_short": {
        "de": {
            "text": "Profil {profile_name}: Eingangsverzögerung {delay} s reicht für den Türbeleg "
            "von {person} nicht ({needed} s).",
            "why": "Das Handy von {person} hat nach dem Öffnen der Tür bis zu {longest} s "
            "gebraucht, um „zuhause“ zu melden ({count} Heimkehrten). Bei „{mode}“ entscheidet "
            "genau dieses Signal – kommt es nach dem Ende der Eingangsverzögerung, gibt es Alarm.",
        },
        "en": {
            "text": "Profile {profile_name}: entry delay {delay} s is too short for the door proof "
            "of {person} ({needed} s).",
            "why": "After the door opened, the phone of {person} took up to {longest} s to "
            "report “home” ({count} homecomings). With “{mode}” exactly this signal decides – "
            "if it comes after the entry delay ends, the alarm goes off.",
        },
    },
    "approach_without_direction": {
        "de": {
            "text": "Profil {profile_name}: „Eingangsverzögerung bei Annäherung“ greift nie.",
            "why": "Keine Person aus „Bei Rückkehr“ hat ein Richtungs-Signal (z. B. Nähe mit "
            "„nähert sich“). Ohne dieses Signal wird die Eingangsverzögerung nie verlängert.",
        },
        "en": {
            "text": "Profile {profile_name}: “entry delay when approaching” never applies.",
            "why": "No person in “On return” has a direction signal (e.g. proximity with "
            "“towards”). Without that signal the entry delay is never extended.",
        },
    },
    "location_frozen": {
        "de": {
            "text": "{person}: Die Ortung „{entity}“ meldet seit {duration} exakt dieselbe "
            "Position außerhalb von Zuhause – Hauswacht zählt sie nicht als Beleg für „weg“.",
            "why": "Eine echte Ortung schwankt immer ein wenig. Exakt gleiche Koordinaten über so "
            "lange Zeit deuten auf einen vorgetäuschten Standort oder eine hängende App hin. "
            "Damit niemand fälschlich als weg gilt (und das Haus scharf wird, obwohl jemand da "
            "ist), ignoriert Hauswacht diese Ortung, bis sie sich wieder bewegt. Ist sie dauerhaft "
            "falsch, nimm sie unter System → Anwesenheit aus den Signalen der Person.",
        },
        "en": {
            "text": "{person}: the location “{entity}” has reported exactly the same position "
            "outside home for {duration} – Hauswacht does not count it as proof of “away”.",
            "why": "A real location always varies a little. Exactly the same coordinates for "
            "that long point to a faked location or a stuck app. So that nobody counts as away "
            "by mistake (and the house is armed while someone is there), Hauswacht ignores this "
            "location until it moves again. If it is permanently wrong, remove it from the "
            "person's signals under System → Presence.",
        },
    },
    "presence_conflicts": {
        "de": {
            "text": "{person}: In den letzten 14 Tagen {count}× länger als {minutes} min "
            "widersprüchlich – {what}.",
            "why": "Häufigster Grund: {reason} Der längste Widerspruch dauerte {longest} min. "
            "{tip}",
        },
        "en": {
            "text": "{person}: contradictory {count}× for longer than {minutes} min in the last "
            "14 days – {what}.",
            "why": "Most common reason: {reason} The longest contradiction lasted {longest} min. "
            "{tip}",
        },
    },
    "way_ha_suggested": {
        "de": {
            "text": "{person}: Die Anwesenheit kommt von einem Geofence oder einer Vorlage – "
            "„Einfach“ passt besser.",
            "why": "Bei „Erweitert“ prüft Hauswacht die Ortung selbst. Ein Geofence "
            "(z. B. Apple Home) oder ein Vorlagen-Tracker mit festen Koordinaten liefert dafür oft "
            "keinen brauchbaren Beleg – dann gilt {person} nie als weg, und nichts schaltet. Mit "
            "„Einfach“ folgt Hauswacht der Person in Home Assistant.",
        },
        "en": {
            "text": "{person}: presence comes from a geofence or a template – “Simple” fits "
            "better.",
            "why": "With “Advanced”, Hauswacht checks the location itself. A geofence "
            "(e.g. Apple Home) or a template tracker with fixed coordinates often gives no usable "
            "proof – then {person} never counts as away and nothing switches. With “Simple”, "
            "Hauswacht simply follows the person in Home Assistant.",
        },
    },
    "values_inverted": {
        "de": {
            "text": "{person}: „{entity}“ sagt seit über 10 Minuten das Gegenteil der Person in "
            "Home Assistant – sind die Werte verdreht?",
            "why": "„{entity}“ zeigt {state}. Für Hauswacht heißt das {says}, die Person in Home "
            "Assistant ist aber {person_says}. Ist die Entität bei Abwesenheit „an“ (z. B. ein "
            "Helfer „{person} weg“), muss „Werte umkehren (an = weg)“ angehakt sein – sonst "
            "schaltet „Scharf, wenn alle weg“, während alle zuhause sind.",
        },
        "en": {
            "text": "{person}: “{entity}” has said the opposite of the person in Home Assistant "
            "for more than 10 minutes – are the values inverted?",
            "why": "“{entity}” shows {state}. For Hauswacht that means {says}, but the person in "
            "Home Assistant is {person_says}. If the entity is “on” when away (e.g. a helper "
            "“{person} away”), “Invert values (on = away)” must be ticked – otherwise “arm when "
            "everyone is away” arms while everyone is home.",
        },
    },
    "automation_mixed": {
        "de": {
            "text": "„{name}“ schaltet nach Uhrzeit und wenn alle weg sind – bitte eines wählen.",
            "why": "Ab 0.68 schaltet ein Profil entweder nach Uhrzeit (oder Zeitplan) oder wenn "
            "alle weg sind. „{name}“ läuft vorerst weiter wie bisher; öffne das Profil und "
            "wähle unter „Was schaltet von selbst?“ eine Art – erst dann lässt es sich wieder "
            "speichern. Für beides zwei Profile anlegen, z. B. „Nacht“ (22–07 Uhr) und "
            "„Abwesend“ (alle weg).",
        },
        "en": {
            "text": "“{name}” arms by time and when everyone is away – please choose one.",
            "why": "From 0.68 a profile arms either by time (or schedule) or when everyone is "
            "away. “{name}” keeps working as before for now; open the profile and choose one "
            "kind under “What switches by itself?” – only then can it be saved again. For both, "
            "create two profiles, e.g. “Night” (22–07) and “Away” (everyone away).",
        },
    },
    "way_unset": {
        "de": {
            "text": "Für {persons} ist kein Weg gewählt – sie laufen über „Erweitert – Hauswacht "
            "bestätigt“.",
            "why": "Das ist bei Installationen von vor 0.67 der Standard. „Erweitert“ verlangt "
            "zusätzlich einen Beleg (z. B. Ortung draußen) und ist so langsam wie das langsamste "
            "Signal. Für die meisten reicht „Einfach – Home Assistant entscheidet“: Hauswacht "
            "folgt dann der Person in Home Assistant. Unter System → Anwesenheit änderst du das.",
        },
        "en": {
            "text": "No way is chosen for {persons} – they use “Advanced – Hauswacht confirms”.",
            "why": "That is the default for installations from before 0.67. “Advanced” also "
            "needs proof (e.g. a location outside) and is as slow as the slowest signal. For most "
            "people “Simple – Home Assistant decides” is enough: Hauswacht then follows the "
            "person in Home Assistant. Change it under System → Presence.",
        },
    },
    "person_trigger": {
        "de": {
            "text": "{person}: Ob {person} zuhause oder weg ist, entscheidet „{entity}“ "
            "(„Einfach“).",
            "why": "Zeigt „{entity}“ einen „weg“-Wert ({state}), gilt {person} als weg – ohne "
            "Beleg, egal was Handy und Ortung sagen. Das ist gewollt, wenn deine eigene "
            "Erkennung zuverlässig ist. Irrt sie sich, kann „Scharf, wenn alle weg“ scharf "
            "schalten, obwohl {person} zuhause ist.",
        },
        "en": {
            "text": "{person}: whether {person} is home or away is decided by “{entity}” "
            "(“Simple”).",
            "why": "When “{entity}” shows an “away” value ({state}), {person} counts as away – "
            "without proof, whatever phone and location say. That is intended if your own "
            "detection is reliable. If it is wrong, “arm when everyone is away” may arm although "
            "{person} is home.",
        },
    },
    "exit_no_inside": {
        "de": {
            "text": "Profil {profile_name}: Die Ausgangserkennung läuft ohne Melder im Haus – auch "
            "ein Einbruch durch die Eingangstür gibt erst nach {m} min Alarm, solange jemand "
            "zuhause ist.",
            "why": "Ohne Melder im Haus kann Hauswacht nicht unterscheiden, ob jemand von innen "
            "kam. Die Nachricht mit „Alarm jetzt“ kommt sofort, die Sirene erst nach der "
            "Wartezeit. Ein Bewegungsmelder im Flur oder an der Treppe oder das Treppenlicht als "
            "„Melder im Haus“ beschränkt die Wartezeit auf Öffnungen von innen.",
        },
        "en": {
            "text": "Profile {profile_name}: exit detection runs without a sensor in the house – "
            "a break-in through the entry door also only gives an alarm after {m} min while "
            "someone is home.",
            "why": "Without a sensor in the house Hauswacht cannot tell whether someone came from "
            "inside. The message with “Alarm now” comes immediately, the siren only after the "
            "waiting time. A motion sensor in the hallway or on the stairs or the stair light as "
            "“sensor in the house” limits the waiting time to openings from inside.",
        },
    },
    "exit_no_delay": {
        "de": {
            "text": "Profil {profile_name}: Die Ausgangserkennung ist an, aber das Profil hat "
            "keine Eingangsverzögerung – sie greift so nie.",
            "why": "Die stille Wartezeit ersetzt die Eingangsverzögerung. Ohne sie löst eine "
            "Eingangstür sofort aus, und es gibt nichts aufzuschieben.",
        },
        "en": {
            "text": "Profile {profile_name}: exit detection is on, but the profile has no entry "
            "delay – so it never applies.",
            "why": "The silent waiting time replaces the entry delay. Without it an entry door "
            "triggers immediately and there is nothing to postpone.",
        },
    },
    "away_persons_ignored": {
        "de": {
            "text": "Profil {profile_name}: Die Personen bei „Scharf, wenn alle weg“ werden "
            "nicht beachtet – es gilt der eigene Auslöser „{entity}“.",
            "why": "Ist ein eigener Auslöser gesetzt, entscheidet nur er, ob in diesem Profil alle "
            "weg sind. Die angehakten Personen ({persons}) und ihre Signale unter Anwesenheit "
            "spielen dafür keine Rolle. Das ist kein Fehler, aber leicht misszuverstehen.",
        },
        "en": {
            "text": "Profile {profile_name}: the persons in “arm when all away” are ignored – the "
            "own trigger “{entity}” applies.",
            "why": "When an own trigger is set, only it decides whether everyone is away in this "
            "profile. The ticked persons ({persons}) and their signals under Presence play no "
            "part in that. This is not an error, but easy to misunderstand.",
        },
    },
    "presence_unused": {
        "de": {
            "text": "{person}: Die Einstellungen unter Anwesenheit wirken zurzeit nirgends.",
            "why": "{person} steht in keinem Profil bei „Scharf, wenn alle weg“ (ohne eigenen "
            "Auslöser) und bei keinem „Bei Rückkehr“, und die Heimkehr-Beobachtung misst "
            "{person} nicht. Signale, Haken und „Weggehen erkennen“ ändern so nichts.",
        },
        "en": {
            "text": "{person}: the settings under Presence currently have no effect anywhere.",
            "why": "{person} is not in “arm when all away” of any profile (without an own "
            "trigger), not in any “On return”, and the homecoming observation does not measure "
            "{person}. Signals, ticks and “detect leaving” therefore change nothing.",
        },
    },
    "weak_not_needed": {
        "de": {
            "text": "{person}: „Tür + Signal“ ist an, obwohl es eine Ortung gibt.",
            "why": "Der unsichere Beleg ist für Personen ohne Ortung gedacht. Mit Ortung reicht "
            "der sichere Beleg; „Tür + Signal“ kann dann ein schlafendes Handy fälschlich als "
            "weg zählen.",
        },
        "en": {
            "text": "{person}: “door + signal” is on although there is a location.",
            "why": "The uncertain proof is meant for persons without a location. With a "
            "location the safe proof is enough; “door + signal” can then count a sleeping "
            "phone as away by mistake.",
        },
    },  # Automationen mit Hauswacht (ADR 0026) – nur Hinweis, Hauswacht ändert keine Automation
    "approach_noise": {
        "de": {
            "text": "{person}: Der Richtungssensor meldete in 24 h {count}× „nähert sich“, obwohl "
            "{person} weit weg war.",
            "why": "Das ist meist GPS-Zittern (z. B. bei der Arbeit). Hauswacht zählt solche "
            "Annäherungen nicht (Höchstentfernung im Profil), aber der Sensor ist unruhig. "
            "Abhilfe: In der Integration „Nähe“ die Toleranz erhöhen, z. B. auf 100–200 m "
            "(Einstellungen → Geräte & Dienste → Nähe → Konfigurieren).",
        },
        "en": {
            "text": "{person}: the direction sensor reported “towards” {count}× in 24 h although "
            "{person} was far away.",
            "why": "That is usually GPS jitter (e.g. at work). Hauswacht does not count such "
            "approaches (maximum distance in the profile), but the sensor is restless. Remedy: "
            "raise the tolerance in the Proximity integration, e.g. to 100–200 m (Settings → "
            "Devices & services → Proximity → Configure).",
        },
    },
    "approach_no_distance": {
        "de": {
            "text": "Profil {profile_name}: Für {person} ist keine Entfernung bekannt – eine "
            "Annäherung verlängert die Eingangsverzögerung bei {person} nie.",
            "why": "Seit 0.73 zählt eine Annäherung nur in der Nähe (Höchstentfernung). Die "
            "Entfernung kommt aus der Integration „Nähe“, aus der Ortung der Person oder aus "
            "einem eigenen Entfernungs-Sensor. Eintragen unter System → Anwesenheit → "
            "{person} → „Entfernung für die Annäherung“.",
        },
        "en": {
            "text": "Profile {profile_name}: no distance is known for {person} – an approach "
            "never extends the entry delay for {person}.",
            "why": "Since 0.73 an approach only counts nearby (maximum distance). The distance "
            "comes from the Proximity integration, the person's location or your own distance "
            "sensor. Enter it under System → Presence → {person} → “Distance for approaching”.",
        },
    },
    "push_entry_off": {
        "de": {
            "text": "Der Push-Knopf „Unscharf schalten“ ist an, die Nachricht „Tür geöffnet“ "
            "aber aus.",
            "why": "Beim Öffnen einer Eingangstür kommt dann keine Nachricht – „Unscharf "
            "schalten“ und „Reinlassen“ gibt es erst mit dem Alarm, also zu spät. Einschalten "
            "unter Benachrichtigungen → Empfänger und Ereignisse bearbeiten → „Tür geöffnet "
            "(Eingangsverzögerung)“.",
        },
        "en": {
            "text": "The push button “Disarm” is on, but the message “Door opened” is off.",
            "why": "When an entry door opens no message arrives – “Disarm” and “Let in” only "
            "come with the alarm, i.e. too late. Switch it on under Notifications → Edit "
            "recipients and events → “Door opened (entry delay)”.",
        },
    },
    "automation_profile_unknown": {
        "de": {
            "text": "„{automation}“ fragt nach dem Profil „{profile_name}“ – das gibt es nicht.",
            "why": "Dann tut die Automation still nichts, z. B. wird die Tür nicht "
            "abgeschlossen. Ist das Profil umbenannt oder gelöscht? Den Namen in der "
            "Automation anpassen (Einstellungen → Automationen) – Hauswacht ändert keine "
            "Automationen.",
        },
        "en": {
            "text": "“{automation}” asks for the profile “{profile_name}” – it does not exist.",
            "why": "Then the automation silently does nothing, e.g. the door is not locked. "
            "Was the profile renamed or deleted? Change the name in the automation (Settings → "
            "Automations) – Hauswacht does not change automations.",
        },
    },
    "automation_profile_renamed": {
        "de": {
            "text": "„{automation}“ nutzt noch den alten Namen „{profile_name}“ – nach dem "
            "Speichern heißt das Profil „{new}“.",
            "why": "Die Automation vergleicht den Profilnamen und würde danach still nichts mehr "
            "tun. Nach dem Speichern den Namen in der Automation anpassen – Hauswacht ändert "
            "keine Automationen.",
        },
        "en": {
            "text": "“{automation}” still uses the old name “{profile_name}” – after saving the "
            "profile is called “{new}”.",
            "why": "The automation compares the profile name and would then silently do "
            "nothing. After saving, change the name in the automation – Hauswacht does not "
            "change automations.",
        },
    },
    "automation_entity_missing": {
        "de": {
            "text": "„{automation}“ nutzt {entity} – diese Entität gibt es nicht (mehr).",
            "why": "Vielleicht wurde sie umbenannt oder ein Bereich gelöscht. Die Automation "
            "anpassen (Einstellungen → Automationen) – Hauswacht ändert keine Automationen.",
        },
        "en": {
            "text": "“{automation}” uses {entity} – this entity does not exist (any more).",
            "why": "Maybe it was renamed or an area was deleted. Change the automation "
            "(Settings → Automations) – Hauswacht does not change automations.",
        },
    },
}

FIX_TEXTS: Mapping[str, Mapping[str, str]] = {
    "remove_away_person": {
        "de": "{person} aus „Scharf, wenn alle weg“ nehmen",
        "en": "Remove {person} from “arm when all away”",
    },
    "allow_weak": {
        "de": "Für {person} „Tür + Signal“ erlauben (unsicher)",
        "en": "Allow “door + signal” for {person} (uncertain)",
    },
    "remove_return_person": {
        "de": "{person} aus „Bei Rückkehr“ nehmen",
        "en": "Remove {person} from “On return”",
    },
    "set_entry_delay": {
        "de": "Eingangsverzögerung auf {value} s setzen",
        "en": "Set entry delay to {value} s",
    },
    "set_approach_delay": {
        "de": "Eingangsverzögerung nach Annäherung auf {value} s setzen (nur wer sich "
        "genähert hat)",
        "en": "Set entry delay after approaching to {value} s (only for whoever approached)",
    },
    "set_entry_delay_all": {
        "de": "Eingangsverzögerung für alle auf {value} s setzen – gilt auch für Einbrecher",
        "en": "Set entry delay for everyone to {value} s – also applies to burglars",
    },
    "approach_off": {
        "de": "Verlängerung bei Annäherung ausschalten",
        "en": "Turn off the extension when approaching",
    },
    "clear_away_persons": {
        "de": "Personen bei „Scharf, wenn alle weg“ abwählen (sie werden ohnehin nicht beachtet)",
        "en": "Untick the persons in “arm when all away” (they are ignored anyway)",
    },
    "weak_off": {
        "de": "„Tür + Signal“ für {person} ausschalten",
        "en": "Turn off “door + signal” for {person}",
    },
    "window_set": {
        "de": "Bestätigungsfenster auf {value} min setzen",
        "en": "Set the confirmation window to {value} min",
    },
    "way_ha": {
        "de": "Für {person} „Einfach“ wählen (die Person selbst)",
        "en": "Choose “Simple” for {person} (the person itself)",
    },
    "invert_on": {
        "de": "Für {person} „Werte umkehren (an = weg)“ anhaken",
        "en": "Tick “Invert values (on = away)” for {person}",
    },
    "invert_off": {
        "de": "Für {person} „Werte umkehren“ abhaken",
        "en": "Untick “Invert values” for {person}",
    },
}

MODE_NAMES: Mapping[str, Mapping[str, str]] = {
    "door": {"de": "Unscharf mit Türbeleg", "en": "Disarm with door proof"},
    "passage": {"de": "Reinlassen", "en": "Let in"},
}


def _lang(language: str) -> str:
    return "de" if language == "de" else "en"


def _fix(  # noqa: PLR0913
    kind: str,
    lang: str,
    *,
    profile: str | None,
    path: str,
    op: str,
    value: Any,
    weakens: bool = False,
    current: Any = None,
    **values: Any,
) -> dict[str, Any]:
    return {
        "label": FIX_TEXTS[kind][lang].format(value=value, **values),
        "profile": profile,
        "path": path,
        "op": op,
        "value": value,
        "current": current,  # bisheriger Wert (nur bei "set") – für die Vorschau „vorher → nachher“
        "weakens": weakens,
    }


def _finding(  # noqa: PLR0913
    code: str,
    level: str,
    lang: str,
    *,
    key: str,
    profile: str | None = None,
    fixes: list[dict[str, Any]] | None = None,
    **values: Any,
) -> dict[str, Any]:
    texts = TEXTS[code][lang]
    return {
        "code": code,
        "key": key,
        "level": level,
        "profile": profile,
        "text": texts["text"].format(**values),
        "why": texts["why"].format(**values),
        "fixes": fixes or [],
    }


# --- Prüfungen je Profil -------------------------------------------------------------------


def _away(
    options: Mapping[str, Any], pid: str, facts: Facts, lang: str, pname: str
) -> list[dict[str, Any]]:
    weak = parse_proof_settings(options).weak | leaves_by_door(options)
    auto = parse_automation(options, pid)
    if auto.away_entity:
        entity_found = [
            _finding(
                "away_entity",
                WARNING,
                lang,
                key=pid,
                profile=pid,
                profile_name=pname,
                entity=facts.name(auto.away_entity),
                state=auto.away_entity_state,
            )
        ]
        if auto.away_persons:
            entity_found.append(
                _finding(
                    "away_persons_ignored",
                    TIP,
                    lang,
                    key=pid,
                    profile=pid,
                    profile_name=pname,
                    entity=facts.name(auto.away_entity),
                    persons=", ".join(facts.name(p) for p in auto.away_persons),
                    fixes=[
                        _fix(
                            "clear_away_persons",
                            lang,
                            profile=pid,
                            path="automation.auto_away_persons",
                            op=OP_SET,
                            value=[],
                            current=list(auto.away_persons),
                        )
                    ],
                )
            )
        return entity_found
    found = _window_short(options, pid, facts, lang, pname)
    ha = {p for p, r in parse_presence_rules(options).items() if r.mode == MODE_HA}
    for person in auto.away_persons:
        if person in facts.located or person in weak or person in ha:
            continue
        name = facts.name(person)
        found.append(
            _finding(
                "away_never",
                ERROR,
                lang,
                key=f"{pid}:{person}",
                profile=pid,
                profile_name=pname,
                person=name,
                fixes=[
                    _fix(
                        "remove_away_person",
                        lang,
                        profile=pid,
                        path="automation.auto_away_persons",
                        op=OP_REMOVE,
                        value=person,
                        person=name,
                    ),
                    _fix(
                        "allow_weak",
                        lang,
                        profile=None,
                        path="away_proof_weak",
                        op=OP_ADD,
                        value=person,
                        weakens=True,
                        person=name,
                    ),
                ],
            )
        )
    return found


def _window_short(
    options: Mapping[str, Any], pid: str, facts: Facts, lang: str, pname: str
) -> list[dict[str, Any]]:
    """Bestätigungsfenster kürzer, als das Weggehen gemessen dauert (ADR 0022) – nur für
    Personen mit Beleg; „Home Assistant entscheidet“ hat kein Fenster."""
    auto = parse_automation(options, pid)
    rules = parse_presence_rules(options)
    slow = {
        p: need
        for p in auto.away_persons
        if (need := facts.leave_needed.get(p)) is not None
        and need > auto.away_delay
        and not (p in rules and rules[p].mode == MODE_HA)
    }
    if not slow:
        return []
    value = min(max(slow.values()), MAX_AWAY_DELAY)
    persons = ", ".join(f"{facts.name(p)} ({m} min)" for p, m in sorted(slow.items()))
    return [
        _finding(
            "window_short",
            WARNING,
            lang,
            key=pid,
            profile=pid,
            profile_name=pname,
            minutes=auto.away_delay,
            persons=persons,
            fixes=[
                _fix(
                    "window_set",
                    lang,
                    profile=pid,
                    path="automation.auto_away_delay",
                    op=OP_SET,
                    value=value,
                    current=auto.away_delay,
                )
            ],
        )
    ]


def _return(
    options: Mapping[str, Any], pid: str, facts: Facts, lang: str, pname: str
) -> list[dict[str, Any]]:
    back = parse_return(options, pid)
    if not back.active:
        return []
    found: list[dict[str, Any]] = []
    weak = parse_proof_settings(options).weak | leaves_by_door(options)
    for person in back.persons:
        if person in facts.located or person in weak:
            continue
        name = facts.name(person)
        found.append(
            _finding(
                "return_never",
                WARNING,
                lang,
                key=f"{pid}:{person}",
                profile=pid,
                profile_name=pname,
                person=name,
                fixes=[
                    _fix(
                        "remove_return_person",
                        lang,
                        profile=pid,
                        path="return.persons",
                        op=OP_REMOVE,
                        value=person,
                        person=name,
                    ),
                    _fix(
                        "allow_weak",
                        lang,
                        profile=None,
                        path="away_proof_weak",
                        op=OP_ADD,
                        value=person,
                        weakens=True,
                        person=name,
                    ),
                ],
            )
        )
    if back.mode == RETURN_AUTO_ONLY and not parse_automation(options, pid).enabled:
        found.append(
            _finding(
                "auto_only_without_automation",
                ERROR,
                lang,
                key=pid,
                profile=pid,
                profile_name=pname,
            )
        )
    if back.with_door and not facts.entry_doors.get(pid):
        found.append(
            _finding(
                "return_without_door",
                ERROR,
                lang,
                key=pid,
                profile=pid,
                profile_name=pname,
                mode=MODE_NAMES[back.mode][lang],
            )
        )
    if back.extends and not any(p in facts.direction for p in back.persons):
        found.append(
            _finding(
                "approach_without_direction",
                WARNING,
                lang,
                key=pid,
                profile=pid,
                profile_name=pname,
                fixes=[
                    _fix(
                        "approach_off",
                        lang,
                        profile=pid,
                        path="return.approach_delay",
                        op=OP_SET,
                        value=0,
                        current=back.approach_delay,
                    )
                ],
            )
        )
    return found


def _exit(options: Mapping[str, Any], pid: str, lang: str, pname: str) -> list[dict[str, Any]]:
    """Ausgangserkennung (ADR 0014): ohne Eingangsverzögerung wirkungslos, ohne Melder im Haus
    verzögert sie auch einen Einbruch."""
    config = parse_exit(options, pid)
    if not config.enabled:
        return []
    if not profile_settings(options, pid)["entry_delay"]:
        return [_finding("exit_no_delay", ERROR, lang, key=pid, profile=pid, profile_name=pname)]
    if not config.inside:
        return [
            _finding(
                "exit_no_inside",
                WARNING,
                lang,
                key=pid,
                profile=pid,
                profile_name=pname,
                m=config.wait,
            )
        ]
    return []


def _delays(
    options: Mapping[str, Any], pid: str, facts: Facts, lang: str, pname: str
) -> list[dict[str, Any]]:
    delay = profile_settings(options, pid)["entry_delay"]
    found: list[dict[str, Any]] = []
    doors = [
        (door, m)
        for door in facts.entry_doors.get(pid, ())
        if (m := facts.entry_needed.get(door)) is not None and m.count >= MIN_SAMPLES
    ]
    if doors:
        door, measured = max(doors, key=lambda d: d[1].seconds)
        if measured.seconds > delay:
            found.append(
                _finding(
                    "entry_too_short",
                    WARNING,
                    lang,
                    key=pid,
                    profile=pid,
                    profile_name=pname,
                    delay=delay,
                    needed=measured.seconds,
                    longest=measured.longest,
                    count=measured.count,
                    door=facts.name(door),
                    fixes=[
                        _fix(
                            "set_entry_delay",
                            lang,
                            profile=pid,
                            path="entry_delay",
                            op=OP_SET,
                            value=measured.seconds,
                            weakens=True,
                            current=delay,
                        )
                    ],
                )
            )
    back = parse_return(options, pid)
    if not back.with_door or not facts.entry_doors.get(pid):
        return found
    persons = [
        (p, m)
        for p in back.persons
        if (m := facts.proof_needed.get(p)) is not None and m.count >= MIN_SAMPLES
    ]
    if not persons:
        return found

    # Mit Richtungs-Signal zählt die Eingangsverzögerung nach Annäherung, wenn sie länger ist
    # (0.70.2) – sie gilt nur für Personen, die sich vorher genähert haben
    def needed_over(item: tuple[str, Measured]) -> float:
        person, m = item
        usable = max(delay, back.approach_delay) if facts.approaches(person) else delay
        return m.seconds - usable

    person, measured = max(persons, key=needed_over)
    if needed_over((person, measured)) > 0:
        entry_fix = _fix(
            "set_entry_delay_all" if facts.approaches(person) else "set_entry_delay",
            lang,
            profile=pid,
            path="entry_delay",
            op=OP_SET,
            value=measured.seconds,
            weakens=True,
            current=delay,
        )
        fixes = [entry_fix]
        if facts.approaches(person) and measured.seconds <= MAX_APPROACH_DELAY:
            fixes.insert(
                0,
                _fix(
                    "set_approach_delay",
                    lang,
                    profile=pid,
                    path="return.approach_delay",
                    op=OP_SET,
                    value=measured.seconds,
                    current=back.approach_delay,
                ),
            )
        found.append(
            _finding(
                "proof_too_short",
                WARNING,
                lang,
                key=pid,
                profile=pid,
                profile_name=pname,
                delay=delay,
                needed=measured.seconds,
                longest=measured.longest,
                count=measured.count,
                person=facts.name(person),
                mode=MODE_NAMES[back.mode][lang],
                fixes=fixes,
            )
        )
    return found


def _duration(seconds: float, lang: str) -> str:
    hours = int(seconds // 3600)
    if hours < 48:
        return f"{hours} Stunden" if lang == "de" else f"{hours} hours"
    days = hours // 24
    return f"{days} Tagen" if lang == "de" else f"{days} days"


def _frozen(facts: Facts, lang: str) -> list[dict[str, Any]]:
    return [
        _finding(
            "location_frozen",
            WARNING,
            lang,
            key=entity,
            person=facts.name(person),
            entity=facts.name(entity),
            duration=_duration(seconds, lang),
        )
        for person in sorted(facts.frozen)
        for entity, seconds in sorted(facts.frozen[person].items())
    ]


USE_AWAY = "away"  # „Scharf, wenn alle weg“
USE_AWAY_IGNORED = "away_ignored"  # angehakt, aber das Profil hat einen eigenen Auslöser
USE_RETURN = "return"  # „Bei Rückkehr“
USE_OBSERVE = "observe"  # Heimkehr-Beobachtung


def person_uses(options: Mapping[str, Any], person: str) -> list[tuple[str, str | None]]:
    """Wofür die Anwesenheit einer Person zählt: (Art, Profil-ID oder None)."""
    uses: list[tuple[str, str | None]] = []
    for pid in profile_ids(options):
        auto = parse_automation(options, pid)
        if person in auto.away_persons:
            uses.append((USE_AWAY_IGNORED if auto.away_entity else USE_AWAY, pid))
        back = parse_return(options, pid)
        if back.active and person in back.persons:
            uses.append((USE_RETURN, pid))
    observed = options.get("homecoming_persons", [])
    if measuring(options) and isinstance(observed, list) and person in observed:
        uses.append((USE_OBSERVE, None))
    return uses


def _configured_persons(options: Mapping[str, Any]) -> list[str]:
    """Personen, für die unter Anwesenheit etwas eingestellt ist (Signale oder Regeln)."""
    signals = options.get("homecoming_signals", {})
    found = [p for p, e in signals.items() if e] if isinstance(signals, Mapping) else []
    found.extend(parse_presence_rules(options))
    return sorted({p for p in found if isinstance(p, str)})


def _default_away(entity_id: str | None) -> tuple[str, ...]:
    """Standard-„weg“-Werte einer Entität (z. B. „off“ bei einem Schalter) – für die Anzeige."""
    defaults = default_values(entity_id or "")
    return defaults[1] if defaults is not None else ()


def _push_entry(options: Mapping[str, Any], lang: str) -> list[dict[str, Any]]:
    """Push-Knopf an, aber „Tür geöffnet“ aus: die Knöpfe kommen erst mit dem Alarm (0.72)."""
    if options.get("push_disarm") is not True:
        return []
    if enabled(options, NotifyEvent.ENTRY, push_disarm=True):
        return []
    return [_finding("push_entry_off", WARNING, lang, key="push_entry_off")]


def _approach_checks(options: Mapping[str, Any], facts: Facts, lang: str) -> list[dict[str, Any]]:
    """Annäherung (ADR 0028): flatternder Richtungssensor, Annäherung ohne Entfernung."""
    found: list[dict[str, Any]] = []
    for person, count in sorted(facts.approach_noise.items()):
        found.append(
            _finding(
                "approach_noise",
                WARNING,
                lang,
                key=f"approach_noise:{person}",
                person=facts.name(person),
                count=count,
            )
        )
    for pid in profile_ids(options):
        back = parse_return(options, pid)
        if not back.extends:
            continue
        for person in back.persons:
            if person in facts.direction and person in facts.no_distance:
                found.append(
                    _finding(
                        "approach_no_distance",
                        TIP,
                        lang,
                        key=f"approach_no_distance:{pid}:{person}",
                        profile=pid,
                        person=facts.name(person),
                        profile_name=profile_info(options, pid).name,
                    )
                )
    return found


def _system(options: Mapping[str, Any], facts: Facts, lang: str) -> list[dict[str, Any]]:
    found = _frozen(facts, lang)
    found.extend(_push_entry(options, lang))
    found.extend(_approach_checks(options, facts, lang))
    found.extend(_conflicts(facts, lang))
    rules = parse_presence_rules(options)
    for person, rule in sorted(triggered(options).items()):
        if rule.trigger == person:
            continue  # die Person selbst: der normale Weg (ADR 0022), kein Hinweis
        found.append(
            _finding(
                "person_trigger",
                TIP,
                lang,
                key=person,
                person=facts.name(person),
                entity=facts.name(rule.trigger or ""),
                state=", ".join(rule.trigger_away or _default_away(rule.trigger)) or "–",
            )
        )
    for person in sorted(facts.geofenced):
        if rules.get(person) is not None and rules[person].mode == MODE_HA:
            continue
        name = facts.name(person)
        found.append(
            _finding(
                "way_ha_suggested",
                WARNING,
                lang,
                key=person,
                person=name,
                fixes=[
                    _fix(
                        "way_ha",
                        lang,
                        profile=None,
                        path="presence_way",
                        op=OP_SET,
                        value=person,
                        person=name,
                    )
                ],
            )
        )
    found.extend(_inverted(options, facts, lang))
    found.extend(_way_unset(options, facts, lang))
    for person in _configured_persons(options):
        if any(kind != USE_AWAY_IGNORED for kind, _pid in person_uses(options, person)):
            continue
        found.append(_finding("presence_unused", TIP, lang, key=person, person=facts.name(person)))
    for person in sorted(parse_proof_settings(options).weak):
        if person not in facts.located:
            continue
        name = facts.name(person)
        found.append(
            _finding(
                "weak_not_needed",
                TIP,
                lang,
                key=person,
                person=name,
                fixes=[
                    _fix(
                        "weak_off",
                        lang,
                        profile=None,
                        path="away_proof_weak",
                        op=OP_REMOVE,
                        value=person,
                        person=name,
                    )
                ],
            )
        )
    return found


ON_OFF: Mapping[str, Mapping[str, str]] = {
    "de": {"on": "„an“", "off": "„aus“"},
    "en": {"on": "“on”", "off": "“off”"},
}
SAYS: Mapping[str, Mapping[bool, str]] = {
    "de": {True: "„zuhause“", False: "„weg“"},
    "en": {True: "“home”", False: "“away”"},
}


def _inverted(options: Mapping[str, Any], facts: Facts, lang: str) -> list[dict[str, Any]]:
    """„Werte verdreht?“ (Nachtrag 0.68): an/aus-Entität widerspricht der Person seit 10 min."""
    rules = parse_presence_rules(options)
    found = []
    for person, (inverted, raw) in sorted(facts.inverted.items()):
        rule = rules.get(person)
        if rule is None or rule.trigger is None:
            continue
        name = facts.name(person)
        hw_home = (raw == "on") != inverted  # was Hauswacht daraus liest
        found.append(
            _finding(
                "values_inverted",
                WARNING,
                lang,
                key=person,
                person=name,
                entity=facts.name(rule.trigger),
                state=ON_OFF[lang].get(raw, raw),
                says=SAYS[lang][hw_home],
                person_says=SAYS[lang][not hw_home],
                fixes=[
                    _fix(
                        "invert_off" if inverted else "invert_on",
                        lang,
                        profile=None,
                        path="presence_invert",
                        op=OP_REMOVE if inverted else OP_ADD,
                        value=person,
                        person=name,
                    )
                ],
            )
        )
    return found


def _way_unset(options: Mapping[str, Any], facts: Facts, lang: str) -> list[dict[str, Any]]:
    """Ältere Installation: Personen ohne gewählten Weg laufen still über „Erweitert“."""
    if OPT_DEFAULT_WAY in options:
        return []
    rules = parse_presence_rules(options)
    unset = [p for p in facts.persons if (rule := rules.get(p)) is None or rule.is_default]
    if not unset or any(r.mode != MODE_ALL for r in [rules.get(p) for p in unset] if r):
        return []
    names = ", ".join(facts.name(p) for p in unset)
    return [
        _finding(
            "way_unset",
            TIP,
            lang,
            key="way_unset",
            persons=names,
            fixes=[
                _fix(
                    "way_ha",
                    lang,
                    profile=None,
                    path="presence_way",
                    op=OP_SET,
                    value=p,
                    person=facts.name(p),
                )
                for p in unset
            ],
        )
    ]


CONFLICT_WORDS: Mapping[str, Mapping[str, str]] = {
    "ha_away": {
        "de": "Home Assistant sagte „weg“, Hauswacht nicht",
        "en": "Home Assistant said “away”, Hauswacht did not",
    },
    "hw_away": {
        "de": "Hauswacht sagte „weg“, Home Assistant „zuhause“",
        "en": "Hauswacht said “away”, Home Assistant “home”",
    },
    "tip_ha_away": {
        "de": "Tipp: „Einfach“ wählen oder das bremsende Signal fürs Weggehen abwählen.",
        "en": "Tip: choose “Simple” or untick the slowing signal for leaving.",
    },
    "tip_hw_away": {
        "de": "Tipp: Das Signal suchen, das zu früh „weg“ sagt, und es fürs Weggehen abwählen.",
        "en": "Tip: find the signal that says “away” too early and untick it for leaving.",
    },
    "home": {"de": "ein Signal sagte noch „zuhause“.", "en": "a signal still said “home”."},
    "unclear": {"de": "ein Signal war unklar.", "en": "a signal was unclear."},
    "no_proof": {"de": "es fehlte ein Beleg.", "en": "proof was missing."},
    "frozen": {"de": "die Ortung war eingefroren.", "en": "the location was frozen."},
    "away": {"de": "Hauswacht hatte einen Beleg.", "en": "Hauswacht had proof."},
    "": {"de": "unbekannt.", "en": "unknown."},
}


def _conflicts(facts: Facts, lang: str) -> list[dict[str, Any]]:
    """Rückblick „Hinweis bei Widerspruch“ (ADR 0022)."""
    found = []
    for key, item in sorted(facts.conflicts.items()):
        direction = str(item.get("direction"))
        words = CONFLICT_WORDS.get(str(item.get("reason") or ""), CONFLICT_WORDS[""])
        found.append(
            _finding(
                "presence_conflicts",
                WARNING if direction == "hw_away" else TIP,
                lang,
                key=key,
                person=facts.name(str(item.get("person"))),
                count=item.get("count", 0),
                minutes=facts.conflict_minutes,
                what=CONFLICT_WORDS.get(direction, CONFLICT_WORDS[""])[lang],
                reason=words[lang],
                longest=round(int(item.get("longest", 0)) / 60),
                tip=CONFLICT_WORDS[f"tip_{direction}"][lang]
                if f"tip_{direction}" in CONFLICT_WORDS
                else "",
            )
        )
    return found


def advise(options: Mapping[str, Any], facts: Facts, language: str = "de") -> list[dict[str, Any]]:
    """Alle Befunde: Fehler zuerst, dann Warnungen, dann Tipps."""
    lang = _lang(language)
    found: list[dict[str, Any]] = []
    for pid in profile_ids(options):
        pname = profile_info(options, pid).name
        found.extend(_away(options, pid, facts, lang, pname))
        found.extend(_return(options, pid, facts, lang, pname))
        found.extend(_delays(options, pid, facts, lang, pname))
        found.extend(_exit(options, pid, lang, pname))
        if parse_automation(options, pid).mixed:
            found.append(
                _finding("automation_mixed", WARNING, lang, key=pid, profile=pid, name=pname)
            )
    found.extend(_system(options, facts, lang))
    return sorted(found, key=lambda f: LEVELS.index(f["level"]))


def automation_findings(
    refs: Iterable[Mapping[str, Any]],
    options: Mapping[str, Any],
    before: Mapping[str, Any] | None = None,
    language: str = "de",
) -> list[dict[str, Any]]:
    """Automationen, die einen Profilnamen oder eine Entität nutzen, die es nicht gibt
    (ADR 0026). ``options``: alle Profile (auch ausgeschaltete); ``before``: gespeicherter Stand
    – ein Name, den es nur dort gibt, wurde gerade umbenannt (Hinweis im Profilblatt)."""
    lang = _lang(language)
    known = [i.name for i in profile_infos(options)] + list(profile_ids(options))
    renamed: dict[str, tuple[str, str]] = {}
    if before is not None:
        now = {i.profile_id: i.name for i in profile_infos(options)}
        for info in profile_infos(before):
            new = now.get(info.profile_id)
            if new is not None and new != info.name:
                renamed[info.name.strip().casefold()] = (info.profile_id, new)
    found: list[dict[str, Any]] = []
    for ref in refs:
        if not ref.get("on", True):
            continue  # ausgeschaltete Automationen stören nicht
        name, eid = str(ref.get("name") or ref.get("entity_id")), str(ref.get("entity_id"))
        for profile in unknown_profiles(ref.get("profiles", ()), known):
            old = renamed.get(profile.strip().casefold())
            if old is not None:
                found.append(
                    _finding(
                        "automation_profile_renamed",
                        WARNING,
                        lang,
                        key=f"{eid}:{profile}",
                        profile=old[0],
                        automation=name,
                        profile_name=profile,
                        new=old[1],
                    )
                )
            else:
                found.append(
                    _finding(
                        "automation_profile_unknown",
                        WARNING,
                        lang,
                        key=f"{eid}:{profile}",
                        automation=name,
                        profile_name=profile,
                    )
                )
        for entity in ref.get("missing", ()):
            found.append(
                _finding(
                    "automation_entity_missing",
                    WARNING,
                    lang,
                    key=f"{eid}:{entity}",
                    automation=name,
                    entity=entity,
                )
            )
    return found


def errors(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Nur die Fehler – die stehen auch in den Prüfhinweisen."""
    return [f for f in findings if f["level"] == ERROR]


# --- Vorschlag übernehmen (Check-up) -----------------------------------------------------------

FIX_KEYS = ("profile", "path", "op", "value")


def find_fix(
    findings: list[dict[str, Any]], wanted: Mapping[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """Den Vorschlag unter den **aktuellen** Befunden suchen.

    Übernommen wird nur, was der Assistent gerade selbst vorschlägt – so lässt sich über diesen
    Weg nichts anderes ändern, und ein veralteter Vorschlag (inzwischen behoben) greift nicht.
    """
    for finding in findings:
        for fix in finding["fixes"]:
            if all(fix.get(k) == wanted.get(k) for k in FIX_KEYS):
                return finding, fix
    return None


def patch(target: dict[str, Any], path: str, op: str, value: Any) -> None:
    """Einen Vorschlag in ein Formular (Profil oder Anwesenheit) eintragen: ``a.b`` = Pfad."""
    *parents, last = path.split(".")
    node = target
    for key in parents:
        child = node.get(key)
        if not isinstance(child, dict):
            child = {}
            node[key] = child
        node = child
    if op == OP_SET:
        node[last] = value
        return
    items = [v for v in node.get(last) or [] if v != value]
    if op == OP_ADD:
        items.append(value)
    node[last] = items
