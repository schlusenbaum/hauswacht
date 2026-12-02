"""Sichern und wiederherstellen (ADR 0024) – reine Logik."""

from __future__ import annotations

import json
from typing import Any

import pytest

from custom_components.hauswacht.core.backup import (
    ADD,
    REPLACE,
    BackupError,
    Reference,
    Selection,
    apply_mapping,
    build_backup,
    chosen_content,
    decrypt,
    inspect,
    merge,
    references,
    section_of,
    split_secrets,
    suggest,
)

ANNA = "person.anna"


def _options() -> dict[str, Any]:
    return {
        "zones": {"eg": {"name": "Erdgeschoss", "entities": ["binary_sensor.haustuer"]}},
        "sensor_types": {"binary_sensor.haustuer": "door"},
        "profiles": {
            "away": {"name": "Abwesend", "zones": ["eg"], "rules": ["keller"]},
            "night": {"name": "Nacht", "zones": ["eg"], "auto_arm_time": "22:00"},
        },
        "rules": {"keller": {"name": "Keller", "steps": [{"any": [{"group": "eg"}]}]}},
        "users": {
            "anna": {"name": "Anna", "pin_salt": "s1", "pin_digest": "d1", "tags": ["04AB"]},
            "ben": {"name": "Ben", "can_arm": True},
        },
        "pin_salt": "ms",
        "pin_digest": "md",
        "action_codes": {"licht": {"name": "Licht", "code": "7777", "key": "home"}},
        "notify_system": ["notify.mobile_app_anna"],
        "presence_default_way": "ha",
        "homecoming_persons": [ANNA],
        "sirens": ["siren.flur"],
        "sirens_hardware_enabled": True,
        "restart_behavior": "disarmed",
        "something_new": 1,
    }


def _backup(password: str | None = None, sections: tuple[str, ...] | None = None) -> dict[str, Any]:
    from custom_components.hauswacht.core.backup import SECTIONS  # noqa: PLC0415

    return build_backup(
        _options(),
        sections=sections or SECTIONS,
        version="0.68.0b2",
        created="2026-12-02T10:00:00+00:00",
        instance="abc123",
        language="de",
        password=password,
    )


def test_sections_by_key() -> None:
    assert section_of("zones") == "sensors"
    assert section_of("presence_trigger") == "presence"
    assert section_of("away_proof_window") == "presence"
    assert section_of("reminder_delay") == "notifications"
    assert section_of("something_new") == "system"


def test_export_has_no_secrets_without_password() -> None:
    backup = _backup()
    text = json.dumps(backup)
    for secret in ("s1", "d1", "04AB", "7777", '"ms"', '"md"'):
        assert secret not in text
    assert "secrets" not in backup
    # Freigabe der echten Sirenen kommt nie in die Datei
    assert "sirens_hardware_enabled" not in text
    assert backup["sections"]["users"]["users"]["anna"] == {"name": "Anna"}
    assert backup["sections"]["system"] == {"restart_behavior": "disarmed", "something_new": 1}


def test_secrets_encrypted_and_decryptable() -> None:
    backup = _backup(password="geheim123")
    text = json.dumps(backup)
    assert "7777" not in text
    assert "04AB" not in text
    secrets = decrypt(backup["secrets"], "geheim123")
    assert secrets["users"]["anna"]["tags"] == ["04AB"]
    assert secrets["action_codes"] == {"licht": "7777"}
    with pytest.raises(BackupError, match="wrong_password"):
        decrypt(backup["secrets"], "falsch")


def test_inspect() -> None:
    info = inspect(_backup(), instance="abc123")
    assert info.same_system
    assert info.profiles == (("away", "Abwesend"), ("night", "Nacht"))
    assert "users" in info.sections
    assert not inspect(_backup(), instance="other").same_system
    for bad, code in (
        ({}, "not_a_backup"),
        ({"format": "hauswacht-backup", "format_version": 2, "sections": {}}, "too_new"),
        ({"format": "hauswacht-backup", "format_version": "1", "sections": {}}, "not_a_backup"),
    ):
        with pytest.raises(BackupError, match=code):
            inspect(bad, instance="x")


def test_references_and_mapping() -> None:
    data = {"zones": {"eg": {"entities": ["binary_sensor.a", "binary_sensor.b"]}},
            "sensor_types": {"binary_sensor.a": "door"}, "notify": ["notify.x"],
            "controls": {"k": {"device": "f00d", "icon": "mdi:home"}},
            "users": {"u": {"ha_user": "u123"}}}  # fmt: skip
    refs = references(data)
    assert Reference("entity", "binary_sensor.a") in refs
    assert Reference("notify", "notify.x") in refs
    assert Reference("device", "f00d") in refs
    assert Reference("user", "u123") in refs
    assert not any(r.value == "mdi:home" for r in refs)
    mapped = apply_mapping(data, {"binary_sensor.a": "binary_sensor.c", "binary_sensor.b": None})
    assert mapped["zones"]["eg"]["entities"] == ["binary_sensor.c"]
    assert mapped["sensor_types"] == {"binary_sensor.c": "door"}
    mapped = apply_mapping(data, {"binary_sensor.a": None, "u123": None})
    assert mapped["sensor_types"] == {}
    assert mapped["users"]["u"]["ha_user"] is None


def test_merge_replace_keeps_pins_of_same_users() -> None:
    current = _options()
    backup = _backup()
    backup["sections"]["users"]["users"]["carla"] = {"name": "Carla"}
    content = chosen_content(backup, Selection({"users": REPLACE}))
    merged = merge(current, content, Selection({"users": REPLACE})).options
    assert merged["users"]["anna"]["pin_digest"] == "d1"  # bleibt
    assert merged["users"]["anna"]["tags"] == ["04AB"]
    assert merged["users"]["carla"] == {"name": "Carla"}
    assert merged["pin_digest"] == "md"


def test_merge_with_secrets_from_file() -> None:
    backup = _backup(password="pw")
    secrets = decrypt(backup["secrets"], "pw")
    current: dict[str, Any] = {"users": {}, "action_codes": {}}
    selection = Selection({"users": REPLACE, "controls": REPLACE})
    merged = merge(current, chosen_content(backup, selection), selection, secrets=secrets).options
    assert merged["users"]["anna"]["pin_digest"] == "d1"
    assert merged["action_codes"]["licht"]["code"] == "7777"


def test_merge_never_enables_real_sirens() -> None:
    current = {"sirens_hardware_enabled": False}
    backup = _backup()
    backup["sections"]["sirens"]["sirens_hardware_enabled"] = True  # von Hand eingefügt
    selection = Selection({"sirens": REPLACE})
    merged = merge(current, chosen_content(backup, selection), selection).options
    assert merged["sirens_hardware_enabled"] is False
    assert merged["sirens"] == ["siren.flur"]


def test_merge_add_profiles_groups_rules_with_new_ids() -> None:
    current = _options()
    selection = Selection({"sensors": ADD, "rules": ADD, "profiles": ADD}, frozenset({"away"}))
    backup = _backup()
    result = merge(current, chosen_content(backup, selection), selection)
    new = result.options
    assert result.added == {"zones": ["erdgeschoss_importiert"], "rules": ["keller_importiert"],
                            "profiles": ["abwesend_importiert"]}  # fmt: skip
    added = new["profiles"]["abwesend_importiert"]
    assert added["name"] == "Abwesend (importiert)"
    assert added["zones"] == ["erdgeschoss_importiert"]
    assert added["rules"] == ["keller_importiert"]
    assert new["rules"]["keller_importiert"]["steps"][0]["any"][0]["group"] == (
        "erdgeschoss_importiert"
    )
    assert "night" in new["profiles"]  # Bestehendes bleibt
    assert new["profiles"]["away"]["name"] == "Abwesend"


def test_merge_replace_profiles_only_chosen_and_drops_dead_links() -> None:
    current = {"profiles": {"other": {"name": "Andere"}}, "zones": {}, "rules": {}}
    selection = Selection({"profiles": REPLACE}, frozenset({"away"}))
    result = merge(current, chosen_content(_backup(), selection), selection)
    assert set(result.options["profiles"]) == {"other", "away"}
    assert result.options["profiles"]["away"]["zones"] == []
    assert ("missing_group", {"profile": "Abwesend", "count": "1"}) in result.notes
    assert ("missing_rule", {"profile": "Abwesend", "count": "1"}) in result.notes


def test_split_secrets_does_not_touch_input() -> None:
    options = _options()
    clean, secrets = split_secrets(options)
    assert options["users"]["anna"]["pin_digest"] == "d1"
    assert "pin_digest" not in clean["users"]["anna"]
    assert secrets["top"] == {"pin_salt": "ms", "pin_digest": "md"}


def test_suggest() -> None:
    names = {"binary_sensor.haustuer_kontakt": "Haustür"}.get
    pool = ["binary_sensor.haustuer_kontakt", "binary_sensor.keller", "sensor.haustuer"]
    assert suggest("binary_sensor.haustuer", pool, lambda e: names(e) or e) == (
        "binary_sensor.haustuer_kontakt"
    )
    assert suggest("light.x", pool, lambda e: e) is None
