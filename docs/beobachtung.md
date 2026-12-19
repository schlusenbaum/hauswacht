# Messwerte

**Deutsch** | [English](en/observations.md)

Hauswacht misst still im Hintergrund, wie lange Handys, WLAN und Türen beim Heimkommen und
Weggehen brauchen – und schlägt daraus Zeiten vor. Messwerte **schalten nichts**. Die
[Funkstille-Beobachtung](melder.md#funkstille-beobachtung-der-richtige-wert-aus-euren-daten)
steht bei den Meldern.

## Messwerte sammeln

*Ab 0.69* ([ADR 0025](entwicklung/adr/0025-messwerte-und-anwesenheit-neu.md)): **Einstellungsseite
→ System → Messwerte → Bearbeiten.**

- **„Messwerte sammeln (nur auf diesem System)“** – bei neuen Installationen an. Bis 0.68 hieß
  das „Heimkehr beobachten“; der Wert wird übernommen.
- **Wer gemessen wird, ergibt sich aus den Einstellungen:** die Personen unter
  [Anwesenheit](profile.md#drei-wege-je-person) und die Personen der Automatik („Scharf, wenn
  alle weg“, „Bei Rückkehr“), mit ihren Signalen. Eine eigene Personenliste gibt es nicht mehr.
- **Aufbewahren:** 14, 30, 60 oder 90 Tage, **Standard 30**. Ältere Werte werden gelöscht.
- **Ausschalten löscht alle Messwerte** (nach Rückfrage).
- Gespeichert werden nur Zeitpunkte, Entitäten und Dauern – **keine Orte**. Messwerte kommen nie
  in eine [Sicherung](sichern-und-wiederherstellen.md).
- **Die Ergebnisse stehen am Feld**, für das sie gedacht sind – mit „übernehmen“, wo es passt.
  *Beispiele* im Profil:
  - an der Eingangsverzögerung: „📏 Gemessen: Tür auf bis unscharf typisch 14 s, längstens 22 s
    (8 Mal) → Empfehlung 45 s. [übernehmen]“
  - bei „Bei Rückkehr“: „📏 Gemessen: Das Handy von Anna meldet ‚zuhause‘ höchstens 40 s nach
    der Tür (6 Heimkehrten).“
  - am Bestätigungsfenster: „📏 Gemessen: Weggehen dauert bei Ben höchstens 3 min (7 Mal).“
  - an der Wartezeit der Ausgangserkennung: „📏 Gemessen: Empfehlung 4 min …“

Mit 0.69 fangen die Messwerte einmal **neu** an (die alten werden gelöscht).

## Was gemessen wird

Hauswacht zeichnet auf, wann eine **Eingangstür** (Sensoren mit der Rolle „entry“)
geöffnet wird und wann eine Person als **heimgekommen** erkannt wird – für die Person insgesamt
und für jede ihrer Ortungsquellen einzeln (z. B. Router, App, iCloud). Daraus berechnet
Hauswacht, wie eine automatische Heimkehr bei euch funktionieren würde.

> Das Messen **schaltet nichts**: kein Unscharf, kein Alarm, keine Benachrichtigung.
> Ein Test stellt sicher, dass dieser Teil des Codes keine Aktionen aufrufen kann.

Ausgewertet wird jede Heimkehr nach mindestens 5 Minuten Abwesenheit:

| Wert | Bedeutung |
|---|---|
| mit Tür | Innerhalb von 5 Minuten wurde eine Eingangstür geöffnet |
| ohne Tür | Keine Türöffnung – meist eine Falschmeldung der Ortung |
| Verzögerung | Sekunden zwischen Türöffnung und erkannter Heimkehr (negativ = vorher erkannt) |
| Fehlalarme bei X s | So oft wäre die Heimkehr erst nach einer Eingangsverzögerung von X Sekunden erkannt worden |

- **Sensor „Heimkehr-Beobachtung“**: Anzahl ausgewerteter Heimkehrten; die Zahlen pro Quelle
  stehen im Attribut `sources`, die letzten zehn Heimkehrten im Attribut `recent`, die Zeiten
  „Tür auf bis unscharf“ im Attribut `entry_times`.
- **Knopf „Heimkehr-Bericht“**: erstellt eine Übersicht als Benachrichtigung in Home Assistant.
- **Ansehen, speichern, zurücksetzen:** auf der Einstellungsseite, siehe
  [Messungen auf der Einstellungsseite](#messungen-auf-der-einstellungsseite).
- **Herunterladen:** auch in der Karte [„Hauswacht Übersicht“](uebersicht.md) → Abschnitt **Überwachung** →
  - **Bericht** – derselbe Bericht als Markdown-Datei, dazu die letzten Heimkehrten;
  - **Tabelle (CSV)** – jede einzelne Heimkehr und jeder Eingang als Zeile: Zeitpunkt, Person
    und Quelle, Tür, Sekunden nach dem Öffnen, wie lange die Person weg war, Ergebnis. Die
    Datei öffnet sich direkt in Excel, Numbers oder LibreOffice (Semikolon, Umlaute korrekt).
- Gespeichert werden nur Zeitpunkte, so lange wie unter „Aufbewahren“ eingestellt (Standard 30 Tage).

Nach zwei bis vier Wochen zeigt der Bericht, ob eine Heimkehr-Automatik bei euch zuverlässig
wäre, für welche Personen und Ortungsquellen, und mit welcher Eingangsverzögerung.

### Messungen auf der Einstellungsseite

Alles, was Hauswacht misst, steht auch auf der
[Einstellungsseite](einstellungsseite.md) → **System** → Karte **Messwerte**:

- **Seit wann:** „Heimkommen gemessen seit 07.11.2026 (15 Tage, 84 Türöffnungen) · Weggehen
  gemessen seit 21.11.2026 (1 Tag)“.
- **Tabelle je Person:**

  | Person | Heimgekommen (mit Tür) | Rausgegangen mit Tür | längste Zeit bis „weg“ | Schweigepausen (längste) |
  |---|---|---|---|---|
  | Ben | 23 (21) | 4 | 95 s | 2 (6 min) |

  Hinter jeder Spaltenüberschrift steht ein **ⓘ**: Mauszeiger drauf zeigt die Erklärung,
  Antippen (Handy, Tablet) zeigt sie direkt unter der Tabelle, nochmal Antippen blendet sie aus.
  Darunter klappt **„Was bedeuten die Spalten?“** alle Erklärungen auf einmal auf. Eine
  **Schweigepause** ist ein „weg“ ohne Tür davor, siehe [Was ist eine Schweigepause?](#was-ist-eine-schweigepause).
  Gezählt wird beim Heimkommen das **frühestes Signal** je Person, beim Rausgehen **alle
  Signale** zusammen – beides so, wie die Profil-Automatik zählt (siehe [Weggehen](#weggehen-vorbereitung-für-rausgehen-ohne-pin-erkennen)).
- **Empfehlung je Person** für „Rausgehen ohne PIN erkennen“: ✅ zuverlässig mit Wartezeit,
  ⚠️ Warnhinweis mit Tipp, oder grau „noch zu wenig gemessen“.
- **Eingänge:** je Tür, wie oft die Eingangsverzögerung lief, die längste Zeit bis unscharf und
  die empfohlene Eingangsverzögerung (siehe [Tür auf bis unscharf](#tür-auf-bis-unscharf)).

Darunter die Knöpfe:

| Knopf | Was passiert |
|---|---|
| **Bericht anzeigen** | Zeigt den ganzen Bericht direkt auf der Seite (noch einmal drücken: ausblenden) |
| **Bericht speichern** | Lädt den Bericht als Markdown-Datei herunter |
| **Tabelle speichern (CSV)** | Lädt jede einzelne Messung als Tabelle herunter |
| **Einzelwerte prüfen** | *Ab 0.67:* Zeigt jeden einzelnen Messwert mit einem Haken „zählt mit“ – siehe [Einzelne Werte nicht mitzählen](#einzelne-werte-nicht-mitzählen) |
| **Heimkommen zurücksetzen** | Beginnt nur die Messung „Heimkommen“ neu (Heimkehrten, Türöffnungen, Empfehlung „Unscharf mit Türbeleg“); Weggehen und Eingänge bleiben |
| **Weggehen zurücksetzen** | Löscht nur die Messung „Weggehen“ und beginnt sie neu; Heimkommen und Eingänge bleiben |
| **Alle Messungen zurücksetzen** | Löscht Heimkommen, Eingänge und Weggehen und beginnt neu |

Zurücksetzen fragt vorher nach, ändert **keine Einstellung** und schaltet nichts. Sinnvoll z. B.
nach dem Einrichten neuer Signale (Companion App), damit alte Werte die Empfehlung nicht
verfälschen. Tipp: vorher **Tabelle speichern**, wenn du die alten Werte behalten willst.
Die Knöpfe zum Zurücksetzen sehen nur Administratoren.

### Einzelne Werte nicht mitzählen

*Ab 0.67.* Manchmal verfälscht **ein einziger Ausreißer** die Empfehlung – z. B. hat Bens Handy
einmal 755 s gebraucht, bis es nach der Tür „zuhause“ meldete, sonst immer unter 40 s. Der
Check-up warnt dann „Eingangsverzögerung 50 s reicht für den Türbeleg von Ben nicht (755 s)“.
Damit du dafür nicht die ganze Messung zurücksetzen musst:

1. **Einzelwerte prüfen** drücken. Es erscheint je Person eine Liste ihrer Heimkehren
   („Handy 755 s nach der Tür erkannt“, „Handy vor der Tür erkannt“, „Heimkehr ohne Tür“) und
   darunter die Liste der **Eingänge** („Haustür: unscharf nach 18 s“).
2. Beim Ausreißer den Haken **„zählt mit“** wegnehmen.
3. Die Empfehlung rechnet **sofort** neu. Neben der Person steht dann z. B. „Empfehlung
   ‚Unscharf mit Türbeleg‘: Eingangsverzögerung 45 s **(geändert: vorher 755 s, jetzt 45 s)**“.
   Auch der Check-up und alle Hinweise nutzen ab jetzt den neuen Wert.

**Gelöscht wird nichts.** Der Wert bleibt in der Liste (grau) und in der CSV-Tabelle; den Haken
kannst du jederzeit wieder setzen. Nur Administratoren können Haken ändern.

*Ab 0.75* nennt der Check-up beim Hinweis, **wann** der größte Wert war („Der größte Wert war am
12.12. 20:34“) – so findest du ihn in der Liste schnell. Die Liste zeigt die letzten 50 Werte je
Person und die letzten 50 Eingänge. (Bis 0.75 kam der Haken wegen eines Fehlers nie an.)

### Welche Tür zu einer Heimkehr gehört

Hauswacht nimmt die Türöffnung, die dem ersten „zuhause“-Signal am nächsten liegt – mit zwei
Ausnahmen (*ab 0.75*), die vorher Ausreißer erzeugt haben:

- **Die Tür muss nach dem Weggehen aufgegangen sein.** Beispiel: Ben ist zuhause, Carla kommt
  durch die Hintertür, kurz danach meldet Bens Handy für ein paar Minuten „weg“ (WLAN schläft)
  und dann wieder „zuhause“. Carlas Tür ist nicht Bens Heimkehr.
- **Eine Tür, durch die gerade jemand anderes gegangen ist,** zählt nicht, wenn das Signal erst
  danach kommt. Beispiel: Anna geht um 20:53 raus, Carlas Handy meldet um 20:59 „zuhause“ –
  ohne eigene Türöffnung. Annas Tür ist nicht Carlas Heimkehr.

„Tür auf bis unscharf“ wird außerdem nicht gemessen, wenn die Tür in der Testkarte nur simuliert
war (*ab 0.75*).

## Zusätzliche Signale je Person

*Ab 0.69:* Einstellungsseite → System → Karte **Anwesenheit** → bei der Person **Ändern** → Weg
„Erweitert“ oder „Spezial“ → **Zusätzliche Signale**. Bei „Einfach“ braucht es keine. Je früher und
zuverlässiger ein Signal, desto besser.

Die Signale gelten **auch für die Profil-Automatik** („Scharf, wenn alle weg“, „Bei
Rückkehr“). Wie die Automatik die Signale verbindet, steht unter
[Profile → Woran Hauswacht erkennt, wer zuhause ist](profile.md#woran-hauswacht-erkennt-wer-zuhause-ist).

| Signal | Woher | gilt als „zuhause“ |
|---|---|---|
| WLAN-Sensor | Companion App: Android „WLAN-Verbindung“ (`sensor.<handy>_wifi_connection`, unter Einstellungen → Companion App → Sensoren verwalten aktivieren), iPhone „SSID“ (`sensor.<handy>_ssid`, Standort „Immer“ + „Genauer Standort“) | verbunden mit einem der **Heim-WLANs** (Feld bei den Signalen der Person, durch Komma getrennt) |
| Bluetooth | z. B. Bermuda mit dem BLE-Sender der Android-App | `device_tracker` = zuhause |
| Router | z. B. FRITZ!Box Tools (ohne App, aber träge) | `device_tracker` = zuhause |
| Annäherung | Integration **„Nähe“** (Einstellungen → Geräte & Dienste → Integration hinzufügen → Nähe; Zone Zuhause, Personen): Sensor `sensor.<nähe>_<person>_direction_of_travel` | nähert sich oder angekommen; Fenster 15 min statt 5 min, weil die Annäherung oft Minuten vor der Tür kommt |
| Annäherung (Places) | Zusatz-Integration **Places** (HACS): Sensor `sensor.places_<person>_direction_of_travel` | „towards home“ = zuhause, „away from home“ = weg, „stationary“ zählt nicht (ab 0.60) |
| Binärsensor | beliebig | an |

Zusätzlich wertet Hauswacht je Person das **„frühestes Signal“** aus: der Zeitpunkt, an dem
die Person wieder als zuhause gilt – **genau so, wie die Profil-Automatik entscheidet**: Person,
Ping, WLAN, Bluetooth … und die Richtung (Nähe, Places) nur mit **„angekommen“**.
**„Nähert sich“ zählt nicht** – sonst würde jede Fahrt in der Umgebung, die kurz Richtung
Zuhause führt, als Heimkommen gelten. So zeigt die Empfehlung für „Unscharf mit Türbeleg“
(unten), was die Automatik wirklich braucht (ab 0.60). Wie früh die Annäherung kommt, steht
weiter in der eigenen Zeile des Richtungssensors. Die Beobachtung nimmt dabei auch die
Geräte-Tracker der Person einzeln dazu.

### Empfehlung für „Unscharf mit Türbeleg“

Sobald es Heimkehrten **mit Tür** gibt, enthält der Bericht einen Abschnitt **„Unscharf mit
Türbeleg – nötige Eingangsverzögerung je Person“**. Beispiel:

```
- Ben: mindestens 60 s (längste Erkennung nach dem Öffnen: 48 s; 30 Heimkehrten mit
  Tür, 2 ohne Tür – die würden ignoriert)
- Leo: mindestens 5 s (längste Erkennung nach dem Öffnen: 0 s; 22 Heimkehrten mit Tür,
  23 ohne Tür – die würden ignoriert)
```

So liest du das:

- **mindestens … s:** Mit dieser Eingangsverzögerung hätte „Mit Türbeleg“ bei jeder
  beobachteten Heimkehr rechtzeitig unscharf geschaltet (längste Verspätung plus 25 %
  Puffer, mindestens 5 s). Die Eingangsverzögerung selbst stellst du im Profil ein – für
  das Aufschließen ohne Handy brauchst du ohnehin genug Zeit.
- **ohne Tür:** Geister-Heimkehrten. „Mit Türbeleg“ ignoriert sie.
- Den Wert findest du auch im Attribut `door_proof` des Sensors „Heimkehr-Beobachtung“.

## Tür auf bis unscharf

Läuft eine Eingangsverzögerung, misst Hauswacht, wie lange es bis zum Unscharfschalten dauert
(oder ob es zu spät war). Je Tür: Anzahl, rechtzeitig, zu spät, typische und längste Zeit und
eine **Empfehlung für die Eingangsverzögerung** (längste Zeit plus 25 %, mindestens 5 s, auf
5 s aufgerundet). Hilfreich z. B., um den Platz für ein Bedienteil an der Wand zu prüfen.

Wirst du per [Durchgang](durchgang.md) reingelassen (z. B. per Handy), bleibt die Anlage scharf
und niemand muss unscharf schalten. So ein Eingang steht in der CSV-Tabelle als „per Durchgang
reingelassen“, zählt aber **weder als rechtzeitig noch als zu spät** (ab 0.60).

## Weggehen (Vorbereitung für „Rausgehen ohne PIN erkennen“)

Ab 0.60 misst die Heimkehr-Beobachtung auch das **Weggehen**. Das ist die Messung für eine
spätere Funktion ([ADR 0014](entwicklung/adr/0014-ausgangserkennung.md)): Wer bei scharfem
Profil vergisst, den PIN einzugeben, und durch die Haustür rausgeht, soll keinen Alarm
auslösen – weil sein Handy kurz danach „weg“ meldet. Dafür muss Hauswacht wissen, **wie schnell**
eure Handys „weg“ melden und **wie oft sie einfach nur schweigen**. Auch diese Messung
**schaltet nichts**.

Es gilt ein einfacher Grundsatz: **Ohne geöffnete Tür kann niemand weggehen.**

| Wert | Bedeutung |
|---|---|
| Rausgehen mit Tür | Eine Quelle meldet „weg“, und bis zu 15 Minuten vorher ging eine Eingangstür auf |
| typisch / längste bis „weg“ | Zeit von „Tür auf“ bis „weg“ |
| Schweigepause | „weg“, ohne dass vorher eine Tür aufging: meist schläft das Handy – siehe [Was ist eine Schweigepause?](#was-ist-eine-schweigepause) |
| längste Pause | wie lange die längste Schweigepause gedauert hat |

Wichtig ist vor allem die Zeile **„alle Signale“** je Person: Sie meldet erst „weg“, wenn kein
Signal der Person mehr „zuhause“ sagt (schweigende Signale zählen als weg) **und** es einen
Beleg gibt – Tür und danach Ortung außerhalb oder eine frische, genaue Ortung außerhalb (ab 0.61,
genau wie die Automatik, siehe [„weg“ nur mit Beleg](profile.md#weg-nur-mit-beleg)). „Zurück“
meldet sie, sobald eines wieder „zuhause“ meldet. Ein schlafendes Handy erscheint in dieser
Zeile deshalb nicht mehr als Rausgehen und Heimkehr. Die Zeilen der einzelnen Signale messen
weiter ohne Beleg – dort siehst du, wie oft ein Signal allein „weg“ meldet.

**Richtungs-Sensoren** (Integration „Nähe“, Places) zählen hier wie in der Profil-Automatik nur
mit **„angekommen“** (zuhause) und **„entfernt sich“** (weg). „Nähert sich“ und „steht“ werden
übergangen – wer draußen auf dem Rückweg ist, gilt also nicht als „zurück“, und ein Spaziergang
zählt nicht als zweimal Rausgehen. In der Tabelle stehen sie zusätzlich als eigene Zeile.

### Was ist eine Schweigepause?

Eine **Schweigepause** ist ein „weg“ **ohne Tür davor**: Alle Signale einer Person melden „weg“,
aber in den 15 Minuten davor (oder höchstens 1 Minute danach) ging **keine Eingangstür** auf.
Die Zahl in Klammern auf der Einstellungsseite ist die längste solche Pause in Minuten – so
lange galt die Person als „weg“, bis ein Signal wieder „zuhause“ meldete.

Weil ohne Tür niemand weggehen kann, ist eine Schweigepause meistens ein **schlafendes Handy**.
Es gibt aber drei typische Ursachen – beim Nachschauen hilft die Tabelle (CSV) oder der Verlauf
der Person in Home Assistant:

| Ursache | Woran man es erkennt | Was hilft |
|---|---|---|
| **Handy schläft** – WLAN aus, Ping kommt nicht durch, die Person ist zuhause | Die Person war in der Zeit zuhause, oft nachts | ein Signal, das nicht schläft (WLAN-Sensor der Companion App), oder Ortung „Immer“ |
| **Signal zu langsam** – die Person ist wirklich gegangen, aber ihr letztes Signal meldete erst nach mehr als 15 Minuten „weg“ | Kurz vor der Pause ging eine Tür auf, nur länger als 15 Minuten davor | schnelleres Signal; bei iCloud3 die Companion App als „Mobile App“ eintragen (sonst merkt iCloud3 das Verlassen der Zone erst bei der nächsten Abfrage) |
| **Tür ohne Kontakt** – raus durch Garage, Keller oder Terrasse | Keine Tür im Verlauf, die Person war aber unterwegs | Tür mit Kontakt als Eingangstür eintragen |

**Beispiel:** Mia geht um 17:07 durch die Haustür. Ihr iPhone meldet den Ort „Stadt“ erst um
17:22:52 – 15½ Minuten später. Hauswacht findet in den 15 Minuten davor keine Tür und zählt eine
Schweigepause, obwohl sie wirklich weg war (Ursache „Signal zu langsam“).

Warum das zählt: Für die spätere [Ausgangserkennung](#weggehen-vorbereitung-für-rausgehen-ohne-pin-erkennen)
wartet Hauswacht nach einer Türöffnung still, ob das Handy „weg“ meldet. Schläft ein Handy
zufällig genau dann ein, sähe ein Einbruch wie „Rausgehen“ aus. Deshalb warnt Hauswacht, wenn
Schweigepausen länger sind als die Wartezeit.

**Nach dem Zurücksetzen** (ab 0.61): Ein „weg“ ohne Tür in den ersten 15 Minuten nach dem
Zurücksetzen aller Messungen (oder dem Start der Beobachtung) zählt **nicht** als Schweigepause.
Die Tür kann kurz vor dem Zurücksetzen aufgegangen sein – Hauswacht weiß es nicht und lässt
dieses „weg“ deshalb weg.

### Empfehlung je Person

Der Bericht endet mit **„Rausgehen ohne PIN erkennen – Empfehlung je Person“**. Dieselben
Sätze stehen auf der Einstellungsseite in der Karte **Messwerte**,
und Empfehlung bzw. Warnhinweis erscheinen zusätzlich als [Prüfhinweis](uebersicht.md#prüfhinweise) (Tab **Übersicht**). Beispiel:

```
- Ben: Rausgehen wird zuverlässig erkannt – empfohlene Wartezeit 3 min (aus 12× Rausgehen).
- Leo: Alle Signale haben 9× länger als 4 min geschwiegen, ohne dass eine Tür aufging.
  So wäre Rausgehen nicht sicher von einem Einbruch zu unterscheiden. Tipp: ein zweites
  Signal einrichten, z. B. die Companion App mit WLAN-Sensor.
- Mia: noch zu wenig gemessen (1× Rausgehen) – die Empfehlung kommt nach mindestens
  3× Rausgehen und 2 Tagen.
```

So liest du das:

- **empfohlene Wartezeit:** längste gemessene Zeit von „Tür auf“ bis „weg“ plus Puffer (25 %,
  mindestens 1 Minute), auf ganze Minuten aufgerundet, zwischen 1 und 15 Minuten. So lange
  würde Hauswacht später still warten, bevor es Alarm gibt.
- **zuverlässig:** Die Person ist mindestens 3× durch eine Tür rausgegangen, das Weggehen
  wurde mindestens 2 Tage gemessen (gezählt ab der Installation von 0.60, nicht ab dem Start der
  Heimkehr-Beobachtung; Attribut `departure_days`), und es gab **keine** Schweigepause, die länger war als die
  Wartezeit.
- **Warnhinweis „geschwiegen“:** Alle Signale der Person waren schon länger als die Wartezeit
  still, ohne dass eine Tür aufging. Fiele so eine Pause in die Wartezeit nach einem Einbruch,
  hielte Hauswacht das für „Rausgehen“. Abhilfe: ein zusätzliches Signal, das nicht schläft –
  am besten der WLAN-Sensor der Companion App. Ein reiner Ping aufs iPhone reicht meist nicht,
  weil schlafende iPhones nicht antworten.
- **Warnhinweis „zu spät“:** Die Signale merken das Rausgehen erst nach mehr als 15 Minuten.
  Abhilfe: ein schnelleres Signal (WLAN-Sensor oder Bluetooth).
- **Schweigepausen bei mehreren Personen gleichzeitig** (innerhalb einer Minute) sehen nach
  einem WLAN- oder Router-Ausfall aus. Sie zählen für die Empfehlung nicht mit, weil die spätere
  Funktion so einen Fall eigens abfängt. Im Bericht stehen sie trotzdem.

Personen mit Warnhinweis werden später **nicht ausgeschlossen** – der Hinweis zeigt nur, dass
die Erkennung für sie unsicher wäre.

Die Werte stehen auch in den Attributen `departure` (je Quelle), `leaving_advice` (je Person) und
`departure_days` (Tage seit Beginn der Messung)
des Sensors „Heimkehr-Beobachtung“, und jede einzelne Messung als Zeile „Weggehen“ in der
**Tabelle (CSV)**.

> Gut zu wissen: Fällt eine Schweigepause zufällig in die 15 Minuten nach einer Türöffnung
> (jemand anderes geht raus), zählt sie als „Rausgehen mit Tür“ mit langer Zeit. Wirkt eine
> Empfehlung zu hoch, lohnt ein Blick in die CSV-Tabelle.

### Lebenszeichen rund um die Tür

*Ab 0.63.1 – nur Messung, schaltet nichts.*

Für die spätere Ausgangserkennung reicht es nicht zu wissen, wie schnell „weg“ kommt. Zwei
weitere Fragen entscheiden, ob sie bei euch überhaupt schützt. Deshalb hält die Beobachtung bei
**jeder Türöffnung** je Person fest, wann ihre Signale zuletzt und danach wieder „zuhause“
gemeldet haben. Ein **Lebenszeichen** ist jede Meldung „zuhause“ eines Signals der Person, auch
wenn sich der Wert nicht ändert (z. B. Ping antwortet bei jeder Abfrage erneut). Die Person
selbst und Richtungssensoren zählen nicht.

**a) Lebenszeichen vor dem Rausgehen.** Die Ausgangserkennung greift später nur für Personen,
deren Handy kurz vor dem Öffnen (bis 3 Minuten) „zuhause“ gemeldet hat. Schläft das Handy beim
Rausgehen meist schon, nützt die Ausgangserkennung dieser Person wenig.

> *Beispiel:* „Leo: beim Rausgehen 2 von 9× mit Lebenszeichen kurz vorher.“ – Sein iPhone
> schläft meistens schon, wenn er geht. Die Ausgangserkennung würde ihn selten erkennen.

**b) „Noch da“ nach der Tür.** Jemand mit Lebenszeichen bleibt zuhause, während eine Tür aufgeht
(z. B. ein Einbrecher – oder jemand anderes geht raus). Wie schnell meldet sich danach eines
seiner Signale wieder mit „zuhause“? Die Ausgangserkennung wird bei einem Einbruch Alarm geben,
sobald sich alle, die zuhause waren, wieder gemeldet haben. **So lange bliebe ein Einbruch
höchstens still.**

> *Beispiel:* „Ben: bleibt zuhause, während eine Tür aufgeht – meldet sich typisch nach
> 20 s, spätestens nach 45 s wieder.“ – Ein Einbruch bliebe höchstens 45 s still.
>
> „Mia: … meldet sich typisch nach 60 s wieder, aber 3 von 12× 15 Minuten lang gar nicht.“
> – In diesen Fällen käme der Alarm erst am Ende der Wartezeit.

Dazu gehört die Gegenprobe: **„zuhause“ nach dem Rausgehen.** Melden die Signale von jemandem,
der gerade rausgeht, nach dem Öffnen noch eine Weile „zuhause“? Das passiert z. B. bei Ping:
Die Ping-Integration meldet ein Handy erst nach einer Nachlaufzeit (meist 3 Minuten) als „weg“.
Die Ausgangserkennung muss solche Meldungen später richtig einordnen – die Messung zeigt, wie
lange sie dauern. *Ab 0.66.0b8* zählt dieser Nachklang nur bis zu dem Moment, in dem alle
Signale der Person „weg“ sagen. Ein „zuhause“ danach ist die Rückkehr. Vorher wurde z. B. eine
Rückkehr nach 6 Minuten als 6 Minuten Nachklang gezählt.

**Wo du das siehst:**

- Einstellungsseite → System → Anwesenheit → **Messungen**: Tabelle **„Vorbereitung
  Ausgangserkennung“** mit ⓘ an jeder Spalte und den Sätzen je Person (erst ab 3 Messungen).
- Im Bericht der Abschnitt **„Vorbereitung Ausgangserkennung“**.
- Attribut `exit_checks` des Sensors „Heimkehr-Beobachtung“.

| Spalte | Bedeutung |
|---|---|
| Lebenszeichen vor dem Rausgehen | mit Lebenszeichen / alle Male durch eine Tür rausgegangen |
| „noch da“ nach der Tür | typische / längste Zeit bis zum nächsten „zuhause“, wenn die Person blieb |
| ohne „noch da“ | wie oft 15 Minuten lang gar nichts kam / alle Male |
| „zuhause“ nach dem Rausgehen | wie oft und bis wie lange nach dem Öffnen noch „zuhause“ kam |

Gezählt wird eine Türöffnung erst **15 Minuten danach** – vorher ist noch offen, ob jemand
rausgegangen ist. „Weggehen zurücksetzen“ löscht auch diese Messung.
