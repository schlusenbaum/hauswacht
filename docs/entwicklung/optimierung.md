# Code-Optimierung – Plan

Stand: 2026-12-04, Version 0.73.0. Ziel: **gleiches Verhalten, besserer Code** – weniger
Doppeltes, kleinere Dateien, überall dieselben Bausteine.

## Vorgehen

- Alles nach dem letzten Release läuft im Entwicklungs-Branch der nächsten Version, derzeit
  `entwicklung/0.74` (ab 0.73.1, `f780816`). `main` bleibt auf dem Stand des letzten Releases.
- Je Thema ein eigener, kurzer Branch `optimierung/<thema>` (bzw. `fix/…`, `feature/…`), ein PR,
  Merge nach `entwicklung/0.74` – nicht nach `main`.
- Vor dem Release wird der Entwicklungsstand auf der echten Anlage getestet (Dateien einspielen,
  Neustart). Erst danach geht `entwicklung/0.74` gesammelt nach `main`, und das Release entsteht.
- Verhalten bleibt gleich. Alle Tests vorher und nachher grün; fehlen Tests für eine Stelle,
  kommen sie **vor** dem Umbau.
- Im CHANGELOG als „Intern“ nur, wenn ohnehin eine Version ansteht.

## Bestandsaufnahme

Rund 35 000 Zeilen Python, 13 200 Zeilen Frontend-JavaScript. Größte Dateien:
`runtime.py` (3 925), `hauswacht-panel.js` (2 181), `hauswacht-panel-system.js` (1 714),
`hauswacht-panel-profile.js` (1 478), `core/advisor.py` (1 453), `controls.py` (1 284).

## Themen (Reihenfolge)

| # | Thema | Was | Stand |
|---|---|---|---|
| 1 | Python-Hilfsfunktionen | `_main()` 5× (+9 Umwege über `settings_ws`) → `lookup.main_runtime`; `_signals()` 3× (+1) → `core.presence_rules.person_signals`/`all_signals`. (`_entities()` sind vier verschiedene Funktionen mit gleichem Namen – bleiben.) | erledigt |
| 2 | Frontend-Grundbausteine | Escape-Funktion unter 5 Namen (`esc`, `pe`, `se`, `ce`, `escHtml`), `_t()` in 14 Dateien, `_err()` in 7, Seitenblatt-Gerüst (Speichern/Abbrechen/Löschen/Revision) 7×, CSS je Datei → gemeinsame Datei `hauswacht-shared.js` | erledigt: 2a Escape-Funktion erledigt (6 Dateien); 2b Texte `tr()` erledigt (9 Dateien – Karten, Sicherung und Ziele behalten ihren eigenen Rückfall); 2c Fehleranzeige `errBox()` erledigt (7 Dateien) und Escape-Funktion in 5 weiteren Dateien; 2d Seitenblatt-CSS `SHEET_STYLE` (9 Dateien, statt globaler Variable) und Knopfleiste `saveBar()` (7 Dateien) erledigt |
| 3 | Entity-Picker | 4 eigene Auswahl-Lösungen → ein Bauteil: Suche (Name oder ID), Entitäts-ID unter dem Namen, Eintragen von Hand, „gibt es gerade nicht“ – überall gleich | erledigt: `picker()` in Profil, Anwesenheit, Bedienteilen, Regeln, Alarmgeber; Melder-Editor behält seine Liste mit Zusatzangaben |
| 4 | `core/advisor.py` | Texte und Prüfungen trennen, Prüfungen nach Thema | erledigt: Paket `core/advisor/` – texts, base, profile_checks, presence, system, fixes; Importpfad unverändert |
| 5 | `runtime.py` | in Teile verschieben: Durchgang, Bedienung, Neustart, Regeln, Stellung, Simulation … | erledigt: Mixins in `runtime_*.py` (profile_settings, restart, controls, passage, guest, position, rules, simulation, notify, alarm) und `runtime_common.py`; `runtime.py` 3 975 → 1 189 Zeilen |
| 6 | Große Frontend-Dateien | Panel, System, Profil je Reiter bzw. Art aufteilen (nach 2) | erledigt: 6a Texte von Panel, System und Profil in eigene Dateien (`*-texts.js`) – Panel 2 192 → 1 567, System 1 655 → 1 004, Profil 1 358 → 819 Zeilen. Weiter je Reiter aufteilen lohnt bei dieser Größe nicht (Klassen über mehrere Dateien, Ladereihenfolge) |
| 7 | Test-Helfer | `_ws`, `_later`, `_person` u. a. aus den Integrationstests bündeln | erledigt: `later`, `panel_state`, `ws_call` in `conftest.py` (vorher 5×, 4× und 2× gleich kopiert); `_setup`/`_options` sind je Datei verschieden und bleiben |
| 8 | Altlasten | Umrechnungen alter Einstellungen (bis 0.60/0.66, `homecoming_observe`) | zurückgestellt: nicht in 0.74, später als eigenes kleines Release (siehe unten) |

## Altlasten (Punkt 8) – zurückgestellt

Entschieden am 2026-12-04: nicht in 0.74. Der Gewinn ist klein (grob 60–100 Zeilen), die
Umstellung läuft aber bei jeder Installation über die gespeicherten Einstellungen und berührt PIN
und „Bei Rückkehr“. 0.74 ist schon ein großer Umbau; Fehler sind leichter zu finden, wenn sich nur
der Aufbau ändert. Später als eigenes, kleines Release, gezielt auf der Anlage getestet.

Grundlage: unterstützt wird die Aktualisierung ab 0.60. Sicherungen gibt es erst seit 0.68 –
das Einspielen muss nichts Älteres kennen.

1. Neue Umstellung 5.3: „Heimkehr beobachten“ (`homecoming_observe`) wird zu „Messwerte sammeln“
   (`measure_enabled`); die alten Rückkehr-Schlüssel und die alte Einzel-PIN (`pin`) kommen aus den
   Einstellungen. Bisher wird `homecoming_observe` nie umgestellt, nur im Betrieb ersatzweise
   gelesen.
2. Danach entfallen die Ersatzabfragen: `homecoming_observe` in `core/homecoming.py`,
   `core/areas.py`, `advisor_ws.py`, `core/changes/system.py` (auch der Speicherweg des alten
   Dialogs); `legacy_return` beim Lesen (bleibt nur für die Umstellung); alte Einzel-PIN in
   `core/users.py`.
3. **Bleibt:** Überschreiben der alten Datei mit Koordinaten in `presence_proof.py` (bis 0.66) –
   Datenschutz: wer von einer alten Version direkt aktualisiert, hätte sonst noch Koordinaten auf
   der Platte.
4. **Bleibt:** „Weggehen erst seit 0.60 gemessen“ in `homecoming_observer.py` – drei harmlose
   Zeilen, schützen alte Messdaten.
5. **Bleiben immer:** die Umstellungen Version 1 → 5.2 in `async_migrate_entry` (klein,
   HA-Standard, laufen nur einmal).
