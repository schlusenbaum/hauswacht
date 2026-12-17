"""Prüfungen je Profil (ADR 0017): alle weg, Bestätigungsfenster, Rückkehr, Ausgang, Verzögerung."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..automation import MAX_AWAY_DELAY, parse_automation
from ..away_proof import parse_proof_settings
from ..exit_detection import parse_exit
from ..presence_rules import (
    MODE_HA,
    leaves_by_door,
    parse_presence_rules,
)
from ..profiles import profile_settings
from ..returning import MAX_APPROACH_DELAY, RETURN_AUTO_ONLY, parse_return
from .base import (
    ERROR,
    MIN_SAMPLES,
    OP_ADD,
    OP_REMOVE,
    OP_SET,
    TIP,
    WARNING,
    Facts,
    Measured,
    _finding,
    _fix,
)
from .texts import LARGEST_HINT, MODE_NAMES

# --- Prüfungen je Profil -------------------------------------------------------------------


def _away(
    options: Mapping[str, Any], pid: str, facts: Facts, lang: str, pname: str
) -> list[dict[str, Any]]:
    weak = parse_proof_settings(options).weak | leaves_by_door(options)
    auto = parse_automation(options, pid)
    if auto.away_entity:
        entity_found = [
            _finding(
                "away_entity",
                WARNING,
                lang,
                key=pid,
                profile=pid,
                profile_name=pname,
                entity=facts.name(auto.away_entity),
                state=auto.away_entity_state,
            )
        ]
        if auto.away_persons:
            entity_found.append(
                _finding(
                    "away_persons_ignored",
                    TIP,
                    lang,
                    key=pid,
                    profile=pid,
                    profile_name=pname,
                    entity=facts.name(auto.away_entity),
                    persons=", ".join(facts.name(p) for p in auto.away_persons),
                    fixes=[
                        _fix(
                            "clear_away_persons",
                            lang,
                            profile=pid,
                            path="automation.auto_away_persons",
                            op=OP_SET,
                            value=[],
                            current=list(auto.away_persons),
                        )
                    ],
                )
            )
        return entity_found
    found = _window_short(options, pid, facts, lang, pname)
    ha = {p for p, r in parse_presence_rules(options).items() if r.mode == MODE_HA}
    for person in auto.away_persons:
        if person in facts.located or person in weak or person in ha:
            continue
        name = facts.name(person)
        found.append(
            _finding(
                "away_never",
                ERROR,
                lang,
                key=f"{pid}:{person}",
                profile=pid,
                profile_name=pname,
                person=name,
                fixes=[
                    _fix(
                        "remove_away_person",
                        lang,
                        profile=pid,
                        path="automation.auto_away_persons",
                        op=OP_REMOVE,
                        value=person,
                        person=name,
                    ),
                    _fix(
                        "allow_weak",
                        lang,
                        profile=None,
                        path="away_proof_weak",
                        op=OP_ADD,
                        value=person,
                        weakens=True,
                        person=name,
                    ),
                ],
            )
        )
    return found


def _window_short(
    options: Mapping[str, Any], pid: str, facts: Facts, lang: str, pname: str
) -> list[dict[str, Any]]:
    """Bestätigungsfenster kürzer, als das Weggehen gemessen dauert (ADR 0022) – nur für
    Personen mit Beleg; „Home Assistant entscheidet“ hat kein Fenster."""
    auto = parse_automation(options, pid)
    rules = parse_presence_rules(options)
    slow = {
        p: need
        for p in auto.away_persons
        if (need := facts.leave_needed.get(p)) is not None
        and need > auto.away_delay
        and not (p in rules and rules[p].mode == MODE_HA)
    }
    if not slow:
        return []
    value = min(max(slow.values()), MAX_AWAY_DELAY)
    persons = ", ".join(f"{facts.name(p)} ({m} min)" for p, m in sorted(slow.items()))
    return [
        _finding(
            "window_short",
            WARNING,
            lang,
            key=pid,
            profile=pid,
            profile_name=pname,
            minutes=auto.away_delay,
            persons=persons,
            fixes=[
                _fix(
                    "window_set",
                    lang,
                    profile=pid,
                    path="automation.auto_away_delay",
                    op=OP_SET,
                    value=value,
                    current=auto.away_delay,
                )
            ],
        )
    ]


def _return(
    options: Mapping[str, Any], pid: str, facts: Facts, lang: str, pname: str
) -> list[dict[str, Any]]:
    back = parse_return(options, pid)
    if not back.active:
        return []
    found: list[dict[str, Any]] = []
    weak = parse_proof_settings(options).weak | leaves_by_door(options)
    for person in back.persons:
        if person in facts.located or person in weak:
            continue
        name = facts.name(person)
        found.append(
            _finding(
                "return_never",
                WARNING,
                lang,
                key=f"{pid}:{person}",
                profile=pid,
                profile_name=pname,
                person=name,
                fixes=[
                    _fix(
                        "remove_return_person",
                        lang,
                        profile=pid,
                        path="return.persons",
                        op=OP_REMOVE,
                        value=person,
                        person=name,
                    ),
                    _fix(
                        "allow_weak",
                        lang,
                        profile=None,
                        path="away_proof_weak",
                        op=OP_ADD,
                        value=person,
                        weakens=True,
                        person=name,
                    ),
                ],
            )
        )
    if back.mode == RETURN_AUTO_ONLY and not parse_automation(options, pid).enabled:
        found.append(
            _finding(
                "auto_only_without_automation",
                ERROR,
                lang,
                key=pid,
                profile=pid,
                profile_name=pname,
            )
        )
    if back.with_door and not facts.entry_doors.get(pid):
        found.append(
            _finding(
                "return_without_door",
                ERROR,
                lang,
                key=pid,
                profile=pid,
                profile_name=pname,
                mode=MODE_NAMES[back.mode][lang],
            )
        )
    if back.extends and not any(p in facts.direction for p in back.persons):
        found.append(
            _finding(
                "approach_without_direction",
                WARNING,
                lang,
                key=pid,
                profile=pid,
                profile_name=pname,
                fixes=[
                    _fix(
                        "approach_off",
                        lang,
                        profile=pid,
                        path="return.approach_delay",
                        op=OP_SET,
                        value=0,
                        current=back.approach_delay,
                    )
                ],
            )
        )
    return found


def _exit(options: Mapping[str, Any], pid: str, lang: str, pname: str) -> list[dict[str, Any]]:
    """Ausgangserkennung (ADR 0014): ohne Eingangsverzögerung wirkungslos, ohne Melder im Haus
    verzögert sie auch einen Einbruch."""
    config = parse_exit(options, pid)
    if not config.enabled:
        return []
    if not profile_settings(options, pid)["entry_delay"]:
        return [_finding("exit_no_delay", ERROR, lang, key=pid, profile=pid, profile_name=pname)]
    if not config.inside:
        return [
            _finding(
                "exit_no_inside",
                WARNING,
                lang,
                key=pid,
                profile=pid,
                profile_name=pname,
                m=config.wait,
            )
        ]
    return []


def _largest(measured: Measured, lang: str) -> str:
    """„Der größte Wert war am …“ – leer, wenn der Zeitpunkt unbekannt ist."""
    return LARGEST_HINT[lang].format(when=measured.when) if measured.when else ""


def _delays(
    options: Mapping[str, Any], pid: str, facts: Facts, lang: str, pname: str
) -> list[dict[str, Any]]:
    delay = profile_settings(options, pid)["entry_delay"]
    found: list[dict[str, Any]] = []
    doors = [
        (door, m)
        for door in facts.entry_doors.get(pid, ())
        if (m := facts.entry_needed.get(door)) is not None and m.count >= MIN_SAMPLES
    ]
    if doors:
        door, measured = max(doors, key=lambda d: d[1].seconds)
        if measured.seconds > delay:
            found.append(
                _finding(
                    "entry_too_short",
                    WARNING,
                    lang,
                    key=pid,
                    profile=pid,
                    profile_name=pname,
                    delay=delay,
                    needed=measured.seconds,
                    longest=measured.longest,
                    count=measured.count,
                    door=facts.name(door),
                    largest=_largest(measured, lang),
                    fixes=[
                        _fix(
                            "set_entry_delay",
                            lang,
                            profile=pid,
                            path="entry_delay",
                            op=OP_SET,
                            value=measured.seconds,
                            weakens=True,
                            current=delay,
                        )
                    ],
                )
            )
    back = parse_return(options, pid)
    if not back.with_door or not facts.entry_doors.get(pid):
        return found
    persons = [
        (p, m)
        for p in back.persons
        if (m := facts.proof_needed.get(p)) is not None and m.count >= MIN_SAMPLES
    ]
    if not persons:
        return found

    # Mit Richtungs-Signal zählt die Eingangsverzögerung nach Annäherung, wenn sie länger ist
    # (0.70.2) – sie gilt nur für Personen, die sich vorher genähert haben
    def needed_over(item: tuple[str, Measured]) -> float:
        person, m = item
        usable = max(delay, back.approach_delay) if facts.approaches(person) else delay
        return m.seconds - usable

    person, measured = max(persons, key=needed_over)
    if needed_over((person, measured)) > 0:
        entry_fix = _fix(
            "set_entry_delay_all" if facts.approaches(person) else "set_entry_delay",
            lang,
            profile=pid,
            path="entry_delay",
            op=OP_SET,
            value=measured.seconds,
            weakens=True,
            current=delay,
        )
        fixes = [entry_fix]
        if facts.approaches(person) and measured.seconds <= MAX_APPROACH_DELAY:
            fixes.insert(
                0,
                _fix(
                    "set_approach_delay",
                    lang,
                    profile=pid,
                    path="return.approach_delay",
                    op=OP_SET,
                    value=measured.seconds,
                    current=back.approach_delay,
                ),
            )
        found.append(
            _finding(
                "proof_too_short",
                WARNING,
                lang,
                key=pid,
                profile=pid,
                profile_name=pname,
                delay=delay,
                needed=measured.seconds,
                longest=measured.longest,
                count=measured.count,
                person=facts.name(person),
                largest=_largest(measured, lang),
                mode=MODE_NAMES[back.mode][lang],
                fixes=fixes,
            )
        )
    return found
