# ADR 0027: Ortung auffrischen, wenn eine Eingangstür aufgeht

- Status: umgesetzt (0.71.0)
- Datum: 2026-12-03

## Ausgangslage

Beim Türbeleg und bei „Reinlassen“ entscheidet, wann das Handy „zuhause“ meldet. Manche Handys
brauchen dafür nach dem Öffnen der Tür über 100 s – dann gibt es Alarm, oder die
Eingangsverzögerung muss für alle (auch Einbrecher) lang sein. Beim Gehen gilt dasselbe für „weg“.

## Entscheidung

- Neue Einstellung `presence_refresh_on_door` (System → Anwesenheit → Allgemein, Standard aus).
- Geht eine Eingangstür auf (echt oder im Testmodus simuliert), frischt Hauswacht die Signale
  aller beobachteten Personen auf (Personen der Automatik und von „Bei Rückkehr“):
  - Geräte der Person, Auslöser von „Home Assistant entscheidet“ und Zusatzsignale – nur
    `device_tracker`, `binary_sensor`, `sensor`;
  - Entitäten der Companion-App (`mobile_app`): stille Nachricht `request_location_update` an den
    Handy-Dienst `notify.mobile_app_<gerät>`; nicht Apple zusätzlich `command_update_sensors`;
  - alle anderen: einmal aktualisieren (wie die Aktion „Entität aktualisieren“, über
    `async_update_entity` – liest nur, schaltet nichts; kein neuer Dienstaufruf).
- Je Person höchstens einmal pro Minute. Nichts wird gespeichert. Fehler werden nur protokolliert.
- Die Entscheidung ist rein (`core/presence_refresh.py`), das Ausführen in `presence_refresh.py`.

## Folgen

- „Zuhause“/„weg“ kommt schneller; oft reicht eine kürzere Eingangsverzögerung.
- iOS bremst solche Anfragen – dort hilft es weniger.
- Beim Öffnen der Tür gehen stille Nachrichten an die Handys; das kostet etwas Akku.
