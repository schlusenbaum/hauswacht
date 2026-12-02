# ADR 0024: Sichern und wiederherstellen (Export und Import der Einstellungen)

- Status: umgesetzt (0.68.0b2)
- Datum: 2026-11-30

## Ausgangslage

- Hauswacht hat viele Einstellungen: Meldergruppen, Profile, Regeln, Benutzer, Benachrichtigungen,
  Sirenen, Bedienfelder, Anwesenheit. Sie stecken in den Optionen des Config-Eintrags.
- Ein Home-Assistant-Backup sichert sie mit, aber nur **alles oder nichts** und nur für **dieses**
  System. Man kann daraus nicht einzelne Profile zurückholen, nichts auf ein anderes System
  übertragen und niemandem ein Beispiel geben.
- „Konfiguration herunterladen“ ([ADR 0019](0019-konfiguration-herunterladen.md)) ist für die
  Fehlersuche gebaut: Namen, WLANs und Geräte sind Platzhalter, PIN-Hashes und Karten fehlen. Zum
  Einspielen taugt die Datei nicht.

Gewünscht (Betreiber, 30.11.2026): Sicherung vor Experimenten, Umzug auf eine neue
Installation und Vorlage für andere – mit einer Datei.

## Entscheidung

### Was in die Datei kommt

- **Nur Einstellungen.** Keine Messwerte (Heimkehr-Beobachtung, Messungen, Funkstille,
  Widersprüche, „Ortung eingefroren“), kein Laufzeitzustand (scharf/unscharf, Timer, Gastmodus,
  Testmodus).
- **Alles Systembezogene kommt mit**: Benachrichtigungsempfänger, Lautsprecher, Keypad-Topic,
  WLAN-Namen, Geräte-IDs, Home-Assistant-Benutzer. Auf **demselben** System werden sie beim
  Import wie gesichert übernommen; auf einem **anderen** System werden sie zugeordnet (siehe
  unten) und sind dort standardmäßig „überspringen“, wenn es nichts Passendes gibt.
- **PINs, Karten, Aktionscodes und Notruf-PINs** (nur als Hashes gespeichert, trotzdem sensibel)
  kommen **nur auf ausdrücklichen Wunsch** mit – Haken „PINs und Karten mitnehmen“, mit Warnung –
  **und nur verschlüsselt** mit einem Passwort, das der Betreiber beim Export wählt. Ohne Haken
  fehlen sie in der Datei; nach dem Import muss man sie neu vergeben. Ohne Passwort ist der Haken
  nicht wählbar.
- Verschlüsselung: AES-256-GCM, Schlüssel aus dem Passwort über scrypt (Bibliothek
  `cryptography`, die Home Assistant mitbringt). Nur der Teil mit PINs und Karten ist
  verschlüsselt; der Rest bleibt lesbar, damit die Vorschau beim Import ohne Passwort geht.
- Keine Koordinaten, keine Tokens, keine Passwörter im Klartext.

### Dateiformat

- JSON, Dateiname `hauswacht-sicherung-<datum>.json`.
- Kopf: `format: "hauswacht-backup"`, `format_version` (beginnt mit **1** in 0.68),
  `hauswacht_version`, `created`, `instance` (kurzer Prüfwert der Home-Assistant-Installation,
  um „dasselbe System“ zu erkennen – keine ID im Klartext), `language`.
- Inhalt in **Abschnitten**, damit man beim Import wählen kann:

  | Abschnitt | Inhalt |
  |---|---|
  | Meldergruppen und Melder | Gruppen, Meldertypen, Kippstellung, Erschütterung, Funkstille-Zeiten, Infrastruktur |
  | Profile | je Profil einzeln wählbar (Automatik, Bei Rückkehr, Durchgang, Ausgangserkennung …) |
  | Regeln | Auslöseregeln |
  | Immer aktiv | Melder, Sirenen, Ton |
  | Sirenen | Sirenen, Töne, Sirenentest |
  | Benachrichtigungen | Ereignisse, Empfänger, Texte, Sprachausgabe |
  | Benutzer | Namen, Rechte, Zuordnung zu HA-Benutzern und Personen (PINs/Karten nur verschlüsselt, siehe oben) |
  | Bedienfelder | Keypads, Knöpfe, Karten-Anlernen, Aktionscodes |
  | Anwesenheit | Personen, Signale, Wege, Beleg, Widerspruch, Heimkehr-Beobachtung an/aus |
  | Bereiche | Bereiche und ihre Zuordnung |
  | System | Neustart-Verhalten, PIN-Regeln, Einstellungsseite, Erinnerung |

- Importiert werden Dateien ab **`format_version` 1** (ab 0.68). Ältere Hauswacht-Stände haben
  kein solches Format; dafür gibt es keinen Import. Eine Datei aus einer **neueren**
  Hauswacht-Version wird abgelehnt („Bitte erst Hauswacht aktualisieren“). Ältere Formate ab 1
  werden beim Import umgewandelt – mit denselben Umwandlungen wie beim Update.

### Import in vier Schritten

1. **Datei wählen** – Hauswacht prüft Format, Version und Aufbau und sagt, von wann und von
   welcher Version die Sicherung ist und ob sie von **diesem** System stammt.
2. **Auswählen, was übernommen wird** – je Abschnitt ein Haken, Profile einzeln. Je Abschnitt:
   „ersetzen“ (Standard) oder bei Profilen, Gruppen und Regeln auch „hinzufügen“ (gleich benannte
   bekommen „(importiert)“ angehängt). PINs und Karten nur mit dem Passwort.
3. **Zuordnen** – jede Entität, jedes Gerät, jede Person, jeder HA-Benutzer und jeder
   Benachrichtigungsdienst aus der Auswahl, den es auf diesem System **nicht** gibt, erscheint in
   einer Liste: **einer vorhandenen zuordnen** (Vorschlag nach Name und Typ), **überspringen**
   (der Eintrag fällt weg, z. B. der Melder aus der Gruppe) oder – nur wo es geht – **wie
   gesichert lassen**. Auf demselben System ist die Liste meist leer.
4. **Vorschau und übernehmen** – wie beim Check-up: was sich ändert, was wegfällt, welche
   Warnungen der Check-up danach hätte. Erst „Übernehmen“ schreibt.

Regeln dabei:

- Nur **Administratoren**, und nur, wenn **alle Bereiche unscharf** sind.
- Vor dem Übernehmen legt Hauswacht automatisch eine Sicherung des **jetzigen** Stands ab (die
  letzte bleibt erhalten); „Import rückgängig machen“ spielt sie zurück.
- Der Import läuft durch dieselbe Prüfung wie das Speichern auf der Einstellungsseite – was dort
  abgelehnt würde, wird auch hier abgelehnt (mit Grund, nichts halb übernommen).
- Es wird **nichts geschaltet**: keine Sirene, kein Scharfschalten, keine Automationen oder
  Skripte in Home Assistant werden angelegt oder geändert. Fehlen Helfer (z. B. ein Zeitplan),
  sagt die Zuordnung das, statt sie anzulegen.

### Export

- System → **Sichern und wiederherstellen** → „Exportieren“: Abschnitte wählen (Standard: alle),
  Haken „PINs und Karten mitnehmen“ (mit Passwort, zweimal einzugeben), Datei herunterladen.
- Warnhinweis: Die Datei enthält Namen, Entitäts-IDs und eure Abläufe – nur an Menschen geben,
  denen ihr das zeigen wollt. Für ein Beispiel an andere: PINs nicht mitnehmen.

### Bedienung

- Neuer Bereich auf der Einstellungsseite: **System → Sichern und wiederherstellen** mit den
  Knöpfen **„Exportieren“**, **„Importieren“** und – nach einem Import – **„Import rückgängig
  machen“**.
- WebSocket: `hauswacht/backup/export`, `hauswacht/backup/inspect` (Schritte 1–3, schreibt
  nichts), `hauswacht/backup/apply` (Schritt 4), `hauswacht/backup/undo`.

## Umsetzung (0.68.0b2)

- Kern `core/backup.py` (rein), WebSocket `backup_ws.py`, Seitenblatt
  `hauswacht-panel-backup.js`.
- **Freigabe der echten Sirenen** (`sirens_hardware_enabled`, `sirens_allow_switch`,
  `siren_fire_tone_ok`) kommt nie in die Datei und wird nie übernommen – die Freigabe gibt es nur
  mit Bestätigung auf dem System selbst.
- „Ersetzen“ bei **Profilen** ersetzt nur die gewählten Profile; übrige Profile bleiben.
- Ohne Passwort behalten Benutzer und Aktions-Codes mit **gleicher ID** ihre PINs, Karten und
  Codes von diesem System.
- Verweise auf Gruppen, Regeln, Bereiche und Profile, die es danach nicht gibt, fallen weg und
  stehen in der Vorschau.
- Geprüft wird mit denselben Lesern wie im Betrieb; die Vorschau zeigt neue Warnungen des
  Check-ups. Abgelegt wird der Stand vor dem letzten Import (`hauswacht.<entry>.backup_undo`).

## Verworfen

- **Einfach die Optionen als Datei:** keine Auswahl, keine Zuordnung, PIN-Hashes im Klartext.
- **PINs immer mit, unverschlüsselt:** Hashes von 4–6-stelligen PINs sind leicht zu erraten.
- **Import älterer Stände ohne Format:** zu viele Sonderfälle; ab 0.68 ist das Format
  versioniert.
- **Fehlende Entitäten automatisch anlegen:** Hauswacht legt keine Geräte, Helfer oder
  Automationen in Home Assistant an.

## Folgen

- Neue Seite, neuer Bereich in der Doku („Sichern und wiederherstellen“, Deutsch und Englisch,
  mit Beispielen: Sicherung vor Experiment, Umzug, Vorlage für andere).
- Jede spätere Änderung an den Optionen braucht eine Umwandlung im Import (wie beim Update) und
  Tests mit Sicherungsdateien jeder `format_version`.
- „Konfiguration herunterladen“ bleibt unverändert für die Fehlersuche.
