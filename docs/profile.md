# Alarmprofile und Bereiche

**Deutsch** | [English](en/profiles.md)

## Alarmprofile

**Einstellungsseite → Profile → Alarmprofil anlegen.** Es gibt keine vorgegebenen Profile – du legst so viele
an, wie du brauchst, z. B. „Zuhause“, „Nacht“, „Abwesend“, „Urlaub“.

> **Jedes Profil ist eine Art, scharf zu schalten.** „Unscharf“ ist kein Profil, sondern der
> Grundzustand – erreichbar über „Unscharf“ am Bedienfeld, die Unscharf-Taste am Keypad oder die
> Alarmkarte. Ein Profil namens „Unscharf“ würde die Anlage scharf schalten. Legst du aus
> Gewohnheit (z. B. von anderen Alarm-Integrationen) eines an, bitte wieder löschen.

| Einstellung | Bedeutung |
|---|---|
| Name, Symbol | Wie das Profil in Auswahlliste, Meldungen und am Bedienfeld erscheint |
| Knopf am Bedienfeld | Optional: Zuhause, Nacht, Abwesend, Urlaub oder Benutzerdefiniert. Jeder Knopf gehört höchstens einem Profil (je Bereich) |
| Bereich | Nur bei mehreren [Bereichen](#bereiche) |
| Meldergruppen – jeder Melder löst allein aus | Jeder Melder dieser Gruppen löst für sich aus (Tür mit Eingangsverzögerung, Fenster sofort …) |
| Ausgenommene Melder | Melder dieser Gruppen, die in diesem Profil **nicht** einzeln auslösen (z. B. Bewegung Flur OG in „Nacht“); in Auslöseregeln zählen sie weiter |
| Auslöseregeln | Zusätzlich: Abfolgen von Meldern, siehe [Auslöseregeln](ausloeseregeln.md). Das Feld erscheint erst, wenn es Auslöseregeln gibt |
| Ausgangs- / Eingangsverzögerung | Zeit zum Verlassen bzw. zum Unscharfschalten nach dem Betreten (Standard je 30 s) |
| Dauer der Alarmreaktion | Wie lange ein Alarmzyklus dauert (Standard 180 s) |
| Offene Sensoren beim Scharfschalten | verweigern · nach Bestätigung erlauben · automatisch überbrücken. Bestätigen: „Trotzdem scharf“ in Karte oder Push – oder am Keypad [dieselbe Taste noch einmal](bedienteile.md#trotzdem-scharf-am-keypad) |
| Ausgefallene Sensoren beim Scharfschalten | verweigern · nach Bestätigung erlauben · automatisch überbrücken (**Experten**). Ein ausgefallener Melder (z. B. leere Batterie) wird **wieder überwacht, sobald er sich meldet** – bis dahin ist er eine Lücke. „Automatisch überbrücken“ schaltet ohne Rückfrage scharf; der [Hinweis beim Scharfschalten](benachrichtigungen.md#hinweis-beim-scharfschalten) nennt ihn |
| Maximale Alarmzyklen | Wie oft nach einem Alarm erneut ausgelöst werden darf |
| Manipulation löst Alarm aus | Sonst wird Manipulation nur gemeldet |
| Gekippte Fenster erlaubt | Nur mit [Meldern mit Kippstellung](melder.md#melder-mit-kippstellung-gekippt) (sonst ausgeblendet): Ein gekipptes Fenster zählt als zu, erst ganz öffnen löst aus. **Aus** (Standard): gekippt zählt wie offen. Typisch: an bei „Nacht“, aus bei „Abwesend“ |
| Sirenen, Ton, Lautstärke, stiller Alarm | Reaktion bei Alarm, siehe [Sirenen](sirenen.md) |
| Benachrichtigen (Alarm) | Wer bei einem Alarm eine Push-Nachricht bekommt |
| Zusätzliche Lautsprecher | Ansagen dieses Profils, siehe [Sprachausgabe](benachrichtigungen.md#sprachausgabe-lautsprecher) |
| Automatik | Uhrzeit und Anwesenheit, siehe [unten](#automatik) |
| Scharf durch Schließen der Tür | siehe [unten](#scharf-durch-schließen-der-tür) |

Oben im Formular steht, welche Melder in diesem Profil derzeit scharf werden.

Ein Profil **ohne Meldergruppen und ohne Auslöseregeln** lässt sich nicht scharf schalten – so
entsteht nie der Eindruck, das Haus sei geschützt, obwohl nichts überwacht wird.

**Bedienen:** Profile mit Knopf über das Bedienfeld; jedes Profil – auch ohne Knopf – über die
Auswahlliste „Profil“ und den Knopf „Scharf schalten“ oder die Aktion `hauswacht.arm`. Profile
ohne eigenen Knopf zeigt das Bedienfeld im scharfen Zustand als „benutzerdefiniert“; das
Attribut `profile_name` nennt das Profil.

Die wichtigsten Werte lassen sich auch im Dashboard ändern, siehe
[Profil-Einstellungen im Dashboard](dashboard.md#profil-einstellungen-im-dashboard).

## Profil an/aus und Automatik an/aus

*Ab 0.67* ([ADR 0023](entwicklung/adr/0023-profil-und-automatik-schalter.md)). Ganz oben im
Profil stehen zwei Schalter. Beide gibt es auch als Schalter-Entität – für Dashboard,
Sprachassistent oder eigene Automationen (siehe [Referenz](referenz.md#bedienung)).

**Profil an/aus** – „Brauche ich dieses Profil gerade überhaupt?“

| Profil aus heißt | |
|---|---|
| Scharf schalten | geht **nicht** – weder von Hand noch über die Aktion `hauswacht.arm`. Wer es trotzdem versucht, bekommt die Meldung „Das Profil … ist ausgeschaltet und lässt sich nicht scharf schalten“ |
| Auswahlliste „Profil“ und Knöpfe am Bedienfeld | das Profil **verschwindet** dort. Ein Keypad mit einer Taste für dieses Profil meldet einen Fehler |
| Automatik | läuft **nicht** (wie Automatik aus) |
| Check-up | prüft das Profil **nicht** und zeigt dazu keine Warnungen |
| Einstellungen | **bleiben** vollständig erhalten. Wieder an – und alles ist wie vorher |

Zwei Regeln schützen vor Fehlern: Ausschalten geht nur, **während das Profil unscharf** ist
(erst unscharf schalten). Und **mindestens ein Profil bleibt an** – das letzte lässt sich nicht
ausschalten.

**Automatik an/aus** – „Darf das Profil gerade von selbst schalten?“

Aus heißt: **Nichts** schaltet dieses Profil von selbst – keine Uhrzeit (scharf und unscharf),
kein Zeitplan, kein „Scharf, wenn alle weg“, kein „Bei Rückkehr“, kein „Scharf durch Schließen
der Tür“. Ein laufendes [Bestätigungsfenster](#bestätigungsfenster) endet sofort. **Von Hand**
geht alles wie immer – auch Unscharf mit PIN, Karte oder Keypad. Alle Einstellungen der Automatik
bleiben erhalten.

**Beispiel:** Anna und Ben fahren zwei Wochen in Urlaub, Carla gießt die Blumen. „Nacht“ soll
diesmal nicht jeden Abend um 23 Uhr scharf werden. Anna schaltet bei „Nacht“ **Automatik aus** und das
Profil „Urlaub“ scharf. Nach dem Urlaub: Automatik wieder an – die Uhrzeiten sind noch da.

**Beispiel:** Ein Profil „Party“ wird nur zweimal im Jahr gebraucht. **Profil aus** – dann steht
es nicht mehr in der Auswahl und auf keinem Knopf, bis es wieder gebraucht wird.

## Automatik

Im Profil, aufklappbar unter **Automatik**. Alle Felder sind optional – leer heißt: aus.

**Entweder Uhrzeit oder Anwesenheit** (*ab 0.68*): Oben wählst du, wie das Profil automatisch
scharf wird – **nicht automatisch**, **nach Uhrzeit oder Zeitplan** oder **wenn alle weg sind**.
Beides in einem Profil geht nicht mehr. Für beides legst du zwei Profile an:

- *Beispiel:* „Nacht“ schaltet nach Uhrzeit (22:00–07:00), „Abwesend“ schaltet, wenn Anna und Ben
  weg sind. Fahren beide um 06:30 los, bleibt „Nacht“ bis 07:00 scharf; danach wird „Abwesend“
  scharf (siehe Sicherheitsregeln unten).
- Ein Profil von vor 0.68 mit beidem läuft weiter wie bisher. Der [Check-up](assistent.md) warnt,
  und beim nächsten Speichern musst du eine Art wählen – die Einstellungen der anderen werden
  dann entfernt.
- **Bei Rückkehr** ist davon unabhängig und geht in jedem Profil.

| Einstellung | Wirkung |
|---|---|
| Scharf um / Unscharf um | Uhrzeit, zu der das Profil scharf bzw. unscharf geschaltet wird |
| Oder nach Zeitplan (Helfer) | Für **je Wochentag andere Zeiten**: ein Zeitplan-Helfer; Beginn eines Zeitblocks = scharf, Ende = unscharf, siehe [unten](#je-wochentag-andere-zeiten-zeitplan) |
| An diesen Tagen | Tage, an denen die Uhrzeiten gelten; leer = täglich. Über Nacht siehe [unten](#uhrzeiten-über-nacht-und-scharf-von-hand) |
| Scharf, wenn alle diese Personen weg sind | Sind alle gewählten Personen sicher weg, wird **sofort** scharf geschaltet – wenn die letzte Person innerhalb des Bestätigungsfensters bestätigt weg ist (*ab 0.67*, siehe [Bestätigungsfenster](#bestätigungsfenster)) |
| Bestätigungsfenster | Standard 15 Minuten (bis 0.66 hieß das Feld „Wartezeit“ und lief **nach** der Bestätigung). Beginnt mit dem ersten „weg“ der letzten Person. Kommt jemand zurück, wird nichts geschaltet |
| Nur in dieser Zeit | Wann „alle weg“ scharf schalten darf: rund um die Uhr (Standard), ein Zeitfenster mit Tagen oder ein Zeitplan, siehe [unten](#nur-in-dieser-zeit) (*ab 0.75*) |

Sicherheitsregeln:

- Automatisch scharf nur, wenn die Anlage unscharf ist – nie über ein anderes Profil hinweg.
  *Ab 0.68:* Sind alle weg, während ein anderes Profil scharf ist (z. B. „Nacht“ bis 07:30),
  wartet „Scharf, wenn alle weg“. Endet das andere Profil **von selbst** (Uhrzeit, Zeitplan),
  prüft Hauswacht neu und schaltet scharf. *Beispiel:* Anna und Ben fahren um 06:45 los; um
  07:30 endet „Nacht“, „Abwesend“ wird scharf.
- Wer **von Hand unscharf** schaltet (App, Dashboard, Keypad, egal wo), entscheidet bewusst: Sind
  dabei alle weg, schaltet die Automatik nicht von selbst wieder scharf – erst, wenn jemand
  heimkommt und danach wieder alle gehen. *Beispiel:* Anna schaltet im Urlaub per App unscharf,
  damit Carla die Blumen gießen kann – es bleibt unscharf.
- Offene oder ausgefallene Melder werden automatisch **nie** bestätigt (außer das Profil
  überbrückt sie ohnehin automatisch). Klappt das
  Scharfschalten deshalb nicht, kommt eine Systemmeldung.
- Ein **laufender Alarm** wird nie automatisch beendet. Eine laufende Eingangsverzögerung nur
  über [Bei Rückkehr](#bei-rückkehr) („Unscharf mit Türbeleg“, „Unscharf, auch nach
  Scharfschalten von Hand“ oder „Reinlassen“).
- Eine Person mit unbekanntem oder nicht verfügbarem Aufenthalt gilt **nicht** als weg.
- Nach einem Neustart gilt das [Verhalten nach Neustart](installation.md#verhalten-nach-einem-neustart)
  (Standard: vorheriger Zustand). *Ab 0.68* merkt sich Hauswacht über Neustart und Neuladen,
  **seit wann** eine Person weg ist und ob „alle weg“ für diesmal schon erledigt ist (z. B. nach
  Unscharf von Hand). Mindestdauer und Rückkehr-Mindestzeit laufen deshalb weiter, statt neu
  zu beginnen; sind nach dem Start alle schon weg, wird gleich scharf geschaltet – außer „erledigt“
  ist gespeichert. Gespeichert werden nur Entitäten, Profile und Uhrzeiten, keine Orte.
  *Beispiel:* Anna ist seit 10 Minuten weg, Home Assistant startet neu. Kommt sie danach heim,
  zählt sie als „10 Minuten und mehr weg“ – nicht als „gerade erst gegangen“.
  *Ab 0.70.1* zählt es auch als Rückkehr, wenn sie **während** des Neustarts heimkommt (vorher
  weg, nach dem Start zuhause – auch über kurz „unbekannt“). Dann schaltet „Bei Rückkehr“ wie
  sonst unscharf, mit Rückkehr-Mindestzeit und „nur wenn automatisch scharf“.

Handys, die nur über das WLAN erkannt werden (Ping am Router), melden im Standby manchmal kurz
„weg“. Davor schützen der Beleg (bei „Hauswacht bestätigt“) bzw. die Mindestdauer (bei „Home
Assistant entscheidet“) – siehe [Drei Wege je Person](#drei-wege-je-person).

### Bestätigungsfenster

*Ab 0.67* ([ADR 0022](entwicklung/adr/0022-anwesenheit-ueberarbeitet.md)). Das Fenster ersetzt
die bisherige Wartezeit:

1. Das **erste „weg“-Signal der letzten Person, die einen Beleg braucht**, öffnet das Fenster
   (z. B. ihr WLAN ist weg). Einen Beleg brauchen Personen mit „Hauswacht bestätigt“ und „eines
   reicht (nach Tür)“.
2. Gilt diese Person **innerhalb des Fensters** als sicher weg – mit Beleg oder nach der Tür, je
   nach [Weg](#drei-wege-je-person) –, wird **sofort** scharf geschaltet, sobald auch alle
   anderen weg sind.
3. Gilt sie erst danach als weg, ist das Fenster **verfallen**: Es wird nicht scharf geschaltet,
   und es kommt eine Systemmeldung („nicht automatisch scharf“). Kommt sie zurück und geht erneut,
   beginnt alles von vorn.

Solange die letzte Person noch als zuhause gilt (ein Signal sagt noch „zuhause“), läuft kein
Fenster ab – es beginnt aber beim ersten „weg“-Signal.

**Kein Fenster bei „Home Assistant entscheidet“** (*ab 0.67.0b4*): Dort gibt es keinen zweiten
Schritt – der Wert sagt „weg“, die Mindestdauer läuft ab, fertig; die Mindestdauer **ist** die
Bestätigung. Solche Personen öffnen das Fenster nicht und begrenzen es nicht, sie zählen einfach,
sobald ihre Mindestdauer um ist. Entscheidet Home Assistant für **alle** angehakten Personen,
blendet das Profil das Feld aus („Kein Bestätigungsfenster nötig“). Bei gemischten Personen
steht unter dem Feld, für wen es gilt.

*Beispiel gemischt:* Anna („Hauswacht bestätigt“) geht um 8:00, ihr WLAN ist weg (Fenster bis
8:15), um 8:06 ortet sie die App draußen – bestätigt. Ben („Home Assistant entscheidet“, 60 s)
geht erst um 9:30; um 9:31 ist er weg → **sofort scharf**, obwohl Annas Fenster längst vorbei
ist: Sie war ja rechtzeitig bestätigt.

*Beispiel:* Ben geht als Letzter. Um 8:00 verliert sein Handy das WLAN (Fenster bis 8:15). Um 8:04
ortet ihn die App 300 m entfernt – Beleg, **sofort scharf**. Schläft das Handy dagegen auf dem
Sofa ein, kommt kein Beleg; um 8:15 verfällt das Fenster, nichts passiert.

*Wie lang?* So lang, wie das langsamste Signal der Person beim Weggehen braucht, plus etwas
Puffer. Die [Messung „Weggehen“](#gemessen-empfehlung-und-was-wäre-wenn) zeigt, wie lang das bei
euch ist. *Ab 0.67.0b4* warnt der [Check-up](assistent.md#check-up-im-reiter-assistent-seit-0640b3),
wenn das Fenster kürzer ist als das gemessene Weggehen einer Person mit Beleg (mit Knopf „Fenster
auf … min setzen“), und die [Szenario-Vorschau](assistent.md#was-passiert-wenn--seit-0640b4) „Alle gehen weg“ rechnet mit
dieser gemessenen Zeit – ist das Fenster zu kurz, zeigt sie ❌.

**Wo stellt man ein, wie über eine Person entschieden wird?** Nicht im Profil, sondern einmal je
Person unter **System → Anwesenheit** – das gilt dann für alle Profile und für „Bei Rückkehr“.
Damit du im Profil siehst, was gilt (*ab 0.67*):

- Neben jedem Namen bei „Scharf, wenn alle weg“ steht klein der Weg, z. B. „Ben – Home Assistant
  entscheidet: die Person, ab 60 s ‚weg‘“, „Anna – Hauswacht bestätigt“ oder „Leo – eines reicht
  (nach Tür)“.
- Der Knopf **„Wie wird entschieden, ob jemand weg ist? System → Anwesenheit öffnen“** darunter
  springt direkt dorthin. Hast du im Profil schon etwas geändert, fragt Hauswacht vorher, ob die
  ungespeicherten Änderungen verworfen werden dürfen – also besser erst speichern.

> **Update von 0.66:** Die bisherige Wartezeit wird mit demselben Wert zum Bestätigungsfenster.
> Es wird jetzt **sofort nach der Bestätigung** scharf, nicht erst nach Ablauf – also meist
> früher als bisher. **Achtung bei kleinen Werten:** Früher hieß „2 Minuten“ „2 Minuten nach der
> Bestätigung“, jetzt „die Bestätigung muss innerhalb von 2 Minuten kommen“. Bei „Hauswacht
> bestätigt“ reicht das oft nicht – der Check-up zeigt es an.

Statt automatisch scharf zu schalten, kann Hauswacht auch nur erinnern: siehe
[Erinnerung „Alle weg“](benachrichtigungen.md#erinnerung-alle-weg-anlage-unscharf).

### Nur in dieser Zeit

*Ab 0.75.* Unter „Scharf, wenn alle diese Personen weg sind“ legst du fest, **wann** „alle weg“
scharf schalten darf. Das ist eine Bedingung, kein Auslöser: Geschaltet wird weiter, weil alle
gegangen sind – nur eben nicht zu jeder Uhrzeit.

| Auswahl | Wirkung |
|---|---|
| rund um die Uhr | Standard, wie bisher |
| Zeitfenster | Von–bis, dazu die Tage (keiner angehakt = täglich). Über Mitternacht geht, z. B. 22:00–02:00 – die Nacht gehört zum Tag, an dem sie beginnt |
| nach Zeitplan | Ein Zeitplan-Helfer für je Wochentag andere Zeiten. Erlaubt ist, solange er „an“ ist. Unbekannt oder nicht verfügbar heißt: nicht erlaubt |

*Beispiel:* „Abwesend“ mit Anna und Ben, Zeitfenster 08:00–10:00, Mo–Fr.

| Was passiert | Ergebnis |
|---|---|
| Anna und Ben fahren am Dienstag um 08:20 los | scharf, sobald beide sicher weg sind |
| Beide sind schon seit 07:40 weg | um 08:00 scharf – Hauswacht prüft beim Beginn des Fensters nach |
| Beide gehen am Samstag um 09:00 oder am Dienstag um 11:00 | nichts – Ereignis `AutoArmOutsideTime` |
| Es ist 10:00, „Abwesend“ ist scharf | bleibt scharf, bis jemand zurückkommt – das Ende ist kein „Unscharf um“ |

Gut zu wissen:

- Das [Bestätigungsfenster](#bestätigungsfenster) zählt weiter ab dem Weggehen, nicht ab dem
  Beginn der Zeit. Sind beide um 07:40 los, aber Ben erst um 08:30 bestätigt weg (bei 15 Minuten
  Fenster), verfällt das Fenster – wie sonst auch.
- Wird die Anlage von Hand unscharf geschaltet, während alle weg sind, bleibt es dabei – auch
  wenn danach die Zeit beginnt (siehe Sicherheitsregeln oben).
- Endet ein anderes Profil wie „Nacht“ von selbst, während alle weg sind, aber außerhalb der
  Zeit, wartet „Abwesend“ bis zum Beginn der Zeit.
- Fehlt Beginn oder Ende, lässt sich das Profil nicht speichern. Zeitfenster und Zeitplan gehen
  nicht zusammen.

### Uhrzeiten, über Nacht und „scharf von Hand“

**Über Nacht:** Liegt „Unscharf um“ vor „Scharf um“ (z. B. scharf 23:00, unscharf 06:30), gehört
der Morgen zur Nacht davor. Hauswacht schaltet dann auch am Morgen **nach** einem aktiven Tag
unscharf.

Beispiel „Nacht“, scharf 23:00, unscharf 06:30, Tage Mo–Fr:

| Wann | Was passiert |
|---|---|
| Freitag 23:00 | scharf (Freitag ist aktiv) |
| Samstag 06:30 | **unscharf** – die Nacht hat am Freitag begonnen |
| Samstag 23:00 | nichts (Samstag ist nicht aktiv) |
| Sonntag 06:30 | nichts – Samstag und Sonntag sind nicht aktiv |
| Montag 06:30 | unscharf (Montag ist aktiv) |

Ein Tagesprofil (z. B. scharf 07:30, unscharf 16:00) gilt nur an den gewählten Tagen.

**Scharf von Hand:** Ein Profil mit Uhrzeiten lässt sich jederzeit auch von Hand scharf
schalten. Dann gilt:

- **„Scharf um“** tut nichts, wenn die Anlage schon scharf ist – Hauswacht schaltet nie über ein
  scharfes Profil hinweg.
- **„Unscharf um“** schaltet das Profil unscharf, egal wer es scharf geschaltet hat (nicht
  während einer Eingangsverzögerung oder eines Alarms).
- Ein **anderes** Profil, von Hand scharf geschaltet, beendet „Unscharf um“ nicht – die Uhrzeit
  gilt nur für ihr eigenes Profil.

Beispiel: „Nacht“ um 22:00 von Hand scharf → 23:00 nichts → 06:30 unscharf.

### Je Wochentag andere Zeiten (Zeitplan)

„Scharf um“ und „Unscharf um“ gelten an allen gewählten Tagen gleich. Brauchst du **an
verschiedenen Tagen verschiedene Zeiten**, nimm statt eines zweiten Profils einen
**Zeitplan-Helfer** von Home Assistant:

1. Einstellungen → Geräte & Dienste → **Helfer** → Helfer erstellen → **Zeitplan**, Name z. B.
   „Nacht“.
2. Im Zeitplan je Wochentag die Zeitblöcke ziehen, in denen das Profil scharf sein soll.
3. Im Profil unter **Automatik → Oder nach Zeitplan (Helfer)** den Zeitplan wählen.

Den Zeitplan legst du selbst an: Home Assistant bietet Integrationen keinen offiziellen Weg,
Zeitpläne anzulegen, und Hauswacht greift nicht in interne Teile ein, die sich mit Updates ändern
können. Die Zeiten änderst du später direkt im Zeitplan – Hauswacht musst du dafür nicht öffnen.

*Beispiel „Nacht“:*

| Tag | Zeitblock im Zeitplan | Was passiert |
|---|---|---|
| Mo–Do | 22:30–24:00 und 0:00–6:00 | 22:30 scharf, 6:00 unscharf |
| Fr | 0:00–6:00 | 6:00 unscharf (Freitag Abend kein Block) |
| Sa | 0:30–8:00 | 0:30 scharf, 8:00 unscharf |
| So | 0:30–8:00 und 22:30–24:00 | 0:30 scharf, 8:00 unscharf, 22:30 scharf |

Ein Block über Mitternacht wird im Zeitplan als zwei Blöcke eingetragen (bis 24:00 und ab 0:00);
Home Assistant zeigt das als durchgehend an – Hauswacht schaltet dann nicht dazwischen.

Es gelten dieselben Regeln wie für die Uhrzeiten:

- **Scharf** nur aus „unscharf“ heraus; im **Gastmodus** wird nicht scharf geschaltet. Offene
  Melder werden nie bestätigt – dann kommt eine Meldung.
- **Unscharf** nur, wenn genau dieses Profil scharf ist – nie während Eingangsverzögerung oder
  Alarm. Hast du das Profil von Hand scharf geschaltet, schaltet das Ende des Blocks es trotzdem
  unscharf.
- Die Wochentage der Automatik gelten für den Zeitplan **nicht** – der Zeitplan hat seine eigenen.
- **Nach einem Neustart** holt der Zeitplan nichts nach: Hat ein Block während des Neustarts
  begonnen oder geendet, gilt das [Verhalten nach Neustart](installation.md#verhalten-nach-einem-neustart).
  So wird eine von Hand unscharf geschaltete Anlage nicht durch einen Neustart wieder scharf.
- Uhrzeiten und Zeitplan lassen sich kombinieren, sinnvoll ist aber meist nur eins von beiden.

### Woran Hauswacht erkennt, wer zuhause ist

#### Drei Wege je Person

*Ab 0.67* ([ADR 0022](entwicklung/adr/0022-anwesenheit-ueberarbeitet.md)). Unter
**Einstellungsseite → System → Anwesenheit** wählst du im Kasten jeder Person, **wie** Hauswacht
entscheidet. *Ab 0.68* heißen die Wege **Einfach**, **Erweitert** und **Spezial** – die Logik ist
dieselbe wie in 0.67. Fang mit **Einfach** an; die anderen beiden brauchst du nur, wenn Hauswacht
selbst nachprüfen soll:

| Weg | Weg, wenn … | Zuhause, wenn … | Gut für |
|---|---|---|---|
| **Einfach – Home Assistant entscheidet** | die gewählte Entität einen „weg“-Wert zeigt – mindestens die **Mindestdauer** lang | die Entität einen „zuhause“-Wert zeigt | eine Anwesenheitserkennung, die schon zuverlässig läuft (Person, Geofence, eigene Automation) |
| **Erweitert – Hauswacht bestätigt** | **alle** Weggehen-Signale „weg“ sagen **und** es einen [Beleg](#weg-nur-mit-beleg) gibt | ein Ankommen-Signal „zuhause“ sagt | mehrere Signale, die sich einzeln manchmal irren (WLAN, Ping, Ortung) |
| **Spezial – eines reicht nach Tür** | eine Eingangstür war auf, danach sagt eines der Weggehen-Signale „weg“ | ein Ankommen-Signal „zuhause“ sagt | schnelle, zuverlässige Signale (z. B. WLAN-Sensor der App) |

**Standard:** Bei **neuen Installationen** ist es „Home Assistant entscheidet“ mit der Person
selbst. **Bestehende Installationen** behalten beim Update ihr Verhalten (meist „Hauswacht
bestätigt“). Der [Check-up](assistent.md) schlägt „Home Assistant entscheidet“ vor, wenn eine
Person einen Geofence- oder Vorlagen-Tracker hat – dort liefert „Hauswacht bestätigt“ oft keinen
Beleg. *Ab 0.68* weist der Check-up außerdem auf Personen hin, für die gar nichts gewählt ist –
sie laufen bei älteren Installationen still über „Erweitert“.

##### „Home Assistant entscheidet“

Hauswacht folgt **genau einer Entität** und prüft nichts dazu – keine Ortung, keine Tür, keine
Genauigkeit, keine eingefrorene Ortung. Du weißt, was du tust.

| Einstellung | Bedeutung | Standard |
|---|---|---|
| Entität | Person, Tracker, Sensor, Binärsensor, Helfer (`input_boolean`, `input_select` …) oder eine Vorlage | die Person selbst |
| Werte umkehren (an = weg) | *ab 0.68*, nur bei Binärsensor, `input_boolean` und Schalter: Haken setzen, wenn die Entität bei Abwesenheit **an** ist (z. B. ein Helfer „Ben weg“). Das trägt `on` als „weg“-Wert ein | aus (an = zuhause) |
| Diese Werte heißen „weg“ | einer oder mehrere, mit Komma getrennt. Alle anderen Werte heißen **zuhause** | leer = Standard je Art (siehe unten) |
| Mindestdauer „weg“ | so lange muss „weg“ stabil sein, bevor die Person als weg gilt (0 bis 1800 Sekunden). Fängt einen einzelnen Ausreißer ab. Zuhause gilt sofort | 60 Sekunden |
| *Experte:* Attribut statt Zustand | z. B. `in_zones` oder ein eigenes Attribut. Eine Liste passt, wenn eines der Elemente passt | leer = Zustand |
| *Experte:* eigene Werte für „zuhause“ | dann heißen nur diese Werte zuhause, die „weg“-Werte weg und **alles andere „unklar“** (zählt nicht als weg) | leer |
| *Experte:* „unbekannt“ und „nicht verfügbar“ zählen als weg | sonst zählen sie **nie** als weg | aus, mit Warnung |

Standard je Art, wenn keine Werte angegeben sind:

| Art der Entität | zuhause | weg |
|---|---|---|
| `person`, `device_tracker` | `home` | jeder andere Wert – auch eine andere Zone wie „Arbeit“ |
| `binary_sensor`, `input_boolean`, `switch` | `on` | `off` |
| alles andere (`sensor`, `input_select` …) | – | **du musst Werte angeben**, sonst ist die Person nie weg (die Seite warnt) |

Dieselbe Entität gilt für „Scharf, wenn alle weg“, für [Bei Rückkehr](#bei-rückkehr) (bei
„Unscharf mit Türbeleg“ braucht es weiter die Tür) und für die
[Ausgangserkennung](durchgang.md#rausgehen-ohne-pin-erkennen-ausgangserkennung). Unter den Feldern
steht, was die Entität **jetzt** zeigt und was das heißt, und in einem Satz „So verhält sich das“.

*Beispiele:*

- **Anna** hat die Companion App, ihre Person in Home Assistant ist zuverlässig. Weg: „Home
  Assistant entscheidet“, Entität: die Person, sonst nichts. Ist `person.anna` 60 Sekunden lang
  nicht `home`, ist Anna weg.
- **Ben** wird über Apple Home erkannt (Geofence, etwa 100 m). Gleiches Vorgehen: die Person
  selbst. Hauswacht wartet nicht mehr auf eine Ortung, die ein Geofence gar nicht liefert.
- **Familie mit `input_select.anna_status`** („Zuhause“, „Arbeit“, „Unterwegs“, „Schlafen“):
  Entität `input_select.anna_status`, „weg“ = `Arbeit, Unterwegs`. Mit der Expertenoption „eigene
  Werte für zuhause“ = `Zuhause, Schlafen` zählt ein unbekannter neuer Wert als „unklar“ statt
  als zuhause.
- **Eigene Automation:** Eine Automation hat keinen Zustand „weg“ oder „da“. Lass sie einen Helfer
  setzen, z. B. `input_boolean.ben_weg` (an = weg), und wähle den Helfer mit „weg“ = `on`.

> ⚠️ Hauswacht prüft bei diesem Weg nicht selbst. Irrt sich die Entität, während die Person
> zuhause ist, kann „Scharf, wenn alle weg“ scharf schalten. Dafür gibt es die Mindestdauer.

##### Signale bei „Hauswacht bestätigt“ und „eines reicht“

Grundlage ist die **Person** in Home Assistant (`person.…`). Zusätzlich kannst du je Person
weitere **Signale** wählen – unter **Einstellungsseite → System → Anwesenheit und
Heimkehr-Beobachtung**, im Kasten der Person. Dieselben Signale nutzt auch die
[Heimkehr-Beobachtung](beobachtung.md#zusätzliche-signale-je-person); du stellst sie nur an
einer Stelle ein.

Geeignet sind z. B. der WLAN-Sensor der Companion App, Bluetooth (Bermuda), ein Router-Tracker,
die Richtung aus der Integration „Nähe“ (oder „Places“) oder ein beliebiger Binärsensor (an = zuhause) – etwa
eine HomeKit-Variable „Martin zuhause“.

| Die Person gilt als … | wenn … |
|---|---|
| **zuhause** | irgendein Signal zuhause meldet (die Person selbst oder eines der Signale) |
| **weg** | **alle** Signale sicher „weg“ melden **und** es einen Beleg gibt (ab 0.61, siehe [unten](#weg-nur-mit-beleg)) – oder ab 0.66 je Person „eines reicht (nach Tür)“, siehe [Ankommen und Weggehen je Signal](#ankommen-und-weggehen-je-signal) |
| unbekannt | sonst, z. B. ein Signal ist „nicht verfügbar“ oder es fehlt der Beleg – das zählt **nie** als weg |

**Richtung (Nähe, Places)** zählt *ab 0.67* standardmäßig **nur fürs Ankommen**: Beim Weggehen
ist sie oft minutenlang „unbekannt“, weil sie zwei Positionen braucht, und hielt damit „alle müssen
weg sein“ auf. Wer sie auch fürs Weggehen will, setzt in der Tabelle den Haken „Weggehen“. Sie
zählt nur mit zwei Werten: **„angekommen“** = zuhause und **„entfernt sich“** = weg. **„Nähert sich“** und **„steht“** werden übergangen (ab 0.60): Wer
sich nähert, ist noch nicht da – sonst würde eine Fahrt in der Umgebung, die kurz Richtung
Zuhause führt, schon als Rückkehr gelten und z. B. „Bei Rückkehr“ auslösen. Und „steht“
(etwa im Büro) hält „alle weg“ nicht auf.

**Beispiel:** Anna ist laut Person „nicht zuhause“, ihr WLAN-Sensor meldet aber noch das
Heim-WLAN. Dann ist Anna zuhause, „Scharf, wenn alle weg“ wartet. Erst wenn auch das WLAN
weg ist und es einen Beleg gibt, ist Anna weg.

So schaltet ein kurz aussetzendes Signal nicht gleich scharf, und das schnellste Signal
erkennt die Rückkehr.

#### Ankommen und Weggehen je Signal

*Ab 0.66.0b1* ([ADR 0021](entwicklung/adr/0021-anwesenheit-je-person.md)). Nicht jedes Signal
taugt für beide Richtungen. Bluetooth erkennt das Heimkommen schnell, sieht beim Weggehen aber oft
noch durch die Haustür. Die Ortung der App merkt das Weggehen zuverlässig, aber erst nach
Minuten. Deshalb steht im Kasten jeder Person eine Tabelle:

| Spalte | Bedeutung |
|---|---|
| **Signal** | die Person selbst und jedes ihrer Signale |
| **Ankommen** | Haken an: Das Signal zählt, um zu erkennen, dass die Person heimkommt |
| **Weggehen** | Haken an: Das Signal zählt, um zu erkennen, dass die Person weg ist |
| **Jetzt** | was das Signal gerade sagt: zuhause, weg, unbekannt oder nur Richtung |

Darunter wählst du, wie **Weggehen** erkannt wird:

- **alle müssen weg sein (sicher)** – wie bisher: Alle Weggehen-Signale sagen „weg“, dazu braucht
  es einen [Beleg](#weg-nur-mit-beleg). Sicher, aber es zählt immer das langsamste Signal.
- **eines reicht (nach Tür)** – schnell: Eine Eingangstür war auf, und danach sagt **eines** der
  Weggehen-Signale „weg“. Das reicht, ein Beleg ist nicht nötig. Das Zeitfenster nach der Tür
  ist dasselbe wie bei „Tür + Signal“ (unter „Mehr Einstellungen“, Standard 5 Minuten). Kommt
  genau dieses Signal wieder auf „zuhause“, war es ein Irrtum: Die Person gilt wieder als
  zuhause. Daneben gilt weiter auch „alle weg mit Beleg“ – „eines reicht“ ist also nie
  langsamer.
- **Nur nach einer Eingangstür** (bei „eines reicht“, Standard an): Schaltest du es aus, reicht
  ein Signal, das „weg“ sagt, auch ohne Tür. Das ist unsicher: Schläft das Handy nachts ein, gilt
  die Person als weg. Deshalb steht dann eine Warnung da.

**Ankommen** ist immer „eines reicht“: Sobald ein Ankommen-Signal „zuhause“ sagt, ist die Person
zuhause. Schnelles Erkennen beim Heimkommen macht nie einen Fehlalarm.

**Weggehen hat Vorrang.** Ein Signal, das nur fürs Ankommen zählt und einfach weiter „zuhause“
sagt (Bluetooth durch die Tür), hält die Person beim Weggehen nicht zuhause. Es zählt erst
wieder, wenn es zwischendurch weg war und dann wieder „zuhause“ sagt.

Über der Tabelle steht **„Wofür zählt das?“** (*ab 0.66.0b3*): in welchen Profilen die Person bei
„Scharf, wenn alle weg“ oder „Bei Rückkehr“ steht und ob die Heimkehr-Beobachtung sie misst. Steht
sie in einem Profil mit [eigenem Auslöser](#eigener-auslöser-für-alle-weg), steht dort, dass sie
in diesem Profil nicht zählt. Zählt sie nirgends, warnt die Seite: Dann ändern die Einstellungen
in der Tabelle nichts.

Unter der Tabelle steht in einem Satz, **was passiert** – er ändert sich sofort, wenn du einen
Haken setzt. Fehlt ein Haken in einer ganzen Spalte, warnt die Seite: Ohne Ankommen-Signal wird
die Person nie als zuhause erkannt, ohne Weggehen-Signal nie als weg.

**Beispiel:** Anna hat WLAN, Ping, Bluetooth und die Ortung der App.

| Signal | Ankommen | Weggehen |
|---|---|---|
| Anna (Person) | ☑ | ☑ |
| WLAN | ☑ | ☑ |
| Ping | ☑ | ☑ |
| Bluetooth | ☑ | ☐ |

Weggehen: **eines reicht (nach Tür)**. Anna geht morgens aus der Haustür, 40 Sekunden später ist
ihr WLAN weg → Anna ist **weg**, obwohl Ping und Bluetooth noch „zuhause“ sagen. Ohne neue Tür
passiert nachts nichts, wenn ihr WLAN einschläft.

Ben hat nur Ping, und das irrt sich öfter. Für ihn bleibt **alle müssen weg sein** die richtige
Wahl.

#### Gemessen, Empfehlung und „Was wäre wenn“

*Ab 0.66.0b5.* Werden [Messwerte](beobachtung.md#messwerte-sammeln) gesammelt und wird
die Person beobachtet, rechnet Hauswacht die Einstellungen auf den **letzten 14 Tagen** nach. Es
wird dabei nichts geschaltet und nichts gespeichert.

- **Unter jedem Signal** steht klein, was gemessen wurde, z. B. „weg nach ~40 s · 1 Irrtum“. Sagt
  ein Signal beim Weggehen meist gar nicht „weg“ (Bluetooth, das durch die Tür sieht), steht dort
  „sagt beim Weggehen meist nicht ‚weg‘ – fürs Weggehen besser abwählen“.
- **Empfehlung je Person** mit Vergleich „Jetzt“ gegen „Mit Empfehlung“: nach wie vielen Sekunden
  oder Minuten sie als weg erkannt worden wäre und wie oft vermutlich fälschlich. Darunter, was
  ohne „nach Tür“ passiert wäre, mit der Zahl der Fälle nachts. Ein Knopf **„Empfehlung
  übernehmen“** stellt „Weggehen erkennen“ um. Gespeichert wird erst mit „Speichern“.
- **„Was heißt das fürs Haus?“** – je Profil mit „Scharf, wenn alle weg“: wie oft es in den
  14 Tagen scharf geworden wäre und wie lange nach der Tür des Letzten. Einmal so wie jetzt,
  einmal mit den Empfehlungen. Dort steht auch, wie oft jemand nach weniger als 10 Minuten wieder
  da war. *Ab 0.67* zählt dabei das [Bestätigungsfenster](#bestätigungsfenster) des Profils:
  Wäre die letzte Person erst danach bestätigt gewesen, zählt das nicht als „scharf geworden“.

Alles ändert sich **sofort**, wenn du einen Haken setzt oder „Weggehen erkennen“ umstellst.

So zählt Hauswacht:

| Begriff | Bedeutung |
|---|---|
| **Weggang** | Eine Eingangstür war auf, danach waren alle Signale der Person weg, und bei der Rückkehr ging wieder eine Tür auf (oder die Person ist noch weg) |
| **Irrtum** | Ein Signal sagt „weg“ und kommt zurück, **ohne** dass dabei eine Tür aufging – die Person war also gar nicht draußen |
| **Vermutlich fälschlich „weg“** | So oft hätte die Regel jemanden als weg gezählt, obwohl es ein Irrtum war. Bei „nach Tür“ zählen nur Irrtümer kurz nach einer Tür |

- **Jeder Irrtum zählt** (*ab 0.67*): Weil sofort scharf geschaltet wird, sobald alle bestätigt
  weg sind, hätte auch ein kurzer WLAN-Schluckauf nach einer fremden Tür scharf geschaltet, wenn
  alle anderen weg waren. Bis 0.66 zählten nur Irrtümer, die länger als die Wartezeit dauerten.
  Unter jedem Signal steht, wie lang der längste Irrtum war, z. B. „2 Irrtümer (längster ~40 s)“.
  Darunter steht, welches Bestätigungsfenster gilt: das kürzeste der Profile, in denen die Person
  bei „Scharf, wenn alle weg“ steht, sonst die voreingestellten **15 Minuten**.
- Eine Empfehlung gibt es erst ab **5 Weggängen** in den 14 Tagen. Davor zeigt der Kasten
  trotzdem die **vorläufigen Zahlen**, z. B. „Vorläufig für Ben – noch keine Empfehlung (4 von 5
  Weggängen in 14 Tagen)“, aber ohne Knopf „Übernehmen“ (*ab 0.66.0b6*).
- Die Empfehlung **probiert alle Kombinationen** der Signale fürs Weggehen durch (*ab 0.66.0b6*)
  und sagt konkret, was sich ändern soll, z. B. „Fürs Weggehen abwählen: Bluetooth“.
  „Empfehlung übernehmen“ setzt dann auch diese Haken.
- „Eines reicht (nach Tür)“ wird nur empfohlen, wenn es in den 14 Tagen **nie** fälschlich gewesen
  wäre und mindestens 4 von 5 Weggängen erkannt hätte. Von allen Kombinationen, die das schaffen,
  gewinnt die, die am meisten erkennt und am schnellsten ist.
- Bleibt es bei „alle müssen weg sein“, steht der **Grund** darunter, z. B. „‚Eines reicht (nach
  Tür)‘ mit WLAN wäre schneller gewesen (~52 s), aber 1× vermutlich fälschlich“. Bei „alle
  müssen“ schlägt Hauswacht nur vor, Signale abzuwählen, die Weggänge **verhindern** (weil sie
  beim Weggehen nie „weg“ sagen).
- Hat ein Profil einen [eigenen Auslöser](#eigener-auslöser-für-alle-weg), steht bei „Was heißt das
  fürs Haus?“: „eigener Auslöser – hier entscheidet die Entität, keine Nachrechnung“. Schaltet
  kein Profil bei „alle weg“, steht dort genau das.
- Bei **„alle müssen weg sein“** braucht es im Echtbetrieb zusätzlich den Beleg (Ortung). Den kann
  die Nachrechnung nicht nachspielen. Sie zeigt nur, wann alle Weggehen-Signale weg waren, und
  schreibt bei den Irrtümern „durch Beleg geschützt“.
- **Alles ist geschätzt.** Hauswacht weiß nicht sicher, wer wirklich draußen war, sondern schließt
  es aus Türen und Rückkehr.
- Gerechnet wird mit den Daten, die die Heimkehr-Beobachtung ohnehin speichert: nur Uhrzeiten,
  keine Orte. Wie lange sie aufbewahrt werden, steht unter
  [Beobachtungen](beobachtung.md#messwerte-sammeln).

**Beispiel:** Bei Anna steht nach zwei Wochen:

> Empfehlung für Anna: eines reicht (nach Tür)
>
> | | Jetzt | Mit Empfehlung |
> |---|---|---|
> | Als weg erkannt nach | ~9 min | ~45 s |
> | Vermutlich fälschlich „weg“ | durch Beleg geschützt | 0× |
>
> Grundlage: 6 Weggänge, 14 Tage. Ohne „nach Tür“: vermutlich fälschlich 4×, davon 3× nachts.

Und darunter: „Profil Abwesend (Bestätigungsfenster 15 min) – so wie jetzt: 5× scharf geworden,
typisch 9,5 min nach der Tür des Letzten. Mit den Empfehlungen: 6× scharf geworden, typisch
0,8 min nach der Tür des Letzten, davon 1× nur kurz.“

**Wer nichts ändert, merkt keinen Unterschied:** Alle Haken sind gesetzt, Weggehen steht auf
„alle müssen weg sein“ – genau wie vor 0.66. Der [eigene Auslöser](#eigener-auslöser-für-alle-weg)
im Profil gilt weiter statt der Personen. Und das Haus ist weiterhin erst leer, wenn **alle**
Personen weg sind – „eines reicht“ gilt nur innerhalb einer Person.

#### Eigener Auslöser je Person

*0.66.0b11 bis 0.66.* Der eigene Auslöser je Person ist *ab 0.67* in
[„Home Assistant entscheidet“](#home-assistant-entscheidet) aufgegangen – mit mehr
Möglichkeiten (mehrere Werte, Attribut, Mindestdauer). Ein eingestellter Auslöser wird beim Update
übernommen; neu ist nur die Mindestdauer (Standard 60 Sekunden).

#### Hinweis bei Widerspruch

*Ab 0.67.* Bei „Hauswacht bestätigt“ und „eines reicht“ kann Hauswacht etwas anderes sagen als
die Person in Home Assistant. Das nimmt Hauswacht nicht mehr still hin:

| Richtung | Was passiert | Folge |
|---|---|---|
| **Home Assistant sagt „weg“, Hauswacht nicht** | z. B. ein Signal ist noch „unbekannt“ oder der Beleg fehlt | es wird nicht scharf, obwohl alle weg sind |
| **Hauswacht sagt „weg“, Home Assistant „zuhause“** | ein Signal sagt zu früh „weg“ | es könnte scharf werden, obwohl jemand da ist |

Ein Hinweis kommt, wenn der Widerspruch **länger als die Schwelle** dauert (Standard 10 Minuten,
einstellbar unter System → Anwesenheit → „Hinweis bei Widerspruch“), **eine Folge hat** (die Person
steht in einem Profil mit „Scharf, wenn alle weg“, und die Anlage ist unscharf) – höchstens einmal
je Weggehen bzw. Heimkommen.

- **Live** steht er bei der Person unter „Wer gilt gerade als zuhause?“ und in der Testkarte.
- Im **Check-up** steht ein Rückblick der letzten 14 Tage (wie oft, längster, häufigster Grund).
  *Ab 0.72.1:* Stellst du eine Person auf **„Einfach“**, verschwindet ihr Rückblick sofort – sie
  kann dann nicht mehr widersprechen, die alten Einträge sind erledigt.
- „Hauswacht weg, Home Assistant zuhause“ kommt **sofort auch als Nachricht** an die
  System-Empfänger. Die andere Richtung nur, wenn du „auch als Nachricht“ einschaltest.
- Bei „eines reicht“ ist „Hauswacht weg, Home Assistant zuhause“ beim Weggehen gewollt (das WLAN
  ist weg, die Ortung hängt noch) und zählt dort nicht.

*Beispiel:* Bens Handy ist seit 09:18 laut Home Assistant „nicht zuhause“. Sein
Richtungssensor „Home Bewegung“ ist aber „unbekannt“, und Ben hat ihn fürs Weggehen angehakt. Um
09:28 steht bei Ben: „Home Assistant sagt seit 10 min ‚weg‘, Hauswacht noch nicht. Grund: ‚Home Bewegung‘ (unknown) liefert gerade nichts Brauchbares.“ Es werden keine Orte
gespeichert, nur Person, Richtung, Zeit, Dauer und die Art des Grundes.

#### Ortung auffrischen, wenn eine Eingangstür aufgeht

*Ab 0.71.* Unter System → Anwesenheit → **Allgemein**. Ist es eingeschaltet, fragt Hauswacht beim
Öffnen einer Eingangstür die Signale aller beobachteten Personen sofort neu ab, statt auf das
nächste Update zu warten:

- **Ping, Router, Bermuda und ähnliche** werden einmal aktualisiert.
- **Handys mit der Companion-App** bekommen eine stille Nachricht: „Standort senden“; Android
  zusätzlich „Sensoren aktualisieren“ (z. B. die WLAN-Verbindung).

So kommt „zuhause“ beim Heimkommen bzw. „weg“ beim Gehen schneller – gut für den Türbeleg und
„Reinlassen“, dann reicht oft eine kürzere Eingangsverzögerung. Je Person höchstens einmal pro
Minute. Gespeichert wird nichts. iPhones schicken den Standort nicht immer sofort (iOS bremst
solche Anfragen). Standard: aus.

*Beispiel:* Ben öffnet abends die Haustür, „Nacht“ ist scharf mit „Reinlassen“. Sein Handy hätte
sich erst nach 90 s gemeldet – durch die Anfrage meldet es sich nach 15 s, Hauswacht lässt ihn rein.

#### „weg“ nur mit Beleg

*Ab 0.61.* Ein schlafendes Handy darf niemanden abwesend machen. Fällt nachts das WLAN eines
Handys im Haus weg, melden vielleicht alle Signale „weg“ – trotzdem ist die Person da. Deshalb
gilt jemand erst als **weg**, wenn es zusätzlich einen **Beleg** gibt, dass die Person draußen ist:

1. **Tür und Ortung:** Eine Eingangstür ging auf, und danach – höchstens das Zeitfenster
   später (Standard 15 Minuten) – wurde das Handy **außerhalb** der Zone „Zuhause“ geortet.
   Wie genau die Ortung ist, spielt hier keine Rolle: Die Tür ist der zweite Beleg.
2. **Frische Ortung allein:** Das Handy ist gerade **außerhalb** geortet, die Ortung ist
   **frisch** (in den letzten 15 Minuten gemeldet) und **genau genug**. Das hilft, wenn die
   Türöffnung fehlt – z. B. Home Assistant war gerade im Neustart oder es war die Terrassentür
   ohne Kontakt.

Als **Ortung** zählt alles mit Koordinaten: die Companion App (GPS), iCloud3, ein GPS-Tracker,
die Person selbst, wenn sie gerade per GPS geortet wird. **WLAN, Ping, Router und Bluetooth**
haben keine Koordinaten – sie bestätigen nur, ein Beleg sind sie nie.

**Geofence ohne Koordinaten – „zählt als Ortung“** (*ab 0.65.0b4*, [ADR 0018](entwicklung/adr/0018-geofence-und-eigener-ausloeser.md)):
Manche Quellen werten den **Standort** des Handys aus, melden aber nur „zuhause“ oder „weg“ –
z. B. die Anwesenheit aus Apple Home, über einen Template-Device-Tracker nach Home Assistant
gebracht. Unter System → Anwesenheit, im Kasten der Person, lässt sich so ein Signal (oder ein
Tracker der Person) unter **„Zählt als Ortung (Geofence)“** markieren. Dann zählt es wie eine
genaue Ortung: „weg“ (nicht „home“) ist ein Beleg, solange die letzte Meldung im Zeitfenster
liegt, und die Person gilt als „kann geortet werden“. Unbekannt oder nicht verfügbar ortet
nichts.

> **Nur für Standort-Quellen.** WLAN, Ping oder Bluetooth nie als Ortung markieren: Die werden
> „weg“, wenn das Handy schläft – markiert, würde ein schlafendes Handy die Person abwesend machen,
> und genau das soll „weg nur mit Beleg“ verhindern.

*Beispiel:* Annas Tracker kommt aus Apple Home und meldet „not_home“, sobald ihr iPhone den
Geofence verlässt – ohne Koordinaten. Bisher war sie für Hauswacht nie belegt weg. Als Ortung
markiert, gilt sie kurz nach dem Verlassen als weg (frische Ortung), und „Scharf, wenn alle weg“
greift.

**Genau genug** – einstellbar unter Einstellungsseite → System → Anwesenheit → Allgemein:

| Einstellung | „außerhalb“ heißt | Beispiel |
|---|---|---|
| **genau prüfen** (Standard, empfohlen) | weiter weg als der Radius der Zone „Zuhause“ **plus** die gemeldete Ungenauigkeit | Handy im Keller, GPS meldet 250 m daneben mit ±300 m Ungenauigkeit → zählt **nicht** |
| **einfach** | außerhalb der Zone, egal wie ungenau | dasselbe Handy → zählt als außerhalb |

**Beispiele:**

- *Ben fährt zur Arbeit:* Haustür auf, eine Minute später meldet die Companion App den
  Standort an der Straßenecke, kurz darauf ist das WLAN weg → **weg** (Tür und Ortung).
- *Leos Handy schläft im Bett:* Um 2 Uhr fällt das WLAN weg, die App meldet seit Stunden
  keinen neuen Standort → **nicht weg** (kein Beleg). „Scharf, wenn alle weg“ schaltet nicht.
  Und weil er nie „weg“ war, kann es morgens auch keine falsche „Heimkehr“ geben.
- *Home Assistant startet neu, während Anna unterwegs ist:* Keine Türöffnung bekannt, aber ihr
  Handy meldet einen frischen, genauen Standort in der Stadt → **weg** (frische Ortung).

Ist jemand einmal belegt weg, bleibt das so, bis die Person wieder zuhause ist – auch wenn die
Ortung danach einschläft. Türen und Ortungen von vor der letzten Heimkehr zählen nicht.

**Eingefrorene Ortung** (*ab 0.64.0b5*): Eine echte Ortung schwankt immer ein wenig. Meldet eine
Ortung seit mindestens **24 Stunden exakt dieselbe Position außerhalb** der Zone „Zuhause“, ist der
Standort vorgetäuscht oder die App hängt. Dann zählt sie **nicht** als Beleg und auch nicht als
„kann geortet werden“ – bis sie sich wieder bewegt (dann sofort wieder). Der
[Assistent](assistent.md#was-geprüft-wird) zeigt dazu eine Warnung. Eine Ortung, die zuhause steht
(z. B. ein Tablet), ist davon nie betroffen. Wann sich die Koordinaten zuletzt geändert haben,
merkt sich Hauswacht auch über einen Neustart hinweg – *ab 0.67* **ohne die Position zu
speichern**: In der Datei steht je Tracker nur ein kurzer Prüfwert (8 Zeichen) und die Uhrzeit.
Für „hat sich bewegt oder nicht“ reicht das; einen Standort kann man daraus nicht zurückrechnen.
Eine alte Datei mit Koordinaten wird beim ersten Start von 0.67 sofort umgewandelt.

*Beispiel:* Ein Handy meldet über die App seit Tagen dieselbe Position in einer anderen Stadt,
obwohl die Person zuhause ist (vorgetäuschter Standort). Ohne diese Regel könnte das Haus bei
schlafendem WLAN-Handy scharf werden, obwohl die Person da ist.

**Personen ohne Ortung – „auch Tür + Signal (unsicher)“:** Hat eine Person keine Ortung (z. B.
nur WLAN-Sensor oder Ping), kannst du für sie unter Einstellungsseite → System → Anwesenheit und
Heimkehr-Beobachtung, im Kasten der Person, **„Beleg für ‚weg‘: auch Tür + Signal (unsicher)“**
wählen. Dann gilt zusätzlich als Beleg: Eine Eingangstür ging auf, und **danach** – höchstens das
**Zeitfenster Tür + Signal** später (Standard 5 Minuten, unter „Mehr Einstellungen“, mit
Empfehlung aus der Messung) – wechselte ein Signal der Person von „da“ auf „weg“.

| Was passiert (Zeitfenster 5 Minuten) | Ergebnis für Leo (nur WLAN, „unsicher“) |
|---|---|
| Haustür auf, 2 Minuten später ist sein WLAN weg | **weg** |
| Nachts fällt sein WLAN weg, keine Tür | nicht weg – schlafendes Handy |
| Anna geht um 7 Uhr raus, genau in den 5 Minuten danach schläft Leos Handy ein | **fälschlich weg** – das ist das Restrisiko |

> **Warum „unsicher“?** Hauswacht weiß nicht, **wer** die Tür geöffnet hat. Schläft das Handy
> zufällig kurz nach einer fremden Türöffnung ein, gilt die Person als weg. Sind dann alle weg,
> schaltet „Scharf, wenn alle weg“ scharf, obwohl sie zuhause ist – steht sie auf, gibt es
> Fehlalarm. Einen Einbruch macht das nicht leichter. Deshalb: Warnung an der Einstellung, ein
> Prüfhinweis und ein kurzes Zeitfenster. Besser bleibt eine Ortung (Standort in der Companion
> App auf „Immer“).

**Personen ohne Ortung und ohne „Tür + Signal“** (z. B. Standort in der Companion App
abgeschaltet, nur ein Router-Tracker) gelten **nie** als weg. „Scharf, wenn alle weg“ wartet mit so einer Person in
der Liste für immer – das ist die sichere Seite. Hauswacht zeigt das an der Personenauswahl im
Profil („⚠ keine Ortung – gilt nie als weg“), unter System → Anwesenheit und als
[Prüfhinweis](uebersicht.md#prüfhinweise). Abhilfe: in der Companion App den Standort auf
**„Immer“** stellen oder einen GPS-Tracker als Signal eintragen.

Dasselbe gilt für die [Heimkehr-Beobachtung](beobachtung.md): Sie zählt „weg“ genauso, damit
Messung und Automatik übereinstimmen.

**Warum nicht scharf?** (*ab 0.65.0b4*): Unter System → Anwesenheit zeigt **„Wer gilt gerade als
zuhause?“** je Person, was Hauswacht gerade glaubt – und bei „kein Beleg“, **was fehlt**: keine
Ortung (dann eine einrichten, ein Geofence-Signal als Ortung markieren oder „Tür + Signal“
erlauben), Ortung nicht frisch oder nicht draußen, oder bei „Tür + Signal“ die Uhrzeit der letzten
Tür und wann das Signal wegfiel (beides muss im Zeitfenster zusammenkommen). **Aktualisieren**
holt den Stand neu.

#### Eigener Auslöser für „alle weg“

*Ab 0.65.0b4* ([ADR 0018](entwicklung/adr/0018-geofence-und-eigener-ausloeser.md)). Wer schon
eine eigene Logik hat (z. B. einen Schalter `input_boolean.alle_weg` oder eine Personengruppe),
kann sie im Profil im Block „Was schaltet von selbst?“ (mit „Alle Einstellungen zeigen“, bis 0.66 „Mehr Einstellungen“) → **„Eigener Auslöser für ‚alle weg‘“**
wählen – ein Klick ins Feld zeigt alle passenden Entitäten nach Art sortiert, Tippen filtert nach Name oder Entitäts-ID –, dazu den Zustand, der „alle weg“ heißt (an, aus oder `not_home` für eine
Personengruppe). Dann gilt die Entität **statt** der Personen: Zeigt sie den Zustand mindestens
die **Mindestdauer** lang (*ab 0.67*, Standard 60 Sekunden, einstellbar darunter), wird **sofort**
scharf geschaltet; unbekannt oder nicht verfügbar zählt nie als weg. Die übrigen
Regeln bleiben (nur aus „unscharf“, offene Melder nie automatisch bestätigt).

> **Hauswacht prüft dann nicht mehr selbst**, ob wirklich alle weg sind – auch nicht mit Beleg.
> Irrt sich die Entität, während jemand zuhause ist, gibt es einen Fehlalarm. Der
> [Assistent](assistent.md#was-geprüft-wird) zeigt dazu eine Warnung, und die Szenario-Vorschau
> spielt „alle gehen weg“ für so ein Profil nicht durch. „Bei Rückkehr“ bleibt bei den Personen.

**Was beim eigenen Auslöser noch zählt – und was nicht** (*ab 0.66.0b3*):

| Einstellung | Zählt für dieses Profil? |
|---|---|
| Die Entität und ihr Zustand „alle weg“ | **ja** – nur sie entscheidet, ob alle weg sind |
| Die Mindestdauer des Auslösers (*ab 0.67*) | **ja** – so lange muss der Zustand stabil sein |
| Das Bestätigungsfenster | spielt keine Rolle – die Mindestdauer bestätigt |
| Die angehakten Personen bei „Scharf, wenn alle weg“ | **nein** – sie werden nicht beachtet |
| Signale, Haken und „Weggehen erkennen“ dieser Personen unter System → Anwesenheit | **nein**, nicht für „alle weg“ in diesem Profil |
| „Weg nur mit Beleg“ (Ortung, Zeitfenster, „Tür + Signal“) | **nein** – die Entität braucht keinen Beleg |
| „Bei Rückkehr“ in diesem Profil | **ja** – das bleibt bei den Personen und ihren Signalen |
| Andere Profile ohne eigenen Auslöser, Heimkehr-Beobachtung | **ja** – dort zählen Personen und Signale wie gewohnt |

Damit man nichts einstellt, was gar nicht wirkt, zeigt Hauswacht das an drei Stellen:

- **Im Profil** steht unter den Personen ein Hinweis, sobald ein eigener Auslöser gesetzt ist, und
  der Satz „So verhält sich das:“ nennt die Entität statt der Personen.
- **Unter System → Anwesenheit** steht bei jeder Person **„Wofür zählt das?“** – z. B.
  „„Bei Rückkehr“ im Profil Abwesend · Heimkehr-Beobachtung“ – und darunter „Nicht im Profil
  Nacht: Dort entscheidet ein eigener Auslöser …“. Zählt die Person nirgends, steht dort eine
  Warnung.
- **Im Check-up** des [Assistenten](assistent.md#was-geprüft-wird) stehen die Tipps „Personen
  werden nicht beachtet“ (mit Vorschlag, sie abzuwählen) und „Einstellungen unter Anwesenheit
  wirken nirgends“.

*Beispiel:* Im Profil „Abwesend“ ist `input_boolean.alle_weg` als eigener Auslöser gesetzt, und
Anna und Ben sind noch angehakt. Abwesend wird scharf, wenn der Schalter 15 Minuten „an“ ist –
egal, was Annas WLAN sagt. Kommt Anna heim, greift „Bei Rückkehr“ trotzdem über ihre Signale.

### Bei Rückkehr

*Neu in 0.61. Einstellen nur auf der [Einstellungsseite](einstellungsseite.md) → Profile →
Profil → Abschnitt **„Bei Rückkehr“**. Passt etwas nicht zusammen (z. B. „Unscharf mit Türbeleg“
ohne Eingangstür), zeigt der [Assistent](assistent.md#hinweise-beim-bearbeiten-seit-0640b2) das
schon beim Bearbeiten.*

Hier legst du fest, was passiert, wenn eine bestimmte Person nach Hause kommt. Grundlage ist der
Personen-Status in Home Assistant (meist das Handy) plus die [Signale](#woran-hauswacht-erkennt-wer-zuhause-ist)
der Person. „Heimkommen“ heißt immer: Die Person war vorher sicher weg und ist jetzt zuhause.

| Einstellung | Wirkung | Standard |
|---|---|---|
| Wenn jemand heimkommt | Eine der fünf Stufen unten | **Nichts** |
| Für diese Personen | Wer „Bei Rückkehr“ auslöst. Eigene Liste – unabhängig von „Scharf, wenn alle diese Personen weg sind“. Ohne Person lässt sich eine Stufe außer „Nichts“ nicht speichern | keine |
| Zeitfenster Handy und Tür (mit „Alle Einstellungen zeigen“) | Nur für „Unscharf mit Türbeleg“ und „Reinlassen“: so weit dürfen Handy-Meldung und Türöffnung auseinanderliegen. 1–30 Minuten. Verzögert den Alarm **nicht**, siehe [Was das Zeitfenster bedeutet](#was-das-zeitfenster-bedeutet) | 5 Minuten |
| Eingangsverzögerung nach Annäherung, Annäherung gilt (mit „Alle Einstellungen zeigen“) | Nur für „Unscharf mit Türbeleg“ und „Reinlassen“: mehr Zeit fürs Handy, wenn sich die Person vorher genähert hat – siehe [Annäherung](#annäherung-verlängert-die-eingangsverzögerung) | aus, 15 Minuten |

Neben jedem Feld steht ein **ⓘ**: Mauszeiger drauf zeigt die Erklärung, Antippen (Handy,
Tablet) klappt sie auf. Unter der Auswahl steht in einem Satz **„So verhält sich das:“** – er
ändert sich sofort mit der Stufe und dem Zeitfenster.

| Stufe | Was passiert | Was schützt vor einer falschen Ortung | Gut für |
|---|---|---|---|
| **Nichts** | Hauswacht tut nichts. Unscharf nur per PIN, Karte, Keypad oder App | – | Urlaub |
| **Unscharf, nur wenn automatisch scharf** | Eine der Personen kommt heim → unscharf. Nur wenn Hauswacht das Profil **selbst** scharf geschaltet hat (z. B. „alle weg“) und noch keine Tür aufging | Kopplung an die Automatik: von Hand scharf bleibt scharf | wie bis 0.60 „Wie bisher“ |
| **Unscharf mit Türbeleg** | Eine der Personen kommt heim **und** eine Eingangstür geht auf – beides innerhalb des Zeitfensters, egal in welcher Reihenfolge. Auch in der Eingangsverzögerung, egal wie scharf geschaltet wurde | zwei Belege: Ortung **und** Tür | „Abwesend“ – die **Empfehlung** für die meisten Häuser |
| **Unscharf, auch nach Scharfschalten von Hand** | Eine der Personen kommt heim (vorher mindestens die **Rückkehr-Mindestzeit** weg, Standard 5 Minuten) → sofort unscharf, egal wie scharf geschaltet wurde. Keine Tür nötig | nur die Ortung – deshalb die Warnung im Formular | wenn du bequem willst und das Risiko kennst |
| **Reinlassen (Durchgang)** | Eine Eingangstür geht auf und das Handy einer Person meldet bis zum Zeitfenster davor oder noch in der Eingangsverzögerung „zuhause“ (vorher mindestens die Rückkehr-Mindestzeit weg) → Hauswacht lässt sie **ohne PIN herein, das Profil bleibt scharf** | Ortung **und** Tür; der Rest im Haus bleibt scharf | „Nacht“: die anderen schlafen, die Anlage bleibt an. Einzelheiten unter [Reinlassen per Handy](durchgang.md#reinlassen-per-handy) |

**Beispiel „Nacht“ mit Reinlassen:** Ben und Anna schlafen, die Anlage steht auf „Nacht“.
Leo kommt um 1 Uhr heim. Sein Handy meldet in der Einfahrt „zuhause“, eine Minute später
schließt er die Haustür auf → kein Alarm, keine PIN, „Nacht“ bleibt scharf. Ein Fremder an
derselben Tür bekommt die normale Eingangsverzögerung und dann Alarm.

**Beispiel „Abwesend“ mit Türbeleg:** Alle sind weg, Hauswacht hat automatisch scharf
geschaltet. Anna kommt vom Einkaufen, ihr Handy meldet „zuhause“, sie öffnet die Haustür →
sofort unscharf.

> **Warum ist „Unscharf, auch nach Scharfschalten von Hand“ nicht die Empfehlung?** Hier reicht
> das Handy allein. Wer das Handy einer Person hat – oder ein gefundenes Handy –, kommt heim und
> die Anlage ist aus. Bei „Unscharf mit Türbeleg“ muss zusätzlich eine Tür aufgehen, und erst
> dann zählt die Heimkehr.

#### Rückkehr-Mindestzeit

*Ab 0.68, bei „Unscharf, auch nach Scharfschalten von Hand“ und „Reinlassen“.*

So lange muss eine Person **vorher sicher weg** gewesen sein, damit ihre Rückkehr zählt:
0 bis 15 Minuten, **Standard und Empfehlung 5 Minuten** (bis 0.67 fest 5 Minuten). Kürzere
„weg“-Phasen sind oft nur ein Ortungs-Sprung – das GPS springt kurz aus dem Zuhause-Bereich.

- *Beispiel:* Anna stellt die Mülltonne raus und ist nach 3 Minuten zurück. Mit 5 Minuten
  passiert nichts – die Anlage bleibt, wie sie ist.
- Mit **0** zählt jede Rückkehr, auch nach einem kurzen Sprung. Unter 2 Minuten zeigt das
  Formular einen Hinweis.
- Schaltet eine Rückkehr deswegen nicht unscharf, steht das in der Testkarte, z. B. „Ben ist
  zurück, war aber nur 4 Minuten weg (mindestens 5)“ – und als Ereignis `ReturnTooShort`.

**Nach dem Update auf 0.61** übernimmt Hauswacht deine bisherigen Einstellungen:
„Unscharf bei Rückkehr“ (Wie bisher / Mit Türbeleg) mit den Personen aus „Scharf, wenn alle weg“
und das Handy-Reinlassen aus dem Durchgang. Waren in einem Profil **beide** an, gewinnt
**Reinlassen** – das Profil bleibt dann scharf, also die sichere Seite –, und du bekommst eine
Benachrichtigung in Home Assistant.

**„Unscharf mit Türbeleg“ im Alltag**

- *Die Ortung kommt zu spät:* Ben öffnet die Haustür, die Eingangsverzögerung läuft.
  20 Sekunden später meldet sein Handy „zuhause“ → Hauswacht schaltet unscharf, noch bevor
  der Alarm kommt.
- *Die Ortung kommt früh:* Das Handy meldet schon an der Straßenecke „zuhause“. Es passiert
  erst einmal nichts. Zwei Minuten später geht die Haustür auf → sofort unscharf.
- *Geister-Heimkehr:* Leos Handy meldet nachts „zuhause“, obwohl er unterwegs ist. Ohne
  geöffnete Tür passiert **nichts**.
- *Einbruch:* Jemand öffnet die Tür, aber niemand ist heimgekommen → normale
  Eingangsverzögerung und Alarm.

#### Annäherung verlängert die Eingangsverzögerung

*Ab 0.61, nur bei „Unscharf mit Türbeleg“ und „Reinlassen“ – mit „Alle Einstellungen zeigen“ (bis 0.66 unter „Mehr Einstellungen“).*

Manche Handys melden „zuhause“ erst, wenn die Tür schon offen ist – manchmal nach 60 oder 70
Sekunden. Mit 30 s Eingangsverzögerung gäbe es dann Alarm. Die Eingangsverzögerung für **alle**
zu verlängern, gäbe aber auch einem Einbrecher mehr Zeit. Deshalb nutzt Hauswacht die
**Richtung** (Integration „Nähe“ oder Places, als Signal der Person unter System →
Anwesenheit eingetragen):

> Hat sich eine Person aus der Liste „Bei Rückkehr“ in den letzten **15 Minuten** genähert
> (Richtung „nähert sich“) und geht dann eine Eingangstür auf, wartet Hauswacht **länger** auf
> ihr Handy – z. B. 90 s statt 30 s. Wer sich nicht genähert hat, hat weiter nur die normale Zeit.

| Einstellung | Wirkung | Standard |
|---|---|---|
| Eingangsverzögerung nach Annäherung | Sekunden insgesamt; 0 = aus. Wirkt nur, wenn länger als die normale Eingangsverzögerung des Profils – verkürzt wird nie | 0 (aus) |
| Annäherung gilt | Minuten nach „nähert sich“ | 15 |

Beide Felder zeigen eine **Empfehlung aus der Heimkehr-Beobachtung** mit Knopf
**„übernehmen“** (dafür müssen die Personen in der Beobachtung sein):

- Verlängerung: längste gemessene Zeit von „Tür auf“ bis „zuhause“ plus Puffer – derselbe Wert
  wie die [Empfehlung für „Unscharf mit Türbeleg“](beobachtung.md#empfehlung-für-unscharf-mit-türbeleg).
- Gültigkeit: längste Zeit von „nähert sich“ bis zur Tür plus 5 Minuten.

**Beispiel:** Eingangsverzögerung 30 s, nach Annäherung 90 s. Ben fährt heim, „Nähe“
meldet um 18:02 „nähert sich“. Um 18:06 öffnet er die Haustür, sein iPhone meldet erst nach 70 s
„zuhause“ → unscharf, kein Alarm. Ein Einbrecher um 3 Uhr nachts, vor dem sich niemand genähert
hat → nach 30 s Alarm wie immer.

- Die Richtung **schaltet nie selbst unscharf** und lässt nie herein – sie gibt nur dem Handy
  mehr Zeit.
- Eine Tür mit Sofortalarm bleibt Sofortalarm.
- In der Push-Nachricht zur Eingangsverzögerung steht die verlängerte Zeit; das Ereignis
  `EntryDelayExtended` nennt, wer sich genähert hat.

##### Nur in der Nähe: Höchstentfernung

*Ab 0.73 ([ADR 0028](entwicklung/adr/0028-annaeherung-nur-in-der-naehe.md)).* Die Richtung
allein sagt nichts über die Entfernung: Wer 500 km weg ist und 10 km Richtung Heimat fährt,
„nähert sich“ auch. Und bei der Arbeit springt der Richtungssensor durch GPS-Zittern oft
zwischen „nähert sich“ und „entfernt sich“. Die längere Eingangsverzögerung gälte dann für
**jeden**, der die Tür öffnet – auch für einen Einbrecher.

Darum zählt eine Annäherung nur, wenn die Person **beim Öffnen der Tür** höchstens die
**Höchstentfernung** weg ist:

| Einstellung | Wirkung | Standard |
|---|---|---|
| Annäherung zählt nur im Umkreis von | km (0–50, in Schritten von 0,1). **0 = eine Annäherung zählt nie** | 2 km |

Die Entfernung nimmt Hauswacht in dieser Reihenfolge:

1. einen **eigenen Entfernungs-Sensor**, eingetragen unter System → Anwesenheit → Person →
   „Entfernung für die Annäherung“. Er gilt dann **allein**: Liefert er nichts (unbekannt,
   nicht verfügbar), ist die Entfernung unbekannt – Hauswacht nimmt dann nicht still „Nähe“ oder
   die Ortung,
2. den **Entfernungs-Sensor der Integration „Nähe“** (gehört zum Richtungssensor – wird
   automatisch gefunden),
3. die **Ortung der Person** (Abstand zur Zone „Zuhause“),
4. die **Zone**, in der die Person gerade ist (Abstand ihrer Mitte zu „Zuhause“) – wer in einer
   Zone weiter weg ist als die Höchstentfernung, zählt also nicht.

Ist keine Entfernung bekannt, **zählt die Annäherung nie** – und das Profil bietet die
Eingangsverzögerung nach Annäherung gar nicht erst an. Gerechnet wird nur live, gespeichert wird
nichts.

*Beispiel 1:* Christian sitzt bei der Arbeit, 15 km weg. Sein Richtungssensor meldet alle paar
Minuten „nähert sich“ (GPS-Zittern). Um 10:16 öffnet jemand die Haustür → 15 km > 2 km, also
**normale** 50 s Eingangsverzögerung. Der Check-up meldet den unruhigen Sensor und rät, in „Nähe“
die Toleranz zu erhöhen (z. B. 100–200 m).

*Beispiel 2:* Anna kommt aus dem Urlaub, 500 km weg. Auf der Autobahn „nähert sie sich“ seit
Stunden. Zuhause bleibt es bei 50 s, bis sie wirklich vor der Tür steht – dann ist sie 0 km weg und
bekommt die 130 s.

*Beispiel 3 – ohne Ortung:* Ben hat keine Ortung im Handy, nur sein Auto meldet per Bluetooth an
der Garage „kommt heim“. Ohne Entfernung zählt seine Annäherung nicht. Abhilfe: ein eigener
Entfernungs-Sensor, z. B. eine Vorlage (Einstellungen → Geräte & Dienste → Helfer → Vorlage →
Sensor, Einheit „km“):

```jinja
{{ 0 if is_state('binary_sensor.bens_auto_garage', 'on') else 99 }}
```

Diesen Sensor bei Ben als „Entfernung für die Annäherung“ eintragen – dann zählt Bens Annäherung,
solange das Auto an der Garage ist.

Ein „unbegrenzt“ gibt es bewusst nicht: Es würde die Lücke wieder öffnen. Wem 2 km zu knapp sind,
stellt mehr ein, z. B. 10 km.

> **Restrisiko:** Bricht jemand genau dann ein, wenn sich eine Person aus der Liste nähert, hat
> er die längere Zeit. Das ist ein enges, seltenes Fenster.

#### Was das Zeitfenster bedeutet

Das Zeitfenster **verzögert den Alarm nie**. Wann der Alarm kommt, bestimmt allein die
**Eingangsverzögerung** – genau wie ohne diese Funktion. Das Zeitfenster sagt nur, wie weit
Ortung und Türöffnung auseinanderliegen dürfen, damit sie als **eine** Heimkehr zählen.

Beispiel mit 30 Sekunden Eingangsverzögerung und 5 Minuten Zeitfenster:

| Was passiert | Ergebnis |
|---|---|
| Handy meldet „zuhause“, 2 Minuten später geht die Tür auf | Beim Öffnen **sofort unscharf**, kein Countdown |
| Handy meldet „zuhause“, erst 7 Minuten später geht die Tür auf | Zu lange her: normale Eingangsverzögerung, nach 30 s Alarm (wenn niemand unscharf schaltet) |
| Tür geht auf, 20 s später meldet das Handy „zuhause“ | Nach 20 s **unscharf** (noch in der Eingangsverzögerung) |
| Tür geht auf, das Handy meldet sich erst nach 45 s | Nach 30 s **Alarm** wie immer; das Handy beendet ihn nicht |
| Tür geht auf, kein Handy meldet sich (Einbrecher, oder du ohne Handy) | Nach 30 s **Alarm** wie immer |

Kurz: Das Handy darf sich bis zu 5 Minuten **vor** der Tür melden. Meldet es sich **nach** der
Tür, muss das innerhalb der Eingangsverzögerung passieren.

Genau genommen gilt:

- **Heimkommen** heißt: Die Person war vorher sicher weg und ist jetzt zuhause. Wer die ganze
  Zeit zuhause war, „kommt nicht heim“.
- Rückkehr und Tür zählen nur, solange das Profil **scharf** ist oder die
  **Eingangsverzögerung** läuft – nicht in der Ausgangsverzögerung.
- Als Tür zählen alle **Eingangstüren** (Melder mit der Rolle „Eingang“). Eine Tür, die sofort
  Alarm auslöst, ist kein Beleg.
- Ein laufender **Alarm** wird nie beendet.
- Nach dem Unscharfschalten verfallen beide Belege; sie werden nicht für später gesammelt.

**Welche Eingangsverzögerung brauche ich?** Kommt die Ortung erst nach dem Öffnen, muss die
Eingangsverzögerung so lange reichen. Die [Heimkehr-Beobachtung](beobachtung.md#empfehlung-für-unscharf-mit-türbeleg)
rechnet das je Person aus und nennt einen Wert.

> **Restrisiko:** Wer das Handy einer der Personen **und** Zugang zur Tür hat (z. B. Handy und
> Schlüssel gestohlen), schaltet damit unscharf. Für „Urlaub“ deshalb besser **Aus**.


### Gastmodus

Gäste, Babysitter oder Handwerker sind im Haus, haben aber keine Ortung – für Hauswacht sieht
das Haus leer aus. Damit die Automatik dann nicht scharf schaltet, gibt es den **Gastmodus**.

**Solange er an ist,** schaltet Hauswacht den Bereich **nicht automatisch** scharf: weder nach
Uhrzeit noch „wenn alle weg“ noch „immer scharf nach Neustart“. Die Erinnerung „niemand zuhause,
nicht scharf“ entfällt. **Von Hand** scharf schalten (Keypad, Karte, Tablet, Alexa) geht
weiterhin; „Bei Rückkehr“ funktioniert normal. Will die Automatik scharf schalten, kommt
die Nachricht „Gastmodus an – ‚Nacht‘ wurde nicht automatisch scharf geschaltet“.

**Einschalten:**

- **Alarm-Karte:** Knopf **👥 Gastmodus** → wie lange: schnell *bis ich ihn ausschalte*,
  *4 Stunden*, *bis morgen 10 Uhr* oder *3 Tage* – oder **frei**: unter „Oder bis:“ Datum und
  Uhrzeit wählen (vorgeschlagen ist morgen zur selben Stunde) und „Übernehmen“. Die Karte zeigt
  dann „Gastmodus an – bis …“ und den Knopf „Gastmodus beenden“. Jeder, der die Karte bedienen
  darf, kann ihn schalten – ohne PIN. *Ab 0.72:* Ist die Anlage gerade scharf, sagt die Karte
  dazu: Sie bleibt scharf, der Gastmodus gilt ab dem nächsten Unscharf. (Gesperrt wird das
  Schalten bewusst nicht – sonst würde z. B. ein Gastmodus aus dem Kalender abgelehnt, und die
  Automatik schaltete später scharf, während die Gäste da sind.)
- **Schalter** `switch.hauswacht_gastmodus`: an/aus für **alle** Bereiche, bis zum Ausschalten.
- **Aktion** `hauswacht.guest_mode` – auch mit Ende-Zeitpunkt und für einzelne Bereiche:

```yaml
action: hauswacht.guest_mode
target:
  entity_id: alarm_control_panel.hauswacht   # oder alarm_control_panel.hauswacht_alle
data:
  "on": true
  until: "2026-11-20 12:00:00"   # weglassen = bis zum Ausschalten
```

**Bereiche:** Standard ist **alle Bereiche**. Eine Alarm-Karte mit `bereich: einliegerwohnung`
schaltet den Gastmodus nur für diesen Bereich – so kann die Einliegerwohnung Gäste haben, während
das Haus normal automatisch scharf wird.

**Beispiel mit freier Zeit:** Die Schwiegereltern bleiben bis Sonntag 18 Uhr. 👥 Gastmodus → Oder
bis: *Sonntag, 18:00* → Übernehmen.

**Beispiel:** Freitagabend kommt die Babysitterin. Auf dem Tablet: 👥 Gastmodus → *bis morgen
10 Uhr*. Die Eltern fahren los – Hauswacht schaltet nicht „Abwesend“, um 23 Uhr auch nicht
„Nacht“. Samstag um 10 Uhr endet der Gastmodus von selbst, die Automatik gilt wieder.

Ein- und Ausschalten stehen im Logbuch (Ereignis `GuestMode`) und kommen als Nachricht über das
Ereignis „Automatik“.

## Scharf durch Schließen der Tür

Im Profil, aufklappbar unter **„Scharf durch Schließen der Tür“**:

| Einstellung | Bedeutung |
|---|---|
| Scharf, sobald die Ausgangstür geschlossen ist | an/aus (Standard aus) |
| Ausgangstüren | z. B. Haustür vorne und hinten |
| Beruhigungszeit | so lange muss die Tür nach dem Schließen zu bleiben (Standard 5 s, 1–60 s) |

Ablauf: scharf schalten → Ausgangsverzögerung läuft → Tür auf, raus, Tür zu → nach der
Beruhigungszeit ist die Anlage scharf, ohne die volle Ausgangsverzögerung abzuwarten. Geht die
Tür in der Beruhigungszeit wieder auf, beginnt sie neu.

- Ist die Option an, dürfen die **Ausgangstüren beim Scharfschalten offen** sein. Andere offene
  Melder werden wie gewohnt geprüft.
- Sind die Ausgangstüren am Ende der Ausgangsverzögerung noch offen, gilt die normale Prüfung des
  Profils.

## Bereiche

**Einstellungsseite → System → Bereiche.** Für Anlagen, deren Teile **unabhängig** scharf geschaltet
werden – z. B. Garage scharf, während im Haus jemand ist. Ohne weitere Bereiche ändert sich
nichts.

- Der **erste Bereich** (Standardname „Haus“) ist die Hauptanlage. Er lässt sich umbenennen,
  aber nicht löschen; seine Entitäts-IDs bleiben unverändert. Immer aktive Melder,
  Heimkehr-Beobachtung, Erinnerung „Alle weg“ und Sirenentest gehören zu ihm.
- **Jedes Alarmprofil gehört zu genau einem Bereich.** Die Bedienfeld-Knöpfe sind je Bereich
  frei: Haus und Garage dürfen beide einen Knopf „Abwesend“ haben.
- **Meldergruppen und Auslöseregeln** sind Bausteine für alle Bereiche. Ein Melder darf in
  mehreren Bereichen vorkommen; es lösen nur die Bereiche aus, die gerade scharf sind.
- Jeder weitere Bereich bekommt ein eigenes Gerät **„Hauswacht <Name>“** mit Bedienfeld
  (`alarm_control_panel.hauswacht_garage`), Profilauswahl und Knöpfen.
- **„Alle Bereiche“** (`alarm_control_panel.hauswacht_alle`): Ein Knopf schaltet jeden Bereich
  mit dem Profil, das dort diesem Knopf zugeordnet ist; Bereiche ohne ein solches Profil bleiben,
  wie sie sind. „Unscharf“ schaltet alle Bereiche unscharf (während eines Alarms: Alarm
  beenden). Scheitert ein Bereich (z. B. Fenster offen), werden die übrigen trotzdem geschaltet,
  und die Meldung nennt, was nicht ging. Angezeigt wird der wichtigste Zustand: Alarm >
  Eingangsverzögerung > Ausgangsverzögerung > alle unscharf > gemeinsamer scharfer Zustand;
  unterschiedlich scharf zeigt „Scharf (benutzerdefiniert)“, Details im Attribut `areas`.
- **Benutzer-Rechte** gelten wahlweise für alle Bereiche gleich oder je Bereich, siehe
  [Benutzer](benutzer.md#rechte).
- **Gemeinsam für alle Bereiche:** PIN-Sperre, Testmodus und Sirenen. Der Testmodus lässt sich
  nur umschalten, wenn alle Bereiche unscharf sind; eine Sirene, die zwei Bereiche gleichzeitig
  nutzen, bleibt an, bis beide ihren Alarm beendet haben.
- **Anwesenheit ist in allen Bereichen gleich** (*ab 0.66.0b4*): Signale je Person, Heim-WLANs,
  [Ankommen und Weggehen je Signal](#ankommen-und-weggehen-je-signal), „Weg nur mit Beleg“ und
  alle Eingangstüren gelten für jeden Bereich. Wer im Haus als weg gilt, gilt auch für „Scharf,
  wenn alle weg“ in der Garage als weg. Bis 0.66.0b3 sah ein weiterer Bereich nur die
  Personen-Entität, nicht die zusätzlichen Signale. Gemessen (Heimkehr-Beobachtung) wird nur im
  ersten Bereich.
- **Benachrichtigungen** tragen den Bereichsnamen im Titel, z. B. „Hauswacht: Alarm (Garage)“.
- Ein Bereich lässt sich nur löschen, wenn ihm kein Alarmprofil mehr gehört. Gerät und
  Entitäten verschwinden dann mit.
