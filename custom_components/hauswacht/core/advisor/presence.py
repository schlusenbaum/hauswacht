"""Prüfungen rund um Personen und Anwesenheit (ADR 0017, 0022, 0025, 0028)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..automation import parse_automation
from ..homecoming import measuring
from ..presence_rules import (
    MODE_ALL,
    OPT_DEFAULT_WAY,
    default_values,
    parse_presence_rules,
)
from ..profiles import profile_ids, profile_info
from ..returning import parse_return
from .base import OP_ADD, OP_REMOVE, OP_SET, TIP, WARNING, Facts, _duration, _finding, _fix
from .texts import CONFLICT_WORDS, ON_OFF, SAYS


def _frozen(facts: Facts, lang: str) -> list[dict[str, Any]]:
    return [
        _finding(
            "location_frozen",
            WARNING,
            lang,
            key=entity,
            person=facts.name(person),
            entity=facts.name(entity),
            duration=_duration(seconds, lang),
        )
        for person in sorted(facts.frozen)
        for entity, seconds in sorted(facts.frozen[person].items())
    ]


USE_AWAY = "away"  # „Scharf, wenn alle weg“
USE_AWAY_IGNORED = "away_ignored"  # angehakt, aber das Profil hat einen eigenen Auslöser
USE_RETURN = "return"  # „Bei Rückkehr“
USE_OBSERVE = "observe"  # Heimkehr-Beobachtung


def person_uses(options: Mapping[str, Any], person: str) -> list[tuple[str, str | None]]:
    """Wofür die Anwesenheit einer Person zählt: (Art, Profil-ID oder None)."""
    uses: list[tuple[str, str | None]] = []
    for pid in profile_ids(options):
        auto = parse_automation(options, pid)
        if person in auto.away_persons:
            uses.append((USE_AWAY_IGNORED if auto.away_entity else USE_AWAY, pid))
        back = parse_return(options, pid)
        if back.active and person in back.persons:
            uses.append((USE_RETURN, pid))
    observed = options.get("homecoming_persons", [])
    if measuring(options) and isinstance(observed, list) and person in observed:
        uses.append((USE_OBSERVE, None))
    return uses


def _configured_persons(options: Mapping[str, Any]) -> list[str]:
    """Personen, für die unter Anwesenheit etwas eingestellt ist (Signale oder Regeln)."""
    signals = options.get("homecoming_signals", {})
    found = [p for p, e in signals.items() if e] if isinstance(signals, Mapping) else []
    found.extend(parse_presence_rules(options))
    return sorted({p for p in found if isinstance(p, str)})


def _default_away(entity_id: str | None) -> tuple[str, ...]:
    """Standard-„weg“-Werte einer Entität (z. B. „off“ bei einem Schalter) – für die Anzeige."""
    defaults = default_values(entity_id or "")
    return defaults[1] if defaults is not None else ()


def _approach_checks(options: Mapping[str, Any], facts: Facts, lang: str) -> list[dict[str, Any]]:
    """Annäherung (ADR 0028): flatternder Richtungssensor, Annäherung ohne Entfernung."""
    found: list[dict[str, Any]] = []
    for person, count in sorted(facts.approach_noise.items()):
        found.append(
            _finding(
                "approach_noise",
                WARNING,
                lang,
                key=f"approach_noise:{person}",
                person=facts.name(person),
                count=count,
            )
        )
    for pid in profile_ids(options):
        back = parse_return(options, pid)
        if not back.extends:
            continue
        for person in back.persons:
            if person in facts.direction and person in facts.no_distance:
                found.append(
                    _finding(
                        "approach_no_distance",
                        TIP,
                        lang,
                        key=f"approach_no_distance:{pid}:{person}",
                        profile=pid,
                        person=facts.name(person),
                        profile_name=profile_info(options, pid).name,
                    )
                )
    return found


def _inverted(options: Mapping[str, Any], facts: Facts, lang: str) -> list[dict[str, Any]]:
    """„Werte verdreht?“ (Nachtrag 0.68): an/aus-Entität widerspricht der Person seit 10 min."""
    rules = parse_presence_rules(options)
    found = []
    for person, (inverted, raw) in sorted(facts.inverted.items()):
        rule = rules.get(person)
        if rule is None or rule.trigger is None:
            continue
        name = facts.name(person)
        hw_home = (raw == "on") != inverted  # was Hauswacht daraus liest
        found.append(
            _finding(
                "values_inverted",
                WARNING,
                lang,
                key=person,
                person=name,
                entity=facts.name(rule.trigger),
                state=ON_OFF[lang].get(raw, raw),
                says=SAYS[lang][hw_home],
                person_says=SAYS[lang][not hw_home],
                fixes=[
                    _fix(
                        "invert_off" if inverted else "invert_on",
                        lang,
                        profile=None,
                        path="presence_invert",
                        op=OP_REMOVE if inverted else OP_ADD,
                        value=person,
                        person=name,
                    )
                ],
            )
        )
    return found


def _way_unset(options: Mapping[str, Any], facts: Facts, lang: str) -> list[dict[str, Any]]:
    """Ältere Installation: Personen ohne gewählten Weg laufen still über „Erweitert“."""
    if OPT_DEFAULT_WAY in options:
        return []
    rules = parse_presence_rules(options)
    unset = [p for p in facts.persons if (rule := rules.get(p)) is None or rule.is_default]
    if not unset or any(r.mode != MODE_ALL for r in [rules.get(p) for p in unset] if r):
        return []
    names = ", ".join(facts.name(p) for p in unset)
    return [
        _finding(
            "way_unset",
            TIP,
            lang,
            key="way_unset",
            persons=names,
            fixes=[
                _fix(
                    "way_ha",
                    lang,
                    profile=None,
                    path="presence_way",
                    op=OP_SET,
                    value=p,
                    person=facts.name(p),
                )
                for p in unset
            ],
        )
    ]


def _conflicts(facts: Facts, lang: str) -> list[dict[str, Any]]:
    """Rückblick „Hinweis bei Widerspruch“ (ADR 0022)."""
    found = []
    for key, item in sorted(facts.conflicts.items()):
        direction = str(item.get("direction"))
        words = CONFLICT_WORDS.get(str(item.get("reason") or ""), CONFLICT_WORDS[""])
        found.append(
            _finding(
                "presence_conflicts",
                WARNING if direction == "hw_away" else TIP,
                lang,
                key=key,
                person=facts.name(str(item.get("person"))),
                count=item.get("count", 0),
                minutes=facts.conflict_minutes,
                what=CONFLICT_WORDS.get(direction, CONFLICT_WORDS[""])[lang],
                reason=words[lang],
                longest=round(int(item.get("longest", 0)) / 60),
                tip=CONFLICT_WORDS[f"tip_{direction}"][lang]
                if f"tip_{direction}" in CONFLICT_WORDS
                else "",
            )
        )
    return found
