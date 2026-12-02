# Back up and restore

[Deutsch](../sichern-und-wiederherstellen.md) | **English**

*From 0.68.* Hauswacht saves your settings to **one file** and restores them – completely or in
parts. You find it on the [settings page](settings-page.md) under **System → Back up and
restore**.

What for?

- **Backup before an experiment:** Anna rebuilds her profiles. She creates a backup first – if
  she does not like the result, she restores it.
- **Moving:** Ben sets up Home Assistant again. He restores the backup and maps the sensors that
  now have different names.
- **Template for others:** Carla gives her sister her profiles and rules as an example – without
  PINs and cards.

A Home Assistant backup also includes Hauswacht, but only all or nothing and only for the same
system. "[Download configuration](settings-page.md#download-configuration)" is something else:
that file is for troubleshooting, with placeholders instead of real names, and cannot be
restored.

## What is in the file

- **Only settings**, in sections: sensor groups and sensors, profiles, trigger rules, always
  active, sirens, notifications and speech, users and rights, control panels and action codes,
  presence, areas, system.
- **Not** included: measurements (homecoming observation, leaving, radio silence), the current
  state (armed/disarmed, guest mode, test mode) and coordinates.
- **Never** included: the **enabling of the real sirens**. It only exists on the system itself,
  with confirmation – even after restoring, the enabling set there stays as it is.
- **PINs, cards and action codes** only if you tick "Include PINs, cards and action codes" when
  creating – and only **encrypted** with a password (at least 8 characters). Without the password
  nobody can read them, not even you. The rest of the file stays readable.

> The file contains names, entity IDs and your routines. Only give it to people you want to show
> this to. For an example for others: do not include PINs and cards.

## Create a backup

1. **System → Back up and restore → Create backup.**
2. Choose sections (default: all).
3. If wanted: tick "Include PINs, cards and action codes" and enter the password twice.
4. **Download file** – it is called `hauswacht-sicherung-<date>.json`.

## Restore a backup

Only for administrators, and only while **all areas are disarmed**. Nothing is switched, and
nothing is created or changed in Home Assistant.

1. **Choose file.** Hauswacht checks it and tells you when and from which version it is and
   whether it comes from **this** system.
2. **Select.** One tick per section, profiles one by one.
   - **Replace** swaps the section. For profiles only the chosen ones are replaced – your other
     profiles stay.
   - **Add** (for sensor groups, profiles and rules) keeps yours and adds those from the file.
     Equal names get "(imported)"; profiles and rules then point to the newly added groups.
   - If the file contains PINs and cards, you enter the password here. **Without the password**
     the PINs and cards of users that already exist here are kept; new users have no PIN.
3. **Map.** Entities, devices, notifications and Home Assistant accounts from the file that do
   not exist here are mapped to an existing one – Hauswacht suggests one with a similar name – or
   **skipped**: then the entry is dropped (e.g. the sensor from the group). On the same system
   the list is usually empty.
   *Example:* the file contains `binary_sensor.haustuer`, here the sensor is called
   `binary_sensor.haustuer_kontakt` – Hauswacht suggests it.
4. **Preview.** Which sections change, what is added, what is dropped (e.g. "profile 'Away':
   1 sensor group is missing") and which new warnings the [check-up](setup-wizard.md) would
   have afterwards. Only **Apply** writes.

## Undo

Before applying, Hauswacht saves the **current** state. Under **System → Back up and restore**
you then find **Undo import** – it brings back the state before the last import (also only while
everything is disarmed). Whatever you changed since then is lost. Only the state before the
**last** import is kept.

## Versions

- Backups exist from 0.68 (format 1). Older Hauswacht versions could not create any.
- A backup from a **newer** Hauswacht version is refused: "Please update Hauswacht first."
- Backups from older versions from 0.68 on are converted on restore like on an update.

Technical background: [ADR 0024](../entwicklung/adr/0024-sichern-und-wiederherstellen.md)
(German).
