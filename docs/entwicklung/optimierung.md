# Code-Optimierung – Plan

Stand: 2026-12-04, Version 0.73.0. Ziel: **gleiches Verhalten, besserer Code** – weniger
Doppeltes, kleinere Dateien, überall dieselben Bausteine.

## Vorgehen

- Je Thema ein eigener, kurzer Branch `optimierung/<thema>`, ein PR, Merge nach `main`.
  Neue Funktionen laufen normal daneben (kurze Branches, kleine Schritte, wenige Konflikte).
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
| 6 | Große Frontend-Dateien | Panel, System, Profil je Reiter bzw. Art aufteilen (nach 2) | offen |
| 7 | Test-Helfer | `_ws`, `_later`, `_person` u. a. aus den Integrationstests bündeln | offen |
| 8 | Altlasten | Umrechnungen alter Einstellungen (bis 0.60/0.66, `homecoming_observe`) – nur nach Absprache, der Import alter Sicherungen braucht manches noch | Absprache |
