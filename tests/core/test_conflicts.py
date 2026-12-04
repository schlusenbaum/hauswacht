"""Hinweis bei Widerspruch (ADR 0022)."""

from __future__ import annotations

from custom_components.hauswacht.core.conflicts import (
    HA_AWAY,
    HW_AWAY,
    ConflictWatch,
    conflict_minutes,
    conflict_notify,
    direction_of,
    summary,
)

BEN = "person.ben"


def test_direction() -> None:
    assert direction_of(False, None, "all") == HA_AWAY  # HA weg, Hauswacht unklar
    assert direction_of(False, True, "all") == HA_AWAY
    assert direction_of(False, False, "all") is None  # einig
    assert direction_of(True, False, "all") == HW_AWAY
    assert direction_of(True, False, "one") is None  # „eines reicht“: beim Gehen gewollt
    assert direction_of(None, False, "all") is None
    assert direction_of(True, True, "all") is None


def test_threshold_once_per_episode_and_history() -> None:
    watch = ConflictWatch()
    watch.update(BEN, HA_AWAY, "no_proof", 0.0, relevant=True)
    assert watch.due(600, 599) == []
    assert watch.next_due(600) == 600
    due = watch.due(600, 600)
    assert [c.person for c in due] == [BEN]
    assert watch.due(600, 1200) == []  # nur einmal
    assert watch.shown(BEN) is not None
    watch.update(BEN, None, "", 1500.0, relevant=True)  # aufgelöst
    assert watch.shown(BEN) is None
    assert watch.history == [
        {"person": BEN, "direction": HA_AWAY, "at": 0.0, "seconds": 1500, "reason": "no_proof"}
    ]


def test_short_conflict_leaves_no_trace() -> None:
    watch = ConflictWatch()
    watch.update(BEN, HA_AWAY, "unclear", 0.0, relevant=True)
    watch.update(BEN, None, "", 100.0, relevant=True)
    assert watch.history == []


def test_without_consequence_nothing_counts() -> None:
    watch = ConflictWatch()
    watch.update(BEN, HA_AWAY, "unclear", 0.0, relevant=False)
    assert watch.due(1, 1000) == []


def test_summary_and_load() -> None:
    history = [
        {"person": BEN, "direction": HA_AWAY, "at": 100.0, "seconds": 700, "reason": "unclear"},
        {"person": BEN, "direction": HA_AWAY, "at": 200.0, "seconds": 900, "reason": "unclear"},
        {"person": BEN, "direction": HA_AWAY, "at": 300.0, "seconds": 650, "reason": "no_proof"},
        {"person": BEN, "direction": "kaputt", "at": 300.0, "seconds": 1},
    ]
    watch = ConflictWatch()
    watch.load(history)
    assert len(watch.history) == 3
    found = summary(watch.history, 1000.0)
    assert found[f"{BEN}|{HA_AWAY}"] == {
        "person": BEN,
        "direction": HA_AWAY,
        "count": 3,
        "longest": 900,
        "reason": "unclear",
    }
    assert summary(watch.history, 100.0 + 15 * 86400) == {}


def test_options() -> None:
    assert conflict_minutes({}) == 10
    assert conflict_minutes({"presence_conflict_minutes": 3}) == 3
    assert conflict_minutes({"presence_conflict_minutes": 0}) == 1
    assert conflict_notify({}) is False
    assert conflict_notify({"presence_conflict_notify": True}) is True


def test_summary_skips_persons_now_simple() -> None:
    """0.72.1: Wer jetzt „Einfach“ hat, kann nicht mehr widersprechen."""
    history = [{"person": BEN, "direction": HA_AWAY, "at": 100.0, "seconds": 700, "reason": ""}]
    assert summary(history, 1000.0)
    assert summary(history, 1000.0, skip=[BEN]) == {}
