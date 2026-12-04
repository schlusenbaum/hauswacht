"""Annäherung nur in der Nähe (ADR 0028)."""

from __future__ import annotations

import pytest

from custom_components.hauswacht.core.advisor import TIP, WARNING, Facts, advise
from custom_components.hauswacht.core.approach import (
    NOISE_LIMIT,
    first,
    haversine,
    noisy,
    to_meters,
    within,
)
from custom_components.hauswacht.core.returning import parse_return

ANNA = "person.anna"


def test_within() -> None:
    assert within(1999.0, 2000)
    assert within(2000.0, 2000)
    assert not within(2001.0, 2000)
    assert not within(None, 2000)
    assert not within(0.0, 0)  # 0 km: Annäherung zählt nie


@pytest.mark.parametrize(
    ("value", "unit", "meters"),
    [("1.5", "km", 1500.0), ("800", "m", 800.0), ("1", "mi", 1609.344), ("2,5", "km", 2500.0)],
)
def test_to_meters(value: str, unit: str, meters: float) -> None:
    assert to_meters(value, unit) == pytest.approx(meters)


def test_to_meters_rejects_garbage() -> None:
    assert to_meters("unknown", "km") is None
    assert to_meters("-3", "km") is None
    assert to_meters("5", "parsec") is None
    assert to_meters(True, "m") is None
    assert to_meters("12", None) == 12.0


def test_haversine_roughly() -> None:
    # ein Breitengrad sind rund 111 km
    assert haversine(50.0, 8.0, 51.0, 8.0) == pytest.approx(111_195, rel=0.01)
    assert haversine(50.0, 8.0, 50.0, 8.0) == 0.0


def test_first_known() -> None:
    assert first([None, 250.0, 10.0]) == 250.0
    assert first([None, None]) is None


def test_noisy() -> None:
    now = 100_000.0
    assert noisy([now - i * 60 for i in range(NOISE_LIMIT)], now)
    assert not noisy([now - i * 60 for i in range(NOISE_LIMIT - 1)], now)
    assert not noisy([now - 2 * 86400] * NOISE_LIMIT, now)  # zu alt


def test_return_approach_max_default_and_limits() -> None:
    def back(raw: dict[str, object]) -> int:
        options = {"profiles": {"away": {"return": {"mode": "door", **raw}}}}
        return parse_return(options, "away").approach_max

    assert back({}) == 2000
    assert back({"approach_max": 0}) == 0
    assert back({"approach_max": 999_999}) == 50_000


def _options() -> dict[str, object]:
    return {
        "profiles": {
            "away": {
                "name": "Abwesend",
                "zones": [],
                "return": {"mode": "passage", "persons": [ANNA], "approach_delay": 120},
            }
        }
    }


def test_checkup_warns_noisy_direction_sensor() -> None:
    found = [
        f
        for f in advise(_options(), Facts(approach_noise={ANNA: 12}))
        if f["code"] == "approach_noise"
    ]
    assert found
    assert found[0]["level"] == WARNING
    assert "12" in found[0]["text"]


def test_checkup_tip_direction_without_distance() -> None:
    facts = Facts(direction=frozenset({ANNA}), no_distance=frozenset({ANNA}))
    found = [f for f in advise(_options(), facts) if f["code"] == "approach_no_distance"]
    assert found
    assert found[0]["level"] == TIP
    assert found[0]["profile"] == "away"
    ok = Facts(direction=frozenset({ANNA}))
    assert not [f for f in advise(_options(), ok) if f["code"] == "approach_no_distance"]
