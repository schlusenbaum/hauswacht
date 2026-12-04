"""Entscheidungen der Profil-Automatik (ADR 0017) – ohne Home Assistant."""

from __future__ import annotations

from custom_components.hauswacht.core.automation import AutoConfig
from custom_components.hauswacht.core.automation_engine import (
    MIN_AWAY_FOR_PASSAGE,
    REASON_ARRIVAL,
    REASON_ARRIVAL_DOOR,
    REASON_AWAY,
    REFRESH,
    AlarmView,
    Arm,
    AutomationEngine,
    CancelTimer,
    Disarm,
    LetIn,
    Note,
    StartTimer,
    arm_allowed,
    disarm_allowed,
)
from custom_components.hauswacht.core.returning import ReturnConfig
from custom_components.hauswacht.core.state_machine import AlarmState

A = "person.anna"
B = "person.ben"
DOOR = "binary_sensor.haustuer"
DISARMED = AlarmView(None, AlarmState.DISARMED)
ARMED = AlarmView("away", AlarmState.ARMED)
PENDING = AlarmView("away", AlarmState.PENDING)


def engine(
    *,
    away: tuple[str, ...] = (A, B),
    back: ReturnConfig | None = None,
    delay: int = 15,
    direct: tuple[str, ...] = (),
) -> AutomationEngine:
    e = AutomationEngine()
    configs = {"away": AutoConfig(away_persons=away, away_delay=delay)} if away else {}
    e.configure(configs, {"away": back} if back else {}, direct)
    e.begin({p: True for p in e.persons}, 0.0)
    return e


def test_all_away_arms_at_once_within_window() -> None:
    """Bestätigungsfenster (ADR 0022): bestätigt weg im Fenster -> sofort scharf."""
    e = engine()
    assert e.presence({A: False, B: True}, 10, DISARMED) == []
    actions = e.presence({A: False, B: False}, 20, DISARMED, {A: 5, B: 15})
    assert actions == [Note("AutoArmConfirmed", "away", {"seconds": 5}), Arm("away", REASON_AWAY)]
    # schon entschieden: kein zweites Scharfschalten
    assert e.presence({A: False, B: False}, 30, DISARMED, {A: 5, B: 15}) == []


def test_window_opens_with_first_signal_of_last_person() -> None:
    """Das erste „weg“ der letzten Person öffnet das Fenster; danach verfällt es."""
    e = engine()
    # A ist weg, bei B ist das WLAN weg (erstes „weg“ um 100), Beleg fehlt noch
    actions = e.presence({A: False, B: None}, 110, DISARMED, {A: 0, B: 100})
    assert actions == [
        Note("AutoArmScheduled", "away", {"minutes": 15}),
        StartTimer("away", 900 - 10),
    ]
    assert e.away_due == {"away": 100 + 900}
    # B kommt zurück: abbrechen
    actions = e.presence({A: False, B: True}, 200, DISARMED, {A: 0, B: None})
    assert actions == [CancelTimer("away"), Note("AutoArmCancelled", "away")]
    assert e.away_due == {}


def test_window_expired_does_not_arm() -> None:
    e = engine()
    e.presence({A: False, B: None}, 110, DISARMED, {A: 0, B: 100})
    # Fenster abgelaufen, B immer noch nicht bestätigt
    assert e.away_elapsed("away", [False, None]) == [
        Note("AutoArmExpired", "away", {"minutes": 15})
    ]
    # Später doch bestätigt: zu spät, kein Scharfschalten
    assert e.presence({A: False, B: False}, 2000, DISARMED, {A: 0, B: 100}) == []
    # B kommt heim und geht neu: wieder ganz normal
    e.presence({A: False, B: True}, 3000, DISARMED, {A: 0, B: None})
    actions = e.presence({A: False, B: False}, 3100, DISARMED, {A: 0, B: 3050})
    assert Arm("away", REASON_AWAY) in actions


def test_confirmed_too_late_notes_expiry() -> None:
    e = engine()
    actions = e.presence({A: False, B: False}, 2000, DISARMED, {A: 0, B: 100})
    assert actions == [Note("AutoArmExpired", "away", {"minutes": 15})]


def test_ha_decides_has_no_window() -> None:
    """„Home Assistant entscheidet“ für alle: kein Fenster, die Mindestdauer bestätigt."""
    e = engine(delay=2, direct=(A, B))
    # A ist weg, B wartet noch auf die Mindestdauer: kein Fenster, kein Timer
    assert e.presence({A: False, B: None}, 10, DISARMED, {A: 0, B: 5}) == []
    assert e.away_due == {}
    # B erst lange danach weg (viel später als 2 min): trotzdem sofort scharf
    assert e.presence({A: False, B: False}, 5000, DISARMED, {A: 0, B: 4900}) == [
        Arm("away", REASON_AWAY)
    ]


def test_ha_person_neither_opens_nor_limits_the_window() -> None:
    """Gemischt: das Fenster gilt nur für die Person mit Beleg (B), nicht für A (Home Assistant)."""
    e = engine(delay=2, direct=(A,))
    # B: WLAN weg um 0 -> Fenster bis 120; A wartet noch auf seine Mindestdauer
    actions = e.presence({A: None, B: None}, 10, DISARMED, {A: 5, B: 0})
    assert actions == [Note("AutoArmScheduled", "away", {"minutes": 2}), StartTimer("away", 110)]
    # B bestätigt um 100 (im Fenster): Timer weg, aber kein „abgebrochen“
    assert e.presence({A: None, B: False}, 100, DISARMED, {A: 5, B: 0}) == [CancelTimer("away")]
    # A erst um 400 nach der Mindestdauer weg: sofort scharf, obwohl das Fenster längst vorbei ist
    actions = e.presence({A: False, B: False}, 400, DISARMED, {A: 340, B: 0})
    assert actions == [Note("AutoArmConfirmed", "away", {"seconds": 100}), Arm("away", REASON_AWAY)]


def test_ha_person_leaving_last_does_not_open_window() -> None:
    """A (Home Assistant) geht zuletzt – das Fenster misst nur B ab seinem ersten „weg“."""
    e = engine(delay=15, direct=(A,))
    # B: WLAN weg um 0, Beleg um 600 – A „weg“ um 180, nach der Mindestdauer um 240
    e.presence({A: True, B: None}, 0, DISARMED, {A: None, B: 0})
    e.presence({A: False, B: None}, 240, DISARMED, {A: 180, B: 0})
    actions = e.presence({A: False, B: False}, 600, DISARMED, {A: 180, B: 0})
    assert Arm("away", REASON_AWAY) in actions


def test_unknown_never_counts_as_away() -> None:
    e = engine()
    assert e.presence({A: False, B: None}, 10, DISARMED) == []


def test_return_auto_only() -> None:
    e = engine(back=ReturnConfig(mode="auto_only", persons=(A,)))
    e.presence({A: False, B: False}, 0, ARMED)
    actions = e.presence({A: True, B: False}, 60, ARMED)
    assert Disarm("away", REASON_ARRIVAL, only_if_auto=True) in actions


def test_return_always_needs_five_minutes_away() -> None:
    e = engine(back=ReturnConfig(mode="always", persons=(A,)))
    e.presence({A: False, B: True}, 0, ARMED)
    actions = e.presence({A: True, B: True}, 4 * 60 + 30, ARMED)
    assert not [a for a in actions if isinstance(a, Disarm)]
    # Hinweis für die Testkarte: zurück, aber nur 4 Minuten weg (mindestens 5)
    assert Note("ReturnTooShort", "away", {"persons": [A], "minutes": 4, "need": 5}) in actions
    e.presence({A: False, B: True}, 1000, ARMED)
    actions = e.presence({A: True, B: True}, 1000 + 5 * 60, ARMED)
    assert next(a for a in actions if isinstance(a, Disarm)).allow_entry


def test_return_min_away_adjustable() -> None:
    """Rückkehr-Mindestzeit je Profil (ADR 0022, Nachtrag 0.68): 0 schaltet jede Rückkehr."""
    e = engine(back=ReturnConfig(mode="always", persons=(A,), min_away=0))
    e.presence({A: False, B: True}, 0, ARMED)
    assert [a for a in e.presence({A: True, B: True}, 1, ARMED) if isinstance(a, Disarm)]
    e = engine(back=ReturnConfig(mode="always", persons=(A,), min_away=15))
    e.presence({A: False, B: True}, 0, ARMED)
    actions = e.presence({A: True, B: True}, 14 * 60, ARMED)
    assert not [a for a in actions if isinstance(a, Disarm)]
    e.presence({A: False, B: True}, 1000, ARMED)
    actions = e.presence({A: True, B: True}, 1000 + 15 * 60, ARMED)
    assert [a for a in actions if isinstance(a, Disarm)]


def test_return_too_short_only_when_profile_armed() -> None:
    """Kein Hinweis, wenn das Profil gar nicht scharf ist – dann gab es nichts zu schalten."""
    e = engine(back=ReturnConfig(mode="always", persons=(A,)))
    e.presence({A: False, B: True}, 0, DISARMED)
    actions = e.presence({A: True, B: True}, 60, DISARMED)
    assert not [a for a in actions if isinstance(a, Note) and a.kind == "ReturnTooShort"]


def test_door_proof_arrival_then_door() -> None:
    e = engine(back=ReturnConfig(mode="door", persons=(A,), window=5))
    e.presence({A: False, B: True}, 0, ARMED)
    actions = e.presence({A: True, B: True}, 100, ARMED)
    assert Note("ArrivalNoted", "away", {"persons": [A]}) in actions
    assert not [a for a in actions if isinstance(a, Disarm)]
    actions = e.door_opened(DOOR, 200, PENDING)
    assert Disarm("away", REASON_ARRIVAL_DOOR, allow_entry=True) in actions
    assert actions[-1] is REFRESH
    assert e.arrival_at == {}
    assert e.door_at == {}


def test_door_proof_door_then_arrival_and_window() -> None:
    e = engine(back=ReturnConfig(mode="door", persons=(A,), window=5))
    e.presence({A: False, B: True}, 0, ARMED)
    e.door_opened(DOOR, 1000, PENDING)
    actions = e.presence({A: True, B: True}, 1000 + 4 * 60, PENDING)
    assert Disarm("away", REASON_ARRIVAL_DOOR, allow_entry=True) in actions
    # außerhalb des Zeitfensters: nichts
    e2 = engine(back=ReturnConfig(mode="door", persons=(A,), window=5))
    e2.presence({A: False, B: True}, 0, ARMED)
    e2.door_opened(DOOR, 1000, PENDING)
    assert not [a for a in e2.presence({A: True}, 1000 + 6 * 60, PENDING) if isinstance(a, Disarm)]


def test_door_proof_not_while_disarmed() -> None:
    e = engine(back=ReturnConfig(mode="door", persons=(A,)))
    e.presence({A: False, B: True}, 0, DISARMED)
    actions = e.presence({A: True, B: True}, 100, DISARMED)
    assert actions == []
    assert e.door_opened(DOOR, 110, DISARMED) == [REFRESH]


def test_let_in_only_during_entry_delay() -> None:
    e = engine(back=ReturnConfig(mode="passage", persons=(A,), window=5))
    e.presence({A: False, B: True}, 0, ARMED)
    later = MIN_AWAY_FOR_PASSAGE + 10
    e.presence({A: True, B: True}, later, ARMED)  # Handy zuerst, noch scharf
    actions = e.door_opened(DOOR, later + 20, PENDING)
    assert LetIn("away", A) in actions
    # einmal reinlassen, dann ist die Heimkehr verbraucht
    assert not [a for a in e.door_opened(DOOR, later + 30, PENDING) if isinstance(a, LetIn)]


def test_let_in_needs_long_absence() -> None:
    e = engine(back=ReturnConfig(mode="passage", persons=(A,), window=5))
    e.presence({A: False, B: True}, 0, ARMED)
    e.presence({A: True, B: True}, 60, ARMED)  # nur 1 Minute weg
    assert not [a for a in e.door_opened(DOOR, 70, PENDING) if isinstance(a, LetIn)]


def test_entry_extension_after_approach() -> None:
    back = ReturnConfig(mode="door", persons=(A,), approach_delay=90, approach_valid=15)
    e = engine(back=back)
    assert e.entry_extension("away", 100) == (0, [])
    e.note_approach(A, 100)
    assert e.entry_extension("away", 100 + 14 * 60) == (90, [A])
    assert e.entry_extension("away", 100 + 16 * 60) == (0, [])
    assert e.entry_extension("other", 200) == (0, [])


def test_entry_extension_only_nearby() -> None:
    """ADR 0028: Annäherung zählt nur bis zur Höchstentfernung, ohne Entfernung nie."""
    back = ReturnConfig(mode="door", persons=(A,), approach_delay=90, approach_max=2000)
    e = engine(back=back)
    e.note_approach(A, 100)
    assert e.entry_extension("away", 200, {A: 300.0}) == (90, [A])
    assert e.entry_extension("away", 200, {A: 500_000.0}) == (0, [])  # 500 km weg
    assert e.entry_extension("away", 200, {A: None}) == (0, [])  # unbekannt
    assert e.entry_extension("away", 200, {}) == (0, [])
    zero = engine(back=ReturnConfig(mode="door", persons=(A,), approach_delay=90, approach_max=0))
    zero.note_approach(A, 100)
    assert zero.entry_extension("away", 200, {A: 0.0}) == (0, [])  # 0 km: nie


def test_on_disarmed_clears_proofs() -> None:
    e = engine(back=ReturnConfig(mode="door", persons=(A,)))
    e.auto_armed_by = "away"
    e.presence({A: False, B: True}, 0, ARMED)
    e.presence({A: True, B: True}, 100, ARMED)
    e.on_disarmed()
    assert e.auto_armed_by is None
    assert e.arrival_at == {}


def test_return_report() -> None:
    e = engine(back=ReturnConfig(mode="door", persons=(A,), window=5))
    e.presence({A: False, B: True}, 0, ARMED)
    e.presence({A: True, B: True}, 100, ARMED)
    report = e.return_report("away", 160, ARMED)
    assert report == {"mode": "door", "active": True, "arrival_until": 400, "door_until": None}
    assert e.return_report("away", 160, DISARMED)["arrival_until"] is None


def test_guards() -> None:
    assert arm_allowed(AlarmState.DISARMED, guest=False) is None
    assert arm_allowed(AlarmState.ARMED, guest=False) == "not_disarmed"
    assert arm_allowed(AlarmState.DISARMED, guest=True) == "guest_mode"
    assert disarm_allowed(ARMED, "away", allow_entry=False)
    assert not disarm_allowed(PENDING, "away", allow_entry=False)
    assert disarm_allowed(PENDING, "away", allow_entry=True)
    assert not disarm_allowed(AlarmView("away", AlarmState.TRIGGERED), "away", allow_entry=True)
    assert not disarm_allowed(ARMED, "night", allow_entry=True)


def test_all_away_not_rearmed_after_manual_disarm() -> None:
    """Nach dem Scharfschalten nichts neu planen; nach Unscharf (alle noch weg) nicht sofort
    wieder scharf – erst wenn jemand heimkommt und wieder geht."""
    e = engine()
    assert Arm("away", REASON_AWAY) in e.presence({A: False, B: False}, 0, DISARMED, {A: 0, B: 0})
    assert e.presence({A: False, B: False}, 60, ARMED) == []
    assert e.away_due == {}
    assert e.presence({A: False, B: False}, 120, DISARMED, {A: 0, B: 0}) == []


def test_own_trigger_replaces_persons() -> None:
    """ADR 0018: eigener Auslöser statt Personen – die Entität ist die einzige „Person“."""
    from custom_components.hauswacht.core.automation import (  # noqa: PLC0415
        entity_away_value,
        parse_automation,
    )

    options = {
        "profiles": {
            "away": {
                "auto_away_persons": [A, B],
                "auto_away_entity": "input_boolean.alle_weg",
                "auto_away_entity_state": "on",
            }
        }
    }
    cfg = parse_automation(options, "away")
    assert cfg.away_sources == ("input_boolean.alle_weg",)
    assert cfg.enabled is True
    assert entity_away_value("on", "on") is False  # „weg“
    assert entity_away_value("off", "on") is True
    assert entity_away_value("unavailable", "on") is None
    assert entity_away_value(None, "on") is None
    e = AutomationEngine()
    e.configure({"away": cfg}, {})
    assert set(e.persons) == {"input_boolean.alle_weg"}
    actions = e.presence({"input_boolean.alle_weg": False}, 0, DISARMED)
    assert Arm("away", REASON_AWAY) in actions


NIGHT = AlarmView("night", AlarmState.ARMED)


def test_all_away_while_other_profile_armed_waits_and_is_released() -> None:
    """„Nacht“ ist scharf, alle fahren los: „Abwesend“ wartet; endet „Nacht“ von selbst, wird
    neu geprüft (ADR 0022, Nachtrag 0.68)."""
    e = engine(direct=(A, B))
    e.presence({A: False, B: True}, 10, NIGHT)
    actions = e.presence({A: False, B: False}, 20, NIGHT)
    assert actions == [Note("AutoArmWaiting", "away", {"other": "night"})]
    assert e.presence({A: False, B: False}, 30, NIGHT) == []
    assert e.release_blocked() == {"away"}
    assert e.presence({A: False, B: False}, 40, DISARMED) == [Arm("away", REASON_AWAY)]


def test_manual_disarm_of_other_profile_stays_disarmed() -> None:
    """„Nacht“ wird von Hand unscharf geschaltet, während alle weg sind: bleibt unscharf, bis
    jemand zurückkommt."""
    e = engine(direct=(A, B))
    e.presence({A: False, B: False}, 20, NIGHT)
    e.on_disarmed()  # von Hand
    assert e.release_blocked() == set()
    assert e.presence({A: False, B: False}, 40, DISARMED) == []
    # Anna kommt zurück und geht wieder: jetzt wie gewohnt
    e.presence({A: True, B: False}, 50, DISARMED)
    assert e.presence({A: False, B: False}, 60, DISARMED) == [Arm("away", REASON_AWAY)]


def test_manual_disarm_of_auto_armed_profile_stays_disarmed() -> None:
    e = engine(direct=(A, B))
    assert e.presence({A: False, B: False}, 20, DISARMED) == [Arm("away", REASON_AWAY)]
    e.on_disarmed()
    assert e.presence({A: False, B: False}, 40, DISARMED) == []


def test_restore_keeps_away_since_over_restart() -> None:
    """Neustart (Nachtrag 0.68): Wer weg war und weg ist, zählt seit der gespeicherten Zeit."""
    e = AutomationEngine()
    e.configure(
        {"away": AutoConfig(away_persons=(A, B), away_delay=15)},
        {"away": ReturnConfig(mode="always", persons=(A,))},
        (A, B),
    )
    e.restore({A: 100.0}, [], [], 1000.0)
    e.begin({A: False, B: True}, 1000.0)
    assert e.away_since[A] == 100.0
    # Rückkehr nach 6 Minuten insgesamt (davon nur 1 nach dem Neustart): zählt
    actions = e.presence({A: True, B: True}, 100.0 + 6 * 60, ARMED)
    assert [a for a in actions if isinstance(a, Disarm)]


def test_restore_done_survives_but_not_if_someone_home() -> None:
    e = AutomationEngine()
    e.configure({"away": AutoConfig(away_persons=(A, B), away_delay=15)}, {}, (A, B))
    e.restore({}, ["away", "gone"], ["away"], 0.0)
    e.begin({A: False, B: False}, 0.0)
    assert e.away_done == {"away"}  # unbekanntes Profil fällt weg
    assert e.presence({A: False, B: False}, 10, DISARMED) == []  # bleibt unscharf
    e2 = AutomationEngine()
    e2.configure({"away": AutoConfig(away_persons=(A, B), away_delay=15)}, {}, (A, B))
    e2.restore({}, ["away"], [], 0.0)
    e2.begin({A: True, B: False}, 0.0)
    assert e2.away_done == set()
    assert e2.presence({A: False, B: False}, 10, DISARMED) == [Arm("away", REASON_AWAY)]


def test_return_during_restart_disarms() -> None:
    """0.70.1: vor dem Neustart weg, danach zuhause – das ist eine Rückkehr."""
    e = AutomationEngine()
    e.configure(
        {"away": AutoConfig(away_persons=(A, B), away_delay=15)},
        {"away": ReturnConfig(mode="always", persons=(A, B), min_away=2)},
        (A, B),
    )
    e.restore({A: 100.0, B: 100.0}, [], [], 1000.0)
    e.begin({A: True, B: True}, 1000.0)
    actions = e.presence({A: True, B: True}, 1000.0, ARMED)
    assert [a for a in actions if isinstance(a, Disarm)]
    assert e.home == {A: True, B: True}
    # danach keine zweite Rückkehr
    assert not [a for a in e.presence({A: True, B: True}, 1010.0, ARMED) if isinstance(a, Disarm)]


def test_return_during_restart_respects_min_away() -> None:
    e = AutomationEngine()
    e.configure({}, {"away": ReturnConfig(mode="always", persons=(A,), min_away=5)}, (A,))
    e.restore({A: 900.0}, [], [], 1000.0)  # nur 100 s weg
    e.begin({A: True}, 1000.0)
    actions = e.presence({A: True}, 1000.0, ARMED)
    assert not [a for a in actions if isinstance(a, Disarm)]


def test_return_after_restart_via_unknown() -> None:
    """Nach dem Start erst „unklar“, dann zuhause: zählt als Rückkehr."""
    e = AutomationEngine()
    e.configure({}, {"away": ReturnConfig(mode="always", persons=(A,), min_away=2)}, (A,))
    e.restore({A: 100.0}, [], [], 1000.0)
    e.begin({A: None}, 1000.0)
    assert not [a for a in e.presence({A: None}, 1001.0, ARMED) if isinstance(a, Disarm)]
    assert [a for a in e.presence({A: True}, 1005.0, ARMED) if isinstance(a, Disarm)]


def test_home_without_memory_is_no_return() -> None:
    e = AutomationEngine()
    e.configure({}, {"away": ReturnConfig(mode="always", persons=(A,), min_away=0)}, (A,))
    e.restore({}, [], [], 1000.0)
    e.begin({A: True}, 1000.0)
    assert not [a for a in e.presence({A: True}, 1000.0, ARMED) if isinstance(a, Disarm)]


def test_restored_since_used_when_proof_comes_later() -> None:
    """Mit Beleg: nach dem Neustart erst „unklar“, dann wieder weg – die alte Zeit gilt."""
    e = AutomationEngine()
    e.configure({}, {"away": ReturnConfig(mode="always", persons=(A,))})
    e.restore({A: 50.0}, [], [], 1000.0)
    e.begin({A: None}, 1000.0)
    e.presence({A: False}, 1010, ARMED)
    assert e.away_since[A] == 50.0
