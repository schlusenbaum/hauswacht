# ADR 0025: Messwerte statt „Beobachtung“, Anwesenheit je Person

- Status: angenommen (geplant für 0.69)
- Datum: 2026-12-02

## Ausgangslage

- Unter System gibt es ein langes Blatt „Anwesenheit und Heimkehr-Beobachtung“. Darin stehen
  zwei verschiedene Dinge vermischt: das **Messen** (schaltet nichts) und die **Anwesenheit je
  Person** (steuert die Automatik). Bei vier Personen wird es endlos; die Reihenfolge passt nicht
  (erst Signale, dann der Weg – bei „Einfach“ braucht man gar keine Signale).
- Messen muss man erst einschalten („Heimkehr beobachten“) und dort eigene Personen und Heim-WLANs
  eintragen, obwohl die Anwesenheit sie schon kennt.
- Die Ergebnisse (Heimkehr, Eingänge, Weggehen, „Lebenszeichen rund um die Tür“) stehen gesammelt
  in einem Block mit Bericht, Proben und Zurücksetzen – weit weg von den Feldern, für die sie
  gedacht sind.

Betreiber, 02.12.2026: „Die Optik ist schlecht, die Funktion konfus und nicht intuitiv.“

## Entscheidung

### Messen: still im Hintergrund, Ergebnisse am Feld

- Es gibt keine eigene „Heimkehr-Beobachtung“ mehr, sondern einen Schalter **„Messwerte
  sammeln (nur auf diesem System)“** – bei **neuen Installationen an**. Bestehende Installationen
  behalten ihre bisherige Einstellung („Heimkehr beobachten“ an/aus).
- **Was gemessen wird, ergibt sich aus den Einstellungen:** die Personen der Automatik (alle weg,
  Bei Rückkehr) und der Anwesenheit, ihre Signale und die Eingangstüren. Keine eigene
  Personenliste mehr. Das Heim-WLAN gehört zu den Anwesenheits-Signalen (WLAN-Sensor).
- Gemessen wird wie bisher: Heimkehr (Tür ↔ Handy/WLAN „zuhause“), Eingänge (Tür auf →
  unscharf), Weggehen (Tür auf → alle Signale „weg“) und „Lebenszeichen rund um die Tür“ (für die
  Ausgangserkennung) – **immer alle**, solange der Schalter an ist, auch wenn niemand die
  Ausgangserkennung nutzt (die Mengen sind klein, siehe unten).
- Die **Ergebnisse stehen am Feld**, mit Knopf „übernehmen“, wo es passt:
  - Eingangsverzögerung (Profil): „Gemessen: Tür bis unscharf meist 18 s (7 Mal) → Empfehlung 30 s“
  - Zeitfenster bei „Bei Rückkehr mit Türbeleg“/„Reinlassen“: „Annas Handy meldet meist 40 s nach
    der Tür“
  - Bestätigungsfenster (Erweitert/Spezial): „Weggehen dauert bei Ben meist 3 min“
  - Wartezeit und Melder im Haus der Ausgangserkennung
- Eine schlichte Seite **„Messwerte“** (System): je Messung eine Zeile mit Anzahl, typischem
  Wert, „ansehen“ und „zurücksetzen“, dazu „Bericht herunterladen“.

### Datenschutz und Menge

- Gespeichert werden nur Zeitpunkte, Entitäten, Zustände und Dauern – **keine Orte**. Die Werte
  zeigen trotzdem, wann wer heimkommt und weggeht; deshalb:
- **Aufbewahrung einstellbar: 14, 30, 60 oder 90 Tage, Standard 30** (bisher fest 60). Ältere
  Einträge werden gelöscht; höchstens 5.000 Einträge je Liste bleiben.
- **Ausschalten löscht alle Messwerte** (nach Rückfrage).
- Messwerte kommen nie in eine Sicherung ([ADR 0024](0024-sichern-und-wiederherstellen.md)).
- Menge: bei vier Personen und ~20 Türöffnungen am Tag etwa ein halbes Megabyte in 60 Tagen.

### Anwesenheit: eine Karte, ein Blatt je Person

- Karte **„Anwesenheit“** (System): eine Zeile je Person, z. B. „Anna · Einfach – Person Anna,
  ab 60 s · jetzt: weg seit 08:14 · [Ändern]“.
- „Ändern“ öffnet ein Blatt **nur für diese Person**:
  1. Drei Auswahlkarten **Einfach**, **Erweitert**, **Spezial** mit je einem Satz.
  2. Nur die Felder des gewählten Wegs: Einfach – Entität, Werte umkehren, Mindestdauer,
     „Experte“; Erweitert/Spezial – Signale (Ankommen/Weggehen), Beleg, Geofence.
  3. „So verhält sich das“ und „Jetzt“, dazu die Messwerte dieser Person.
- Allgemeines (Standardweg, Hinweis bei Widerspruch) unter „Mehr“ auf der Karte.
- **Die Logik bleibt** ([ADR 0022](0022-anwesenheit-ueberarbeitet.md)); gespeichert wird wie
  bisher.

### Beim Update

- **Sauberer Neuanfang:** Die bisherigen Messwerte werden einmal gelöscht (die Auswertung ändert
  sich nicht, aber Personen und Signale ergeben sich jetzt aus den Einstellungen).
- „Heimkehr beobachten“ wird zu „Messwerte sammeln“ (gleicher Wert); die bisherige
  Personenliste der Beobachtung entfällt.

## Verworfen

- **Messungen ganz abschaffen:** Ohne sie wären Rückkehr-Fenster, Bestätigungsfenster und
  Wartezeit der Ausgangserkennung geraten.
- **„Lebenszeichen“ nur messen, wenn die Ausgangserkennung an ist:** spart rund 150 KB, aber beim
  Einschalten gäbe es noch keine Empfehlung.

## Folgen

- System bekommt die Karten „Anwesenheit“ und „Messwerte“; „Anwesenheit und
  Heimkehr-Beobachtung“ entfällt.
- Doku: „Beobachtungen“ wird zu „Messwerte“ (Deutsch und Englisch), Profil- und
  Anwesenheitsseiten zeigen die Werte am Feld.
