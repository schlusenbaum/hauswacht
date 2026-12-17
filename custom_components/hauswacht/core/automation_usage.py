"""Welche Automationen und Skripte nutzen Hauswacht? (ADR 0026) – rein, ohne Home Assistant.

Hauswacht startet selbst keine Automationen. Viele bauen aber eigene drumherum („Tür abschließen,
wenn scharf“). Diese Prüfung **liest** die Konfiguration einer Automation oder eines Skripts und
sagt:

- welche Hauswacht-Entitäten darin vorkommen (auch in Templates),
- ob sie auf das Ereignis ``hauswacht_event`` reagiert oder es nennt,
- welche **Profilnamen** sie benutzt (Bedingung ``profile_name``, Dienst ``hauswacht.arm``,
  Auswahl „Profil“, Templates mit ``profile_name``),
- welche Entitäten nach Hauswacht aussehen, es aber nicht (mehr) gibt.

Geändert wird nichts. Profilnamen in Templates werden nur grob erkannt: alle Texte in
Anführungszeichen innerhalb von ``{{ … }}``/``{% … %}``, wenn dort ``profile_name`` steht – ohne
Entitäten, Attributnamen und übliche Zustände.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from typing import Any

EVENT = "hauswacht_event"
PROFILE_ATTR = "profile_name"
ARM_SERVICE = "hauswacht.arm"
SELECT_SERVICE = "select.select_option"

# Domänen, in denen Hauswacht Entitäten anlegt
DOMAINS = (
    "alarm_control_panel",
    "binary_sensor",
    "button",
    "event",
    "number",
    "select",
    "sensor",
    "switch",
    "time",
)
_ENTITY = re.compile(r"\b(" + "|".join(DOMAINS) + r")\.([a-z0-9_]+)\b")
_ANY_ENTITY = re.compile(r"^[a-z_]+\.[a-z0-9_]+$")
_JINJA = re.compile(r"\{\{.*?\}\}|\{%.*?%\}", re.S)
_LITERAL = re.compile(r"'([^'\\\n]*)'|\"([^\"\\\n]*)\"")
# Attributname in state_attr(x, 'name') / is_state_attr(x, 'name', …) – nie ein Profilname (0.75)
_ATTR_ARG = re.compile(r"""\b(?:is_)?state_attr\(\s*[^,()]+,\s*(['"])([^'"\n]+)\1""")

# Attribute des Hauswacht-Bedienfelds – in Templates kein Profilname (0.75, Forum #73:
# state_attr(…, 'monitored_sensors') galt als unbekanntes Profil)
PANEL_ATTRIBUTES = frozenset(
    {
        "alarm_cycles",
        "areas",
        "bypassed_sensors",
        "bypassed_until_closed",
        "changed_by",
        "code_arm_required",
        "code_failures",
        "code_format",
        "code_locked_until",
        "exit_detection",
        "guest_until",
        "last_alarm_at",
        "last_contact",
        "last_siren_decision",
        "monitored_sensors",
        "open_rule_sensors",
        "open_sensors",
        "passage",
        "sirens_hardware_enabled",
        "supported_features",
        "tilted_sensors",
        "timer_ends_at",
        "unavailable_sensors",
        "zones",
    }
)

# Texte in Templates, die sicher kein Profilname sind
NOT_NAMES = (
    frozenset(
        {
            "",
            PROFILE_ATTR,
            "profile",
            "phase",
            "test_mode",
            "guest_mode",
            "area",
            "area_name",
            "timer",
            "trigger_sensor",
            "friendly_name",
            "on",
            "off",
            "home",
            "not_home",
            "away",
            "true",
            "false",
            "none",
            "unknown",
            "unavailable",
            "armed",
            "disarmed",
            "arming",
            "pending",
            "triggered",
            "armed_away",
            "armed_home",
            "armed_night",
            "armed_vacation",
            "armed_custom_bypass",
            "locked",
            "unlocked",
            "open",
            "closed",
        }
    )
    | PANEL_ATTRIBUTES
)
_STATE_KEYS = ("state", "to", "from", "not_to", "not_from")


@dataclass(frozen=True)
class Usage:
    """Was eine Automation oder ein Skript von Hauswacht benutzt."""

    entities: tuple[str, ...] = ()
    event: bool = False
    profiles: tuple[str, ...] = ()
    missing: tuple[str, ...] = ()

    @property
    def uses(self) -> bool:
        return bool(self.entities or self.event or self.missing)


def _strings(node: Any) -> Iterator[str]:
    if isinstance(node, str):
        yield node
    elif isinstance(node, Mapping):
        for value in node.values():
            yield from _strings(value)
    elif isinstance(node, (list, tuple)):
        for value in node:
            yield from _strings(value)


def _dicts(node: Any) -> Iterator[Mapping[str, Any]]:
    if isinstance(node, Mapping):
        yield node
        for value in node.values():
            yield from _dicts(value)
    elif isinstance(node, (list, tuple)):
        for value in node:
            yield from _dicts(value)


def _plain(value: Any) -> list[str]:
    """Feste Texte (keine Templates) aus einem Wert oder einer Liste."""
    items = value if isinstance(value, (list, tuple)) else [value]
    return [v for v in items if isinstance(v, str) and v and "{{" not in v and "{%" not in v]


def _targets(item: Mapping[str, Any]) -> set[str]:
    found: set[str] = set()
    for holder in (item, item.get("target"), item.get("data")):
        if isinstance(holder, Mapping):
            found.update(_plain(holder.get("entity_id")))
    return found


def _template_names(text: str, keep: frozenset[str] = frozenset()) -> list[str]:
    """``keep``: Profilnamen (klein) – ein Profil „Away“ zählt, obwohl „away“ sonst ein Zustand
    ist."""
    names: list[str] = []
    for block in _JINJA.findall(text):
        if PROFILE_ATTR not in block:
            continue
        attributes = {name.strip().casefold() for _quote, name in _ATTR_ARG.findall(block)}
        for single, double in _LITERAL.findall(block):
            literal = single or double
            word = literal.strip().casefold()
            if (word in NOT_NAMES and word not in keep) or _ANY_ENTITY.match(literal):
                continue
            if word in attributes and word not in keep:
                continue
            if not any(c.isalnum() for c in literal):
                continue
            names.append(literal)
    return names


def _profiles(config: Any, selects: frozenset[str], keep: frozenset[str]) -> list[str]:
    names: list[str] = []
    for item in _dicts(config):
        if item.get("attribute") == PROFILE_ATTR:
            for key in _STATE_KEYS:
                names.extend(_plain(item.get(key)))
        service = item.get("action") or item.get("service")
        raw = item.get("data")
        data: Mapping[str, Any] = raw if isinstance(raw, Mapping) else {}
        if service == ARM_SERVICE:
            names.extend(_plain(data.get("profile")))
        if service == SELECT_SERVICE and _targets(item) & selects:
            names.extend(_plain(data.get("option")))
    for text in _strings(config):
        names.extend(_template_names(text, keep))
    return list(dict.fromkeys(names))


def scan(  # noqa: PLR0913
    config: Any,
    *,
    ours: frozenset[str],
    existing: frozenset[str] = frozenset(),
    selects: frozenset[str] = frozenset(),
    referenced: Iterable[str] = (),
    profile_names: Iterable[str] = (),
) -> Usage:
    """Eine Automation/ein Skript lesen.

    - ``ours``: Entitäten von Hauswacht
    - ``existing``: alle Entitäten, die es gibt (für „gibt es nicht mehr“)
    - ``selects``: die Auswahl-Entitäten „Profil“ von Hauswacht
    - ``referenced``: was Home Assistant selbst als benutzt meldet
    - ``profile_names``: die Profilnamen – übliche Zustandswörter („away“, „home“ …) zählen in
      Templates nur, wenn ein Profil so heißt
    """
    named: set[str] = {e for e in referenced if e in ours}
    missing: set[str] = set()
    event = False
    for text in _strings(config):
        if EVENT in text:
            event = True
        for domain, object_id in _ENTITY.findall(text):
            entity_id = f"{domain}.{object_id}"
            if entity_id in ours:
                named.add(entity_id)
            elif object_id.startswith("hauswacht") and entity_id not in existing:
                missing.add(entity_id)
    keep = frozenset(n.strip().casefold() for n in profile_names)
    profiles = _profiles(config, selects, keep) if (named or event) else []
    return Usage(
        entities=tuple(sorted(named)),
        event=event,
        profiles=tuple(profiles),
        missing=tuple(sorted(missing)),
    )


def unknown_profiles(used: Iterable[str], known: Iterable[str]) -> list[str]:
    """Profilnamen, die es nicht gibt (Name oder ID, Groß-/Kleinschreibung egal)."""
    wanted = {k.strip().casefold() for k in known}
    return [name for name in used if name.strip().casefold() not in wanted]
