"""Gemeinsame Prüfung der Einstellungen (ADR 0017) – rein, ohne Home Assistant.

Der Assistent schaut die Einstellungen an und sagt, was **nicht zusammenpasst**: Einstellungen,
die nie greifen, sich widersprechen oder laut Messung zu knapp sind. Dieselbe Prüfung läuft an
drei Stellen:

1. live in den Seitenblättern (Profil, Anwesenheit) – schon **vor** dem Speichern, nur Hinweis;
2. in den Prüfhinweisen (nur Befunde der Stufe „Fehler“);
3. im Check-up des Reiters „Assistent“ (ab 0.64.0b3).

Ein Befund::

    {"code": "...", "key": "...", "level": "error" | "warning" | "tip", "profile": id | None,
     "text": "...", "why": "...", "fixes": [Fix, ...]}

- ``text``: was nicht passt, in einem Satz
- ``why``: warum das wichtig ist – mit Messwert, wenn es einen gibt
- ``fixes``: Vorschläge. Ein Vorschlag ändert genau **einen** Wert::

      {"label": "...", "profile": id | None, "path": "entry_delay", "op": "set" | "add" | "remove",
       "value": ..., "weakens": bool}

  ``profile`` = None heißt: allgemeine Einstellung (System). ``weakens`` = der Vorschlag macht
  die Anlage an einer Stelle nachgiebiger (z. B. längere Eingangsverzögerung) – das muss
  ausdrücklich bestätigt werden.

Die Prüfung schaltet nichts und ändert nichts. Was Home Assistant weiß (wer geortet werden kann,
Messwerte der Heimkehr-Beobachtung, Eingangstüren je Profil), kommt als :class:`Facts` herein.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from ..automation import parse_automation
from ..automation_usage import unknown_profiles
from ..profiles import profile_ids, profile_info, profile_infos
from .base import (
    ERROR,
    LEVELS,
    MIN_SAMPLES,
    OP_ADD,
    OP_REMOVE,
    OP_SET,
    TIP,
    WARNING,
    Facts,
    Measured,
    _finding,
    _lang,
)
from .fixes import FIX_KEYS, find_fix, patch
from .presence import USE_AWAY, USE_AWAY_IGNORED, USE_OBSERVE, USE_RETURN, person_uses
from .profile_checks import _away, _delays, _exit, _return
from .system import _system
from .texts import TEXTS


def advise(options: Mapping[str, Any], facts: Facts, language: str = "de") -> list[dict[str, Any]]:
    """Alle Befunde: Fehler zuerst, dann Warnungen, dann Tipps."""
    lang = _lang(language)
    found: list[dict[str, Any]] = []
    for pid in profile_ids(options):
        pname = profile_info(options, pid).name
        found.extend(_away(options, pid, facts, lang, pname))
        found.extend(_return(options, pid, facts, lang, pname))
        found.extend(_delays(options, pid, facts, lang, pname))
        found.extend(_exit(options, pid, lang, pname))
        if parse_automation(options, pid).mixed:
            found.append(
                _finding("automation_mixed", WARNING, lang, key=pid, profile=pid, name=pname)
            )
    found.extend(_system(options, facts, lang))
    return sorted(found, key=lambda f: LEVELS.index(f["level"]))


def automation_findings(
    refs: Iterable[Mapping[str, Any]],
    options: Mapping[str, Any],
    before: Mapping[str, Any] | None = None,
    language: str = "de",
) -> list[dict[str, Any]]:
    """Automationen, die einen Profilnamen oder eine Entität nutzen, die es nicht gibt
    (ADR 0026). ``options``: alle Profile (auch ausgeschaltete); ``before``: gespeicherter Stand
    – ein Name, den es nur dort gibt, wurde gerade umbenannt (Hinweis im Profilblatt)."""
    lang = _lang(language)
    known = [i.name for i in profile_infos(options)] + list(profile_ids(options))
    renamed: dict[str, tuple[str, str]] = {}
    if before is not None:
        now = {i.profile_id: i.name for i in profile_infos(options)}
        for info in profile_infos(before):
            new = now.get(info.profile_id)
            if new is not None and new != info.name:
                renamed[info.name.strip().casefold()] = (info.profile_id, new)
    found: list[dict[str, Any]] = []
    for ref in refs:
        if not ref.get("on", True):
            continue  # ausgeschaltete Automationen stören nicht
        name, eid = str(ref.get("name") or ref.get("entity_id")), str(ref.get("entity_id"))
        for profile in unknown_profiles(ref.get("profiles", ()), known):
            old = renamed.get(profile.strip().casefold())
            if old is not None:
                found.append(
                    _finding(
                        "automation_profile_renamed",
                        WARNING,
                        lang,
                        key=f"{eid}:{profile}",
                        profile=old[0],
                        automation=name,
                        profile_name=profile,
                        new=old[1],
                    )
                )
            else:
                found.append(
                    _finding(
                        "automation_profile_unknown",
                        WARNING,
                        lang,
                        key=f"{eid}:{profile}",
                        automation=name,
                        profile_name=profile,
                    )
                )
        for entity in ref.get("missing", ()):
            found.append(
                _finding(
                    "automation_entity_missing",
                    WARNING,
                    lang,
                    key=f"{eid}:{entity}",
                    automation=name,
                    entity=entity,
                )
            )
    return found


def errors(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Nur die Fehler – die stehen auch in den Prüfhinweisen."""
    return [f for f in findings if f["level"] == ERROR]


__all__ = [
    "ERROR",
    "FIX_KEYS",
    "LEVELS",
    "MIN_SAMPLES",
    "OP_ADD",
    "OP_REMOVE",
    "OP_SET",
    "TEXTS",
    "TIP",
    "USE_AWAY",
    "USE_AWAY_IGNORED",
    "USE_OBSERVE",
    "USE_RETURN",
    "WARNING",
    "Facts",
    "Measured",
    "advise",
    "automation_findings",
    "errors",
    "find_fix",
    "patch",
    "person_uses",
]
