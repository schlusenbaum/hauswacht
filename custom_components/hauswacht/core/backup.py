"""Sichern und wiederherstellen (ADR 0024): Einstellungen als Datei – und wieder zurück.

Rein und ohne Home Assistant. Hinein kommen die Einstellungen (Optionen des Config-Eintrags),
heraus eine Sicherung in Abschnitten; beim Import wird eine Sicherung geprüft, Verweise auf
Entitäten, Geräte und Konten werden gesammelt (zum Zuordnen) und die gewählten Abschnitte in die
jetzigen Einstellungen übernommen.

**Geheimnisse** (PIN-Hashes, Karten, Aktions-Codes) stehen nie lesbar in der Datei: Ohne
Passwort fehlen sie; mit Passwort sind nur sie verschlüsselt (AES-256-GCM, Schlüssel über
scrypt). Beim Import ohne Geheimnisse bleiben die PINs und Karten der Benutzer erhalten, die es
hier schon gibt (gleiche ID).

**Nie übernommen:** die Freigabe der echten Sirenen (``sirens_hardware_enabled``) und
verwandte Bestätigungen – die gibt es nur mit Bestätigung auf diesem System.
"""

from __future__ import annotations

import base64
import copy
import json
import os
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from .sensors import slugify

FORMAT = "hauswacht-backup"
FORMAT_VERSION = 1

# Abschnitte in der Reihenfolge der Oberfläche
SECTIONS: tuple[str, ...] = (
    "sensors",
    "profiles",
    "rules",
    "always_active",
    "sirens",
    "notifications",
    "users",
    "controls",
    "presence",
    "areas",
    "system",
)
SECTION_KEYS: Mapping[str, frozenset[str]] = {
    "sensors": frozenset(
        {
            "zones",
            "sensor_roles",
            "sensor_types",
            "tilt_sensors",
            "vibration_sources",
            "stale_after_hours",
            "stale_overrides",
            "infrastructure",
        }
    ),
    "profiles": frozenset({"profiles"}),
    "rules": frozenset({"rules"}),
    "always_active": frozenset({"always_active"}),
    "sirens": frozenset({"sirens", "siren_tones", "siren_test"}),
    "notifications": frozenset(
        {
            "events",
            "notify_system",
            "notify_in_test_mode",
            "push_disarm",
            "duress_notify",
            "critical_alerts",
            "speech",
        }
    ),
    "users": frozenset(
        {
            "users",
            "pin_salt",
            "pin_digest",
            "code_arm_required",
            "buttons_without_pin",
            "end_alarm_without_pin",
            "card_pin_unlinked",
        }
    ),
    "controls": frozenset({"controls", "card_learn_minutes", "action_codes"}),
    "areas": frozenset({"areas"}),
    "presence": frozenset(),  # über Präfixe, siehe section_of
    "system": frozenset(),  # alles Übrige
}
PREFIXES: tuple[tuple[str, str], ...] = (
    ("presence_", "presence"),
    ("away_proof_", "presence"),
    ("homecoming_", "presence"),
    ("measure_", "presence"),
    ("reminder_", "notifications"),
)
# Nur mit Bestätigung auf diesem System – nie aus einer Datei (Sicherheitsregeln)
NEVER_IMPORT = frozenset({"sirens_hardware_enabled", "sirens_allow_switch", "siren_fire_tone_ok"})
# Abschnitte, deren Einträge auch hinzugefügt werden können (Abschnitt -> Schlüssel)
ADDABLE: Mapping[str, str] = {"sensors": "zones", "profiles": "profiles", "rules": "rules"}
REPLACE = "replace"
ADD = "add"
IMPORTED = {"de": " (importiert)", "en": " (imported)"}

# Geheimnisse je Benutzer und oben (alter Master-PIN)
USER_SECRETS = (
    "pin_salt",
    "pin_digest",
    "duress_salt",
    "duress_digest",
    "tags",
    "tags_disabled",
    "tag_names",
)
TOP_SECRETS = ("pin_salt", "pin_digest")

ENTITY = re.compile(r"^([a-z_]+)\.([a-z0-9_]+)$")
DEVICE_KEYS = frozenset({"device", "device_id"})
USER_KEYS = frozenset({"ha_user"})
# Werte, die wie Entitäts-IDs aussehen, aber keine sind (Dateiendungen, Töne …)
NOT_DOMAINS = frozenset({"mdi"})

SCRYPT_N = 2**15
SCRYPT_R = 8
SCRYPT_P = 1


class BackupError(Exception):
    """Datei unbrauchbar – ``code`` ist der Übersetzungsschlüssel."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def section_of(key: str) -> str:
    for section, keys in SECTION_KEYS.items():
        if key in keys:
            return section
    for prefix, section in PREFIXES:
        if key.startswith(prefix):
            return section
    return "system"


# --- Geheimnisse ------------------------------------------------------------


def split_secrets(options: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Einstellungen ohne Geheimnisse und die Geheimnisse für sich."""
    clean = copy.deepcopy(dict(options))
    secrets: dict[str, Any] = {"top": {}, "users": {}, "action_codes": {}}
    for key in TOP_SECRETS:
        if key in clean:
            secrets["top"][key] = clean.pop(key)
    users = clean.get("users")
    if isinstance(users, dict):
        for uid, data in users.items():
            if not isinstance(data, dict):
                continue
            found = {k: data.pop(k) for k in USER_SECRETS if k in data}
            if found:
                secrets["users"][str(uid)] = found
    codes = clean.get("action_codes")
    if isinstance(codes, dict):
        for cid, data in codes.items():
            if isinstance(data, dict) and "code" in data:
                secrets["action_codes"][str(cid)] = data.pop("code")
    return clean, secrets


def merge_secrets(options: dict[str, Any], secrets: Mapping[str, Any]) -> None:
    """Geheimnisse in Einstellungen einsetzen – nur dort, wo es den Eintrag gibt."""
    top = secrets.get("top")
    if isinstance(top, Mapping):
        for key in TOP_SECRETS:
            if isinstance(top.get(key), str):
                options[key] = top[key]
    users = options.get("users")
    stored = secrets.get("users")
    if isinstance(users, dict) and isinstance(stored, Mapping):
        for uid, found in stored.items():
            if isinstance(users.get(uid), dict) and isinstance(found, Mapping):
                users[uid].update({k: v for k, v in found.items() if k in USER_SECRETS})
    codes = options.get("action_codes")
    stored = secrets.get("action_codes")
    if isinstance(codes, dict) and isinstance(stored, Mapping):
        for cid, code in stored.items():
            if isinstance(codes.get(cid), dict) and isinstance(code, str):
                codes[cid]["code"] = code


def _key(password: str, salt: bytes) -> bytes:
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt  # noqa: PLC0415

    return Scrypt(salt=salt, length=32, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P).derive(
        password.encode()
    )


def encrypt(secrets: Mapping[str, Any], password: str) -> dict[str, str]:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: PLC0415

    salt, nonce = os.urandom(16), os.urandom(12)
    data = AESGCM(_key(password, salt)).encrypt(
        nonce, json.dumps(secrets, sort_keys=True).encode(), FORMAT.encode()
    )
    return {
        "kdf": "scrypt",
        "cipher": "aes-256-gcm",
        "salt": base64.b64encode(salt).decode(),
        "nonce": base64.b64encode(nonce).decode(),
        "data": base64.b64encode(data).decode(),
    }


def decrypt(blob: Mapping[str, Any], password: str) -> dict[str, Any]:
    from cryptography.exceptions import InvalidTag  # noqa: PLC0415
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: PLC0415

    try:
        salt = base64.b64decode(str(blob["salt"]))
        nonce = base64.b64decode(str(blob["nonce"]))
        data = base64.b64decode(str(blob["data"]))
        raw = AESGCM(_key(password, salt)).decrypt(nonce, data, FORMAT.encode())
    except (InvalidTag, KeyError, ValueError) as err:
        raise BackupError("wrong_password") from err
    result = json.loads(raw)
    if not isinstance(result, dict):
        raise BackupError("wrong_password")
    return result


# --- Export -----------------------------------------------------------------


def build_backup(  # noqa: PLR0913 – Kopfangaben als Schlüsselwörter
    options: Mapping[str, Any],
    *,
    sections: Iterable[str],
    version: str,
    created: str,
    instance: str,
    language: str,
    password: str | None = None,
) -> dict[str, Any]:
    """Sicherung bauen. Mit ``password`` kommen die Geheimnisse verschlüsselt mit."""
    wanted = [s for s in SECTIONS if s in set(sections)]
    clean, secrets = split_secrets(options)
    content: dict[str, dict[str, Any]] = {s: {} for s in wanted}
    for key, value in clean.items():
        section = section_of(key)
        if section in content and key not in NEVER_IMPORT:
            content[section][key] = value
    backup: dict[str, Any] = {
        "format": FORMAT,
        "format_version": FORMAT_VERSION,
        "hauswacht_version": version,
        "created": created,
        "instance": instance,
        "language": language,
        "sections": content,
    }
    if password:
        keep = {
            "top": secrets["top"] if "users" in content else {},
            "users": secrets["users"] if "users" in content else {},
            "action_codes": secrets["action_codes"] if "controls" in content else {},
        }
        backup["secrets"] = encrypt(keep, password)
    return backup


# --- Import: prüfen ---------------------------------------------------------


@dataclass(frozen=True)
class Inspection:
    format_version: int
    version: str
    created: str
    same_system: bool
    sections: tuple[str, ...]
    profiles: tuple[tuple[str, str], ...]  # (ID, Name)
    has_secrets: bool


def inspect(raw: Any, *, instance: str) -> Inspection:
    """Aufbau prüfen. Wirft :class:`BackupError` mit Übersetzungsschlüssel."""
    if not isinstance(raw, Mapping) or raw.get("format") != FORMAT:
        raise BackupError("not_a_backup")
    version = raw.get("format_version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise BackupError("not_a_backup")
    if version > FORMAT_VERSION:
        raise BackupError("too_new")
    sections = raw.get("sections")
    if not isinstance(sections, Mapping) or not all(
        isinstance(v, Mapping) for v in sections.values()
    ):
        raise BackupError("not_a_backup")
    profiles = sections.get("profiles", {}).get("profiles", {})
    return Inspection(
        format_version=version,
        version=str(raw.get("hauswacht_version") or ""),
        created=str(raw.get("created") or ""),
        same_system=bool(instance) and raw.get("instance") == instance,
        sections=tuple(s for s in SECTIONS if s in sections),
        profiles=tuple(
            (str(pid), str(p.get("name") or pid))
            for pid, p in (profiles.items() if isinstance(profiles, Mapping) else ())
            if isinstance(p, Mapping)
        ),
        has_secrets=isinstance(raw.get("secrets"), Mapping),
    )


@dataclass(frozen=True)
class Selection:
    """Was übernommen wird: Abschnitt -> ``replace``/``add``; Profile einzeln."""

    sections: Mapping[str, str]
    profiles: frozenset[str] | None = None  # None = alle aus der Datei


def chosen_content(raw: Mapping[str, Any], selection: Selection) -> dict[str, dict[str, Any]]:
    content: dict[str, dict[str, Any]] = {}
    for section, mode in selection.sections.items():
        data = raw["sections"].get(section)
        if section not in SECTIONS or not isinstance(data, Mapping) or mode not in (REPLACE, ADD):
            continue
        part = {k: copy.deepcopy(v) for k, v in data.items() if k not in NEVER_IMPORT}
        if section == "profiles" and selection.profiles is not None:
            stored = part.get("profiles", {})
            part["profiles"] = {pid: p for pid, p in stored.items() if pid in selection.profiles}
        content[section] = part
    return content


@dataclass(frozen=True)
class Reference:
    kind: str  # entity, notify, device, user
    value: str


def references(data: Any) -> set[Reference]:
    """Alle Verweise auf Entitäten, Benachrichtigungsdienste, Geräte und HA-Konten."""
    found: set[Reference] = set()

    def text(value: str, key: str | None) -> None:
        if key in DEVICE_KEYS:
            found.add(Reference("device", value))
            return
        if key in USER_KEYS:
            found.add(Reference("user", value))
            return
        match = ENTITY.match(value)
        if match and match.group(1) not in NOT_DOMAINS:
            kind = "notify" if match.group(1) == "notify" else "entity"
            found.add(Reference(kind, value))

    def walk(value: Any, key: str | None) -> None:
        if isinstance(value, Mapping):
            for k, v in value.items():
                text(str(k), None)
                walk(v, str(k))
        elif isinstance(value, list | tuple):
            for item in value:
                walk(item, key)
        elif isinstance(value, str):
            text(value, key)

    walk(data, None)
    return found


SKIP = None


def apply_mapping(data: Any, mapping: Mapping[str, str | None]) -> Any:
    """Verweise ersetzen; ``None`` = überspringen (aus Listen und Zuordnungen entfernen)."""
    drop = object()

    def walk(value: Any) -> Any:
        if isinstance(value, Mapping):
            result: dict[str, Any] = {}
            for k, v in value.items():
                if k in mapping and mapping[k] is SKIP:
                    continue
                new = walk(v)
                result[mapping.get(k) or k if k in mapping else k] = None if new is drop else new
            return result
        if isinstance(value, list | tuple):
            return [x for x in (walk(i) for i in value) if x is not drop]
        if isinstance(value, str) and value in mapping:
            return drop if mapping[value] is SKIP else mapping[value]
        return value

    return walk(data)


# --- Import: übernehmen -----------------------------------------------------


@dataclass
class Merged:
    options: dict[str, Any]
    notes: list[tuple[str, dict[str, str]]] = field(default_factory=list)  # (Schlüssel, Werte)
    added: dict[str, list[str]] = field(default_factory=dict)  # Schlüssel -> neue IDs


def merge(
    current: Mapping[str, Any],
    content: Mapping[str, Mapping[str, Any]],
    selection: Selection,
    *,
    secrets: Mapping[str, Any] | None = None,
    language: str = "de",
) -> Merged:
    """Gewählte Abschnitte in die jetzigen Einstellungen übernehmen (Kopie)."""
    new = copy.deepcopy(dict(current))
    _, kept = split_secrets(current)  # PINs und Karten, die es hier schon gibt
    result = Merged(options=new)
    remap: dict[str, dict[str, str]] = {"zones": {}, "rules": {}}
    suffix = IMPORTED.get(language, IMPORTED["en"])
    # Erst hinzufügen (neue IDs), damit Profile und Regeln auf die neuen Gruppen zeigen
    for section in ("sensors", "rules", "profiles"):
        if section in content and selection.sections.get(section) == ADD:
            key = ADDABLE[section]
            result.added[key] = _add(new, key, content[section].get(key), remap, suffix)
    for section, data in content.items():
        mode = selection.sections.get(section)
        if mode == ADD:
            continue
        if section == "profiles":
            stored = new.setdefault("profiles", {})
            for pid, profile in (data.get("profiles") or {}).items():
                stored[pid] = profile
            continue
        for key in [k for k in new if section_of(k) == section and k not in NEVER_IMPORT]:
            del new[key]
        new.update(data)
    if "users" in content or "controls" in content:
        merge_secrets(new, kept)  # gleiche Benutzer behalten ihre PINs und Karten
        if secrets is not None:
            merge_secrets(new, secrets)
    _fix_links(new, result)
    return result


def _add(
    new: dict[str, Any],
    key: str,
    items: Any,
    remap: dict[str, dict[str, str]],
    suffix: str,
) -> list[str]:
    stored = new.setdefault(key, {})
    names = {str(v.get("name")) for v in stored.values() if isinstance(v, Mapping)}
    created: list[str] = []
    for old_id, raw in (items or {}).items():
        if not isinstance(raw, Mapping):
            continue
        item: Any = copy.deepcopy(dict(raw))
        name = str(item.get("name") or old_id)
        if name in names:
            name += suffix
        item["name"] = name
        new_id = slugify(name, existing=stored.keys())
        if key == "profiles":
            item["zones"] = [remap["zones"].get(z, z) for z in item.get("zones") or []]
            item["rules"] = [remap["rules"].get(r, r) for r in item.get("rules") or []]
        if key == "rules":
            item = _regroup(item, remap["zones"])
        stored[new_id] = item
        names.add(name)
        created.append(new_id)
        if key in remap:
            remap[key][str(old_id)] = new_id
    return created


def _regroup(value: Any, zones: Mapping[str, str]) -> Any:
    if isinstance(value, Mapping):
        return {
            k: (zones.get(v, v) if k == "group" and isinstance(v, str) else _regroup(v, zones))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_regroup(v, zones) for v in value]
    return value


def _fix_links(new: dict[str, Any], result: Merged) -> None:
    """Verweise auf Gruppen, Regeln, Bereiche und Profile, die es nicht (mehr) gibt."""
    zones = set((new.get("zones") or {}).keys())
    rules = set((new.get("rules") or {}).keys())
    areas = set((new.get("areas") or {}).keys()) | {"main"}
    profiles = new.get("profiles") or {}
    for pid, profile in profiles.items():
        if not isinstance(profile, dict):
            continue
        name = str(profile.get("name") or pid)
        for key, known, note in (
            ("zones", zones, "missing_group"),
            ("rules", rules, "missing_rule"),
        ):
            values = profile.get(key)
            if isinstance(values, list):
                gone = [v for v in values if v not in known]
                if gone:
                    profile[key] = [v for v in values if v in known]
                    result.notes.append((note, {"profile": name, "count": str(len(gone))}))
        area = profile.get("area")
        if isinstance(area, str) and area not in areas:
            profile.pop("area")
            result.notes.append(("missing_area", {"profile": name}))
    for key in ("restart_profiles",):
        value = new.get(key)
        if isinstance(value, dict):
            new[key] = {a: p for a, p in value.items() if p in profiles}
    if isinstance(new.get("reminder_profile"), str) and new["reminder_profile"] not in profiles:
        new.pop("reminder_profile")
        result.notes.append(("missing_reminder_profile", {}))
    codes = new.get("action_codes")
    if isinstance(codes, dict):
        for cid in list(codes):
            code = codes[cid]
            if isinstance(code, dict) and code.get("profile") and code["profile"] not in profiles:
                del codes[cid]
                result.notes.append(
                    ("missing_code_profile", {"code": str(code.get("name") or cid)})
                )
            elif isinstance(code, dict) and not code.get("code"):
                result.notes.append(("code_without_digits", {"code": str(code.get("name") or cid)}))


def summary(current: Mapping[str, Any], merged: Mapping[str, Any]) -> dict[str, list[str]]:
    """Welche Abschnitte sich ändern (geänderte Schlüssel je Abschnitt)."""
    keys = set(current) | set(merged)
    changed: dict[str, list[str]] = {}
    for key in sorted(keys):
        if current.get(key) != merged.get(key):
            changed.setdefault(section_of(key), []).append(key)
    return changed


def suggest(missing: str, candidates: Iterable[str], name: Callable[[str], str]) -> str | None:
    """Vorschlag für eine fehlende Entität: gleiche Domäne, ähnlichster Name."""
    import difflib  # noqa: PLC0415

    domain = missing.split(".", 1)[0]
    pool = [c for c in candidates if c.split(".", 1)[0] == domain]
    if not pool:
        return None
    wanted = missing.split(".", 1)[-1].replace("_", " ")
    scored = sorted(
        pool,
        key=lambda c: (
            -max(
                difflib.SequenceMatcher(
                    None, wanted, c.split(".", 1)[-1].replace("_", " ")
                ).ratio(),
                difflib.SequenceMatcher(None, wanted, name(c).lower()).ratio(),
            )
        ),
    )
    best = scored[0]
    ratio = difflib.SequenceMatcher(None, wanted, best.split(".", 1)[-1].replace("_", " ")).ratio()
    return best if ratio >= 0.6 else None
