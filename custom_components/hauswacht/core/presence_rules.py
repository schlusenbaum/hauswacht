"""Anwesenheit je Person (ADR 0021) – rein, ohne Home Assistant.

Je Person lässt sich festlegen, welche Signale fürs **Ankommen** und welche fürs **Weggehen**
zählen, und wie Weggehen erkannt wird:

- ``all`` („alle müssen weg sein“, Standard): wie bisher – alle Weggehen-Signale sagen weg, dazu
  ein Beleg (ADR 0015, 0018).
- ``one`` („eines reicht“): Eine Eingangstür war auf, und danach – höchstens im Zeitfenster für
  „Tür + Signal“ – wechselte eines der Weggehen-Signale von „da“ auf „weg“ und ist noch weg.
  Die Tür ersetzt den Beleg. Ohne Tür (abschaltbar, unsicher) reicht der Wechsel allein.

Gespeichert wird nur, was **abweicht**: abgewählte Signale je Spalte, Personen mit „eines
reicht“ und Personen, bei denen keine Tür nötig ist. Wer nichts einstellt, hat
``PersonRules()`` – damit verhält sich alles genau wie vor ADR 0021.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

MODE_ALL = "all"  # „Hauswacht bestätigt“ (alle müssen weg sein, mit Beleg)
MODE_ONE = "one"  # „eines reicht (nach Tür)“
MODE_HA = "ha"  # „Home Assistant entscheidet“ (ADR 0022): eine Entität ist die Wahrheit
MODES = (MODE_ALL, MODE_ONE, MODE_HA)
# Standard-Weg für Personen ohne eigene Einstellung (ADR 0022): neue Installationen "ha",
# bestehende ohne diesen Schlüssel "all" (Verhalten bleibt)
OPT_DEFAULT_WAY = "presence_default_way"
DEFAULT_MIN = 60  # Mindestdauer „weg“ bei „Home Assistant entscheidet“ (Sekunden)
MAX_MIN = 30 * 60

OPT_ARRIVE_OFF = "presence_arrive_off"  # {person: [Signale, die fürs Ankommen nicht zählen]}
OPT_LEAVE_OFF = "presence_leave_off"  # {person: [Signale, die fürs Weggehen nicht zählen]}
OPT_LEAVE_MODE = "presence_leave_mode"  # {person: "one"} – fehlt: "all"
OPT_LEAVE_NO_DOOR = "presence_leave_no_door"
# Richtungssensoren zählen standardmäßig nur fürs Ankommen (ADR 0022) – hier, wer sie auch fürs
# Weggehen will: {person: [Richtungssensoren]}
OPT_LEAVE_ON = "presence_leave_on"  # [Personen, bei denen „eines reicht“ ohne Tür gilt]
# „Home Assistant entscheidet“ je Person (bis 0.66 „eigener Auslöser“):
# {person: {"entity": ..., "away": [Werte], "home": [Werte], "attr": ..., "unknown": bool,
#  "min": Sekunden}} – fehlt "entity", gilt die Person selbst
OPT_TRIGGER = "presence_trigger"
DEFAULT_TRIGGER_AWAY = "off"
UNKNOWN_STATES = frozenset({"unknown", "unavailable", ""})


@dataclass(frozen=True)
class PersonRules:
    arrive_off: frozenset[str] = frozenset()
    leave_off: frozenset[str] = frozenset()
    mode: str = MODE_ALL
    door: bool = True  # nur für „eines reicht“: vorher muss eine Tür auf gewesen sein
    # „Home Assistant entscheidet“ (ADR 0022): diese Entität entscheidet allein
    trigger: str | None = None
    trigger_away: tuple[str, ...] = ()  # Werte, die „weg“ heißen (leer: Standard je Art)
    trigger_home: tuple[str, ...] = ()  # Expertenoption: Werte, die „zuhause“ heißen
    trigger_attr: str | None = None  # Attribut statt des Zustands
    trigger_unknown: bool = False  # Expertenoption: unbekannt/nicht verfügbar zählt als weg
    trigger_min: int = DEFAULT_MIN  # Mindestdauer „weg“ in Sekunden
    leave_on: frozenset[str] = frozenset()  # Richtungssensoren, die auch fürs Weggehen zählen

    def arrives(self, entity_id: str) -> bool:
        return entity_id not in self.arrive_off

    def leaves(self, entity_id: str, direction: bool = False) -> bool:
        """Zählt das Signal fürs Weggehen? Richtungssensoren nur, wenn ausdrücklich gewählt."""
        if direction:
            return entity_id in self.leave_on
        return entity_id not in self.leave_off

    @property
    def is_default(self) -> bool:
        """Verhält sich wie vor ADR 0021 (alle Signale in beiden Spalten, „alle müssen“)."""
        return (
            not self.arrive_off
            and not self.leave_off
            and not self.leave_on
            and self.mode == MODE_ALL
            and self.trigger is None
        )


DEFAULT_RULES = PersonRules()


@dataclass(frozen=True)
class Signal:
    """Ein Signal einer Person: zuhause (True), weg (False), unbekannt (None), seit wann."""

    entity_id: str
    value: bool | None
    since: float


def _entities(value: Any) -> frozenset[str]:
    if not isinstance(value, list):
        return frozenset()
    return frozenset(e for e in value if isinstance(e, str) and e)


_TRACKER_DOMAINS = ("person", "device_tracker")
_ON_OFF_DOMAINS = ("binary_sensor", "input_boolean", "switch")


def parse_values(raw: Any) -> tuple[str, ...]:
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list | tuple):
        return ()
    return tuple(dict.fromkeys(str(v).strip() for v in raw if str(v).strip()))


def default_values(entity_id: str) -> tuple[tuple[str, ...], tuple[str, ...]] | None:
    """Standard je Art der Entität: (zuhause, weg) – ``None``, wenn man Werte angeben muss.

    Person und Tracker: ``home`` heißt zuhause, alles andere (auch eine andere Zone) weg.
    Binärsensor, Schalter, ``input_boolean``: ``on`` zuhause, ``off`` weg.
    """
    domain = entity_id.split(".", 1)[0]
    if domain in _TRACKER_DOMAINS:
        return ("home",), ()
    if domain in _ON_OFF_DOMAINS:
        return ("on",), ("off",)
    return None


def ha_value(raw: Any, rule: PersonRules) -> bool | None:
    """„Home Assistant entscheidet“: True zuhause, False weg, None unklar.

    ``raw`` ist der Zustand der Entität oder der Wert des gewählten Attributs. Regeln:

    - „unbekannt“/„nicht verfügbar“/leer: unklar – außer mit der Expertenoption, dann weg.
    - Mit eigenen Werten für „zuhause“ (Expertenoption): diese zuhause, die „weg“-Werte weg,
      alles andere unklar (ohne „weg“-Werte: alles andere weg).
    - Mit „weg“-Werten: diese weg, alles andere zuhause.
    - Ohne Werte: Standard je Art (siehe ``default_values``); Person/Tracker: nicht ``home`` = weg.
    - Ein Attribut mit einer Liste (z. B. ``in_zones``) passt, wenn eines der Elemente passt.
    """
    items = [str(v) for v in raw] if isinstance(raw, list | tuple) else None
    text = None if raw is None else str(raw)
    if items is None and (text is None or text in UNKNOWN_STATES):
        return False if rule.trigger_unknown else None

    def match(values: tuple[str, ...]) -> bool:
        if items is not None:
            return any(i in values for i in items)
        return text in values

    home, away = rule.trigger_home, rule.trigger_away
    if home:
        if match(home):
            return True
        if not away or match(away):
            return False
        return None
    if away:
        return not match(away)
    defaults = default_values(rule.trigger or "")
    if defaults is None:
        return None  # andere Art: ohne Werte nicht auswertbar
    d_home, d_away = defaults
    if match(d_home):
        return True
    if not d_away or match(d_away):
        return False
    return None


def trigger_value(state: str | None, away: str) -> bool | None:
    """Eigener Auslöser (Kompatibilität): True zuhause, False weg, None unbekannt."""
    if state is None or state in UNKNOWN_STATES:
        return None
    return state != away


def known_persons(options: Mapping[str, Any]) -> tuple[str, ...]:
    """Alle Personen, um die sich Hauswacht kümmert (Beobachtung, Profile aller Bereiche)."""
    found: list[str] = []
    for key in ("homecoming_persons", "reminder_persons", "away_proof_weak"):
        raw = options.get(key)
        if isinstance(raw, list):
            found.extend(p for p in raw if isinstance(p, str) and p.startswith("person."))
    blocks = [options.get("profiles")]
    areas = options.get("areas")
    if isinstance(areas, Mapping):
        blocks.extend(a.get("profiles") for a in areas.values() if isinstance(a, Mapping))
    for profiles in blocks:
        if not isinstance(profiles, Mapping):
            continue
        for profile in profiles.values():
            if not isinstance(profile, Mapping):
                continue
            lists = [profile.get("auto_away_persons")]
            for sub in ("return", "passage"):
                part = profile.get(sub)
                if isinstance(part, Mapping):
                    lists.append(part.get("persons"))
            for items in lists:
                if isinstance(items, list):
                    found.extend(p for p in items if isinstance(p, str) and p.startswith("person."))
    return tuple(dict.fromkeys(found))


def default_way(options: Mapping[str, Any]) -> str:
    way = options.get(OPT_DEFAULT_WAY)
    return way if way in MODES else MODE_ALL


def default_rule(person: str, way: str) -> PersonRules:
    """Regeln einer Person, die nichts eingestellt hat."""
    if way == MODE_HA:
        return PersonRules(mode=MODE_HA, trigger=person)
    return PersonRules(mode=way)


def parse_minimum(raw: Any) -> int:
    if isinstance(raw, bool) or not isinstance(raw, int | float):
        return DEFAULT_MIN
    return max(0, min(MAX_MIN, int(raw)))


def _ha_config(person: str, raw: Any) -> dict[str, Any]:
    """„Home Assistant entscheidet“ aus den Optionen (auch das alte Format bis 0.66)."""
    data = raw if isinstance(raw, Mapping) else {}
    entity = data.get("entity")
    attr = data.get("attr")
    return {
        "trigger": entity if isinstance(entity, str) and "." in entity else person,
        "trigger_away": parse_values(data.get("away")),
        "trigger_home": parse_values(data.get("home")),
        "trigger_attr": attr if isinstance(attr, str) and attr else None,
        "trigger_unknown": data.get("unknown") is True,
        "trigger_min": parse_minimum(data.get("min")),
    }


def parse_presence_rules(
    options: Mapping[str, Any], persons: tuple[str, ...] | None = None
) -> dict[str, PersonRules]:
    """Regeln je Person aus den Optionen.

    Enthalten sind Personen, die etwas abweichend eingestellt haben, und – wenn der Standard-Weg
    „Home Assistant entscheidet“ ist – alle bekannten Personen (``persons`` oder
    ``known_persons``), denn für sie gilt dann die Person-Entität.
    """
    arrive = options.get(OPT_ARRIVE_OFF, {})
    leave = options.get(OPT_LEAVE_OFF, {})
    leave_on = options.get(OPT_LEAVE_ON, {})
    leave_on = leave_on if isinstance(leave_on, Mapping) else {}
    modes = options.get(OPT_LEAVE_MODE, {})
    no_door_raw = options.get(OPT_LEAVE_NO_DOOR, [])
    arrive = arrive if isinstance(arrive, Mapping) else {}
    leave = leave if isinstance(leave, Mapping) else {}
    modes = modes if isinstance(modes, Mapping) else {}
    triggers = options.get(OPT_TRIGGER, {})
    triggers = triggers if isinstance(triggers, Mapping) else {}
    no_door = _entities(no_door_raw)
    way = default_way(options)
    configured = {
        p
        for p in (
            *arrive.keys(),
            *leave.keys(),
            *leave_on.keys(),
            *modes.keys(),
            *no_door,
            *triggers.keys(),
        )
        if isinstance(p, str)
    }
    everyone = set(configured)
    if way != MODE_ALL:
        everyone.update(persons if persons is not None else known_persons(options))
    rules: dict[str, PersonRules] = {}
    for person in sorted(everyone):
        stored = modes.get(person)
        if stored in MODES:
            mode = stored
        elif person in triggers:
            mode = MODE_HA  # bis 0.66: eigener Auslöser ohne gespeicherten Weg
        else:
            mode = way
        extra = _ha_config(person, triggers.get(person)) if mode == MODE_HA else {}
        rule = PersonRules(
            arrive_off=_entities(arrive.get(person)),
            leave_off=_entities(leave.get(person)),
            leave_on=_entities(leave_on.get(person)),
            mode=mode,
            door=person not in no_door,
            **extra,
        )
        if rule != DEFAULT_RULES:
            rules[person] = rule
    return rules


def leaves_by_door(options: Mapping[str, Any]) -> frozenset[str]:
    """Personen, die auch ohne Ortung als weg erkannt werden: „eines reicht“ oder ein eigener
    Auslöser."""
    return frozenset(
        p
        for p, r in parse_presence_rules(options).items()
        if r.mode == MODE_ONE or r.trigger is not None
    )


def triggered(options: Mapping[str, Any]) -> dict[str, PersonRules]:
    """Personen mit eigenem Auslöser."""
    return {p: r for p, r in parse_presence_rules(options).items() if r.trigger is not None}


def dump_presence_rules(rules: Mapping[str, PersonRules], way: str = MODE_ALL) -> dict[str, Any]:
    """Regeln zurück in Optionen (nur Abweichungen vom Standard-Weg, sortiert)."""
    items = sorted(rules.items())
    arrive = {p: sorted(r.arrive_off) for p, r in items if r.arrive_off}
    leave = {p: sorted(r.leave_off) for p, r in items if r.leave_off}
    leave_on = {p: sorted(r.leave_on) for p, r in items if r.leave_on}
    modes = {p: r.mode for p, r in items if r.mode != way}
    no_door = sorted(p for p, r in rules.items() if not r.door)
    triggers: dict[str, Any] = {}
    for p, r in items:
        if r.mode != MODE_HA:
            continue
        data: dict[str, Any] = {}
        if r.trigger and r.trigger != p:
            data["entity"] = r.trigger
        if r.trigger_away:
            data["away"] = list(r.trigger_away)
        if r.trigger_home:
            data["home"] = list(r.trigger_home)
        if r.trigger_attr:
            data["attr"] = r.trigger_attr
        if r.trigger_unknown:
            data["unknown"] = True
        if r.trigger_min != DEFAULT_MIN:
            data["min"] = r.trigger_min
        if data:
            triggers[p] = data
    return {
        OPT_TRIGGER: triggers,
        OPT_ARRIVE_OFF: arrive,
        OPT_LEAVE_OFF: leave,
        OPT_LEAVE_ON: leave_on,
        OPT_LEAVE_MODE: modes,
        OPT_LEAVE_NO_DOOR: no_door,
    }


def person_signals(options: Mapping[str, Any], person: str) -> tuple[str, ...]:
    """Zusatzsignale einer Person (System → Anwesenheit)."""
    raw = options.get("homecoming_signals", {})
    entities = raw.get(person, []) if isinstance(raw, Mapping) else []
    return tuple(e for e in entities if isinstance(e, str))


def all_signals(options: Mapping[str, Any]) -> dict[str, list[str]]:
    """Zusatzsignale aller Personen."""
    raw = options.get("homecoming_signals", {})
    return {
        str(p): [e for e in entities if isinstance(e, str)]
        for p, entities in (raw.items() if isinstance(raw, Mapping) else [])
        if isinstance(entities, list)
    }
