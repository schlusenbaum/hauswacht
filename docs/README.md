# Dokumentation

**Deutsch** | [English](en/README.md)

Hauswacht ist eine Einbruchmeldeanlage als Integration für Home Assistant. Diese Seiten
erklären Einrichtung und Bedienung – von der Installation bis zum Keypad an der Wand.

Die Anleitung gibt es auch [auf Englisch](en/README.md). Jede Seite verlinkt oben ihr
Gegenstück in der anderen Sprache.

## Für Anwender

| Seite | Inhalt |
|---|---|
| [So entscheidet Hauswacht](so-entscheidet-hauswacht.md) | **Überblick zuerst:** Was passiert, wenn eine Tür aufgeht, wann die Automatik schaltet, was beim Heimkommen passiert, wann jemand als zuhause oder weg gilt – als Bilder mit Beispielen |
| [Installation und erste Schritte](installation.md) | Voraussetzungen, Installation über Marketplace oder HACS, die Einstellungsseite, der kürzeste Weg zur ersten Scharfschaltung, Updates |
| [Assistent und Einrichtung](assistent.md) | Hinweise beim Bearbeiten, Check-up, „Was passiert, wenn …?“ und Einrichten nach Zielen (nachts absichern, automatisch scharf, beim Heimkommen unscharf) |
| [Melder und Meldergruppen](melder.md) | Welche Sensoren gehen, Meldergruppen, Typen (Tür, Fenster, Bewegung …), immer aktive Melder, Funkstille, Funknetz und Gateways |
| [Alarmprofile und Bereiche](profile.md) | Profile anlegen, Verzögerungen, Reaktion, Automatik, Scharf durch Schließen der Tür, mehrere Bereiche (z. B. Haus und Garage) |
| [Durchgang](durchgang.md) | Rein oder raus, ohne unscharf zu schalten: nachts heimkommen, kurz den Müll rausbringen – das Profil bleibt scharf |
| [Auslöseregeln](ausloeseregeln.md) | Abfolgen wie „Tür, dann Keller“, Ausnahmen, Bedingungen, YAML-Expertenmodus |
| [Bedienung und Dashboard](dashboard.md) | Scharf und unscharf schalten, Alarm beenden, Beispielkarte, Karten „Hauswacht Einstellungen“ und „Hauswacht Test“ |
| [Benutzer, PINs und Sperre](benutzer.md) | Benutzer, Rechte je Bereich, PIN-Regeln, Master-PIN, Sperre nach falschen Eingaben, Bedrohungs-PIN |
| [Bedienteile](bedienteile.md) | Zigbee-Keypads, RFID-Karten anlernen, NFC-Aufkleber, RFID-Leser, Fingerabdruck-Leser, Taster, Türschlösser (Nuki) |
| [Sirenen](sirenen.md) | Welche Sirenen gehen, Freigabe, Ton je Sirene, Sirene aus Schalter, Sirenentest, Gründe bei stummer Sirene, Brandschutz |
| [Benachrichtigungen und Sprachausgabe](benachrichtigungen.md) | Empfänger je Ereignis, eigene Texte, Ansagen über Lautsprecher, Push-Knöpfe |
| [Testmodus und Testkarte](testmodus.md) | Alles gefahrlos durchspielen: Sensoren simulieren, ohne Sirene |
| [Messwerte](beobachtung.md) | Heimkommen, Weggehen und „Tür auf bis unscharf“ still messen – Empfehlungen direkt an den Feldern |
| [Einstellungsseite](einstellungsseite.md) | Seite „Hauswacht“ in der Seitenleiste: die ganze Einrichtung auf einen Blick, Matrix „Melder × Profile“, Konfiguration herunterladen |
| [Sichern und wiederherstellen](sichern-und-wiederherstellen.md) | *Ab 0.68:* Einstellungen als Datei sichern und wieder einspielen – ganz oder teilweise, mit Zuordnen fehlender Entitäten, Vorschau und Rückgängig |
| [Anlagenübersicht](uebersicht.md) | Karte mit der ganzen Konfiguration, Drucken, Notfallblatt, Prüfhinweise, Diagnose-Datei |
| [Automationen: was nehme ich wofür?](automationen.md) | Spickzettel: für jeden Anlass der richtige Auslöser (`phase`, Ereignis, Entität), die häufigsten Stolperfallen und welche Automationen Hauswacht nutzen |
| [Beispiele](beispiele.md) | Hauswacht mit anderen Geräten verbinden: bei Alarm Licht an und wieder wie vorher, Kamerabild aufs Handy, Rollläden, Statuslicht, Heizung bei Abwesenheit, Gastmodus aus dem Kalender … |
| [Referenz](referenz.md) | Nachschlagewerk: alle Entitäten (deutsche und englische IDs), Attribute des Bedienfelds, alle Ereignisse mit ihren Feldern, Aktionen |
| [Fehlersuche](fehlersuche.md) | Häufige Fragen und Probleme, Debug-Log einschalten und lesen, was für einen Fehlerbericht hilft |

## Für Entwickler

| Seite | Inhalt |
|---|---|
| [Architektur](entwicklung/architecture.md) | Reiner Kern und Home-Assistant-Schicht |
| [Zustandsmodell](entwicklung/state-model.md) | Zustände, Ereignisse, Übergänge |
| [Sicherheitsregeln](entwicklung/safety.md) | Verbindliche Regeln für Sirenen und Brandalarm |
| [Tests](entwicklung/testing.md) | Teststrategie |
| [Architekturentscheidungen](entwicklung/adr/README.md) | ADRs mit Begründung |
| [Roadmap](roadmap.md) | Was fertig ist, was kommt |
| [Änderungen](../CHANGELOG.md) | Alle Versionen |

## Begriffe

| Begriff | Bedeutung |
|---|---|
| **Melder** | Ein Sensor, den Hauswacht überwacht: Tür- und Fensterkontakt, Bewegungsmelder, Sabotagekontakt, Schloss, Garagentor … |
| **Meldergruppe** | Melder, die zusammengehören und gemeinsam scharf werden (z. B. „Außen“, „Keller“) |
| **Alarmprofil** | Eine Art, scharf zu schalten (z. B. „Nacht“): welche Meldergruppen, welche Verzögerungen, welche Sirenen |
| **Auslöseregel** | Alarm erst bei einer Abfolge von Meldern („Tür, dann Keller“) |
| **Bereich** | Ein unabhängig scharf schaltbarer Teil der Anlage (z. B. Garage) |
| **Bedienfeld** | Die Alarm-Entität in Home Assistant (`alarm_control_panel.hauswacht`) |
| **Bedienteil** | Ein Gerät zum Bedienen: Keypad, NFC-Aufkleber, RFID-Leser, Taster, Türschloss |
| **Ausweis** | PIN, RFID-Karte oder Schloss-Kennung eines Benutzers |
| **Überbrückt** | Ein Melder wird vorübergehend nicht überwacht: nach „Trotzdem scharf“ bis zum Unscharfschalten, nach „Alarm beenden“ oder einem Neustart bis zum Schließen |
