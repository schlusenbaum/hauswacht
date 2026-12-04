# Architekturentscheidungen (ADR)

Wichtige Entscheidungen mit Kontext, Abwägung und Folgen.

| Nr. | Entscheidung |
|---|---|
| [0001](0001-custom-integration.md) | Umsetzung als Custom Integration statt reiner Packages |
| [0002](0002-reiner-kern.md) | Reiner Kern nach dem Muster „Ereignis rein, Effekte raus“ |
| [0003](0003-brandsperre.md) | Globale Brandsperre, auch bei unklarem Zustand |
| [0004](0004-neustart-unscharf.md) | Nach Neustart immer unscharf (abgelöst durch 0008) |
| [0005](0005-ausweise.md) | Ausweise: PIN und RFID-Karte am Benutzer, Aufkleber und Leser als Bedienteile |
| [0006](0006-regeln.md) | Auslöseregeln – Abfolgen von Meldern |
| [0007](0007-bereiche.md) | Bereiche |
| [0008](0008-verhalten-nach-neustart.md) | Verhalten nach Neustart einstellbar, Standard: wiederherstellen |
| [0009](0009-einrichtungsassistent.md) | Einrichtungsassistent und gemeinsame Logikschicht |
| [0010](0010-fenster-kippstellung-erschuetterung.md) | Fenster richtig überwachen: Kippstellung („gekippt“) je Profil und Erschütterung als eigener Typ |
| [0011](0011-einstellungsseite.md) | Einstellungsseite in der Seitenleiste – zusätzlich zum Dialog |
| [0012](0012-keypads-allgemein.md) | Keypads allgemein anbinden – ein Eingang für alle Geräte, Blueprints und MQTT |
| [0013](0013-durchgang.md) | Durchgang – rein oder raus, ohne unscharf zu schalten |
| [0014](0014-ausgangserkennung.md) | Ausgangserkennung – Rausgehen ohne PIN erkennen (umgesetzt, 0.66) |
| [0015](0015-rueckkehr.md) | Rückkehr neu geregelt – „Bei Rückkehr“, „weg“ nur mit Beleg, Annäherung (umgesetzt in 0.61.0, Nachtrag „Tür + Signal“) |
| [0016](0016-anwesenheit-testen.md) | Anwesenheit in der Testkarte – simulieren und sehen, warum (angenommen, 0.63) |
| [0017](0017-assistent-check-up.md) | Assistent auf der Einstellungsseite – Check-up, Szenarien, Einrichten nach Zielen (umgesetzt, 0.64; Ziele in 0.65) |
| [0018](0018-geofence-und-eigener-ausloeser.md) | Geofence als Ortung, eigener Auslöser für „alle weg“, „Warum nicht scharf?“ (angenommen, 0.65.0b4) |
| [0019](0019-konfiguration-herunterladen.md) | Konfiguration herunterladen: alles für die Fehlersuche, Platzhalter statt Namen und Geheimnisse (angenommen, 0.65.0b8) |
| [0020](0020-debug-log.md) | Debug-Log: Entscheidungen nachvollziehen, ohne Namen und Geheimnisse; kein Verlauf im Export (angenommen, 0.65.0b9) |
| [0021](0021-anwesenheit-je-person.md) | Anwesenheit je Person: Signale fürs Ankommen und Weggehen, „eines reicht (nach Tür)“, Empfehlung mit „Was wäre wenn“ (umgesetzt, 0.66) |
| [0022](0022-anwesenheit-ueberarbeitet.md) | Anwesenheit überarbeitet: drei Wege je Person („Home Assistant entscheidet“, „Hauswacht bestätigt“, „eines reicht“), Bestätigungsfenster statt Wartezeit, Hinweis bei Widerspruch (angenommen, 0.67; Nachtrag 0.68: neu prüfen nach Zeitprofil, Unscharf von Hand bleibt, Uhrzeit oder Anwesenheit, Rückkehr-Mindestzeit, Neustart, Werte umkehren, Einfach/Erweitert/Spezial) |
| [0023](0023-profil-und-automatik-schalter.md) | Profil an/aus, Automatik an/aus und neu gegliederte Profilseite (angenommen, 0.67) |
| [0024](0024-sichern-und-wiederherstellen.md) | Sichern und wiederherstellen: Export und Import der Einstellungen (umgesetzt, 0.68.0b2) |
| [0025](0025-messwerte-und-anwesenheit-neu.md) | Messwerte statt „Beobachtung“ (still, am Feld, 30 Tage), Anwesenheit mit einem Blatt je Person (umgesetzt, 0.69.0) |
| [0026](0026-automationen-mit-hauswacht.md) | Automationen mit Hauswacht anzeigen (nur lesen), Check-up warnt bei unbekannten oder umbenannten Profilnamen (umgesetzt, 0.70.0) |
| [0027](0027-ortung-auffrischen-tuer.md) | Ortung auffrischen, wenn eine Eingangstür aufgeht (umgesetzt, 0.71.0) |
| [0028](0028-annaeherung-nur-in-der-naehe.md) | Annäherung zählt nur in der Nähe (Höchstentfernung, umgesetzt, 0.73.0) |
