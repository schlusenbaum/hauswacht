# Fehlersuche

**Deutsch** | [English](en/troubleshooting.md)

## Scharfschalten

**„Scharfschalten abgelehnt“ – warum?**
Die Meldung nennt den Grund: offene Melder, ausgefallene Melder, Störung von Funknetz/Gateway
oder ein Profil ohne Meldergruppen. Offene Melder zeigt auch
`binary_sensor.hauswacht_offene_sensoren`. Erlaubt das Profil „nach Bestätigung“, geht
[Trotzdem scharf](dashboard.md#trotzdem-scharf-schalten).

**Das Bedienfeld zeigt meinen Knopf nicht.**
Nur Profile mit zugeordnetem Bedienfeld-Knopf erscheinen dort. Alle anderen über Auswahlliste
„Profil“ + „Scharf schalten“.

**Nach einem Neustart ist die Anlage unscharf (oder scharf), ich wollte es anders.**
Das regelt Einstellungsseite → System → [Verhalten nach Neustart](installation.md#verhalten-nach-einem-neustart).
Standard ist „vorherigen Zustand wiederherstellen“. Unscharf trotz Wiederherstellen heißt: Die
Anlage war vorher unscharf, oder das Profil wurde inzwischen gelöscht (dann kommt eine
Nachricht).

**Nach einem Neustart steht ein Fenster unter „überbrückt bis geschlossen“.**
Es wurde beim Hochfahren offen gemeldet. Hauswacht kann nicht unterscheiden, ob es vorher schon
offen war, und überbrückt es deshalb, statt Alarm auszulösen. Sobald es geschlossen ist, wird es
wieder normal überwacht.

**Der Zeitplan schaltet nicht scharf (oder nicht unscharf).**
- Scharf nur aus **unscharf** heraus – war schon ein anderes Profil scharf, passiert nichts.
- Im **Gastmodus** schaltet Hauswacht nicht automatisch scharf (Nachricht „übersprungen“).
- **Offene Fenster** werden nie automatisch bestätigt – dann kommt die Meldung „nicht scharf
  geschaltet“.
- Unscharf nur, wenn **genau dieses Profil** scharf ist, und nie während Eingangsverzögerung oder
  Alarm.
- **Neustart** während eines Blockwechsels: Der Zeitplan holt nichts nach; es gilt das Verhalten
  nach Neustart.
- Den Zeitplan selbst prüfen: Entwicklerwerkzeuge → Zustände → `schedule.…` muss zur
  gewünschten Zeit von `off` auf `on` wechseln. Ereignisse `AutoArmed`/`AutoArmSkipped` mit
  `reason: Zeitplan` zeigen, was Hauswacht daraus gemacht hat.
  Mehr: [Je Wochentag andere Zeiten](profile.md#je-wochentag-andere-zeiten-zeitplan).

**Einstellungen lassen sich nicht ändern.**
Nur möglich, wenn **alle Bereiche unscharf** sind.

**„Scharf, wenn alle weg“ schaltet nicht scharf, obwohl alle weg sind.**
Eine Person gilt erst als weg, wenn die Person selbst **und alle** ihre zusätzlichen Signale
„weg“ melden. Ein Signal auf „nicht verfügbar“ oder „unbekannt“ hält die Automatik an. Prüfe
unter Einstellungsseite → System → Anwesenheit, welche Signale gewählt
sind, und deren Zustand unter Entwicklerwerkzeuge → Zustände.
Seit 0.61 braucht „weg“ außerdem einen **Beleg**: Tür und danach Ortung außerhalb oder eine
frische, genaue Ortung außerhalb ([„weg“ nur mit Beleg](profile.md#weg-nur-mit-beleg)). Steht an
der Person „⚠ keine Ortung“, fehlt eine Ortung mit Koordinaten – Standort in der Companion App
auf „Immer“ stellen. Meldet das GPS im Haus oft „außerhalb“, aber ungenau, bleibt „genau prüfen“
die richtige Wahl; kommt bei euch nie „weg“, obwohl die Ortung stimmt, das Zeitfenster für den
Beleg verlängern.
*Ab 0.66:* Unter „Welche Signale zählen?“ steht bei jeder Person, was gemessen wurde. Ein Signal,
das beim Weggehen „meist nicht ‚weg‘“ sagt (z. B. Bluetooth durch die Tür), hält „alle müssen weg
sein“ auf – dann den Haken bei **Weggehen** rausnehmen oder die Empfehlung übernehmen. Steht im
Profil ein **eigener Auslöser**, zählen die Personen dort gar nicht
([mehr](profile.md#eigener-auslöser-für-alle-weg)). Und *ab 0.67*: Ist die letzte Person erst
**nach dem Bestätigungsfenster** sicher weg (Standard 15 Minuten), wird gar nicht scharf
geschaltet – dann kommt die Meldung „nicht automatisch scharf“
([Bestätigungsfenster](profile.md#bestätigungsfenster)). Hängt es an einer Person, steht unter
„Wer gilt gerade als zuhause?“ nach der Schwelle ein [Hinweis bei
Widerspruch](profile.md#hinweis-bei-widerspruch) mit dem Grund. Wer eine zuverlässige eigene
Erkennung hat, wählt für die Person [„Home Assistant entscheidet“](profile.md#drei-wege-je-person).

**„Bei Rückkehr – Unscharf mit Türbeleg“ schaltet nicht unscharf.**
Ist die Person unter „Bei Rückkehr“ → „Für diese Personen“ angekreuzt? Die Liste ist seit 0.61
unabhängig von „Scharf, wenn alle weg“.
Es braucht beides: Die Person war vorher sicher **weg** und meldet jetzt **zuhause**, und eine
**Eingangstür** (Rolle „Eingang“) geht auf – solange das Profil scharf ist oder die
Eingangsverzögerung läuft. Die Ortung darf höchstens das Zeitfenster (Standard 5 Minuten)
**vor** der Tür liegen; **nach** der Tür muss sie innerhalb der Eingangsverzögerung kommen. Kam die Ortung
erst nach Ablauf der Eingangsverzögerung, läuft schon der Alarm – der wird nie automatisch
beendet. Dann die Eingangsverzögerung verlängern; den nötigen Wert nennt der
[Heimkehr-Bericht](beobachtung.md#empfehlung-für-unscharf-mit-türbeleg). Unter Entwicklerwerkzeuge →
Ereignisse → `hauswacht_event` anhören siehst du `ArrivalNoted` (Rückkehr erkannt) und
`DoorNoted` (Tür erkannt).

## PIN und Bedienung

**Das Dashboard fragt plötzlich nach einem PIN.**
Sobald irgendein PIN existiert (auch der Master-PIN), verlangt das Bedienfeld von Home Assistant
(Kachel, Alarm-Karte von Home Assistant) ihn zum Unscharfschalten von allen. Abhilfe: die Karte
[„Hauswacht Alarm“](dashboard.md#karte-hauswacht-alarm) verwenden – sie schaltet für Konten, die
einem Hauswacht-Benutzer zugeordnet sind, ohne PIN. Siehe auch
[Benutzer](benutzer.md#das-wichtigste-vorab).

**Die Karte „Hauswacht Alarm“ fragt bei mir nach dem PIN.**
Sie fragt, wenn

- dein Home-Assistant-Konto **keinem Hauswacht-Benutzer zugeordnet** ist (Benutzer und PINs →
  Benutzer → „Home-Assistant-Konto (für Alarmkarte, Push-Knopf und Dashboard-Knöpfe)“) und unter PIN-Regeln „Alarmkarte: PIN für
  Home-Assistant-Konten ohne Hauswacht-Benutzer verlangen“ an ist (Standard), oder
- beim zugeordneten Benutzer **„In der Alarmkarte PIN verlangen“** an ist (gedacht für ein
  Wandtablet).

Scharfschalten fragt nur, wenn „PIN auch zum Scharfschalten verlangen“ an ist. Details:
[Ohne PIN-Zwang](dashboard.md#ohne-pin-zwang).

**Die Karte „Hauswacht Alarm“ zeigt „Dieses Konto darf die Alarmanlage nicht bedienen“.**
Das Konto darf in Home Assistant das Bedienfeld nicht steuern (z. B. ein Konto mit
Nur-Lese-Rechten). Ein Administrator kann das unter Einstellungen → Personen ändern.

**Ein Knopf in der Alarmkarte ist ausgegraut.**
Dem zugeordneten Benutzer fehlt das Recht dafür in diesem Bereich (Benutzer → Rechte), oder seine
Gültigkeit ist abgelaufen.

**„Zu viele falsche PIN-Eingaben“.**
Die [Sperre](benutzer.md#sperre-nach-falschen-eingaben) läuft (1–15 Minuten). Administratoren
setzen sie in der Testkarte mit „Falscheingaben zurücksetzen“ zurück. Fehlversuche verfallen
24 Stunden nach dem letzten.

**Die Knöpfe „Unscharf schalten“/„Alarm beenden“ sind nicht verfügbar.**
Mit PIN können Knöpfe keinen PIN abfragen und sind gesperrt – außer die PIN-Regeln erlauben sie.

## Keypad und Karten

**Das Keypad reagiert, aber Hauswacht bekommt keinen Code.**
In Zigbee2MQTT beim Keypad unter „Zustand“ bzw. im Log nachsehen: Steht dort `action_code: ""`,
schickt das Keypad den Code nicht mit.

- Reihenfolge beachten: erst PIN tippen bzw. Karte vorhalten, **dann** die Taste.
- Hilft das nicht, das Keypad in Zigbee2MQTT **entfernen und neu anlernen** (Batterie raus allein
  reicht manchmal nicht). Danach den alten Gerätenamen wieder vergeben, dann stimmt das
  MQTT-Topic in Hauswacht wieder.

**Eine Karte wird nicht zum Anlernen angeboten.**

- Waren alle Bereiche unscharf? Ist die Anlernzeit (Standard 5 Minuten) abgelaufen?
- Ist es eine **Zufallsnummer** (4 Byte, beginnt mit `08`, z. B. ein Handy)? Die ändert sich bei
  jedem Lesen und ist ungeeignet – beim Anlernen erscheint dann ein Hinweis.
- Hat die Karte nur 4–8 Ziffern? Dann könnte sie ein PIN sein und wird nie angezeigt – ID
  eintippen.
- Gehört die Karte schon einem Benutzer?

**Das Keypad piept nicht.**
Hauswacht antwortet auf jeden Tastendruck. Kommt keine Quittung, liegt es meist am Keypad selbst
(siehe oben: neu anlernen). Im HA-Log mit Debug für MQTT ist die Antwort an `<Topic>/set` zu
sehen.

**Kann ich nur mit Karte, ohne Taste, unscharf schalten?**
Mit einem Zigbee-Keypad nicht – es schickt die Kartennummer nur mit einem Tastendruck. Dafür gibt
es den [RFID-Leser](bedienteile.md#rfid-leser) oder [NFC-Aufkleber](bedienteile.md#nfc-aufkleber-companion-app).

**Der Taster schaltet nicht scharf.**

- Ist schon ein Profil scharf? Dann tut der Taster nichts.
- Ist die Druckart einem Profil zugeordnet? Beim Aktions-Sensor muss der eingetragene Wert genau
  dem Wert des Sensors entsprechen (Entwicklerwerkzeuge → Zustände, einmal drücken).
- Verlangen die PIN-Regeln einen PIN zum Scharfschalten? Dann kommt eine Systemmeldung – ein
  Taster kann keinen PIN eingeben.
- Unter Entwicklerwerkzeuge → Ereignisse → `hauswacht_event` anhören: Kommt beim Drücken
  `ButtonPressed` mit der richtigen Druckart (`press`)?

**Das Türschloss schaltet nicht unscharf.**

- Ist die Kennung beim Benutzer eingetragen? Unbekannte Kennungen meldet Hauswacht per
  Systemmeldung, solange scharf ist. Anlernen geht nur, wenn alles unscharf ist.
- Darf der Benutzer in diesem Bereich unscharf schalten, und ist er gültig?
- Wechselt das Schloss in Home Assistant auf „aufgeschlossen“? Ohne diesen Wechsel (innerhalb
  von 30 s) passiert absichtlich nichts.
- Nuki: Stimmt das MQTT-Topic (z. B. `nuki/3A1B2C4D`, ohne `/lockActionEvent`)? Mit einem
  MQTT-Programm (z. B. MQTT Explorer) prüfen, ob beim Aufschließen unter
  `nuki/…/lockActionEvent` fünf Zahlen erscheinen. Die zweite muss `0` sein – Knopf innen,
  Zeitsteuerung oder Aufschließen über Home Assistant zählen nie.
- Unter `hauswacht_event` zeigt `LockIdentified` die erkannte Kennung (`identity`) und den
  Grund (`reason`: `not_by_person`, `no_id`).

## Sirenen

**Bei einem Alarm ertönt keine Sirene.**
Das Attribut `last_siren_decision` am Bedienfeld nennt den Grund – alle Gründe im Klartext unter
[Warum hat eine Sirene nicht geklingelt?](sirenen.md#warum-hat-eine-sirene-nicht-geklingelt).
Häufig:

- Echte Sirenenansteuerung noch nicht freigegeben (Einstellungsseite → Alarmgeber → Sirenen bearbeiten).
- Testmodus an.
- Profil auf „Stiller Alarm“ oder ohne Sirenen.
- Brandsperre: ein Rauchmelder meldet Brand oder ist nicht verfügbar – oder ein Sensor ist in
  Home Assistant fälschlich als „Hitze“ (oder Rauch, Gas, CO) eingestuft und gerade „an“, z. B.
  „Sommerbetrieb“ einer Heizung. Welcher, steht in `fire_sources`; Abhilfe unter
  [Brandschutz](sirenen.md#gilt-immer).
- `no_burglar_tone`: Die Sirene hat eigene Tonnamen (z. B. Homematic IP Alarmsirene) – Ton unter
  [Ton je Sirene](sirenen.md#ton-je-sirene) festlegen.
- Die Sirene lässt sich nicht begrenzen, siehe
  [Welche Sirenen gehen?](sirenen.md#welche-sirenen-gehen).

**Der Sirenentest klappt manchmal erst beim zweiten Mal.**
Typisch für Rauchmelder mit Batterie über Zigbee: Sie holen Befehle erst nach einigen Sekunden
ab. Bis 0.57.1 schickte Hauswacht das „Aus“ schon nach 3,5 s – kam es zusammen mit dem „Ein“
an, blieb der Melder still. Seit 0.57.2 wartet der Test bei solchen Sirenen länger, siehe
[Sirenentest](sirenen.md#sirenentest). Klingelt es trotzdem nicht: in Zigbee2MQTT prüfen, ob der
Melder erreichbar ist (Last seen, Linkquality).

**Meine Sirene gibt es in Home Assistant nur als Schalter.**
Mit [Sirene aus Schalter erstellen](sirenen.md#sirene-aus-schalter-erstellen)
wird daraus eine Sirene. Alternativ die
[Experten-Funktion](sirenen.md#experten-schalter-direkt-als-sirene).

**Ton je Sirene: „Ein Brandton ist für Einbruch gesperrt“.**
Gewollt – siehe [Brandton als Experten-Freigabe](sirenen.md#brandton-als-experten-freigabe). Bei
Rauchmeldern ist ein Brandton für Einbruch nie möglich.

## Melder

**Im Log steht „Hauswacht ignoriert Entitäten ohne offen/zu“.**
Ein Messwert-Sensor (z. B. Temperatur) steht in einer Meldergruppe oder Auslöseregel. Hauswacht
überwacht nur Melder mit offen/zu – entfernen oder mit
[Melder aus anderem Sensor erstellen](melder.md#melder-aus-anderem-sensor-erstellen) einen
Schwellenwert-Melder daraus machen.

**Ein Melder gilt dauernd als ausgefallen.**
Die maximale Funkstille ist zu knapp für diesen Batteriesensor. Die
[Funkstille-Beobachtung](melder.md#funkstille-beobachtung-der-richtige-wert-aus-euren-daten)
empfiehlt einen passenden Wert.

## Karten im Dashboard

**Eine Hauswacht-Karte zeigt nach einem Update die alte Version.**
Seite neu laden; in der App Einstellungen → Companion App → Frontend-Cache zurücksetzen.

**Beim Bearbeiten einer Karte steht „Visueller Editor wird nicht unterstützt“.**
Das betrifft Versionen vor 0.37. Nach dem Update die Seite neu laden (siehe oben).

**Die Übersicht zeigt „nur für Administratoren“.**
Die [Anlagenübersicht](uebersicht.md) enthält Sicherheitsinformationen und ist deshalb nur für
Administratoren.

## Sprache

**Meldungen kommen auf Englisch (oder Deutsch), ich möchte die andere Sprache.**
Hauswacht folgt der Sprache von Home Assistant (Einstellungen → System → Allgemein → Sprache):
Deutsch bei deutscher Einstellung, sonst Englisch. Meldungen folgen der Umstellung sofort;
Entitätsnamen bleiben, wie sie beim Einrichten angelegt wurden. Eigene Texte werden so verschickt,
wie sie eingetragen sind.

## Debug-Log: Was hat Hauswacht entschieden?

*Ab 0.65.0b9.* Wenn Hauswacht etwas anders macht als erwartet, zeigt das Debug-Log Schritt für
Schritt, **was ankam, was Hauswacht daraus gemacht hat und was es getan hat**. Damit lässt sich
fast jeder Fehler einer von vier Ursachen zuordnen:

1. **Der Melder oder das Signal meldet etwas Falsches.** Im Log steht ein anderer Zustand als
   erwartet, oder gar keiner.
2. **Hauswacht deutet es anders als gedacht.** Die Zeile nennt den Grund, z. B. „im Profil night
   nicht überwacht“ oder „Anwesenheit person.… = unklar“.
3. **Hauswacht entscheidet richtig, aber die Aktion klappt nicht.** Dann steht dort z. B. eine
   gesperrte Sirene oder eine Benachrichtigung ohne Empfänger.
4. **Home Assistant oder eine andere Integration hat ein Problem.** Dann stehen Fehler anderer
   Integrationen im Log.

Standardmäßig ist das Debug-Log **aus**; ohne Einschalten schreibt Hauswacht keine dieser Zeilen.

**Einschalten und herunterladen – Schritt für Schritt:**

1. In Home Assistant **Einstellungen → Geräte & Dienste** öffnen und **Hauswacht** anklicken.
2. Oben rechts auf **⋮** tippen und **Debug-Protokollierung aktivieren** wählen.
3. Das Problem nachstellen (z. B. scharf schalten, Tür öffnen) oder abwarten, bis es auftritt.
4. Wieder **⋮ → Debug-Protokollierung deaktivieren**. Home Assistant bietet danach eine Datei mit
   allen Log-Zeilen seit dem Einschalten zum Herunterladen an.

**Live mitlesen, ohne auszuschalten:** **Einstellungen → System → Protokolle**, oben rechts
**⋮ → Unveränderte Protokolle anzeigen** und ins Suchfeld `hauswacht` eintippen. Neue Zeilen
erscheinen dort, sobald etwas passiert.

**Über einen Neustart hinweg:** Tritt der Fehler gerade beim oder nach dem Neustart auf (z. B.
„Verhalten nach Neustart“), schalte das Debug-Log über die `configuration.yaml` ein und starte
Home Assistant neu:

```yaml
logger:
  logs:
    custom_components.hauswacht: debug
```

Steht in deiner `configuration.yaml` schon ein Abschnitt `logger:`, ergänze dort nur die Zeile
unter `logs:`. Nach der Fehlersuche die Zeile wieder entfernen und neu starten – sonst schreibt
Home Assistant dauerhaft mehr ins Log.

**Wie viel und wie lange?** Debug kostet kaum Rechenzeit, macht das Log aber größer. Lass es nur
so lange an, wie du für die Fehlersuche brauchst.

**So sehen die Zeilen aus** (Beispiele):

```
Bereich main: Melder binary_sensor.kuechenfenster off → on (instant, überwacht, löst aus)
Bereich main: SensorTriggered(sensor_key=binary_sensor.kuechenfenster, role=instant) → StateChanged(old=armed, new=triggered, cause=instant_sensor), ActivateReaction(profile_id=night, cycle=1, sensor_key=binary_sensor.kuechenfenster, test_mode=False)
Sirenen activate: gesendet ['turn_on siren.flur'], gesperrt {'keller': 'fire_lock'}
Benachrichtigung alarm: Empfänger ['notify.mobile_app_…'], gesendet ['notify.mobile_app_…']
Bereich main: Melder binary_sensor.haustuer off → on (entry, unscharf, nicht immer aktiv)
Bereich main: Anwesenheit person.… = unklar {kind=no_proof, located=False, weak=False, window=15, …}
Bereich main: AutoArmSkipped (Profil away) {reason=away}
Bedienteil a1b2c3: Taste arm_away, Ausweis ja, trotzdem nein → ok
```

| Zeile | Was sie zeigt |
|---|---|
| `Melder … (…)` | Jeder Wechsel eines Melders, mit Rolle und ob er gerade zählt (überwacht, überbrückt, unscharf, nicht im Profil) |
| `Bereich …: Eingang → Wirkungen` | Was die Zustandsmaschine aus einem Ereignis macht: Scharfschalten, Verzögerungen, Alarm, Ablehnung mit Grund (`Rejected`, `Ignored`) |
| `Anwesenheit … = …` | Wenn sich die Anwesenheit ändert: zuhause, weg oder unklar, mit Grund (Beleg, was fehlt) |
| `Automatik …` | Was „Scharf, wenn alle weg“, Zeitpläne und „Bei Rückkehr“ tun oder warum nicht |
| `Sirenen …` | Welche Sirenen einen Befehl bekamen und welche gesperrt waren (z. B. Brandsperre) |
| `Benachrichtigung …` | An welche Empfänger eine Nachricht ging – ohne Titel und Text |
| `Bedienteil …` | Taste und Ergebnis einer Eingabe – nur „Ausweis ja/nein“, nie der Code |

**Datenschutz – was nie im Log steht:** PINs, Codes und Kartennummern, Benutzernamen,
Koordinaten, WLAN-Namen und die Texte von Benachrichtigungen. Ein Test prüft bei jeder Änderung,
dass keine Log-Zeile von Hauswacht solche Werte enthält – auch nicht ohne Debug. Hauswacht
schickt das Log nirgendwohin; es bleibt auf deinem Home Assistant.

**Vor dem Weitergeben bitte prüfen:** Das Log nennt **Entitäts-IDs**, und die enthalten oft
Namen (`person.anna`, `notify.mobile_app_annas_iphone`). Außerdem ist es ein **zeitlicher
Ablauf**: Wer es liest, sieht z. B., wann die Haustür aufging und wann jemand als weg galt. Ersetze
vor dem Posten Namen in Entitäts-IDs (z. B. `person.anna` → `person.person_1`, überall gleich)
und schicke nur den Zeitraum mit, um den es geht. Für die Einstellungen selbst gibt es
[Konfiguration herunterladen](einstellungsseite.md#konfiguration-herunterladen) – dort ersetzt
Hauswacht Namen automatisch.

## Hilfe holen

Für ein [Issue](https://github.com/schlusenbaum/hauswacht/issues) oder einen Forenbeitrag hilft
am meisten:

1. **Was ist passiert, was hättest du erwartet?** In ein, zwei Sätzen, mit ungefährer Uhrzeit.
2. **Die Datei aus [Konfiguration herunterladen](einstellungsseite.md#konfiguration-herunterladen)**
   (Reiter System, ganz unten). Sie enthält Versionen, Einstellungen und den aktuellen Zustand,
   Namen sind darin schon durch Platzhalter ersetzt.
3. **Die passenden Zeilen aus dem [Debug-Log](#debug-log-was-hat-hauswacht-entschieden)**, nur
   für den Zeitraum, um den es geht.

Bitte vorher Namen in Entitäts-IDs, IP-Adressen, Tokens und andere persönliche Daten aus Logs
entfernen.
