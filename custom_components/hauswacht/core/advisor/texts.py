"""Texte der gemeinsamen Prüfung (ADR 0017): Befunde, Vorschläge, Wörter – Deutsch und Englisch."""

from __future__ import annotations

from collections.abc import Mapping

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
            "Fehlalarme beim Heimkommen.{largest}",
        },
        "en": {
            "text": "Profile {profile_name}: entry delay {delay} s is shorter than measured "
            "({needed} s).",
            "why": "At the door {door} disarming took up to {longest} s ({count} "
            "measurements). With a buffer that is {needed} s. If the time is too short, coming "
            "home causes false alarms.{largest}",
        },
    },
    "proof_too_short": {
        "de": {
            "text": "Profil {profile_name}: Eingangsverzögerung {delay} s reicht für den Türbeleg "
            "von {person} nicht ({needed} s).",
            "why": "Das Handy von {person} hat nach dem Öffnen der Tür bis zu {longest} s "
            "gebraucht, um „zuhause“ zu melden ({count} Heimkehrten). Bei „{mode}“ entscheidet "
            "genau dieses Signal – kommt es nach dem Ende der Eingangsverzögerung, gibt es Alarm."
            "{largest}",
        },
        "en": {
            "text": "Profile {profile_name}: entry delay {delay} s is too short for the door proof "
            "of {person} ({needed} s).",
            "why": "After the door opened, the phone of {person} took up to {longest} s to "
            "report “home” ({count} homecomings). With “{mode}” exactly this signal decides – "
            "if it comes after the entry delay ends, the alarm goes off.{largest}",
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
    "fire_stuck": {
        "de": {
            "text": "„{entity}“ ({entity_id}) meldet seit {duration} „{kind}“ – solange schaltet "
            "Hauswacht keine Einbruchsirene (Brandsperre).",
            "why": "Hauswacht wertet jeden Binärsensor in Home Assistant mit der Geräteklasse "
            "Rauch, Gas, Kohlenmonoxid oder Hitze als Brandmelder – auch wenn er nicht in "
            "Hauswacht eingetragen ist. Brand hat immer Vorrang. Ist das gar kein Brandmelder "
            "(z. B. ein Heizungs-Statussensor „Sommerbetrieb“ als Hitze), ändere in Home "
            "Assistant die Geräteklasse: Entität öffnen → Einstellungen → „Anzeigen als“.",
        },
        "en": {
            "text": "“{entity}” ({entity_id}) has reported “{kind}” for {duration} – until then "
            "Hauswacht does not switch on any intrusion siren (fire lock).",
            "why": "Hauswacht treats every binary sensor in Home Assistant with the device class "
            "smoke, gas, carbon monoxide or heat as a fire detector – even if it is not added to "
            "Hauswacht. Fire always takes priority. If this is not a fire detector at all (e.g. "
            "a heating status sensor “summer mode” classed as heat), change the device class in "
            "Home Assistant: open the entity → Settings → “Show as”.",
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


ON_OFF: Mapping[str, Mapping[str, str]] = {
    "de": {"on": "„an“", "off": "„aus“"},
    "en": {"on": "“on”", "off": "“off”"},
}
SAYS: Mapping[str, Mapping[bool, str]] = {
    "de": {True: "„zuhause“", False: "„weg“"},
    "en": {True: "“home”", False: "“away”"},
}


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


# Zusatz zu entry_too_short / proof_too_short: wann der größte Wert war (0.75)
LARGEST_HINT: Mapping[str, str] = {
    "de": " Der größte Wert war am {when}. War das ein Ausreißer (z. B. ein Test oder jemand "
    "anderes an der Tür), kannst du ihn unter Messwerte „nicht mitzählen“.",
    "en": " The largest value was on {when}. If that was an outlier (e.g. a test or someone "
    "else at the door), you can set it to “don't count” under measurements.",
}
