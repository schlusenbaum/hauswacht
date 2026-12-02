"""Messwerte (ADR 0025): Schalter, Aufbewahrung, wer gemessen wird."""

from __future__ import annotations

from custom_components.hauswacht.core.changes.system import save_homecoming, save_measure
from custom_components.hauswacht.core.homecoming import measure_days, measuring, prune


def test_measuring_falls_back_to_old_observe_switch() -> None:
    assert measuring({"homecoming_observe": True})
    assert not measuring({})
    assert measuring({"measure_enabled": True, "homecoming_observe": False})
    assert measure_days({}) == 30
    assert measure_days({"measure_days": 90}) == 90
    assert measure_days({"measure_days": 7}) == 30


def test_save_measure_needs_confirm_to_switch_off() -> None:
    on = {"measure_enabled": True}
    assert save_measure(on, {"enabled": False, "days": 30}).errors == {
        "confirm": "measure_off_confirm"
    }
    change = save_measure(on, {"enabled": False, "days": 30, "confirm": True})
    assert change.options is not None
    assert change.options["measure_enabled"] is False
    change = save_measure({"homecoming_observe": True}, {"enabled": True, "days": 14})
    assert change.options == {"measure_enabled": True, "measure_days": 14}
    assert save_measure({}, {"enabled": True, "days": 5}).errors == {"days": "measure_days"}


def test_save_homecoming_keeps_measure_switch() -> None:
    change = save_homecoming({"homecoming_observe": True}, {"ssids": "Heim"})
    assert change.options is not None
    assert change.options["homecoming_observe"] is True


def test_prune_uses_retention() -> None:
    records = [{"at": 0.0}, {"at": 20 * 86400.0}]
    assert prune(records, 31 * 86400.0, 30 * 86400.0) == [{"at": 20 * 86400.0}]
