"""„Nur in dieser Zeit“ für „alle weg“ (ADR 0022, Nachtrag 0.75) – ohne Home Assistant."""

from __future__ import annotations

from datetime import datetime, time

from custom_components.hauswacht.core.automation import (
    AutoConfig,
    away_time_open,
    parse_automation,
)
from custom_components.hauswacht.core.automation_engine import (
    REASON_AWAY,
    AlarmView,
    Arm,
    AutomationEngine,
    Note,
)
from custom_components.hauswacht.core.changes.profiles import save_profile
from custom_components.hauswacht.core.state_machine import AlarmState

A = "person.anna"
B = "person.ben"
DISARMED = AlarmView(None, AlarmState.DISARMED)
NIGHT = AlarmView("night", AlarmState.ARMED)

# 2026-12-14 ist ein Montag
MON_0900 = datetime(2026, 12, 14, 9, 0)
MON_1100 = datetime(2026, 12, 14, 11, 0)
SAT_0900 = datetime(2026, 12, 19, 9, 0)


def window(**kw: object) -> AutoConfig:
    return AutoConfig(away_persons=(A, B), **kw)  # type: ignore[arg-type]


def test_without_limit_always_open() -> None:
    cfg = window()
    assert not cfg.away_limited
    assert away_time_open(cfg, MON_0900)
    assert away_time_open(cfg, SAT_0900)


def test_simple_window_and_days() -> None:
    """Anna und Ben, nur Mo–Fr 08:00–10:00."""
    workdays = frozenset({"mon", "tue", "wed", "thu", "fri"})
    cfg = window(away_from=time(8), away_until=time(10), away_days=workdays)
    assert cfg.away_limited
    assert away_time_open(cfg, MON_0900)
    assert not away_time_open(cfg, MON_1100)
    assert not away_time_open(cfg, SAT_0900)
    # Ende gehört nicht mehr dazu
    assert not away_time_open(cfg, datetime(2026, 12, 14, 10, 0))
    assert away_time_open(cfg, datetime(2026, 12, 14, 8, 0))


def test_window_over_midnight_belongs_to_start_day() -> None:
    """Fr 22:00–02:00: Samstag 01:00 zählt zu Freitag, Montag 01:00 nicht (Sonntag fehlt)."""
    cfg = window(away_from=time(22), away_until=time(2), away_days=frozenset({"fri"}))
    assert away_time_open(cfg, datetime(2026, 12, 18, 23, 0))  # Fr
    assert away_time_open(cfg, datetime(2026, 12, 19, 1, 0))  # Sa früh
    assert not away_time_open(cfg, datetime(2026, 12, 19, 23, 0))  # Sa abends
    assert not away_time_open(cfg, datetime(2026, 12, 14, 1, 0))  # Mo früh


def test_days_only() -> None:
    cfg = window(away_days=frozenset({"sat", "sun"}))
    assert cfg.away_limited
    assert away_time_open(cfg, SAT_0900)
    assert not away_time_open(cfg, MON_0900)


def test_schedule_on_only() -> None:
    cfg = window(away_schedule="schedule.abwesend")
    assert away_time_open(cfg, MON_0900, "on")
    assert not away_time_open(cfg, MON_0900, "off")
    assert not away_time_open(cfg, MON_0900, "unavailable")
    assert not away_time_open(cfg, MON_0900, None)


def test_parse_and_not_mixed() -> None:
    options = {
        "profiles": {
            "away": {
                "auto_away_persons": [A],
                "auto_away_from": "08:00",
                "auto_away_until": "10:00",
                "auto_away_days": ["mon", "xx"],
            }
        }
    }
    cfg = parse_automation(options, "away")
    assert cfg.away_from == time(8)
    assert cfg.away_until == time(10)
    assert cfg.away_days == frozenset({"mon"})
    # eine Bedingung, keine Uhrzeit-Automatik: kein „beides“
    assert not cfg.timed
    assert not cfg.mixed


def engine(cfg: AutoConfig) -> AutomationEngine:
    e = AutomationEngine()
    e.configure({"away": cfg}, {}, (A, B))
    e.begin({A: True, B: True}, 0.0)
    return e


def test_outside_time_waits_and_arms_when_window_opens() -> None:
    """Alle weg um 07:40, Fenster ab 08:00: erst warten, dann scharf (Antwort 1 = ja)."""
    e = engine(window(away_from=time(8), away_until=time(10)))
    e.presence({A: False, B: True}, 10, DISARMED, closed={"away"})
    actions = e.presence({A: False, B: False}, 20, DISARMED, closed={"away"})
    assert actions == [Note("AutoArmOutsideTime", "away")]
    # Hinweis nur einmal
    assert e.presence({A: False, B: False}, 30, DISARMED, closed={"away"}) == []
    # Fenster beginnt
    assert e.presence({A: False, B: False}, 40, DISARMED) == [Arm("away", REASON_AWAY)]
    assert e.presence({A: False, B: False}, 50, DISARMED) == []


def test_someone_back_before_window_resets() -> None:
    e = engine(window(away_from=time(8), away_until=time(10)))
    e.presence({A: False, B: False}, 20, DISARMED, closed={"away"})
    e.presence({A: True, B: False}, 30, DISARMED, closed={"away"})
    assert e.presence({A: True, B: False}, 40, DISARMED) == []
    # nächstes Weggehen: wieder Hinweis
    assert e.presence({A: False, B: False}, 50, DISARMED, closed={"away"}) == [
        Note("AutoArmOutsideTime", "away")
    ]


def test_other_profile_then_window() -> None:
    """„Nacht“ bis 07:00, Fenster ab 08:00: nach dem Ende von „Nacht“ noch warten."""
    e = engine(window(away_from=time(8), away_until=time(10)))
    e.presence({A: False, B: False}, 20, NIGHT, closed={"away"})
    assert e.release_blocked() == {"away"}
    assert e.presence({A: False, B: False}, 30, DISARMED, closed={"away"}) == [
        Note("AutoArmOutsideTime", "away")
    ]
    assert e.presence({A: False, B: False}, 40, DISARMED) == [Arm("away", REASON_AWAY)]


BASE = {"profiles": {"away": {"name": "Abwesend", "zones": []}}}


def _save(automation: dict[str, object]) -> dict[str, str]:
    result = save_profile(
        BASE,
        "away",
        {"name": "Abwesend", "automation": {"auto_away_persons": [A], **automation}},
        partial=True,
    )
    return dict(result.errors)


def test_validation() -> None:
    assert _save({"auto_away_from": "08:00", "auto_away_until": "10:00"}) == {}
    assert _save({"auto_away_from": "08:00"}) == {"automation": "away_time_incomplete"}
    assert _save({"auto_away_from": "8x", "auto_away_until": "10:00"}) == {
        "automation": "away_time_incomplete"
    }
    assert _save(
        {"auto_away_from": "08:00", "auto_away_until": "10:00", "auto_away_schedule": "schedule.x"}
    ) == {"automation": "away_time_or_schedule"}
    assert _save({"auto_away_schedule": "schedule.x"}) == {}
