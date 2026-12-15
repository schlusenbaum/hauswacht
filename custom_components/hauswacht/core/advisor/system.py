"""Allgemeine Prüfungen (ADR 0017): Anwesenheit über alle Profile, Benachrichtigungen."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..away_proof import parse_proof_settings
from ..notify_events import NotifyEvent, enabled
from ..presence_rules import (
    MODE_HA,
    parse_presence_rules,
    triggered,
)
from .base import OP_REMOVE, OP_SET, TIP, WARNING, Facts, _duration, _finding, _fix
from .presence import (
    USE_AWAY_IGNORED,
    _approach_checks,
    _configured_persons,
    _conflicts,
    _default_away,
    _frozen,
    _inverted,
    _way_unset,
    person_uses,
)


def _push_entry(options: Mapping[str, Any], lang: str) -> list[dict[str, Any]]:
    """Push-Knopf an, aber „Tür geöffnet“ aus: die Knöpfe kommen erst mit dem Alarm (0.72)."""
    if options.get("push_disarm") is not True:
        return []
    if enabled(options, NotifyEvent.ENTRY, push_disarm=True):
        return []
    return [_finding("push_entry_off", WARNING, lang, key="push_entry_off")]


FIRE_CLASS_NAMES = {
    "de": {"smoke": "Rauch", "gas": "Gas", "carbon_monoxide": "Kohlenmonoxid", "heat": "Hitze"},
    "en": {"smoke": "smoke", "gas": "gas", "carbon_monoxide": "carbon monoxide", "heat": "heat"},
}


def _fire_stuck(facts: Facts, lang: str) -> list[dict[str, Any]]:
    """Brand-/Hitzemelder seit Stunden „an“: sperrt alle Einbruchsirenen (0.75)."""
    return [
        _finding(
            "fire_stuck",
            WARNING,
            lang,
            key=entity,
            entity=facts.name(entity),
            entity_id=entity,
            kind=FIRE_CLASS_NAMES[lang].get(device_class, device_class),
            duration=_duration(seconds, lang),
        )
        for entity, (seconds, device_class) in sorted(facts.fire_stuck.items())
    ]


def _system(options: Mapping[str, Any], facts: Facts, lang: str) -> list[dict[str, Any]]:
    found = _frozen(facts, lang)
    found.extend(_push_entry(options, lang))
    found.extend(_approach_checks(options, facts, lang))
    found.extend(_conflicts(facts, lang))
    rules = parse_presence_rules(options)
    for person, rule in sorted(triggered(options).items()):
        if rule.trigger == person:
            continue  # die Person selbst: der normale Weg (ADR 0022), kein Hinweis
        found.append(
            _finding(
                "person_trigger",
                TIP,
                lang,
                key=person,
                person=facts.name(person),
                entity=facts.name(rule.trigger or ""),
                state=", ".join(rule.trigger_away or _default_away(rule.trigger)) or "–",
            )
        )
    for person in sorted(facts.geofenced):
        if rules.get(person) is not None and rules[person].mode == MODE_HA:
            continue
        name = facts.name(person)
        found.append(
            _finding(
                "way_ha_suggested",
                WARNING,
                lang,
                key=person,
                person=name,
                fixes=[
                    _fix(
                        "way_ha",
                        lang,
                        profile=None,
                        path="presence_way",
                        op=OP_SET,
                        value=person,
                        person=name,
                    )
                ],
            )
        )
    found.extend(_fire_stuck(facts, lang))
    found.extend(_inverted(options, facts, lang))
    found.extend(_way_unset(options, facts, lang))
    for person in _configured_persons(options):
        if any(kind != USE_AWAY_IGNORED for kind, _pid in person_uses(options, person)):
            continue
        found.append(_finding("presence_unused", TIP, lang, key=person, person=facts.name(person)))
    for person in sorted(parse_proof_settings(options).weak):
        if person not in facts.located:
            continue
        name = facts.name(person)
        found.append(
            _finding(
                "weak_not_needed",
                TIP,
                lang,
                key=person,
                person=name,
                fixes=[
                    _fix(
                        "weak_off",
                        lang,
                        profile=None,
                        path="away_proof_weak",
                        op=OP_REMOVE,
                        value=person,
                        person=name,
                    )
                ],
            )
        )
    return found
