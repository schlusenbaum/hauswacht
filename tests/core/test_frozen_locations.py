"""Ortung, die sich nie bewegt (0.64.0b5) – seit 0.67 mit Prüfwert statt Koordinaten."""

from __future__ import annotations

from custom_components.hauswacht.core.away_proof import (
    FROZEN_AFTER,
    FrozenLocations,
    location_digest,
)

GPS = "device_tracker.ben_handy"


def test_same_position_freezes_after_a_day() -> None:
    frozen = FrozenLocations()
    assert frozen.see(GPS, 51.9243091, 8.8408192, 0) is True
    assert frozen.see(GPS, 51.9243091, 8.8408192, 3600) is False  # nichts Neues
    assert frozen.frozen_for(GPS, FROZEN_AFTER - 1) is None
    assert frozen.frozen_for(GPS, FROZEN_AFTER + 10) == FROZEN_AFTER + 10


def test_movement_unfreezes() -> None:
    frozen = FrozenLocations()
    frozen.see(GPS, 51.9243091, 8.8408192, 0)
    assert frozen.see(GPS, 51.924318, 8.8408192, FROZEN_AFTER) is True
    assert frozen.frozen_for(GPS, FROZEN_AFTER + 10) is None


def test_no_coordinates_are_stored() -> None:
    frozen = FrozenLocations(salt="abc")
    frozen.see(GPS, 51.9243091, 8.8408192, 0)
    dumped = frozen.dump()
    assert dumped == {GPS: [location_digest(51.9243091, 8.8408192, "abc"), 0]}
    text = repr(dumped)
    assert "51.92" not in text
    assert "8.84" not in text
    assert len(dumped[GPS][0]) == 8


def test_old_file_with_coordinates_is_converted() -> None:
    frozen = FrozenLocations(salt="abc")
    assert frozen.load({GPS: [51.9243091, 8.8408192, 100.0]}) is True
    assert frozen.seen[GPS] == (location_digest(51.9243091, 8.8408192, "abc"), 100.0)
    # Eine eingefrorene Ortung bleibt nach der Umwandlung eingefroren
    assert frozen.see(GPS, 51.9243091, 8.8408192, FROZEN_AFTER + 200) is False
    assert frozen.frozen_for(GPS, FROZEN_AFTER + 200) == FROZEN_AFTER + 100


def test_new_format_loads_without_conversion() -> None:
    frozen = FrozenLocations(salt="abc")
    assert frozen.load({GPS: ["1234abcd", 5.0]}) is False
    assert frozen.seen[GPS] == ("1234abcd", 5.0)


def test_digest_depends_on_salt() -> None:
    assert location_digest(1.0, 2.0, "a") != location_digest(1.0, 2.0, "b")
