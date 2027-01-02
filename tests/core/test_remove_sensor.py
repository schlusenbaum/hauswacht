"""0.75.2 (#207/#209): Melder auf Knopfdruck ganz aus Hauswacht nehmen.

Idee und erste Fassung: thoosho (PR #208).
"""

from __future__ import annotations

from typing import Any

from custom_components.hauswacht.core.changes.sensors import remove_sensor, stored_sensor_ids

FROST = "binary_sensor.frost"
DOOR = "binary_sensor.tuer"
OPTIONS: dict[str, Any] = {
    "zones": {
        "keller": {"name": "Keller", "entities": [FROST, DOOR], "label": None},
        "flur": {"name": "Flur", "entities": [], "label": "lbl_flur"},
    },
    "always_active": {"zones": [], "sensors": [FROST]},
    "sensor_types": {FROST: "technical", DOOR: "door"},
    "stale_overrides": {FROST: 0},
    "profiles": {
        "nacht": {
            "name": "Nacht",
            "zones": ["keller"],
            "excluded": [FROST],
            "arm_on_close": {"enabled": True, "doors": [DOOR, FROST]},
        }
    },
}


def test_removes_everywhere_but_keeps_the_rest() -> None:
    assert FROST in stored_sensor_ids(OPTIONS)
    change = remove_sensor(OPTIONS, FROST, labels={})
    assert change.options is not None
    new = change.options
    assert new["zones"]["keller"]["entities"] == [DOOR]
    assert new["always_active"]["sensors"] == []
    assert new["sensor_types"] == {DOOR: "door"}
    assert new["stale_overrides"] == {}
    assert new["profiles"]["nacht"]["excluded"] == []
    assert new["profiles"]["nacht"]["arm_on_close"]["doors"] == [DOOR]
    assert FROST not in stored_sensor_ids(new)
    assert OPTIONS["zones"]["keller"]["entities"] == [FROST, DOOR]  # Original unverändert


def test_refused_when_used_in_rule_or_label() -> None:
    rules = {"r": {"name": "Regel A", "steps": [{"sensors": [FROST]}, {"sensors": [DOOR]}]}}
    change = remove_sensor({**OPTIONS, "rules": rules}, FROST, labels={})
    assert change.errors == {"base": "sensor_in_rule"}
    assert change.details["rules"] == ["Regel A"]
    labelled = remove_sensor(
        OPTIONS, "binary_sensor.flur", labels={"lbl_flur": frozenset({"binary_sensor.flur"})}
    )
    assert labelled.errors == {"base": "sensor_via_label"}
    assert labelled.details["group"] == "Flur"
