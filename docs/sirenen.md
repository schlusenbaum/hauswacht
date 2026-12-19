# Sirenen

**Deutsch** | [English](en/sirens.md)

> **Sicherheit zuerst:** Nach der Installation sendet Hauswacht **keinen** Sirenenbefehl. Erst
> die bewusste Freigabe („Echte Sirenenansteuerung erlauben“) schaltet das frei. Im Testmodus
> sind Sirenen immer gesperrt. Ein Brand hat immer Vorrang.

**Kurz erklärt:** Bei einem Alarm schaltet Hauswacht die Sirenen des Profils ein – mit einem
Einbruchton, der gewählten Lautstärke und für die „Dauer der Alarmreaktion“. Danach, beim
Beenden des Alarms und beim Unscharfschalten schaltet Hauswacht sie wieder aus. Vorher prüft ein
eigener Sicherheitsbaustein (der „Sirenen-Guard“) jedes Mal: Ist die Ansteuerung freigegeben?
Ist der Testmodus aus? Meldet kein Rauchmelder Brand? Hat die Sirene einen Einbruchton? Erst dann
geht ein Befehl raus. **Ausschalten** darf Hauswacht seine eigenen Sirenen auch ohne Freigabe –
das ist immer die sichere Richtung; nur Testmodus und Brand verhindern es.

## Der Reiter „Alarmgeber“

Alles zu Sirenen steht auf der [Einstellungsseite](einstellungsseite.md#alarmgeber-bearbeiten) im
Reiter **Alarmgeber**:

| Stelle | Wofür | Abschnitt |
|---|---|---|
| **Sirenen bearbeiten** | Welche Sirenen Hauswacht verwenden darf; echte Ansteuerung freigeben; Experten: Schalter zulassen | [Einrichten](#einrichten) |
| **Sirene aus Schalter erstellen** | Für Sirenen, die nur als Schalter (`switch.…`) erscheinen | [Sirene aus Schalter erstellen](#sirene-aus-schalter-erstellen) |
| **Ton je Sirene** | Ton für Sirenen mit eigenen Tonnamen festlegen (z. B. Homematic IP) | [Ton je Sirene](#ton-je-sirene) |
| **Sirenentest** | Jede Sirene einzeln, kurz und leise prüfen; Erinnerung und Vorwarnung | [Sirenentest](#sirenentest) |
| **Brandsperre** | *Ab 0.75:* Welche Sensoren Hauswacht auf Brand beobachtet und ob einer gerade Brand meldet – nur Anzeige | [Brandschutz](#brandschutz) |

## Welche Sirenen gehen?

Jede Home-Assistant-Entität der Domain `siren` – Innen- und Außensirenen genauso wie
Rauchwarnmelder mit Sirene. Sirenen, die nur als Schalter erscheinen, lassen sich mit einem
[Helfer](#sirene-aus-schalter-erstellen) einbinden.

Hauswacht liest vor jedem Alarm, was eine Sirene kann (`supported_features`,
`available_tones`), und sendet nur das:

| Fähigkeit der Sirene | Verhalten |
|---|---|
| Tonauswahl mit Einbruchton | Ton des Profils; fehlt er, ein anderer Einbruchton (`burglar`, `emergency`, `police_panic`, `emergency_panic`) – **nie automatisch ein Brandton** |
| Tonauswahl mit eigenen Tonnamen (z. B. HmIP-ASIR) | erst nach Wahl des Tons unter [Ton je Sirene](#ton-je-sirene); bis dahin bleibt sie aus |
| Tonauswahl nur mit Brandtönen | für Einbruch **nicht** verwendet – außer mit der [Experten-Freigabe](#brandton-als-experten-freigabe) (nie bei Rauchmeldern) |
| Keine Tonauswahl | Einfache Sirene: ohne Tonangabe. **Rauchmelder** ohne Tonauswahl werden nicht verwendet, weil ihr Standardton meist der Brandton ist |
| Lautstärke, Dauer | nur gesendet, wenn die Sirene sie unterstützt |
| Nur Ein und Aus | Hauswacht schaltet sie nach der Alarmdauer und beim Unscharfschalten selbst aus |
| Weder Dauer noch Ausschalten | nicht verwendet – Hauswacht könnte sie nicht beenden |
| Höchstdauer (`number.<sirene>_max_duration`, Zigbee2MQTT) | Dauer wird darauf begrenzt; fehlt sie, gelten 240 Sekunden |
| Brandsensor am selben Gerät (Rauchmelder) | gerätebezogene Brandsperre; ein aktiver Brand an einem beliebigen Melder sperrt immer |
| Nur als Schalter (`switch.…`) vorhanden | über einen [Helfer](#sirene-aus-schalter-erstellen) oder als [Experten-Funktion](#experten-schalter-direkt-als-sirene) |

**Erprobt** ist der Rauchwarnmelder **Develco/frient SMSZB-120** („Smoke detector with siren“)
über Zigbee2MQTT – auch mit echtem [Sirenentest](#sirenentest). Andere Modelle erst mit Testmodus
und Sirenentest prüfen. Rückmeldungen zu weiteren Modellen sind willkommen
([Issue](https://github.com/schlusenbaum/hauswacht/issues)).

## Einrichten

1. **Sirenen bearbeiten:** Sirenen auswählen, die Hauswacht für Einbruchalarme verwenden darf.
   „Echte Sirenenansteuerung freigegeben“ noch **aus** lassen.
2. **Ton prüfen:** Kennt eine Sirene keinen der üblichen Einbruchtöne, unter
   [Ton je Sirene](#ton-je-sirene) den Ton festlegen. Die [Übersicht](uebersicht.md) weist darauf
   hin („bliebe bei Alarm stumm“).
3. **Profile:** In jedem Alarmprofil festlegen, welche dieser Sirenen ertönen, mit welchem Ton und
   welcher Lautstärke – oder „Stiller Alarm“ für nur Benachrichtigungen. Die Laufzeit ist die
   „Dauer der Alarmreaktion“ des Profils.
4. **Freigeben:** Erst wenn alles passt, unter **Sirenen bearbeiten** **„Echte Sirenenansteuerung freigegeben“** einschalten und
   die Bestätigung anhaken. Ohne diese Freigabe sendet Hauswacht nie einen Sirenenbefehl.
5. **Testen:** Jede Sirene einmal mit dem [Sirenentest](#sirenentest) prüfen.

Nach der Alarmdauer – und beim Beenden des Alarms – schaltet Hauswacht die Sirenen aus, die es
selbst eingeschaltet hat. Das ist für Sirenen wichtig, die nur Ein und Aus kennen. Sirenen mit
eigener Laufzeit (z. B. Rauchmelder mit Höchstdauer) bekommen die Dauer zusätzlich mitgeschickt,
höchstens aber die Höchstdauer des Geräts. Diese Höchstdauer wird nur gelesen, nie verändert.

## Ton je Sirene

Normalerweise wählt Hauswacht selbst einen Einbruchton (`burglar`, `emergency` …). Manche
Sirenen nennen ihre Töne anders. Findet Hauswacht keinen bekannten Einbruchton, bleibt die
Sirene aus Sicherheitsgründen aus (Grund `no_burglar_tone`), und die
[Übersicht](uebersicht.md#prüfhinweise) meldet das als wichtigen Prüfhinweis – auch unter
Einstellungen → Reparaturen.

**So geht's:** Reiter Alarmgeber → **Ton je Sirene** → bei der Sirene **Bearbeiten** → Ton wählen.

- Die Liste zeigt genau die Töne, die die Sirene selbst meldet. „Automatisch (Standard-Einbruchton)“
  hebt die Einstellung wieder auf.
- Der Ton gilt **bei jedem Alarm** dieser Sirene (unabhängig vom Ton im Profil) und **beim
  Sirenentest**.
- Brandtöne – erkennbar an „fire“, „smoke“ oder „Brand“ im Namen – sind gesperrt, außer mit der
  [Experten-Freigabe](#brandton-als-experten-freigabe).
- Danach einen kurzen, leisen [Sirenentest](#sirenentest) machen.

### Beispiel: Homematic IP Alarmsirene (HmIP-ASIR, HmIP-ASIR-2, HmIP-ASIR-O)

Über die Integration „Homematic(IP) Local“ erscheint die Alarmsirene als `siren.…`. Sie bleibt
stumm, wenn sie nicht gleichzeitig **Ton und Dauer** bekommt, und ihre Töne heißen z. B.
`FREQUENCY_RISING`, `FREQUENCY_RISING_AND_FALLING` oder `DISARMED`.

1. Reiter Alarmgeber → **Sirenen bearbeiten** → die Alarmsirene antippen.
2. **Ton je Sirene** → Alarmsirene → **`FREQUENCY_RISING_AND_FALLING`** (oder einen anderen
   Alarmton der Sirene).
3. Im Profil die Alarmsirene bei den Sirenen eintragen.
4. Sirenentest mit 3 Sekunden. Die Dauer schickt Hauswacht automatisch mit.

Ob ein Ton laut ist, verrät nur der Test – Töne wie `DISARMED` oder `LOW_BATTERY` sind kurze
Quittungstöne und für einen Alarm ungeeignet.

### Brandton als Experten-Freigabe

Brandtöne sind für Einbruch gesperrt, aus zwei Gründen:

- **Falsche Reaktion:** Wer nachts einen Brandton hört, verlässt das Haus – womöglich genau
  dorthin, wo der Einbrecher ist. Beim Einbruchton bleibt man eher drin und ruft Hilfe.
- **Der Brandton verliert seinen Wert:** Ertönt er auch bei Einbruch- oder Fehlalarmen, wird er
  bei echtem Feuer weniger ernst genommen.

Manchmal täuscht aber der Name. **Beispiel:** Eine Außensirene hat nur zwei Töne, `chime` (leise
Klingel) und `fire` – und `fire` ist schlicht ihr lauter Sirenenton. Dann:

1. Ton je Sirene → Außensirene → Ton **`fire`** (in der Liste als „Brandton“ markiert).
2. **„Experten: Brandton für Einbruch erlauben“** einschalten.
3. Die Bestätigung anhaken: „Diese Sirene ist kein Rauchmelder, und alle im Haus kennen den Ton
   als Einbruchalarm“.

Was dabei gilt:

- Die Freigabe gilt nur für **diesen einen Ton an dieser einen Sirene**. Hauswacht weicht nie von
  sich aus auf einen Brandton aus.
- **Nie für Rauchmelder mit Sirene** (Geräte mit eigenen Rauch-, Hitze- oder
  Testknopf-Sensoren): Dort bietet die Seite die Freigabe gar nicht an, und der Sirenen-Guard
  lehnt sie zusätzlich ab.
- Die **Brandsperre bleibt:** Meldet irgendwo ein Rauchmelder Brand, schaltet Hauswacht keine
  Sirene – egal mit welchem Ton.
- Die [Übersicht](uebersicht.md#prüfhinweise) zeigt die Freigabe dauerhaft als Hinweis, damit
  sie nicht in Vergessenheit gerät.

## Sirene aus Schalter erstellen

Manche Sirenen erscheinen in Home Assistant nur als Schalter (`switch.…`), z. B. eine Sirene an
einem Homematic-Schaltaktor. Home Assistant kann daraus selbst eine Sirene machen: mit dem Helfer
**„Gerätetyp eines Schalters ändern“**. Hauswacht legt diesen Helfer auf Wunsch an.

**Beispiel:** Die Außensirene hängt an `switch.schaltaktor_garage`.

1. Reiter Alarmgeber → **Sirene aus Schalter erstellen**.
2. Schalter `switch.schaltaktor_garage` wählen.
3. Bestätigen: „Das ist eine reine Alarmsirene, kein Rauchmelder“.
4. Fertig: Die neue Sirene (z. B. `siren.schaltaktor_garage`) steht schon bei den eingetragenen
   Sirenen.
5. Die Sirene im Profil eintragen und mit dem Sirenentest prüfen.

Gut zu wissen:

- Der Schalter wird dabei **nicht** geschaltet. Home Assistant blendet ihn aus und zeigt
  stattdessen die Sirene; in Automationen funktioniert der Schalter weiter.
- Die neue Sirene kennt nur Ein und Aus: Hauswacht schaltet sie bei Alarm ein und nach der
  Alarmdauer wieder aus. Freigabe, Brandsperre, Testmodus und Sirenentest gelten wie bei jeder
  Sirene.
- **Rückgängig:** den Helfer unter Einstellungen → Geräte & Dienste → Helfer löschen. Dann ist der
  Schalter wieder sichtbar.

> Bei einem Schalter weiß Hauswacht nicht, was das Gerät beim Einschalten tut. Nur echte
> Alarmsirenen so einbinden – nie Rauchmelder, Licht oder andere Geräte.

### Experten: Schalter direkt als Sirene

Wer keinen Helfer anlegen möchte, kann Schalter auch direkt eintragen:

1. Reiter Alarmgeber → **Sirenen bearbeiten** → **„Experten: auch Schalter als Sirene
   erlauben“** einschalten und speichern.
2. **Sirenen bearbeiten** erneut öffnen; jetzt bietet die Liste auch Schalter an.
3. Schalter auswählen, speichern, im Profil eintragen, Sirenentest machen.

Hauswacht schaltet einen solchen Schalter genauso wie eine einfache Sirene: `switch.turn_on` bei
Alarm, `switch.turn_off` nach der Alarmdauer und beim Unscharfschalten – mit denselben Sperren
(Freigabe, Testmodus, Brandsperre). Wird die Experten-Funktion wieder ausgeschaltet, fallen die
Schalter aus der Liste.

„Sirene aus Schalter erstellen“ ist meist die bessere Wahl: Die Sirene sieht dann überall in Home Assistant wie
eine Sirene aus.

## Sirenentest

**Reiter Alarmgeber → Karte Sirenentest (echte Sirene!).** Prüft jede Sirene einzeln, kurz und
leise – über denselben sicheren Weg wie ein echter Alarm. Mit Häkchen „Ich bin vor Ort“, Rückfrage
je Sirene und nur für Administratoren – siehe
[Sirenentest auf der Seite](einstellungsseite.md#sirenentest-auf-der-seite-echte-sirene). Ebenso
geht er in der Karte [„Hauswacht Test“](testmodus.md#karte-hauswacht-test).

1. Sirenen wählen (mehrere werden **nacheinander** getestet), Ton (nur Einbruchtöne),
   Lautstärke (Standard **leise**) und Dauer (Standard **3 s**, höchstens **10 s**); anhaken
   „Ich bin vor Ort, Mitbewohner sind informiert“.
2. Für jede Sirene fragt Hauswacht „Sirene … testen?“ und zeigt eine **Vorabprüfung ohne Ton**:
   was gesendet würde (Ton, Lautstärke, Dauer) oder warum es nicht geht. Antwort: testen,
   überspringen oder beenden.
3. Nach dem Ton: „Hast du die Sirene gehört?“ – das Ergebnis wird mit Datum gespeichert
   (Diagnose-Sensor „Letzter Sirenentest“, je Sirene in den Attributen).

Ist für eine Sirene unter [Ton je Sirene](#ton-je-sirene) ein Ton eingestellt, testet Hauswacht
mit diesem Ton – so prüft der Test genau das, was auch bei einem Alarm passiert.

Voraussetzungen – der Sirenen-Guard prüft sie wie bei einem Alarm, ohne Ausnahme:

- alle Bereiche **unscharf**, kein Alarm
- **Hardware-Freigabe an**
- **Testmodus aus** – der Testmodus sperrt Sirenen grundsätzlich; der Sirenentest ist bewusst
  kein Testmodus, sondern ein echtes, kurzes Einschalten
- **keine Brandsperre** (kein Rauchmelder aktiv oder unklar), nur Einbruchtöne
- Sirene ist für Einbruch freigegeben und kann begrenzt werden

Die Dauer wird dreifach begrenzt: als Dauer an das Gerät (wenn es das kann), durch einen eigenen
Ausschaltbefehl und durch die feste Obergrenze von 10 s.

**Batterie-Rauchmelder reagieren verzögert.** Rauchmelder mit Sirene über Zigbee (z. B. Develco,
frient, Heiman) schlafen, um Batterie zu sparen, und holen Befehle erst beim nächsten Nachfragen
ab – oft erst nach einigen Sekunden. Kann die Sirene die Dauer selbst einhalten, schickt
Hauswacht deshalb **nur „Ein für 3 Sekunden“** und das Sicherheits-„Aus“ erst **12 Sekunden
später**. So kommen „Ein“ und „Aus“ nie gemeinsam an und heben sich auf. Der Test läuft dadurch
länger (Standard 15 s); die Frage „gehört?“ kommt erst danach. Sirenen ohne eigene Dauer
schaltet Hauswacht wie bisher gleich nach der Testdauer aus. **Im Alarmfall** kann eine solche
Sirene aus demselben Grund einige Sekunden später anfangen. Während des Tests ist
**Scharfschalten gesperrt**; **Unscharf schalten** bricht den Test ab. Bei Brand greift Hauswacht
nicht ein – dann gilt die Brandsperre.

**Reiter Alarmgeber → Karte Sirenentest → Bearbeiten (Erinnerung und Vorwarnung):**

| Einstellung | Bedeutung |
|---|---|
| Erinnerung | aus, alle 3 oder 6 Monate, jährlich: meldet „Sirenentest fällig“ (höchstens einmal pro Woche), wenn eine Sirene so lange nicht erfolgreich getestet wurde |
| Vorwarnung vor dem Test | schickt vor dem ersten Ton „Sirenentest … in 10 Sekunden“ an die allgemeinen Empfänger |

Dasselbe als Aktionen (nur für Administratoren): `hauswacht.siren_test` (Felder `siren`,
`duration`, `volume`, `tone`), `hauswacht.siren_test_result` (`siren`, `heard`) und
`hauswacht.siren_test_stop`. In der Testkarte gibt es den Sirenentest eingeklappt mit
Sicherheitsabfrage, siehe [Karte „Hauswacht Test“](testmodus.md#karte-hauswacht-test).

## Warum hat eine Sirene nicht geklingelt?

Nach jedem Alarm und jedem Sirenentest steht im Attribut **`last_siren_decision`** am Bedienfeld
(Entwicklerwerkzeuge → Zustände → `alarm_control_panel.hauswacht`), welche Sirenen angesteuert
wurden (`sent`) und welche aus welchem Grund nicht (`blocked`). Beispiel:

```yaml
last_siren_decision:
  action: activate
  sent:
    - siren.flur
  blocked:
    siren.alarmsirene: no_burglar_tone
```

Hier hat die Flursirene geklingelt, die Alarmsirene nicht, weil sie keinen Einbruchton kennt.
Die Gründe im Klartext:

| Grund | Bedeutung | Was tun? |
|---|---|---|
| `hardware_disabled` | Echte Sirenenansteuerung ist nicht freigegeben | Alarmgeber → Sirenen bearbeiten → freigeben |
| `test_mode` | Testmodus ist an | Testmodus aus |
| `fire_lock` | Ein Binärsensor mit Geräteklasse Rauch, Gas, Kohlenmonoxid oder Hitze meldet „an“ (irgendwo in Home Assistant), oder der Brandzustand einer registrierten Sirene ist unklar (Sensor nicht verfügbar). Welcher, steht in `fire_sources` (*ab 0.75*) | Rauchmelder prüfen; bei Brand ist das gewollt. Ist es kein Brandmelder, die Geräteklasse ändern (siehe [Brandschutz](#gilt-immer)) |
| `no_burglar_tone` | Die Sirene kennt keinen Einbruchton (oder nur Brandtöne) | [Ton je Sirene](#ton-je-sirene) |
| `cannot_limit` | Die Sirene kann weder eine Dauer noch Ausschalten | Andere Sirene verwenden |
| `invalid_duration` | Höchstdauer des Geräts ist 0 | Höchstdauer am Gerät prüfen |
| `unknown_device` | Sirene steht im Profil, ist aber nicht (mehr) eingetragen | Alarmgeber → Sirenen bearbeiten prüfen |
| `invalid_tone`, `invalid_volume` | Ton bzw. Lautstärke im Profil ungültig | Profil neu speichern |
| `not_activated_by_hauswacht` | Ausschalten einer Sirene, die Hauswacht nicht eingeschaltet hat | nichts – Hauswacht schaltet nur eigene Sirenen aus |

Dieselbe Entscheidung kommt als Ereignis `hauswacht_event` mit `type: SirenDecision`, siehe
[Referenz](referenz.md#ereignisse).

## Brandschutz

Brand hat immer Vorrang vor Einbruch. Hauswacht achtet deshalb auf Brandmeldungen – **auch wenn
du eigene Sirenen hast und kein einziger Rauchmelder in Hauswacht eingetragen ist.**

Hauswacht ist dabei **keine Brandmeldeanlage**: Es löst bei Rauch keinen Alarm aus und schaltet
bei Feuer keine Sirenen ein – das machen die Rauchmelder selbst. Hauswacht sorgt nur dafür, dass
es ihnen nicht in die Quere kommt.

**Welche Sensoren beobachtet werden** (*ab 0.75*): Reiter **Alarmgeber** → Karte **Brandsperre**.
Dort steht jeder Sensor mit Art und Zustand, z. B.:

- „Rauchmelder Flur – Rauch · ruhig“
- „Heizung Sommerbetrieb – Hitze · meldet Brand – Sirenen gesperrt“ (ein falsch eingestufter
  Sensor, siehe unten)
- „Rauchmelder Keller Rauch – Rauch · ruhig · am Gerät einer eingetragenen Sirene“

Einstellen kann man dort nichts. Gehört ein Sensor nicht dazu, in Home Assistant seine
Geräteklasse ändern.

### Gilt immer

- Bevor Hauswacht eine Sirene schaltet, sieht es **alle** Binärsensoren in Home Assistant an. Ist
  einer mit der Geräteklasse **Rauch, Gas, Kohlenmonoxid oder Hitze** gerade „an“, herrscht
  Brandsperre. Der Melder muss dafür **nicht** in Hauswacht eingetragen sein.
- **Falsch eingestufte Sensoren:** Auch ein Sensor, der gar kein Brandmelder ist, aber in Home
  Assistant als „Hitze“ eingestuft ist (z. B. „Sommerbetrieb“ einer Heizung), löst die
  Brandsperre aus, solange er „an“ ist. Seit 0.75 nennt Hauswacht den Sensor (Sirenentest,
  `last_siren_decision` → `fire_sources`, Debug-Log), und der Check-up warnt, wenn ein solcher
  Melder seit über zwei Stunden „an“ ist. Abhilfe: In Home Assistant die Geräteklasse ändern
  (Entität öffnen → Einstellungen → „Anzeigen als“).
- Während der Brandsperre schaltet Hauswacht **keine Sirene ein und keine aus** – auch keine
  Einbruchsirene. So übertönt eine Einbruchsirene nie den Feueralarm.
- Der Einbruchalarm selbst läuft trotzdem: Das Bedienfeld zeigt Alarm, Benachrichtigungen gehen
  raus, eigene Automationen springen an. Nur die Sirenen bleiben aus.
- Wurde während eines Einbruchalarms Brand gemeldet, schaltet auch das Unscharfschalten keine
  Sirene ab. Sirenen mit eigener Laufzeit verstummen nach ihrer Höchstdauer. Alle anderen
  schaltet Hauswacht aus, sobald kein Brand mehr gemeldet wird (Prüfung jede Minute).
- Fremde Abschalt-Skripte (z. B. „alle Rauchmelder aus“) verwendet Hauswacht nie.
- **Grenze:** Hauswacht weiß nur von Bränden, die ein Melder **in Home Assistant** meldet. Ist ein
  Melder nicht eingebunden oder gerade nicht erreichbar, bekommt Hauswacht davon nichts mit – der
  Melder selbst piept natürlich trotzdem.

### Zusätzlich, wenn Rauchmelder deine Alarmgeber sind

Nutzt du die Sirene eines Rauchmelders auch als Sirene für Hauswacht, erkennt Hauswacht dessen
Rauch- und Testknopf-Sensoren automatisch. Dann gilt außerdem:

- Ist der Brandzustand einer **eingetragenen** Sirene unklar (Sensor nicht verfügbar oder
  deaktiviert), herrscht ebenfalls Brandsperre.
- Ein Rauchmelder spielt bei Einbruch nie seinen Brandton – auch nicht mit der
  [Experten-Freigabe](#brandton-als-experten-freigabe).
- Rauchmelder **untereinander vernetzen** (bei Rauch piepen alle) macht Hauswacht bewusst nicht –
  das ist eine kleine eigene Automation, siehe
  [Beispiele](beispiele.md#rauchmelder-untereinander-vernetzen).

## Sirene lief beim Neustart noch

Startet Home Assistant mitten in einem Alarm neu (Absturz, Stromausfall, Update), würde eine
Sirene ohne eigene Laufzeit – vor allem ein [Schalter als Sirene](#sirene-aus-schalter-erstellen)
– sonst einfach weiterlaufen. Deshalb merkt sich Hauswacht dauerhaft, welche Sirenen **es selbst**
eingeschaltet hat, und schaltet sie nach dem Neustart wieder aus:

- **Wann:** sobald Home Assistant fertig hochgefahren ist. Nach der Startphase (2 Minuten) prüft
  Hauswacht noch einmal: Meldet eine dieser Sirenen dann noch „an“ (z. B. weil sie vorher nicht
  erreichbar war), wird sie ein zweites Mal ausgeschaltet. Danach nicht mehr.
- **Nur eigene:** Sirenen, die eine andere Automation oder ein Rauchmelder eingeschaltet hat,
  fasst Hauswacht nie an.
- **Brand geht vor:** Meldet ein Rauchmelder Brand (oder ist der Zustand einer registrierten
  Sirene unklar), wird nichts ausgeschaltet. Du bekommst eine Nachricht, und Hauswacht versucht es
  jede Minute erneut, bis kein Brand mehr gemeldet wird. Auch Unscharfschalten vergisst die Sirene
  nicht.
- **Ohne Freigabe:** Auch wenn die Sirenenfreigabe inzwischen aus ist, wird ausgeschaltet.
- **Neuer Alarm:** Löst nach dem Neustart ein neuer Alarm aus und schaltet die Sirene wieder ein,
  gehört sie diesem Alarm – der zweite Versuch schaltet sie dann nicht aus.
- **Nachricht:** „Hauswacht: Sirene nach Neustart – lief beim Neustart noch für einen Alarm und
  wurde ausgeschaltet: Garage Sirene.“ (Ereignis „System“ in den
  [Benachrichtigungen](benachrichtigungen.md)).

**Beispiel:** Ein Relais `switch.sirene_garage` ist als Sirene eingetragen. Während eines Alarms
stürzt Home Assistant ab und startet neu. Das Relais bleibt angezogen, die Sirene heult. Etwa eine
halbe Minute später ist Home Assistant hochgefahren, Hauswacht schaltet `switch.sirene_garage` aus
und meldet das.

Die verbindlichen Regeln dahinter stehen unter [Sicherheitsregeln](entwicklung/safety.md).
