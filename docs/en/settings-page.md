# Settings page "Hauswacht" in the sidebar

[Deutsch](../einstellungsseite.md) | **English**

> The page **shows** the whole setup, and you edit **everything** directly on it. Since 0.63.2 it
> is the **only way** – the former settings dialog is gone. The page switches nothing – the only
> exception is the **siren test** (tab Alarm devices, card "Siren test"), with confirmation and
> for administrators only.

The page **Hauswacht** in the Home Assistant sidebar shows everything at a glance: which sensors
are in which group, in which profile they are armed, who gets which message – and you change it
right there.

- Visible to **administrators** only.
- **Open it:** from the sidebar, from the link in the device info on the Hauswacht device page,
  via **Configure** on the integration (shows a link to here) or directly at
  `/hauswacht-settings` (e.g. `http://homeassistant.local:8123/hauswacht-settings`).
- **Hide instead of switch off** (from 0.61): the page always exists. Under System → **Settings
  page** you only choose whether it is shown in the sidebar. When hidden, you reach it the ways
  above. Every user can also hide it for themselves via "Edit sidebar" in Home Assistant.
- **New here?** In the tab **Documentation**, [How Hauswacht decides](how-hauswacht-decides.md)
  explains the flows in pictures.
- **Explanations right at the field** (from 0.62): in all side sheets – profiles, sensors,
  trigger rules, sirens and notifications, persons, controls, system – the fields have an **ⓘ**.
  Hovering shows the explanation, tapping (phone, tablet) expands it. Where it helps, a sentence
  **"This is how it behaves:"** describes what the setting currently does.

## The tabs

| Tab | Content |
|---|---|
| **Overview** | Check hints (e.g. "profile without recipients") and the state per area; buttons **Print** and **Emergency sheet** as in the card [Hauswacht overview](overview.md) |
| **Assistant** | [Set up by goals](setup-wizard.md#set-up-by-goals-since-0650b1), [check-up](setup-wizard.md#check-up-in-the-assistant-tab-since-0640b3) (what does not fit together, with suggestions to apply one by one) and [“What happens if …?”](setup-wizard.md#what-happens-if--since-0640b4) |
| **Sensors** | All sensors **by sensor group**, with type, state and battery – and one column per profile (matrix, see below). Below that [special sensors](sensors.md#sensors-with-tilt-position-tilted) and [always active](sensors.md#always-active-sensors) |
| **Profiles** | Every profile with groups, rules, times, reaction, recipients and automation |
| **Trigger rules** | Every rule as a sentence and where it applies |
| **Alarm devices** | Sirens with their capabilities and the last test |
| **Notifications** | Recipients per event, speakers, quiet time |
| **People and control devices** | People with rights and credentials (PINs are never shown), PIN rules and master PIN, control devices, action codes |
| **System** | Monitoring, restart, radio silence, radio networks, presence, measurements, automations using Hauswacht, areas, settings page, backup, download configuration |
| **Documentation** | All pages of this documentation with a short description |

The page remembers the last selected tab (in this browser only).

## Documentation straight from the page

Next to every heading – on the page and in every side sheet – there is a small **"?"**. It opens
the documentation in a new window, right at the matching place: the "?" at "Always active" for
example at [always-active sensors](sensors.md#always-active-sensors), the one in the sheet of a
trigger rule at [trigger rules](trigger-rules.md) (in YAML mode at
[expert mode](trigger-rules.md#expert-mode-yaml)).

The tab **Documentation** lists all pages. The links point to the documentation of **exactly the
installed version** (on GitHub, German or English by the language of Home Assistant) – so you
never read about something your version cannot do yet.

## The matrix "sensor × profile"

In the tab **Sensors** every sensor has a row, its sensor group above it. Every profile has a
column:

| Sign | Meaning |
|---|---|
| ✓ | triggers **on its own** in this profile |
| R | only counts in **trigger rules** of this profile |
| – | **excluded** in this profile |
| empty | not monitored in this profile |

Groups with vibration sensors show their [false alarm protection](sensors.md#vibration-sensors)
("alarm at 2 reports in 60 s").

Example: if the motion sensor in the hallway shows **–** in the column "Night", it is excluded at
night – you can walk through the hallway at night without an alarm.

## Editing sensors

The tab **Sensors** has the buttons for editing. A click opens a side sheet on the right; **Save**
applies immediately, **Cancel** or a click next to it discards.

| What | Where | What you set |
|---|---|---|
| **Single sensor** | Click the sensor's **name** in the table | **Sensor group** (move it or take it out), **type**, **always active** and per profile whether it **triggers on its own** there – untick = excluded in this profile (e.g. hallway motion sensor at night). Plus the **radio silence** of this sensor (as general, own value, never check) with observation and "use recommendation" – see [own limit per sensor](sensors.md#own-limit-per-sensor). If the sensor is in its group via a label, change the group via the label on the entity |
| **Sensor group** | "+ Add sensor group" or "Edit" at the group | Name, sensors (search field → click), **type per sensor**, additionally a label. If vibration sensors are included, the **false alarm protection** appears (reports until alarm, time window) with the button "Use recommendation" (2 in 60 s). Deleting also removes the group from all profiles |
| **Sensor with tilt position** | Special sensors → "+ Add tilt position" or "Edit" | Source (search field), optionally an attribute, then for every known value **open / tilted / closed** – type further values and press Enter. Optionally add it to a group right away |
| **Vibration strength** | Special sensors → "+ Add vibration strength" | Sensor (search field, the current value is shown) and threshold; optionally add it to a group right away |
| **Always active** | "Edit" under always active | Tick whole groups, add or remove single sensors. Below that **sirens when triggered while disarmed**: off = only a message; on = alarm with the chosen sirens, tone (burglar tones only), volume and duration |
| **Sensor from a measurement** | Special sensors → "+ Create sensor from a measurement" | Measurement (`sensor.…`, e.g. temperature), name, upper and/or lower limit, hysteresis, type and where to (group or always active). Hauswacht creates a threshold helper for it – see [create a sensor from another sensor](sensors.md#create-a-sensor-from-another-sensor) |

**Finding sensors without knowing their names:** when adding, the list immediately shows all
**suitable** sensors (door, window, motion, vibration, water … as well as locks and garage doors),
sorted by room – ready to click. The search field only narrows the list. Below it are two
switches:

- **Also show other entities** – e.g. binary sensors without a suitable device class
  (connectivity, update …), which are hidden otherwise.
- **Also show sensors that are already in a group** – with the group named ("in Outside").
  Normally hidden, because a sensor belongs to exactly one group.

For special sensors the list shows suitable sources: for the tilt position select helpers and
sensors with values like "tilted" or names with "window", "handle" …; for the vibration strength
number helpers and sensors with "vibration" in their name.

Saved safely:

- **Checked:** every change goes through the same settings rules. A sensor in two groups, a group
  without a name, "tilted" and "closed" for the same value – that is refused with a message at
  the field.
- **Only disarmed:** if an area is armed, the buttons are missing; at the top it says "Changes are
  only possible while all areas are disarmed".
- **Nothing gets overwritten:** if someone changed something on another device
  in the meantime, the page does not save but reloads – then simply try again.
- After saving, Hauswacht reloads its settings (a second or two), then the page shows the new
  state with "✓ Saved."

## Editing profiles

The tab **Profiles** lists every profile with its values; **"Edit"** opens the side sheet,
**"+ Add alarm profile"** an empty one with the usual defaults (30 s delay, 180 s alarm …).

**Explanations right at the field** (from 0.62):

- Every field has an **ⓘ**: hovering shows the explanation, tapping (phone, tablet) expands it.
- Below the most important fields of a section there is the sentence **"This is how it
  behaves:"**. It changes right away when you set something – e.g. "After arming you have 30 s
  to leave. If you then open an entry door, you have 30 s to disarm …".
- Rarely changed fields are hidden at first. The switch **"Show all settings"** at the top of
  the profile (*from 0.67*; replaces the individual "More settings") shows them: icon; duration of
  the alarm reaction and alarm cycles; failed sensors and tampering; tone, volume and speakers;
  schedule; own trigger; settle time; for the passage "which door" and "end". The page remembers
  the choice.
- Fields that only make sense with a switch (exit doors, passage times) only appear when the
  switch is on.

### How a profile is structured

*From 0.67* ([ADR 0023](../entwicklung/adr/0023-profil-und-automatik-schalter.md), German). At
the very top there are three switches: **Profile on**, **Automation on** (see [profile on/off
and automation on/off](profiles.md#profile-onoff-and-automation-onoff)) and **Show all
settings**. Below follow five **collapsible blocks**. Even when collapsed, each block shows in one
line what is set, and a **⚠** if it contains a warning – so you see at a glance where to look:

```text
▾ What is monitored?         3 sensor groups, 14 sensors
▸ What happens on alarm?     2 sirens, 3 min, 3 cycles
▸ In and out                 exit 30 s, entry 30 s, passage on
▸ What switches by itself?   arm 23:00, disarm 06:30, everyone away (2)  ⚠
▸ Name, icon, button, area   Night, Night
```

**Several blocks** may be open at the same time. The page remembers which ones you had open; a
new profile starts with all blocks open. Below the fields there are, as before, the **ⓘ** and the
sentence **"This is how it behaves:"**.

| Block | Content |
|---|---|
| **What is monitored?** | Sensor groups (every sensor triggers on its own), **excluded** – the list shows exactly the sensors of the ticked groups –, trigger rules, "Tilted windows allowed" (only with [sensors with tilt position](sensors.md#sensors-with-tilt-position-tilted)). Below it **When arming:** open sensors, failed sensors, tampering triggers an alarm |
| **What happens on alarm?** | Sirens (those registered under alarm devices), silent alarm, recipients; with "Show all settings" tone, volume, additional speakers, duration of the alarm reaction and maximum alarm cycles |
| **In and out** | Exit and entry delay, [passage](passage.md) (allow, times, which door, sensors on the way) and [exit detection](passage.md#detect-going-out-without-a-pin-exit-detection) |
| **What switches by itself?** | Arm at / disarm at, weekdays, persons ("everyone away"), [confirmation window](profiles.md#confirmation-window); with "Show all settings" schedule and [own trigger](profiles.md#own-trigger-for-all-away) with minimum duration – see [automation](profiles.md#automation). **"Create schedule ↗"** opens the helpers in a new window ("Create helper" → "Schedule"); then **"Refresh list"** – your entries in the profile are kept. Also **On return** (level, own list of persons, time window phone and door, [entry delay after approach](profiles.md#approach-extends-the-entry-delay) – see [On return](profiles.md#on-return)) and **Arm by closing the door** (on/off, exit doors, settle time) |
| **Name, icon, button, area** | Name, button on the alarm panel, area (only with several areas); with "Show all settings" the icon (e.g. `mdi:weather-night`) |

These rules apply: a name is needed and must be unique, every button only
once per area, "On return" (except "Nothing") only with at least one person. **Delete** asks once.

## Editing trigger rules

The tab **Trigger rules** lists every rule as a sentence, below it the profiles in which it applies
("in no profile – no effect" if none). **"Edit"** opens the side sheet, **"+ Add trigger rule"** a
new one with two empty steps. What a trigger rule is: see [trigger rules](trigger-rules.md).

At the top of the sheet you switch between **Form** and **YAML**. Below, while editing, it always
says **what the rule does**, e.g. "front door, then within 90 s group Basement → alarm
immediately" – and what does not fit (e.g. "A sensor is in step 2 and in the step before.").

**Form** – for simple rules:

| Field | Content |
|---|---|
| **Name, result** | Alarm immediately · Entry delay, then alarm · Notification only |
| **Step 1, 2, …** | "What has to happen?" – one of them / all of them / at least … of them; plus sensor groups (ticks) and single sensors (type a name or pick from the list). "Time until the next step" in seconds. Move with ↑ ↓, remove with ✕, "+ Step" for more (up to 10) |
| **Not if before …** | Tick, choose sensors or groups and the period before – see [exception](trigger-rules.md#exception-not-if-before-) |
| **Applies in the profiles** | A tick per profile – the same as "trigger rules" in the profile |

**YAML** – for everything, including complex rules (nested expressions, conditions "only if …").
Structure as in [expert mode](trigger-rules.md#expert-mode-yaml): sensor groups by name, sensors by
entity ID. Example:

```yaml
name: Door then basement
result: alarm
steps:
  - any:
      - sensor: binary_sensor.front_door
    within: 90
  - any:
      - group: Basement
```

- From form to YAML always works. Back to the form only if the rule is simple enough.
- **Complex rules are YAML only** – the "Form" button is greyed out, and the list says
  "(YAML only)".
- **Conditions** ("only if …") are shown in the form; they can only be changed in YAML.
- Only a valid rule is saved: a name is needed and must be unique, no empty step,
  not the same sensor in two consecutive steps. **Delete** asks once and also removes the rule
  from all profiles.

## Editing people

The tab **People and control devices** lists every person with their rights and credentials ("all
rights · PIN · 2 cards"). **"Edit"** opens the side sheet, **"+ Add person"** an empty one. What
people, PINs and rights are: see [users, PINs and lockout](users.md).

| Field | Content |
|---|---|
| **Name** | Suggestions from the Home Assistant accounts. If the person has the same name as an account, they are linked |
| **Active** | Off = the person cannot switch anything (e.g. temporarily blocked) |
| **May …** | arm, disarm, end an alarm. With several areas optionally **per area** – then one box per area |
| **Arm anyway at the keypad** | bypass open sensors, see [arm anyway at the keypad](control-devices.md#arm-anyway-at-the-keypad) |
| **PIN in the alarm card** | e.g. for a wall tablet that is always logged in |
| **Valid from / until** | for guests or tradespeople; outside this time the person is refused |
| **Home Assistant account** | link explicitly (otherwise automatically by name) |
| **PIN** | New PIN and new [duress PIN](users.md#duress-pin), 4 to 8 digits each; empty = keep. Set PINs can be removed here |

- **PINs are never shown** – not even here. The page only shows "PIN set" or "No PIN".
- The [PIN rules](users.md#pin-rules) apply: a PIN must not be another person's
  duress PIN or an action code. If something does not fit, **nothing** is saved and the field
  shows the reason.
- **Delete** asks once.

Further down in the same tab:

| Section | On the page |
|---|---|
| **PIN rules and master PIN** | PIN also to arm, end an alarm without PIN, dashboard buttons despite PIN, PIN in the alarm card for accounts without a person; set or remove the [master PIN](users.md#pins) (never visible) |
| **[Cards, tags and lock IDs](control-devices.md#learning-cards)** | every card with person and state (🟢 active, ⏸️ disabled). **"Edit":** rename, give to another person, disable, delete. **"+ Learn a new card":** hold the card to a keypad or reader – it appears in the sheet by itself (the page checks every 2 seconds) – or type in the number; then choose the person. Random IDs (e.g. phones) are refused. Lock IDs appear the same way when someone unlocks once while everything is disarmed |
| **[Control devices](control-devices.md)** | add, set up, delete – keypad (Zigbee2MQTT device or topic, profile per key, login, emergency key), [keypad (generic)](control-devices.md#keypad-generic) (buttons with a free name, ID for automations, import [ready-made templates](control-devices.md#ready-made-templates) – opens in a new tab; if an **unknown keypad** reported, it is listed at the top of the section with **"Set up"**), [MQTT interface](control-devices.md#mqtt-interface) (base topic, command words, state words), NFC sticker, RFID reader, button (profile per press type; press types of event entities appear by themselves) and door lock (source, Nuki topic or ID sensor, optionally arm when locking). Plus the **learning time for cards** |
| **[Action codes](control-devices.md#action-codes)** | add, change, delete: name, code (2–8 digits), key, keypad, action (event, arm with profile, silent emergency). Only with a keypad. An action code must not equal a PIN – this is checked |

## Editing the system

The tab **System** shows the monitoring state at the top – with the buttons **homecoming
report** and **table** to download the [measurements](observations.md#collect-measurements).
Below it one card per topic with **"Edit"**. From 0.62, every side sheet has an **ⓘ** with an
explanation behind every field and, where it helps, a sentence **"This is how it behaves:"** –
e.g. for the PIN rules ("Disarming on the panel, keypad and by voice only with a PIN. Arming works
without a PIN …"), the radio silence, action codes, the sensor from a value ("Below 5 the sensor
reports "problem", normal again above 6.") and the learning time.

| Card | Content |
|---|---|
| **Behaviour after restart** | Restore the previous state · always armed (with a profile per area) · always disarmed; "continue a running alarm" – see [behaviour after a restart](installation.md#behaviour-after-a-restart) |
| **Sensor radio silence** | General value (hours until "failed", 0 = off) and a table **per sensor**: longest gap, recommendation, own value – click a sensor to give it an own value. See [radio silence](sensors.md#sensor-radio-silence) Below it: since when it measures; **Reset measurement** deletes the measurement of all sensors and starts again |
| **Radio networks and gateways** | Status sensors, e.g. the Zigbee2MQTT bridge – see [radio networks](sensors.md#monitor-radio-networks-and-gateways) |
| **Presence** | *From 0.69:* one row per person with the way (Simple, Advanced, Special) and **Edit** – a sheet only for this person: first the way as a choice card, then only its fields. **+ Person** adds one, **General** contains persons, "When is someone away?", the hint on contradiction and *from 0.71* "refresh location when an entry door opens" – see [three ways per person](profiles.md#three-ways-per-person) |
| **Measurements** | *From 0.69:* "Collect measurements" on/off, keep (default 30 days) and the measurements with report, table and reset – see [measurements](observations.md#collect-measurements) |
| **Automations using Hauswacht** | *From 0.70:* which automations and scripts use Hauswacht, with profile names, warnings and **Open** into the Home Assistant editor – read-only, see [Which automations use Hauswacht?](automations.md#which-automations-use-hauswacht) |
| **Areas** | add, rename, icon, delete (only without profiles) – see [areas](profiles.md#areas) |
| **Settings page** | **Show in the sidebar** on/off. When hidden, only the sidebar entry disappears – the page stays reachable from the device page, "Configure" on the integration and `/hauswacht-settings` |
| **Download configuration** | A file (JSON) for troubleshooting, with placeholders instead of names and secrets – see [Download configuration](#download-configuration) (from 0.65.0b8) |

## Back up and restore

*From 0.68.* Under **System → Back up and restore** you save the settings to a file and restore
them – fully or partly, with mapping of missing entities, preview and "Undo import". All about
it: [back up and restore](backup-and-restore.md).

## Download configuration

*From 0.65.0b8.* At the very bottom of the **System** tab there is the card **"Download
configuration"**. The **⬇ Download** button saves a file `hauswacht-konfiguration-<date>.json`.
It is meant for **troubleshooting**: when Hauswacht does something you did not expect, the file
contains everything needed to understand it – without asking ten times. Attach it e.g. to an
[issue](https://github.com/schlusenbaum/hauswacht/issues) or a forum post.

**What it contains**

| Section | Content |
|---|---|
| `versions` | versions of Hauswacht, Home Assistant and Python |
| `options` | all settings, exactly as stored |
| `overview` | the [system overview](overview.md) with check hints |
| `presence` | **"Who counts as home right now?"** – per person with the reason, per profile what the automation does |
| `decisions` | *from 0.68:* the **latest 50 decisions of the automation**, newest first – including non-actions such as "everyone away, but 'Night' is armed – waiting" or "back, but only away for 4 min (at least 5)". With time (UTC timestamp), profile and reason, no locations. The test card also shows the latest 10 |
| `facts` | what Hauswacht knows from Home Assistant: who can be located, who has a direction signal, frozen locations, entry doors and windows per profile |
| `measurements` | the [measurements](observations.md#measurements-on-the-settings-page) (homecoming, leaving, entries) |
| `findings` | the result of the [check-up](setup-wizard.md) – *from 0.70* without the notes on automations, so their names are not in the file |
| `scenarios` | "What happens if …?" – calculated with your settings |
| `entities` | state of Hauswacht's own entities and of all entities used in the settings (e.g. sensors, trackers, signals): state, last change, integration, selected attributes such as `source_type` or `in_zones` |

**What it does not contain – placeholders instead of real values**

Before saving, Hauswacht replaces everything personal with **placeholders**. The mapping is kept:
the same person has the same name everywhere, also in entity IDs and sentences. So you can see
*which* tracker belongs to *which* person, but not who that is.

| Real | In the file |
|---|---|
| `person.anna`, "Anna", `sensor.handy_von_anna`, "Annas Zimmer" | `person.person_1`, "Person 1", `sensor.handy_von_person_1`, "Person 1s Zimmer" |
| user "Ben Beispiel" | `benutzer_1`, "Benutzer 1" |
| card number `04A1B2C3D4`, card name | `karte_1`, "Kartenname 1" |
| `notify.mobile_app_handy_von_anna` | `notify.empfaenger_1` |
| Wi-Fi name, MQTT topic, device ID, HA account, speaker | `wlan_1`, `topic_1`, `geraet_1`, `konto_1`, `media_player.lautsprecher_1` |
| PIN hashes, salts, action codes | `***` |
| coordinates | never included – only `has_coordinates: true/false` |

The placeholders are German words (`benutzer` = user, `karte` = card, `empfaenger` = recipient,
`geraet` = device, `konto` = account, `lautsprecher` = speaker).

There is deliberately no version without placeholders: such a file easily ends up in a forum by
mistake.

**Please still have a quick look:** names of sensors, zones, areas and profiles stay ("Front
door", "Night"), because they are needed to understand the file. If one of them contains
something personal that is not the name of a person in Home Assistant (e.g. "Grandma Erika's
room"), it stays – change it before passing the file on.

The button only reads – it switches nothing and changes nothing. Only administrators can use it.
Home Assistant's [diagnostics file](overview.md#diagnostics-file-for-bug-reports) still exists; the
new file contains more (state, facts, check-up) and does not remove people but replaces them with
placeholders.

## Editing alarm devices

In the tab **Alarm devices**, **"Edit sirens"** opens the side sheet:

- **Registered sirens** – remove with ✕; below, all other sirens (`siren.…`) to tap. When a
  siren is removed, it also disappears from the profiles and its tone is forgotten.
- **Real siren control enabled** – only then can sirens really sound on an alarm. When **turning
  it on**, a warning and a second tick **"I understand …"** appear; without this tick nothing is
  saved ("Please confirm to enable."). Turning it off works any time without asking.
- **Experts: also allow switches as sirens** – after saving, `switch.…` entities also appear in
  the list (see [create siren from switch](sirens.md#create-siren-from-switch)).

Below in the same tab:

| Card | On the page |
|---|---|
| **[Tone per siren](sirens.md#tone-per-siren)** | "Edit" per siren: the tones the device reports, "automatic" (burglar tone) or an own name. **Fire tones** are blocked; only as an expert with the tick "allow fire tone for intrusion" **and** an explicit confirmation – never for sirens with their own smoke detectors |
| **[Fire lock](sirens.md#fire-protection)** | *From 0.75:* display only – which sensors (smoke, gas, carbon monoxide, heat) Hauswacht watches, whether one is reporting fire right now and whether it sits on the device of a registered siren |
| **[Siren test](sirens.md#siren-test)** | Reminder (off, every 3 / 6 months, yearly) and pre-warning "siren test in 10 seconds". Below it the **test itself**, see below |
| **[Create siren from switch](sirens.md#create-siren-from-switch)** | Choose the switch and confirm it is a pure alarm siren: Hauswacht creates the helper "change device type of a switch" (type siren) and registers the siren. The switch is **not** switched |

### Siren test on the page (real siren!)

At the bottom of the card **Siren test** each siren is listed with its last test (date, ✅ heard,
❌ not heard). How to test:

1. Tick **"I am on site, housemates are informed"**. Only then can the buttons be pressed.
2. Press **Test …** at a siren.
3. Question "The siren will sound quietly for 3 s. Really start?" → **Yes, start** or
   **Cancel**.
4. While it sounds, **Stop** is ready. Battery smoke detectors often react only after a few
   seconds.
5. "Did you hear the siren?" → **Yes, heard** or **No**. The result is stored with the date.

It is the same way as in the [test card](sirens.md#siren-test), which still has it too. Hauswacht
checks all locks in the background – no matter where you start: all areas disarmed, hardware
release on, test mode off, no fire lock, burglar tones only, at most 10 s. If something is
blocked, the card shows the reason (⛔). Only **administrators** may start it.

## Editing notifications

The tab **Notifications** has two buttons:

**"Edit recipients and events"** – all notification settings on one sheet:

| Section | Content |
|---|---|
| **General recipients** | get every event that has no own recipients |
| **Switches** | Also notify in test mode · button "Disarm" in the alarm message · important messages break through "Do not disturb" |
| **Duress PIN silently reports to** | who is notified silently on a duress PIN |
| **Events** | a tick per event (on/off); expand → **own recipients**. On the right it says who gets it – "general recipients" if no own ones are ticked |
| **Reminder** | persons, suggested profile, after how many minutes – see [reminder](notifications.md#reminder-everyone-away-system-disarmed) |

Recipients per **profile** (who is notified on an alarm in this profile) are set in the profile
(section "Reaction on alarm").

**"Own texts"** – below, every event is listed with "Hauswacht's text" or your own text. "Edit"
opens title and text – the first time they show **Hauswacht's text as a template** (e.g.
`Profile {profile} armed ({who}).`), which you simply change. The **preview** with example values
changes as you type. Placeholders like `{sensor}` or `{profile}` are listed below. A typo is
refused, e.g. "Text has an error: unknown placeholder {foo}".

- **"↺ Default text"** resets title and text to the template; save – done.
- Template saved **unchanged** = Hauswacht's text stays (nothing is saved).
- `{text}` is Hauswacht's complete text. A custom text replaces it entirely – on an alarm e.g.
  also the note which sirens are running. To keep it, include `{text}`.

Example:

```text
Title:  Alarm in {area}
Text:   {sensor} triggered at {time} (profile {profile}).
```

More under [custom texts and placeholders](notifications.md#custom-texts-and-placeholders).
**Speech** – further down in the same tab: speakers (default for all events), repetition of the
alarm announcement, quiet hours from–to; per event on/off, announcement or speak, own speakers,
"also during quiet hours" and the text (with preview and "↺ default text"). See
[speech](notifications.md#speech-speakers).

## Choosing entities

*From 0.74.* Wherever you choose entities, the choice looks the same: a **search field** at the
top, below it a list with the **name** and – smaller underneath – the **entity ID**. That way even
entities with the same name can be told apart. The search looks at name and entity ID.

- **Choose several** (list with ticks), e.g. “Sensor in the house” in a profile, the sensors of a
  trigger rule, persons and signals under presence: chosen ones are at the top, untick = removed.
- **Choose one**, e.g. the entity for “everyone away”, the schedule, “Home Assistant decides”, your
  own distance sensor, a new person, adding a siren, “siren from switch” or the mapping when
  restoring: type or click into the field, then click the entry. Empty field =
  nothing chosen (for the distance sensor: search automatically).
- **Not in the list?** Where your own entity is allowed, type its ID into the search field, e.g.
  `binary_sensor.hall_motion`, and pick the entry **“Use “binary_sensor.hall_motion””**. Where
  only certain entities fit (e.g. sensors of a trigger rule), there is no such entry.

Example: Anna looks for the hall motion sensor for “Sensor in the house”. She types `hall` – the
list shows “Hall motion” and “Basement hall motion”, each with its ID underneath. She ticks
`binary_sensor.hall_motion`, done.

Adding sensors to a sensor group has its own list with more details (state, group, “show all”) –
see [Editing sensors](#editing-sensors).

## Good to know

- The page **switches nothing** – no devices, no sirens; the only exception is the
  [siren test](#siren-test-on-the-page-real-siren) with confirmation. It only changes settings, and only
  the ones you save. It only creates helpers when you explicitly want it ("create siren from
  switch", "create sensor from a measurement").
- There is currently no **setup wizard**; a new one on this page is planned – see [setup wizard](setup-wizard.md).
- It shows the state at the time of opening; "Reload" (arrow at the top) fetches the current one.
- The same content is available for printing in the card [Hauswacht overview](overview.md).
- The page also works on a phone; wide tables can be scrolled sideways.
