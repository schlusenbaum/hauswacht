# ADR 0003: Globale Brandsperre, auch bei unklarem Zustand

- Status: angenommen
- Datum: 2026-11-06

## Kontext

Die Sirenen sind zugleich Rauchmelder. Es ist nicht dokumentiert, ob ein Stoppbefehl über
Zigbee einen autonom ausgelösten Brandalarm stumm schaltet. Die Geräte melden ihren
Sirenenzustand nur angenommen (`assumed_state`).

## Entscheidung

Sobald **irgendein Melder** aktiv Brand meldet (Rauch oder Testknopf) oder der
Brand-Indikator **einer registrierten Sirene** nicht verfügbar bzw. unklar ist, gilt eine
globale Brandsperre:

- keine Einbruch-Aktivierung an irgendeinem Gerät,
- kein einziger Ausschaltbefehl an irgendeinem Gerät.

Ein Melder ohne registrierte Sirene löst die Sperre nur mit einer **aktiven Brandmeldung** aus.
Seine bloße Unverfügbarkeit sperrt die Einbruchsirenen nicht dauerhaft. Bei einer registrierten
Sirene zählt dagegen bereits ein unklarer Brand-Indikator als Brandverdacht.

Einbruchsirenen laufen bevorzugt über die mitgegebene Dauer aus, sodass ein Stoppbefehl im
Normalfall nicht nötig ist. Die gerätseitige Höchstdauer wird nie verändert.

## Begründung

Ein fälschlich nicht gestoppter Einbruchton ist ärgerlich; ein fälschlich gestoppter
Brandalarm ist lebensgefährlich. Bei Unklarheit gilt deshalb die strengste Annahme.

## Folgen

- Bei einem unklaren Brand-Indikator einer registrierten Sirene kann ein laufender Einbruchton
  nicht per Unscharfschaltung beendet werden; er endet spätestens nach der gerätseitigen
  Höchstdauer.
- Die Unverfügbarkeit eines Melders ohne registrierte Sirene löst allein keine globale
  Brandsperre aus.
- Die Oberfläche muss den Grund („Brandsperre aktiv“) klar anzeigen.
