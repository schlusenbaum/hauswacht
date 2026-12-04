# ADR 0028: Annäherung zählt nur in der Nähe

- Status: umgesetzt (0.73.0)
- Datum: 2026-12-04
- Ergänzt: ADR 0015 (Annäherung verlängert die Eingangsverzögerung)

## Ausgangslage

Seit 0.61 verlängert eine Annäherung („nähert sich“, Integration „Nähe“ oder Places) die
Eingangsverzögerung. Die Richtung allein sagt aber nichts über die Entfernung:

- Wer 500 km weg ist und 10 km Richtung Heimat fährt, „nähert sich“.
- Bei der Arbeit springt der Richtungssensor durch GPS-Zittern ständig zwischen „nähert sich“,
  „entfernt sich“ und „steht“ (bei einem Tester etwa alle paar Minuten).

Die längere Eingangsverzögerung gilt für jeden, der die Tür öffnet – auch für einen Einbrecher.
Im Test lief so um 10:16 eine Türöffnung mit 130 s statt 50 s, obwohl die Person 15 km weg bei
der Arbeit saß.

## Entscheidung

- Je Profil unter „Bei Rückkehr“: **Höchstentfernung** `return.approach_max` in Metern
  (0–50 000, Standard 2 000; 0 = Annäherung zählt nie). Eingabe in km mit 0,1-Schritten.
- Eine Annäherung zählt nur, wenn die Person **beim Öffnen der Tür** höchstens so weit weg ist
  (nicht beim „nähert sich“ – sonst verpasst, wer erst weit weg „nähert sich“ meldet und dann
  ohne neue Meldung näher kommt).
- Ein eigener Sensor (`presence_distance`, je Person, von Hand) gilt **allein** – liefert er
  nichts, ist die Entfernung unbekannt (kein stiller Rückgriff). Sonst in dieser Reihenfolge:
  Entfernungs-Sensor der Integration „Nähe“ (gleiche `unique_id` wie der Richtungssensor, Endung
  `_dist_to_zone` statt `_dir_of_travel`) → Koordinaten der Person (Haversine zur Zone „Zuhause“)
  → Mitte der Zone, in der die Person ist. Einheiten m, km, mi, ft, yd.
- **Ohne Entfernung zählt eine Annäherung nie.** Das Profil bietet sie dann nicht an.
- Kein „unbegrenzt“: Es öffnete die Lücke wieder. Wer kein GPS hat, trägt einen eigenen
  Entfernungs-Sensor ein (z. B. Vorlage 0 km / 99 km nach einem Auto-Signal).
- Check-up:
  - Warnung, wenn der Richtungssensor einer Person in 24 h mindestens 10× „nähert sich“ meldet,
    während sie weiter weg ist als die Höchstentfernung (Tipp: Toleranz in „Nähe“ erhöhen).
  - Tipp, wenn eine Person in einem Profil mit Annäherung eine Richtung, aber keine Entfernung hat.
  - „Eingangsverzögerung reicht nicht für den Türbeleg“ (0.70.2) schlägt die Annäherung nur noch
    vor, wenn die Person Richtung **und** Entfernung hat.
- Die Vorschau (Szenarien) nimmt an, dass die Person gerade heimkommt (Entfernung 0).
- Datenschutz: Entfernung und Koordinaten werden nur live gerechnet, nichts gespeichert.

## Folgen

- Bestehende Profile bekommen automatisch 2 km. Wer bisher aus der Ferne eine Verlängerung bekam,
  bekommt sie nicht mehr – gewollt.
- Personen ohne Ortung und ohne Entfernungs-Sensor verlieren die Annäherung, bis ein Sensor
  eingetragen ist.
