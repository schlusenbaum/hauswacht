# ADR 0023: Profil an/aus, Automatik an/aus und neu gegliederte Profilseite

- Status: angenommen (0.67.0b1)
- Datum: 2026-11-29

## Ausgangslage

- Ein Profil, das man gerade nicht braucht (z. B. „Urlaub“ im Sommer), lässt sich nur löschen.
- Die Automatik eines Profils (Uhrzeit, „Scharf, wenn alle weg“, „Bei Rückkehr“, „Scharf beim
  Schließen der Tür“) lässt sich nur abschalten, indem man jede Einstellung einzeln leert.
- Die Profilseite ist eine lange Liste aus neun Abschnitten. Zusammengehöriges ist verstreut
  („Zeiten“ mischt Eingangsverzögerung und Alarmdauer, „Bei Rückkehr“ steht nicht bei der
  Automatik), eine Übersicht fehlt.

## Entscheidung

### Profil an/aus

- Ein **ausgeschaltetes** Profil lässt sich nicht scharf schalten, verschwindet aus der
  Profilauswahl und von den Knöpfen am Bedienfeld, seine Automatik läuft nicht, und der Check-up
  prüft es nicht. Die Einstellungen bleiben erhalten.
- **Ausschalten nur, wenn das Profil unscharf ist.** Sonst wird abgelehnt (auch über die
  Entität) und gemeldet.
- Zeigt ein **Keypad-Knopf** auf ein ausgeschaltetes Profil, tut er nichts; das Keypad meldet
  einen Fehler, der Check-up warnt.
- Es muss immer mindestens ein Profil an sein.
- Entität: `switch.<bereich>_hauswacht_profil_<name>`.

### Automatik an/aus

- Ein Schalter je Profil für **alles, was das Profil von selbst schaltet**: Uhrzeit, Wochentage,
  Zeitplan, „Scharf, wenn alle weg“ (Personen oder eigener Auslöser), „Bei Rückkehr“, „Scharf
  beim Schließen der Tür“.
- Nicht dazu gehören Durchgang und Ausgangserkennung – sie schalten nicht, sie lassen durch.
- Ausschalten **bricht** ein laufendes Bestätigungsfenster bzw. eine geplante Schaltung **ab**.
- Ist das Profil aus, läuft keine Automatik, egal wie der Schalter steht; er behält seinen Wert.
- Entität: `switch.<bereich>_hauswacht_automatik_<name>` – z. B. für Urlaub aus einer eigenen
  Automation.

### Profilseite

Vier aufklappbare Blöcke, nach den Fragen, die man an ein Profil hat:

| Block | Inhalt |
|---|---|
| **Was wird überwacht?** | Meldergruppen, ausgenommene Melder, Regeln, gekippte Fenster; beim Scharfschalten (offene und ausgefallene Melder, Sabotage) |
| **Was passiert bei Alarm?** | Alarmdauer, Zyklen, Sirenen, Ton, Lautstärke, stiller Alarm, Benachrichtigung, Lautsprecher |
| **Rein und raus** | Ausgangs- und Eingangsverzögerung, Durchgang, Rausgehen ohne PIN |
| **Was schaltet von selbst?** | Uhrzeit, Wochentage, Zeitplan; „Scharf, wenn alle weg“ mit Bestätigungsfenster; Scharf beim Schließen der Tür; Bei Rückkehr |
| Name, Symbol, Knopf, Bereich | selten geändert, deshalb unten |

- Oben stehen **Profil an/aus** und **Automatik an/aus**.
- Zugeklappt zeigt jeder Block eine Zeile mit dem Wichtigsten und ⚠ bei Hinweisen.
- Mehrere Blöcke können offen sein; offene werden gemerkt (im Browser). Ein neues Profil startet
  mit allen offen.
- Die Einstellungen und ihre Erklärungen darunter bleiben wie bisher.
- Ein Schalter **„Alle Einstellungen zeigen“** oben ersetzt die einzelnen „Mehr Einstellungen“.

## Folgen

- Neue Optionen je Profil: `enabled` (Standard an) und `auto_enabled` (Standard an). Bestehende
  Profile sind beide an – es ändert sich nichts.
- Auswahl-Entität, Panel-Knöpfe, Bedienfelder, Automatik, Check-up, Szenarien und „Einrichten nach
  Zielen“ beachten `enabled`.
