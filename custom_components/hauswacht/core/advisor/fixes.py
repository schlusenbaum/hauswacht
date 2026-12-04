"""Vorschlag übernehmen (Check-up, ADR 0017): passenden Vorschlag finden und anwenden."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .base import OP_ADD, OP_SET

# --- Vorschlag übernehmen (Check-up) -----------------------------------------------------------

FIX_KEYS = ("profile", "path", "op", "value")


def find_fix(
    findings: list[dict[str, Any]], wanted: Mapping[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """Den Vorschlag unter den **aktuellen** Befunden suchen.

    Übernommen wird nur, was der Assistent gerade selbst vorschlägt – so lässt sich über diesen
    Weg nichts anderes ändern, und ein veralteter Vorschlag (inzwischen behoben) greift nicht.
    """
    for finding in findings:
        for fix in finding["fixes"]:
            if all(fix.get(k) == wanted.get(k) for k in FIX_KEYS):
                return finding, fix
    return None


def patch(target: dict[str, Any], path: str, op: str, value: Any) -> None:
    """Einen Vorschlag in ein Formular (Profil oder Anwesenheit) eintragen: ``a.b`` = Pfad."""
    *parents, last = path.split(".")
    node = target
    for key in parents:
        child = node.get(key)
        if not isinstance(child, dict):
            child = {}
            node[key] = child
        node = child
    if op == OP_SET:
        node[last] = value
        return
    items = [v for v in node.get(last) or [] if v != value]
    if op == OP_ADD:
        items.append(value)
    node[last] = items
