"""Profil an/aus und Automatik an/aus (ADR 0023)."""

from __future__ import annotations

import pytest

from custom_components.hauswacht.core.profiles import (
    OPT_AUTO_ENABLED,
    OPT_PROFILE_ENABLED,
    active_options,
    auto_enabled,
    enabled_profile_ids,
    profile_enabled,
    profile_for_mode,
    set_profile_flag,
    used_panel_modes,
)

OPTIONS = {
    "profiles": {
        "away": {"name": "Abwesend", "panel_mode": "away"},
        "night": {"name": "Nacht", "panel_mode": "night"},
    }
}


def test_default_everything_on() -> None:
    assert profile_enabled(OPTIONS, "away")
    assert auto_enabled(OPTIONS, "away")
    assert enabled_profile_ids(OPTIONS) == ("away", "night")


def test_switch_profile_off_and_on() -> None:
    off = set_profile_flag(OPTIONS, "night", OPT_PROFILE_ENABLED, False, armed=False)
    assert off["profiles"]["night"][OPT_PROFILE_ENABLED] is False
    assert not profile_enabled(off, "night")
    assert not auto_enabled(off, "night")  # Profil aus: auch keine Automatik
    assert enabled_profile_ids(off) == ("away",)
    assert profile_for_mode(off, "night") is None  # kein Knopf mehr
    assert used_panel_modes(off) == ("away",)
    assert list(active_options(off)["profiles"]) == ["away"]
    on = set_profile_flag(off, "night", OPT_PROFILE_ENABLED, True, armed=False)
    assert OPT_PROFILE_ENABLED not in on["profiles"]["night"]  # Standard: nichts gespeichert
    assert OPTIONS["profiles"]["night"] == {"name": "Nacht", "panel_mode": "night"}  # unverändert


def test_profile_off_only_when_disarmed_and_never_the_last() -> None:
    with pytest.raises(ValueError, match="profile_armed"):
        set_profile_flag(OPTIONS, "night", OPT_PROFILE_ENABLED, False, armed=True)
    off = set_profile_flag(OPTIONS, "night", OPT_PROFILE_ENABLED, False, armed=False)
    with pytest.raises(ValueError, match="last_profile"):
        set_profile_flag(off, "away", OPT_PROFILE_ENABLED, False, armed=False)


def test_automation_off_keeps_profile() -> None:
    off = set_profile_flag(OPTIONS, "away", OPT_AUTO_ENABLED, False, armed=True)
    assert profile_enabled(off, "away")
    assert not auto_enabled(off, "away")


def test_unknown_profile() -> None:
    with pytest.raises(ValueError, match="unknown"):
        set_profile_flag(OPTIONS, "x", OPT_AUTO_ENABLED, False, armed=False)
