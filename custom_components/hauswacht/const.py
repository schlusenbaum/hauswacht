"""Konstanten der Hauswacht-Integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "hauswacht"
NAME: Final = "Hauswacht"

STORAGE_VERSION: Final = 1
EVENT_HAUSWACHT: Final = "hauswacht_event"
# Feld "area" in hauswacht_event für Ereignisse der ganzen Anlage (kein einzelner Bereich)
EVENT_AREA_ALL: Final = "all"

# Optionen
OPT_PIN_SALT: Final = "pin_salt"
OPT_PIN_DIGEST: Final = "pin_digest"
OPT_CODE_ARM_REQUIRED: Final = "code_arm_required"
OPT_PROFILES: Final = "profiles"
OPT_ZONES: Final = "zones"
OPT_SENSOR_ROLES: Final = "sensor_roles"
OPT_STALE_AFTER_HOURS: Final = "stale_after_hours"
ROLE_AUTO: Final = "auto"
OPT_INFRASTRUCTURE: Final = "infrastructure"
OPT_SIRENS: Final = "sirens"
OPT_SIRENS_HARDWARE_ENABLED: Final = "sirens_hardware_enabled"
# Einstellungsseite in der Seitenleiste anzeigen (Standard: ja)
OPT_SETTINGS_PAGE: Final = "settings_page"
# Fest eingestellter Ton je Sirene: {entity_id: Ton}
OPT_SIREN_TONES: Final = "siren_tones"
# Experten: Sirenen, deren eingestellter Ton ein Brandton sein darf (nie Rauchmelder)
OPT_SIREN_FIRE_TONE_OK: Final = "siren_fire_tone_ok"
# Experten: Schalter (switch.…) direkt als Sirene zulassen
OPT_SIRENS_ALLOW_SWITCH: Final = "sirens_allow_switch"
OPT_NOTIFY_SYSTEM: Final = "notify_system"
OPT_NOTIFY_IN_TEST_MODE: Final = "notify_in_test_mode"
OPT_PUSH_DISARM: Final = "push_disarm"
OPT_DURESS_NOTIFY: Final = "duress_notify"
OPT_USERS: Final = "users"
OPT_AREAS: Final = "areas"
OPT_SPEECH: Final = "speech"
OPT_SENSOR_TYPES: Final = "sensor_types"
OPT_SIREN_TEST: Final = "siren_test"
OPT_CONTROLS: Final = "controls"
OPT_CARD_LEARN_MINUTES: Final = "card_learn_minutes"
OPT_HOMECOMING_SIGNALS: Final = "homecoming_signals"
OPT_HOMECOMING_SSIDS: Final = "homecoming_ssids"
# Alarm und Bedrohung durchbrechen "Nicht stören" (kritische Hinweise)
OPT_CRITICAL_ALERTS: Final = "critical_alerts"
OPT_EVENTS: Final = "events"
OPT_REMINDER_PERSONS: Final = "reminder_persons"
OPT_REMINDER_PROFILE: Final = "reminder_profile"
OPT_REMINDER_DELAY: Final = "reminder_delay"
PUSH_ARM_FORCE_PREFIX: Final = "HAUSWACHT_ARM_FORCE_"
PUSH_ARM_RETRY_PREFIX: Final = "HAUSWACHT_ARM_RETRY_"
PUSH_ARM_NOW_PREFIX: Final = "HAUSWACHT_ARM_NOW_"
PUSH_ARM_TAG: Final = "hauswacht_arm"
# Scharf/unscharf und Hinweis beim Scharfschalten: eine Nachricht je Bereich, die sich ersetzt
PUSH_STATE_TAG: Final = "hauswacht_state"
# Falsche PIN-Eingaben: nur die letzte Warnung bleibt auf dem Handy stehen
PUSH_CODE_TAG: Final = "hauswacht_code"
# Ausgefallener Melder: eine Nachricht je Melder (Tag + Entität), weg, sobald er wieder da ist
PUSH_LOST_TAG: Final = "hauswacht_lost"
# Durchgang (ADR 0013): "rausgehen" und die Warnung "noch offen" ersetzen einander
PUSH_PASSAGE_TAG: Final = "hauswacht_passage"
# Dashboard-Knöpfe trotz PIN erlauben (PIN schützt dann nur Bedienfeld und Sprachassistenten)
OPT_BUTTONS_WITHOUT_PIN: Final = "buttons_without_pin"
MASTER_USER_ID: Final = "master"
ISSUE_PIN_COVERAGE: Final = "users_without_pin"
# Code-Entität der Keypads (Zigbee2MQTT) speichert PINs im Verlauf: Abschalten anbieten
ISSUE_CODE_ENTITIES: Final = "code_entities"
# Gleicher Hinweis, aber es gibt einen Master-PIN: sie schalten mit ihm statt mit eigenem PIN
ISSUE_PIN_MASTER_ONLY: Final = "users_master_pin_only"
MASTER_USER_NAME: Final = "Master-PIN"
# "Alarm beenden" (Sirene aus, bleibt scharf) auch bei eingestelltem PIN ohne PIN erlauben
OPT_END_ALARM_WITHOUT_PIN: Final = "end_alarm_without_pin"
# Alarmkarte: Home-Assistant-Konten ohne Hauswacht-Benutzer müssen dort einen PIN eingeben
OPT_CARD_PIN_UNLINKED: Final = "card_pin_unlinked"
OPT_HOMECOMING_OBSERVE: Final = "homecoming_observe"
OPT_HOMECOMING_PERSONS: Final = "homecoming_persons"

# Aktions-Knopf in der Push-Benachrichtigung (Home-Assistant-App)
PUSH_ACTION_EVENT: Final = "mobile_app_notification_action"
PUSH_ACTION_PREFIX: Final = "HAUSWACHT_DISARM_"
# Push-Knopf "Reinlassen" in der Eingangs-Nachricht (Durchgang, ADR 0013)
PUSH_PASSAGE_PREFIX: Final = "HAUSWACHT_PASSAGE_"
# Durchgang sofort beenden (0.72) – beginnt mit PUSH_PASSAGE_PREFIX, darum zuerst prüfen
PUSH_PASSAGE_END_PREFIX: Final = "HAUSWACHT_PASSAGE_END_"
# Ausgangserkennung (ADR 0014): „Alarm jetzt“ und „Durchlassen“ in der Nachricht zur Wartezeit
PUSH_EXIT_ALARM_PREFIX: Final = "HAUSWACHT_EXIT_ALARM_"
PUSH_EXIT_LET_PREFIX: Final = "HAUSWACHT_EXIT_LET_"
PUSH_TAG: Final = "hauswacht"

NOTIFICATION_RESTART: Final = "hauswacht_restart"
NOTIFICATION_ALARM: Final = "hauswacht_alarm"
NOTIFICATION_FAULT: Final = "hauswacht_fault"
NOTIFICATION_ARM_HINT: Final = "hauswacht_arm_hint"
