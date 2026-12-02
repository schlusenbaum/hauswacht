# Sichern und wiederherstellen

**Deutsch** | [English](en/backup-and-restore.md)

*Ab 0.68.* Hauswacht speichert deine Einstellungen in **einer Datei** und spielt sie wieder ein –
ganz oder in Teilen. Du findest es auf der [Einstellungsseite](einstellungsseite.md) unter
**System → Sichern und wiederherstellen**.

Wofür?

- **Sichern vor einem Experiment:** Anna baut ihre Profile um. Vorher erstellt sie eine Sicherung
  – gefällt ihr das Ergebnis nicht, spielt sie sie wieder ein.
- **Umzug:** Ben setzt Home Assistant neu auf. Er spielt die Sicherung ein und ordnet die Melder
  zu, die jetzt anders heißen.
- **Vorlage für andere:** Carla gibt ihrer Schwester ihre Profile und Regeln als Beispiel – ohne
  PINs und Karten.

Ein Home-Assistant-Backup sichert Hauswacht auch mit, aber nur alles oder nichts und nur für
dasselbe System. „[Konfiguration herunterladen](einstellungsseite.md#konfiguration-herunterladen)“
ist etwas anderes: Diese Datei ist für die Fehlersuche, mit Platzhaltern statt echter Namen, und
lässt sich nicht einspielen.

## Was in der Datei steht

- **Nur Einstellungen**, in Abschnitten: Meldergruppen und Melder, Profile, Auslöseregeln, Immer
  aktiv, Sirenen, Benachrichtigungen und Sprachausgabe, Benutzer und Rechte, Bedienfelder und
  Aktions-Codes, Anwesenheit, Bereiche, System.
- **Nicht** dabei: Messwerte (Heimkehr-Beobachtung, Weggehen, Funkstille), der aktuelle Zustand
  (scharf/unscharf, Gastmodus, Testmodus) und Koordinaten.
- **Nie** dabei: die **Freigabe der echten Sirenen**. Die gibt es nur auf dem System selbst, mit
  Bestätigung – auch nach dem Einspielen bleibt es bei der Freigabe, die dort eingestellt ist.
- **PINs, Karten und Aktions-Codes** nur, wenn du beim Erstellen „PINs, Karten und Aktions-Codes
  mitnehmen“ anhakst – und nur **verschlüsselt** mit einem Passwort (mindestens 8 Zeichen). Ohne
  das Passwort kann sie niemand lesen, auch du nicht. Der Rest der Datei bleibt lesbar.

> Die Datei enthält Namen, Entitäts-IDs und eure Abläufe. Gib sie nur Menschen, denen du das
> zeigen willst. Für ein Beispiel an andere: PINs und Karten nicht mitnehmen.

## Sicherung erstellen

1. **System → Sichern und wiederherstellen → Sicherung erstellen.**
2. Abschnitte wählen (Standard: alle).
3. Wenn gewünscht: „PINs, Karten und Aktions-Codes mitnehmen“ anhaken und das Passwort zweimal
   eingeben.
4. **Datei herunterladen** – sie heißt `hauswacht-sicherung-<Datum>.json`.

## Sicherung einspielen

Nur für Administratoren, und nur, wenn **alle Bereiche unscharf** sind. Es wird nichts geschaltet,
und in Home Assistant wird nichts angelegt oder geändert.

1. **Datei wählen.** Hauswacht prüft sie und sagt, von wann und von welcher Version sie ist und ob
   sie von **diesem** System stammt.
2. **Auswählen.** Je Abschnitt ein Haken, Profile einzeln.
   - **Ersetzen** tauscht den Abschnitt aus. Bei Profilen werden nur die gewählten ersetzt –
     deine übrigen Profile bleiben.
   - **Hinzufügen** (bei Meldergruppen, Profilen und Regeln) behält deine und fügt die aus der
     Datei dazu. Gleiche Namen bekommen „(importiert)“; Profile und Regeln zeigen dann auf die
     neu hinzugefügten Gruppen.
   - Enthält die Datei PINs und Karten, gibst du hier das Passwort ein. **Ohne Passwort** bleiben
     die PINs und Karten der Benutzer erhalten, die es hier schon gibt; neue Benutzer haben keinen
     PIN.
3. **Zuordnen.** Entitäten, Geräte, Benachrichtigungen und Home-Assistant-Konten aus der Datei,
   die es hier nicht gibt, ordnest du einer vorhandenen zu – Hauswacht schlägt eine mit
   ähnlichem Namen vor – oder **überspringst** sie: Dann fällt der Eintrag weg (z. B. der Melder
   aus der Gruppe). Auf demselben System ist die Liste meist leer.
   *Beispiel:* In der Datei steht `binary_sensor.haustuer`, hier heißt der Melder
   `binary_sensor.haustuer_kontakt` – Hauswacht schlägt ihn vor.
4. **Vorschau.** Welche Abschnitte sich ändern, was neu dazukommt, was wegfällt (z. B. „Profil
   ‚Abwesend‘: 1 Meldergruppe fehlt“) und welche neuen Warnungen der
   [Check-up](assistent.md) danach hätte. Erst **Übernehmen** schreibt.

## Rückgängig machen

Vor dem Übernehmen legt Hauswacht den **jetzigen** Stand ab. Unter **System → Sichern und
wiederherstellen** erscheint danach **Import rückgängig machen** – damit holst du den Stand vor
dem letzten Import zurück (auch nur, wenn alles unscharf ist). Was du seitdem geändert hast, geht
dabei verloren. Es bleibt immer nur der Stand vor dem **letzten** Import.

## Versionen

- Sicherungen gibt es ab 0.68 (Format 1). Ältere Hauswacht-Versionen konnten keine erstellen.
- Eine Sicherung aus einer **neueren** Hauswacht-Version wird abgelehnt: „Bitte erst Hauswacht
  aktualisieren.“
- Sicherungen aus älteren Versionen ab 0.68 werden beim Einspielen so umgewandelt wie beim Update.

Technischer Hintergrund: [ADR 0024](entwicklung/adr/0024-sichern-und-wiederherstellen.md).
