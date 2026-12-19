"""Automationen mit Hauswacht (ADR 0026): lesen, Profilnamen, fehlende Entitäten."""

from __future__ import annotations

from custom_components.hauswacht.core.advisor import automation_findings
from custom_components.hauswacht.core.automation_usage import scan, unknown_profiles

OURS = frozenset({"alarm_control_panel.hauswacht", "select.hauswacht_profil"})
SELECTS = frozenset({"select.hauswacht_profil"})

# Wie das Doku-Beispiel „Haustür abschließen, wenn scharf“
LOCK = {
    "id": "1700000000000",
    "alias": "Haustür abschließen",
    "triggers": [
        {
            "trigger": "state",
            "entity_id": "alarm_control_panel.hauswacht",
            "attribute": "phase",
            "to": "armed",
        }
    ],
    "conditions": [
        {
            "condition": "template",
            "value_template": "{{ not is_state_attr('alarm_control_panel.hauswacht', "
            "'test_mode', true) }}",
        },
        {
            "condition": "template",
            "value_template": "{{ state_attr('alarm_control_panel.hauswacht', 'profile_name') "
            "in ['Abwesend', 'Nacht'] }}",
        },
    ],
    "actions": [
        {"action": "lock.lock", "target": {"entity_id": "lock.haustuer"}},
        {
            "action": "notify.notify",
            "data": {
                "message": "Hauswacht ({{ state_attr('alarm_control_panel.hauswacht', "
                "'profile_name') | default('–') }}) ist scharf."
            },
        },
    ],
}

OPTIONS = {
    "profiles": {
        "away": {"name": "Abwesend"},
        "night": {"name": "Nacht"},
    }
}


def test_lock_example_is_found_with_profiles() -> None:
    usage = scan(LOCK, ours=OURS, existing=OURS, selects=SELECTS)
    assert usage.uses
    assert usage.entities == ("alarm_control_panel.hauswacht",)
    assert usage.profiles == ("Abwesend", "Nacht")
    assert usage.missing == ()
    assert not usage.event


def test_unrelated_automation_is_not_listed() -> None:
    config = {"triggers": [{"trigger": "state", "entity_id": "binary_sensor.flur"}]}
    assert not scan(config, ours=OURS).uses


def test_event_trigger_counts() -> None:
    config = {"triggers": [{"trigger": "event", "event_type": "hauswacht_event"}]}
    usage = scan(config, ours=OURS)
    assert usage.uses
    assert usage.event


def test_state_condition_arm_service_and_select() -> None:
    config = {
        "conditions": [
            {
                "condition": "state",
                "entity_id": "alarm_control_panel.hauswacht",
                "attribute": "profile_name",
                "state": ["Urlaub", "Nacht"],
            }
        ],
        "actions": [
            {
                "action": "hauswacht.arm",
                "target": {"entity_id": "alarm_control_panel.hauswacht"},
                "data": {"profile": "Abwesend"},
            },
            {
                "action": "select.select_option",
                "target": {"entity_id": "select.hauswacht_profil"},
                "data": {"option": "Zuhause"},
            },
            # fremde Auswahl – kein Profilname
            {
                "action": "select.select_option",
                "target": {"entity_id": "select.radio"},
                "data": {"option": "WDR 2"},
            },
        ],
    }
    usage = scan(config, ours=OURS, selects=SELECTS)
    assert set(usage.profiles) == {"Urlaub", "Nacht", "Abwesend", "Zuhause"}


def test_referenced_by_home_assistant_counts() -> None:
    usage = scan({}, ours=OURS, referenced=["alarm_control_panel.hauswacht", "light.flur"])
    assert usage.entities == ("alarm_control_panel.hauswacht",)


def test_missing_hauswacht_entity() -> None:
    config = {"triggers": [{"trigger": "state", "entity_id": "binary_sensor.hauswacht_alt"}]}
    usage = scan(config, ours=OURS, existing=OURS)
    assert usage.uses
    assert usage.missing == ("binary_sensor.hauswacht_alt",)
    # gibt es (z. B. von einer anderen Integration) – dann nicht „fehlt“
    other = scan(config, ours=OURS, existing=OURS | {"binary_sensor.hauswacht_alt"})
    assert other.missing == ()


def test_template_words_are_not_profiles() -> None:
    config = {
        "conditions": [
            {
                "condition": "template",
                "value_template": "{{ state_attr('alarm_control_panel.hauswacht', "
                "'profile_name') == 'Nacht' and is_state('person.anna', 'home') "
                "and states('alarm_control_panel.hauswacht') == 'armed_night' }}",
            }
        ]
    }
    assert scan(config, ours=OURS).profiles == ("Nacht",)


def test_attribute_names_are_not_profiles() -> None:
    """Forum #73: state_attr(…, 'monitored_sensors') usw. galt als unbekanntes Profil."""
    panel = "alarm_control_panel.hauswacht"
    config = {
        "actions": [
            {
                "action": "notify.send_message",
                "data": {
                    "message": "{{ state_attr('" + panel + "', 'profile_name') }}: "
                    "{{ state_attr('" + panel + "', 'monitored_sensors') | join(', ') }} "
                    "{{ state_attr('"
                    + panel
                    + "', 'bypassed_sensors') }} {{ state_attr('"
                    + panel
                    + "', 'unavailable_sensors') }} {{ is_state_attr('"
                    + panel
                    + "', 'profile_name', 'Nacht') }} {{ state_attr('"
                    + panel
                    + "','profile_name') ~ state_attr('sensor.x', \"eigenes_attribut\") }}",
                },
            }
        ]
    }
    assert scan(config, ours=OURS).profiles == ("Nacht",)


def test_state_word_counts_when_a_profile_has_that_name() -> None:
    config = {
        "conditions": [
            {
                "condition": "template",
                "value_template": "{{ state_attr('alarm_control_panel.hauswacht', "
                "'profile_name') == 'Away' }}",
            }
        ]
    }
    assert scan(config, ours=OURS).profiles == ()
    assert scan(config, ours=OURS, profile_names=["Away", "Night"]).profiles == ("Away",)


def test_unknown_profiles_case_and_id() -> None:
    known = ["Abwesend", "Nacht", "away", "night"]
    assert unknown_profiles(["abwesend", "night", "Urlaub"], known) == ["Urlaub"]


def _ref(**values: object) -> dict[str, object]:
    base: dict[str, object] = {
        "entity_id": "automation.tuer",
        "name": "Haustür abschließen",
        "on": True,
        "profiles": [],
        "missing": [],
    }
    base.update(values)
    return base


def test_findings_unknown_profile() -> None:
    found = automation_findings([_ref(profiles=["Abwesend", "Urlaub"])], OPTIONS)
    assert [f["code"] for f in found] == ["automation_profile_unknown"]
    assert "Urlaub" in found[0]["text"]
    assert found[0]["profile"] is None
    assert found[0]["fixes"] == []


def test_findings_renamed_profile_points_to_profile() -> None:
    after = {"profiles": {"away": {"name": "Weg"}, "night": {"name": "Nacht"}}}
    found = automation_findings([_ref(profiles=["Abwesend"])], after, OPTIONS, "en")
    assert [f["code"] for f in found] == ["automation_profile_renamed"]
    assert found[0]["profile"] == "away"
    assert "Weg" in found[0]["text"]


def test_findings_skip_disabled_automation_and_list_missing() -> None:
    assert automation_findings([_ref(on=False, profiles=["Urlaub"])], OPTIONS) == []
    found = automation_findings([_ref(missing=["sensor.hauswacht_alt"])], OPTIONS)
    assert [f["code"] for f in found] == ["automation_entity_missing"]
