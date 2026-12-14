# ADR 0022: Anwesenheit überarbeitet – drei Wege je Person, Bestätigungsfenster, Hinweis bei Widerspruch

- Status: angenommen (0.67.0b1), Nachtrag 0.68.0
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

## Nachtrag 0.68.0: Einfacher, vorhersagbar, übersteht Neustarts

- Status: angenommen (geplant 0.68.0)
- Datum: 2026-12-01
- Anlass: Ein Tester kam mit einer einfachen, erprobten Logik („alle weg → scharf, einer zurück →
  unscharf“, je Person ein Binärsensor). Mit Hauswacht 0.67 wurde nicht scharf geschaltet bzw.
  nicht unscharf. Ursachen im Code: (1) Sind alle weg, während ein anderes Profil scharf ist
  (z. B. „Nacht“ bis 07:30), ist „alle weg“ für diesmal erledigt – nach dem Ende von „Nacht“
  prüft niemand neu. (2) „Bei Rückkehr: immer“ verlangt fest 5 Minuten „sicher weg“; das steht
  nirgends in der Oberfläche. (3) Ein Neustart oder Neuladen setzt „seit wann weg“ und die
  Mindestdauer auf „jetzt“. (4) Binärsensoren mit `on` = weg sind ohne eigene Werte verdreht –
  die Einstellung dafür findet kaum jemand.

Grundsatz bleibt: **Eine vorhandene, erprobte Anwesenheitserkennung darf Hauswacht nicht
aushebeln** – und was Hauswacht tut, muss man vorhersagen können.

### 1. Neu prüfen, wenn ein Zeitprofil endet

Endet ein Profil **automatisch** (Uhrzeit, Zeitplan-Helfer) und sind alle Personen eines Profils
mit „Scharf, wenn alle weg“ schon weg, prüft Hauswacht dieses Profil sofort neu und schaltet es
scharf – mit seiner Ausgangsverzögerung, wie sonst auch.

*Beispiel:* „Nacht“ ist von 22:00 bis 07:30 scharf. Anna und Ben fahren um 06:45 los. Um 07:30
endet „Nacht“; Hauswacht sieht: beide weg → „Abwesend“ wird scharf.

### 2. Wer von Hand unscharf schaltet, entscheidet bewusst

Schaltet jemand **von Hand** unscharf – App, Dashboard, Keypad, Karte, Sprachassistent, egal
wo –, bleibt die Anlage unscharf, **bis jemand zurückkommt**. Gehen danach wieder alle, wird wie
gewohnt scharf geschaltet. Neu prüfen nach Punkt 1 gilt nur für automatisches Unscharf.

*Beispiel:* Anna und Ben sind im Urlaub, „Abwesend“ ist scharf. Carla soll die Blumen gießen;
Anna schaltet per App unscharf. Hauswacht schaltet nicht von selbst wieder scharf, auch nicht
nach Stunden – erst wenn Anna oder Ben heimkommen und später wieder alle gehen.

Dieser Zustand („alle weg ist für diesmal erledigt“) übersteht Neustarts (Punkt 5).

### 3. Entweder Uhrzeit oder Anwesenheit – kein Vorrang, kein Wechsel

Ein Profil schaltet **entweder** nach Uhrzeit (oder Zeitplan) **oder** wenn alle weg sind – nicht
beides. Im Profil wählt man oben unter „Was schaltet von selbst?“: **nicht automatisch**, **nach
Uhrzeit oder Zeitplan**, **wenn alle weg sind**. Wochentage und „Unscharf um“ gehören zu „nach
Uhrzeit“. „Bei Rückkehr“ ist davon unabhängig und geht in jedem Profil.

- Profile lösen sich **nie** gegenseitig ab. Scharf geschaltet wird weiterhin **nur aus
  unscharf**. Für Uhrzeit und Anwesenheit legt man zwei Profile an („Nacht“ und „Abwesend“);
  Punkt 1 sorgt dafür, dass „Abwesend“ nach dem Ende von „Nacht“ scharf wird.
- Ein Vorrang innerhalb eines Profils (Uhrzeit gegen Anwesenheit) war erwogen und wurde verworfen:
  zu schwer vorherzusagen. Andere Anlagen trennen das ebenso (Zeitplan als eigenes Szenario,
  Ortung oft nur als Erinnerung).
- **Bestehende Profile mit beidem** laufen nach dem Update weiter wie bisher. Der Check-up warnt
  („bitte eines wählen“), und speichern lässt sich das Profil erst wieder, wenn eine Art gewählt
  ist – die Einstellungen der anderen werden dann entfernt. Kein stilles Umstellen.
- Der Assistent hält sich daran: Das Ziel „Abwesend“ ersetzt Uhrzeiten des Profils (als
  Überschreiben markiert), das Ziel „Nacht“ ersetzt „alle weg“; bei der Garage gilt „alle weg“
  oder Uhrzeiten.

### 4. Rückkehr-Mindestzeit einstellbar

Die feste Regel „mindestens 5 Minuten sicher weg“ bei „Bei Rückkehr: immer“ und „reinlassen“
wird eine **Einstellung je Profil**: 0 bis 15 Minuten, **Standard und Empfehlung 5 Minuten**.
Sie gilt für alle Wege der Anwesenheit.

- Die Oberfläche sagt, wozu sie da ist: „Schützt vor kurzen Ortungs-Sprüngen. Mit 0 schaltet
  jede Rückkehr unscharf – auch wenn das Handy nur kurz ‚weg‘ gemeldet hat.“
- Unter 2 Minuten zeigt die Seite einen Hinweis (keine Sperre).
- Schaltet die Rückkehr deswegen **nicht** unscharf, steht das in Testkarte und Logbuch, z. B.
  „Ben ist zurück, war aber nur 4 Minuten weg (mindestens 5) – nicht unscharf geschaltet.“

### 5. Neustart und Neuladen: Zustand übernehmen statt neu zählen

- Hauswacht **speichert** je Person „seit wann sicher weg“ und je Profil „alle weg ist für
  diesmal erledigt“ (Punkt 2).
- Nach Start oder Neuladen gilt: Ist die Person immer noch weg, zählt die **gespeicherte** Zeit.
  Ohne gespeicherte Zeit nimmt Hauswacht bei „Home Assistant entscheidet“ die Zeit der letzten
  Änderung der Entität aus Home Assistant (bei einem Attribut: letzte Aktualisierung); sonst
  „jetzt“ wie bisher.
- Damit laufen Mindestdauer und Rückkehr-Mindestzeit nach einem Neustart **weiter** statt neu.
- „Verhalten nach Neustart“ ([ADR 0008](0008-verhalten-nach-neustart.md)) bleibt unverändert.
  Ist die Anlage nach dem Start unscharf und sind alle weg, schaltet „alle weg“ scharf – außer
  „erledigt“ ist gespeichert (z. B. nach Unscharf von Hand).
- *Ergänzt 0.70.1:* War die Person laut Speicher weg und ist nach dem Start zuhause (auch über
  kurz „unklar“), ist das eine **Rückkehr** – „Bei Rückkehr“ greift wie sonst (Mindestzeit,
  „nur wenn automatisch scharf“). Vorher wurde sie still als „zuhause“ übernommen, und die
  Anlage blieb scharf. Die letzten Entscheidungen werden mit gespeichert.

### 6. Werte umkehren

Bei Binärsensoren, `input_boolean` und Schaltern zeigt „Home Assistant entscheidet“ neben der
Entität die Checkbox **„Werte umkehren (an = weg)“**. Sie setzt intern den „weg“-Wert auf `on`
– dieselbe Speicherung wie bisher, nur auffindbar. Wer schon `on` als „weg“-Wert eingetragen
hat, sieht den Haken gesetzt.

Der **Check-up** (und der Kasten der Person unter System → Anwesenheit) warnt, wenn die Werte
verdreht wirken: Die an/aus-Entität sagt „weg“, die Person-Entität derselben Person aber
„zuhause“ (oder umgekehrt), und beide stehen seit über 10 Minuten so – mit Knopf „Werte umkehren“
bzw. „Werte umkehren abhaken“. Geprüft wird der aktuelle Stand; ein Rückblick wie beim Hinweis
bei Widerspruch (Abschnitt 3) ist dafür nicht nötig.

### 7. Neue Namen für die drei Wege

Die Logik bleibt. Name und Darstellung ändern sich, damit klar ist, womit man anfängt:

| Neu | Bisher | Für wen |
|---|---|---|
| **Einfach** – Home Assistant entscheidet | Home Assistant entscheidet | Standard. Wer eine Person, einen Tracker oder einen Helfer hat, der „weg“ zuverlässig weiß. |
| **Erweitert** – Hauswacht bestätigt | Hauswacht bestätigt | Mehrere unzuverlässige Signale; Hauswacht verlangt einen Beleg. |
| **Spezial** – eines reicht nach Tür | Eines reicht (nach Tür) | Wenn ein schnelles Signal nach dem Türöffnen genügen soll. |

- „Einfach“ steht oben und ist vorgewählt; „Erweitert“ und „Spezial“ zeigen beim Auswählen in
  einem Satz, was zusätzlich geprüft wird.
- Ob die Logik von „Erweitert“ und „Spezial“ später zusammengelegt wird, ist offen (eigene
  Entscheidung).

### 8. Alte Installationen

Personen ohne eigene Einstellung laufen bei Installationen von vor 0.67 weiter über „Erweitert“.
Das bleibt so (kein stilles Umstellen). Der **Check-up** weist darauf hin: „Für Anna und Ben ist
nichts gewählt – sie laufen über ‚Erweitert‘. Für die meisten reicht ‚Einfach‘.“ mit Knopf zum
Übernehmen.

### 9. Nachvollziehbar: warum (nicht) geschaltet

- Hauswacht merkt sich die **letzten 50 Entscheidungen** der Automatik (scharf, nicht scharf,
  unscharf, nicht unscharf – mit Grund, Profil, Personen, Zeit). Sie stehen in Testkarte und
  Diagnose-Download ([ADR 0019](0019-konfiguration-herunterladen.md)), **ohne Koordinaten**.
- Nicht nur Taten, auch Nicht-Taten: „Alle weg, aber ‚Nacht‘ ist scharf –
  ‚Abwesend‘ wartet bis 07:30.“

### 10. Tests

Integrationstests mit Home Assistant für:

- zwei Personen „Einfach“: einer geht, beide weg (scharf), einer kommt zurück (unscharf);
- Binärsensor mit „Werte umkehren“;
- Neustart, während beide weg sind (Mindestdauer und Rückkehr-Mindestzeit laufen weiter);
- „Nacht“ endet, während alle weg sind (Punkt 1); Uhrzeit und „alle weg“ in einem Profil wird
  abgelehnt (Punkt 3);
- Unscharf von Hand, während alle weg sind – bleibt unscharf, auch über einen Neustart;
- Rückkehr-Mindestzeit 0 und 15.

### Folgen

- Martins Fall – und jeder ähnliche – funktioniert mit „Einfach“, ohne versteckte Regeln.
- Bestehende Installationen verhalten sich gleich, bis auf Punkt 1 (nach dem Ende eines
  Zeitprofils kann jetzt „Abwesend“ scharf werden) und Punkt 5 (Neustart zählt nicht mehr neu).
  Profile mit Uhrzeit und „alle weg“ laufen weiter, müssen beim nächsten Speichern aber auf eine
  Art festgelegt werden (Punkt 3). Das steht in den Hinweisen zum Update.
- Oberfläche, Szenario-Vorschau, „Was wäre wenn“, Check-up und Doku (de/en) werden angepasst.

## Nachtrag 0.75.0: „Nur in dieser Zeit“ für „alle weg“

- Status: angenommen (geplant 0.75.0)
- Datum: 2026-12-14
- Anlass: Wunsch, „alle weg“ nur zu bestimmten Zeiten scharf schalten zu lassen, z. B. nur
  werktags 08:00–10:00 – als einfaches Zeitfenster oder mit Zeitplan-Helfer.

### Entscheidung

Neues, optionales Feld bei „Scharf, wenn alle weg“: **rund um die Uhr** (Standard, wie bisher),
**Zeitfenster** (von–bis, dazu Tage; auch über Mitternacht) **oder Zeitplan-Helfer** (an =
erlaubt). Gespeichert als `auto_away_from`, `auto_away_until`, `auto_away_days`,
`auto_away_schedule` – eigene Schlüssel, damit alte Werte von `auto_weekdays` nichts einschränken.

- Es ist eine **Bedingung**, kein Auslöser. Punkt 3 („entweder Uhrzeit oder Anwesenheit“) bleibt:
  Das Profil zählt weiter als „wenn alle weg“, nicht als „nach Uhrzeit“.
- **Beginn:** Sind beim Beginn schon alle weg, wird geprüft und scharf geschaltet – wie beim Ende
  eines anderen Profils (Punkt 1). Bestätigungsfenster und Mindestdauer zählen weiter ab dem
  Weggehen.
- **Ende:** Das Profil bleibt scharf, bis jemand zurückkommt. Kein „Unscharf um“.
- **Außerhalb:** Nichts wird geschaltet und nichts als erledigt vermerkt; einmal je Weggehen das
  Ereignis `AutoArmOutsideTime`. Unscharf von Hand (Punkt 2) gilt unverändert.
- Fenster über Mitternacht gehört zum Tag, an dem es beginnt. Ein Zeitplan, der unbekannt oder
  nicht verfügbar ist, erlaubt nichts (sichere Seite).

### Folgen

- Bestehende Profile ändern sich nicht (leer = rund um die Uhr).
- Szenario-Vorschau und „Was wäre wenn“ berücksichtigen die Zeit noch nicht.
