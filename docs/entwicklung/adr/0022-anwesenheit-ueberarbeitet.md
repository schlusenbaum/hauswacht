# ADR 0022: Anwesenheit überarbeitet – drei Wege je Person, Bestätigungsfenster, Hinweis bei Widerspruch

- Status: angenommen (0.67.0b1)
- Datum: 2026-11-29
- Löst ab bzw. ändert: [ADR 0015](0015-rueckkehr.md) („weg“ nur mit Beleg),
  [ADR 0018](0018-geofence-und-eigener-ausloeser.md) (Geofence, eigener Auslöser),
  [ADR 0021](0021-anwesenheit-je-person.md) (Anwesenheit je Person)
- Anlass: zwei Fälle aus dem Betrieb, in denen Home Assistant längst „weg“ wusste, Hauswacht aber
  nicht scharf schaltete.

## Ausgangslage

Bis 0.66 legt Hauswacht für „weg“ mehrere eigene Prüfungen übereinander: alle Signale müssen
„weg“ sagen, dazu ein Beleg (frische Ortung oder Tür plus Ortung), die Genauigkeit der Ortung,
die Erkennung „Ortung eingefroren“, Richtungssensoren – und danach im Profil noch die
**Wartezeit** (Standard 15 Minuten). Jede Prüfung ist für sich vernünftig. Zusammen ergeben sie
ein Verhalten, das niemand mehr vorhersagen kann.

**Fall 1 (Forum):** Ein Haushalt mit Apple-Home-Geofence. Die Tracker sind Vorlagen *mit*
Koordinaten, die sich nie ändern. Weil sie Koordinaten haben, wertete Hauswacht die Markierung
„Zählt als Ortung (Geofence)“ nicht aus, sondern prüfte die Koordinaten – und hielt sie nach
24 Stunden für eingefroren. Ergebnis: Die Personen galten nie als weg, nichts wurde scharf, auch
„Bei Rückkehr“ griff nie. Der Tester ist zu einer anderen Lösung zurückgegangen.

**Fall 2 (eigener Haushalt):** Ein Richtungssensor („Home Bewegung“) war beim Weggehen
5,5 Minuten „unbekannt“, weil das Handy draußen nur alle paar Minuten eine Position schickt.
„Alle müssen weg sein“ wartete so lange. Danach lief noch die Wartezeit von 15 Minuten.

Grundsatz, der daraus folgt: **Eine vorhandene, erprobte Anwesenheitserkennung darf Hauswacht
nicht aushebeln.** Wer sie hat, soll sie benutzen können, ohne dass Hauswacht still mitdenkt.

## Entscheidung

### 1. Drei gleichwertige Wege je Person

Unter System → Anwesenheit wählt man je Person, **wie** Hauswacht entscheidet:

| Weg | Weg erkannt, wenn … | Zuhause, wenn … |
|---|---|---|
| **Home Assistant entscheidet** | die gewählte Entität einen „weg“-Wert hat – mindestens die **Mindestdauer** lang | die Entität einen „zuhause“-Wert hat |
| **Hauswacht bestätigt** | alle Weggehen-Signale „weg“ sagen **und** es einen Beleg gibt (wie bis 0.66) | ein Ankommen-Signal zuhause sagt |
| **Eines reicht (nach Tür)** | eine Tür war auf, danach sagt eines der Weggehen-Signale „weg“ (wie 0.66) | ein Ankommen-Signal zuhause sagt |

Alle drei sind gleichwertig – „Home Assistant entscheidet“ ist **keine Expertenoption**.

#### „Home Assistant entscheidet“ im Einzelnen

- **Genau eine Entität** je Person, frei wählbar: Person, Tracker, Sensor, Binärsensor, Helfer
  (`input_boolean`, `input_select`, …), Vorlage. Standard: die Person selbst. Wer mehrere Quellen
  verknüpfen will, baut sich in Home Assistant eine Vorlage oder Gruppe – die Logik bleibt beim
  Nutzer.
- **Optional ein Attribut** statt des Zustands.
- **Welche Werte „weg“ heißen:** einer oder mehrere. Bleibt das Feld leer, gilt der Standard je
  Art der Entität:

  | Art | zuhause | weg |
  |---|---|---|
  | `person`, `device_tracker` | `home` | jeder andere Wert (auch eine andere Zone) |
  | `binary_sensor`, `input_boolean`, `switch` | `on` | `off` |
  | alles andere | – | muss angegeben werden |

  Mit angegebenen Werten gilt: diese Werte heißen „weg“, **alle anderen „zuhause“**.
- **Expertenoption „Eigene Werte für zuhause“:** Dann heißen nur diese Werte „zuhause“, die
  „weg“-Werte „weg“ und alles andere „unklar“ (zählt nicht als weg). Gut für `input_select` mit
  z. B. „Zuhause / Arbeit / Unterwegs / Schlafen“.
- **„unbekannt“ und „nicht verfügbar“** zählen nie als weg. **Expertenoption** (Standard aus,
  mit Warnung): Sie dürfen als weg zählen.
- **Mindestdauer:** „weg“ muss so lange stabil bleiben, bevor die Person als weg gilt. Standard
  1 Minute, 0 bis 30 Minuten. Fängt einen einzelnen Ausreißer ab. Zuhause gilt sofort.
- Hauswacht prüft **sonst nichts**: keine Ortung, keine Tür, keine Genauigkeit, keine
  eingefrorene Ortung, keine Signale.
- Dieselbe Entität gilt fürs Ankommen, für „Bei Rückkehr“ und für die Ausgangserkennung.
- **Automationen:** Eine Automation hat keinen Zustand „weg“/„da“. Man lässt sie einen Helfer
  setzen (z. B. `input_boolean.ben_weg`) und wählt den Helfer.

Der eigene Auslöser je Person aus 0.66 geht in diesem Weg auf (gleiche Speicherung, erweitert).

#### Standard

- **Neue Installationen:** „Home Assistant entscheidet“ mit der Person selbst.
- **Bestehende Installationen** behalten ihr Verhalten: Wer nichts eingestellt hat, bleibt bei
  „Hauswacht bestätigt“, „eines reicht“ und eigene Auslöser bleiben, was sie sind.
- Der **Check-up** schlägt „Home Assistant entscheidet“ vor, wenn eine Person bei „Hauswacht
  bestätigt“ einen Geofence- oder Vorlagen-Tracker hat (Fall 1), mit Knopf zum Übernehmen.

#### Vereinfachungen bei „Hauswacht bestätigt“

- Die Markierung **„Zählt als Ortung (Geofence)“ zählt immer**, auch wenn der Tracker
  Koordinaten hat. Geofence-Tracker werden nicht auf eingefrorene Ortung geprüft.
- **Richtungssensoren** (Proximity „Bewegung“) zählen standardmäßig nur fürs Ankommen. Wer will,
  hakt sie fürs Weggehen an. Bestehende Haken bleiben; der Check-up weist darauf hin.
- Eingefrorene Ortung und Genauigkeit „streng“ gibt es nur noch hier – und sie werden angezeigt.

### 2. Bestätigungsfenster statt Wartezeit

Bei „Scharf, wenn alle weg“ ersetzt das **Bestätigungsfenster** die Wartezeit:

- Das **erste „weg“-Signal der letzten Person**, die im Profil steht, öffnet das Fenster
  (Standard 15 Minuten).
- Gilt diese Person **innerhalb des Fensters** als weg (Beleg, Tür, Mindestdauer), wird
  **sofort** scharf geschaltet.
- Gilt sie erst danach als weg, ist das Fenster **verfallen**: nicht scharf, dafür eine
  Systemmeldung mit Grund. Kommt sie zurück und geht erneut, beginnt alles von vorn.
- Bei „Home Assistant entscheidet“ ist das erste „weg“ die Entität selbst – nach der Mindestdauer
  ist sie bestätigt. Gleiches gilt für den **eigenen Auslöser für „alle weg“** im Profil: auch
  er hat eine Mindestdauer (Standard 1 Minute).
- **Beim Update** wird die bisherige Wartezeit mit demselben Wert zum Bestätigungsfenster. Die
  Hinweise zum Update sagen deutlich: Es wird jetzt sofort nach der Bestätigung scharf, nicht
  erst nach Ablauf.

*Beispiel:* Ben geht als Letzter. Um 8:00 verliert sein Handy das WLAN (Fenster bis 8:15). Um 8:04
ortet ihn die App 300 m entfernt – Beleg, sofort scharf. Schläft das Handy dagegen auf dem Sofa
ein, kommt kein Beleg; um 8:15 verfällt das Fenster, nichts passiert.

**Messung und „Was wäre wenn“:** Ein Irrtum zählt als „fälschlich“, wenn er **im Fenster
bestätigt** worden wäre, also scharf geschaltet hätte – nicht mehr nach seiner Dauer.

### 3. Hinweis bei Widerspruch

Bei „Hauswacht bestätigt“ und „eines reicht“ kann Hauswacht etwas anderes sagen als Home
Assistant (die Person-Entität). Das wird nie mehr still hingenommen:

- **Richtung A – HA „weg“, Hauswacht nicht:** Es wird nicht scharf, obwohl alle weg sind.
- **Richtung B – Hauswacht „weg“, HA „zuhause“:** Es könnte scharf werden, obwohl jemand da ist.
  Bei „eines reicht“ ist das beim Weggehen gewollt; dort zählt es nur, wenn danach eines der
  Ankommen-Signale wieder „zuhause“ sagt.
- Ein Hinweis entsteht, wenn der Widerspruch **länger als die Schwelle** dauert (einstellbar,
  Standard 10 Minuten), **eine Folge hat** (die Person steht in einem Profil mit „Scharf, wenn
  alle weg“ oder „Bei Rückkehr“, und das Profil würde schalten) – höchstens einmal je Weggehen
  bzw. Heimkommen.
- Inhalt: ein Satz mit Grund und Tipp, ohne Koordinaten, z. B. „Ben: Home Assistant sagt seit
  10 Minuten ‚weg‘, Hauswacht noch nicht. Grund: ‚Home Bewegung‘ ist ‚unbekannt‘.“
- Anzeige: live bei der Person (Einstellungsseite, Testkarte), im Check-up als Rückblick der
  letzten 14 Tage. Richtung B zusätzlich sofort als Nachricht an die System-Empfänger;
  Richtung A als Nachricht nur, wenn eingeschaltet (Standard aus).

## Folgen

- Wer eine erprobte Erkennung hat, wählt „Home Assistant entscheidet“ – Hauswacht folgt ihr.
- „Hauswacht bestätigt“ bleibt für alle, die mehrere unzuverlässige Signale haben; es wird
  durchschaubarer und meldet, wenn es bremst.
- Bestehende Installationen ändern sich nur beim Bestätigungsfenster (früher scharf); darauf
  weisen die Hinweise zum Update hin.
- Szenario-Vorschau, Check-up, „Einrichten nach Zielen“, „Was wäre wenn“, Testkarte und Doku
  werden angepasst.

## Nachtrag 0.67.0b4: Fenster nur für Personen mit Beleg

Im Betrieb zeigte sich (29.11.2026): Eine Person mit „Home Assistant entscheidet“ ging zuletzt
und öffnete das Fenster; die andere Person („Hauswacht bestätigt“) war erst nach ihrem Beleg
bestätigt, das Fenster (2 Minuten, aus der alten Wartezeit übernommen) war da längst verfallen.

Entscheidung:

- Das Bestätigungsfenster gilt nur für Personen, die einen Beleg brauchen („Hauswacht
  bestätigt“, „eines reicht“). Bei „Home Assistant entscheidet“ und beim eigenen Auslöser für
  „alle weg“ ist die Mindestdauer die Bestätigung; sie öffnen das Fenster nicht und begrenzen es
  nicht.
- Gemessen wird bis zur Bestätigung der letzten Person mit Beleg – wer danach per Mindestdauer
  dazukommt, verlängert nichts.
- Entscheidet Home Assistant für alle Personen eines Profils, blendet das Profil das Feld aus.
- Check-up: Warnung, wenn das Fenster kürzer ist als das gemessene Weggehen einer Person mit
  Beleg (mit Knopf). Die Szenario-Vorschau rechnet mit dieser gemessenen Zeit.
- Fenster unter 15 Minuten werden beim Update **nicht** automatisch angehoben (Entscheidung des
  Betreibers); der Check-up weist darauf hin.
