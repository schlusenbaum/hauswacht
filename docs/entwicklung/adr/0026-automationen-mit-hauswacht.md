# ADR 0026: Automationen mit Hauswacht anzeigen (nur lesen)

- Status: umgesetzt (0.70.0)
- Datum: 2026-12-02

## Ausgangslage

- Hauswacht startet selbst keine Automation und steuert nie ein Schloss. Viele bauen aber eigene
  Automationen drumherum, z. B. „Haustür abschließen, wenn scharf“ (Forum, Nuki).
- Diese Automationen fragen oft den **Profilnamen** ab (`profile_name in ['Abwesend', 'Nacht']`).
  Wird das Profil umbenannt, tut die Automation still nichts mehr – die Tür bleibt offen, und
  niemand merkt es.
- In Hauswacht sieht man nicht, welche Automationen von ihm abhängen.

## Entscheidung

### Karte „Automationen mit Hauswacht“ (System)

- Liste aller Automationen und Skripte, die
  - eine Entität von Hauswacht nennen (auch in Templates) oder
  - auf `hauswacht_event` reagieren bzw. es nennen.
- Je Zeile: Name, an/aus, zuletzt ausgeführt, genutzte Hauswacht-Entitäten, Ereignis,
  abgefragte Profilnamen und Warnungen. „Öffnen“ springt in den Editor von Home Assistant;
  ohne ID (nur YAML) steht „nur in YAML“.
- **Nur lesen.** Hauswacht schaltet keine Automation an oder aus und ändert nichts daran.

### Check-up: Profilnamen und Entitäten

Warnung (keine Fehler, keine Vorschläge zum Übernehmen):

- `automation_profile_unknown`: eine eingeschaltete Automation fragt nach einem Profil, das es
  nicht gibt (Name oder ID, Groß-/Kleinschreibung egal; auch ausgeschaltete Profile zählen).
- `automation_profile_renamed`: im Profilblatt **vor dem Speichern**, wenn eine Automation den
  bisherigen Namen des gerade umbenannten Profils nutzt.
- `automation_entity_missing`: eine Automation nennt eine Entität `<domain>.hauswacht…`, die es
  nicht (mehr) gibt.

### Wie gelesen wird

- Quelle: die Konfiguration, die Home Assistant geladen hat (`raw_config` der Automations- und
  Skript-Entitäten), dazu `referenced_entities`. Die reine Prüfung steht in
  `core/automation_usage.py` (ohne Home Assistant, getestet).
- Profilnamen kommen aus: Zustand/Bedingung mit `attribute: profile_name`, Aktion
  `hauswacht.arm` (`profile`), `select.select_option` auf die Auswahl „Profil“ von Hauswacht
  (`option`) und Templates mit `profile_name` (Texte in Anführungszeichen, ohne Entitäten,
  Attributnamen und übliche Zustände – Zustandswörter wie „away“ zählen, wenn ein Profil so
  heißt). Das ist bewusst grob.
- Bei Blueprints sieht Hauswacht nur die Eingaben, nicht den Inhalt der Blueprint.
- Nicht erkannt wird, was nur über Umwege vorkommt (Gruppe, Variable, anderes Skript).
- Kosten: gelesen wird nur, wenn die Einstellungsseite oder der Check-up geladen wird – kein
  dauernder Listener. Die Übersicht und das Übernehmen eines Vorschlags lesen nicht.

### Datenschutz

- Nur für Administratoren (Websocket `hauswacht/automations/list`).
- Die heruntergeladene Konfiguration (ADR 0019) enthält keine Namen von Automationen; der
  Check-up dort läuft ohne diesen Teil.

## Folgen

- Wer ein Profil umbenennt, sieht sofort, welche Automation den alten Namen nutzt.
- Falsche Treffer bei Profilnamen in Templates sind möglich; deshalb nur Warnung, nie Fehler.
