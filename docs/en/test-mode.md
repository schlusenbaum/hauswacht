# Test mode and test card

[Deutsch](../testmodus.md) | **English**

In **test mode** everything runs as in an emergency – arming, delays, alarm, notifications – but:

- **Sirens are never controlled**, not even with the hardware enabled. This is enforced
  technically, not just displayed.
- Alarms are marked as test alarms.
- Notifications and announcements only if "Also notify in test mode" is on; the title then starts
  with "[TEST]", announcements with "Test.".
- Test mode can only be switched while all areas are disarmed. It is kept across a restart.

Switch: `switch.hauswacht_test_mode` or at the top of the test card.

## Card "Hauswacht Test"

![Card Hauswacht Test](../images/test-karte.png)

Edit dashboard → **Add card** → **"Hauswacht Test"** – or in YAML:

```yaml
type: custom:hauswacht-test-card
title: Test   # optional
```

At the top the card shows the state of the system with the profile (with a countdown during the
entry and exit delay), below that the **trigger rules of the active profile** ("not started" or
"step 1 of 2 fulfilled · 85 s") and **all sensors** with room, real state and buttons:

| Kind of sensor | Buttons |
|---|---|
| door, window, opening, garage door | **Open** / **Closed** |
| [sensors with tilt position](sensors.md#sensors-with-tilt-position-tilted) | **Open** / **Tilted** / **Closed** |
| motion, presence, occupancy | **Motion** / **Clear** |
| tamper | **Tamper** / **OK** |
| vibration | **Vibration** / **Calm** (the false alarm protection counts along) |
| all | **Gone** (unavailable), **Real** (back to the real value) |

Below each sensor it says what Hauswacht is currently doing with it:

| Hint | Meaning |
|---|---|
| monitored | triggers in the active profile |
| not in the active profile | is ignored (e.g. basement with the profile "Home") |
| only in trigger rules: … | belongs only to these trigger rules in the active profile |
| bypassed | was open when arming ("Arm anyway"); not monitored until disarming |
| bypassed until closed | was open when an alarm was ended or after a restart; monitored again only after **Closed** |
| always active | reports even when disarmed |
| tamper triggers alarm / message only | depending on the profile; when disarmed always just a message |

At the top of the card:

- **Test mode** on/off.
- **All real** – resets all simulated sensors.
- **Reset failed attempts (N)** – resets the counter of wrong PIN/card entries and a running
  [lockout](users.md#lockout-after-wrong-entries). Administrators only, only clickable if there
  are failed attempts; during a lockout it says "locked".

## How the simulation works

- Simulating is **only possible in test mode**.
- The simulated state applies **only to Hauswacht**: arming, open sensors, entry delay, alarm,
  tampering, failure – all as real. The device and its state in Home Assistant stay unchanged,
  **other automations notice nothing**.
- As long as a sensor is simulated, its real state does not count for Hauswacht (the card still
  shows it). "Real" takes over the real value – if the window is really open and the system is
  armed, this then causes a test alarm.
- **Test mode off = everything real again.** After a restart, simulations are gone too.
- **Sensors in the house** of exit detection (*from 0.66.0b10*): the card shows the sensors in the
  house of the **selected or armed profile** – if you change the profile, the list changes with it.
  If the sensor is not an alarm sensor anyway, it says "sensor in the house for 'detect going out
  without a PIN' – triggers nothing itself", otherwise as an addition. Simulated "on" counts like a
  real one: this way you can play through going out – sensor in the house "on", door open, then
  set the person to "away" under "Testing presence"
  ([exit detection](passage.md#detect-going-out-without-a-pin-exit-detection)).
  *From 0.66.0b13* the card shows below the state what exit detection is doing right now:
  automatic passage or silent waiting time, the time left, who is watched and whose phone has
  been saying "away" for how many seconds.

The same as actions:

```yaml
action: hauswacht.simulate_state
target:
  entity_id: alarm_control_panel.hauswacht
data:
  sensor: binary_sensor.front_door_contact
  state: "on"        # on · off · unavailable · real
```

`hauswacht.simulate_trigger` (trigger a sensor briefly) and `hauswacht.simulate_reset` (all back)
exist as well.

## Testing presence

The profile automation arms when **everyone is away** and disarms when someone **comes back**
(see [Profiles → Automation](profiles.md#automation)). So you can try this without actually
leaving the house, the test card shows a **"Presence"** block below the sensors.

### What you see (always, even without test mode)

One line per person: **home**, **away** or **unknown** – and why. Examples:

| Display | Meaning |
|---|---|
| Leo: **home** – home according to: Leo iPhone Wi-Fi | At least one signal says "home". |
| Mia: **away** – Proof: fresh location outside (14:32) | A fresh, accurate location is outside the home zone. |
| Martin: **away** – Proof: door + signal (uncertain) | The door opened, then the signal reported "away" (only if allowed for him). |
| Anna: **away** – Proof: door + one of the signals | "Detect leaving: one is enough (after a door)" – the door opened, then one of her leaving signals reported "away" (from 0.66.0b1). Without "after a door" it says "one of the signals (no door, uncertain)". |
| Leo: **home** – all signals "away", but no proof | Everything says "away", but there is no proof. For Hauswacht he still counts as **not away**. |
| Ben: **away** – Home Assistant decides, state "not_home" | *From 0.67:* ["Home Assistant decides"](profiles.md#home-assistant-decides) applies to Ben. The chosen value says "away", and has done so for the minimum duration. |
| Ben: **home** – Home Assistant says "away" ("not_home") – minimum duration until 08:01 | *From 0.67:* the value says "away", but not for long enough yet. At 08:01 Ben counts as away if nothing changes until then. |
| Anna: **home** – … ⚠ Anna: Home Assistant has been saying "away" for 12 min, Hauswacht not yet. Reason: Anna iPad Wi-Fi still says "home". | *From 0.67:* [hint on contradiction](profiles.md#hint-on-contradiction) – Home Assistant and Hauswacht have disagreed for longer than the threshold. The second line gives the reason and a tip. |
| Mia: **unknown** – unclear: Mia iPhone (unknown) | A signal currently delivers nothing usable. *From 0.66.0b13* its real state is shown in brackets – e.g. `unknown` or `unavailable` (often shortly after a restart) or "does not exist" if the entity is missing (renamed or deleted). |

Above that, **for each profile with automation or "On return"**, one line about what is going on:

| Display | Meaning |
|---|---|
| **Away** – arms when everyone is away. Not away yet: Leo, Mia | The automation is waiting. These people do not count as away yet. |
| **Away** – confirmation window running (4:12 left) | *From 0.67:* the last person has a first "away", the confirmation is still missing. If it comes within the window, the profile is armed at once; otherwise the window expires ([confirmation window](profiles.md#confirmation-window)). |
| **Away** – is armed (automatically). On return: disarm with door proof | The profile is armed. "(automatically)" means the automation switched it on. |
| **Away** – is armed. On return: disarm with door proof – homecoming seen, waiting for the door (4:30 left) | Someone came home. If an entry door opens within that time, the system disarms. |
| **Away** – entry delay running. On return: … – door seen, waiting for a homecoming (4:50 left) | The door opened. If someone from the list comes home within that time, the system disarms. |
| **Away** – is armed. On return: disarm, only if armed automatically – does not apply now, because armed by hand | With this setting a homecoming only disarms if the automation armed the system. |
| **Away** – not needed, "Night" is armed | Another profile is armed. The automation never switches over another profile. *From 0.68:* if "Night" ends by itself, it is checked again. |

### Latest decisions

*From 0.68.* Below the persons the card shows the **latest 10 decisions of the automation**,
newest first – including what it did **not** do, with the reason. This lets you find out
afterwards why the system was not armed or not disarmed. *From 0.70.1* they survive a restart
(only time, profile, reason and persons – no locations). Examples:

| Display | Meaning |
|---|---|
| 07:30 · **Away** – another profile ended – “everyone away” checked again | "Night" ended at 07:30, everyone was already away. |
| 06:46 · **Away** – everyone away, but “Night” is armed – waiting until it ends | Anna and Ben left at 06:45, "Night" was still armed. |
| 17:12 · **Away** – Ben is back, but was only away for 4 min (at least 5) – nothing switched | The [minimum time away](profiles.md#minimum-time-away) was not reached. |
| 08:05 · **Away** – armed (everyone away) 🧪 | 🧪 = in test mode. |

All latest 50 decisions are in [download configuration](settings-page.md#download-configuration)
(section `decisions`).

You find the same state on the settings page under **System → Presence** ("Who counts as home
right now?"). There it is the state when the page was opened.

### Simulating presence (test mode only)

In test mode each person has these buttons:

| Button | What Hauswacht then assumes |
|---|---|
| **Home** | The person is home. |
| **Away** | The person is away **and** there is proof. Counts for "everyone away". |
| **Away without proof** | All signals say "away", but without proof. Does **not** count as away – this is how you check that Hauswacht does not arm too early. |
| **Approaching** | The person is away and is coming back right now. Use it to test "On return" and the longer entry delay when approaching. |
| **Real** | Simulation for this person off – the real state applies again. |

The active button is highlighted. As with sensors: **the simulation only affects Hauswacht.**
The persons in Home Assistant and all other automations stay unchanged. **Test mode off** or a
**restart** resets everything to "Real".

**The buttons simulate the result, not the sensor.** "Away" always means "away" – even if
["invert values (on = away)"](profiles.md#three-ways-per-person) is ticked for the person. The
tick only applies when Hauswacht reads the **real** value of an entity. To test inverting,
switch the entity itself, e.g. a helper "Ben home": with the tick, **on** then counts as away and
**off** as home.

**Simulated doors count like real ones:** if you set an entry door to **Open** in the card in
test mode (or trigger it briefly), this also counts for "On return" (door proof, passage) and as
proof for "away" (door + signal). This way you can play through the whole homecoming.

*From 0.67* the profile is armed **at once** as soon as everyone is surely away – there is no
waiting time any more. Simulated **Away** counts as confirmed at once. With **"Away without
proof"** the confirmation window opens without the confirmation arriving; the button **"End
confirmation window"** lets it expire at once, as if the time had run out.

**Example – arm when everyone is away:**

1. Test mode on.
2. Press **Away** for every person → as soon as the last person is away, the profile is armed at
   once (test mode: no siren).
3. Counter-check: press **Away without proof** for the last person → "confirmation window
   running"; **End confirmation window** → not armed, message "not armed automatically".
4. Homecoming with "On return: disarm with door proof": **Open** the front door in the card →
   the entry delay runs, the profile line says "door seen, waiting for a homecoming".
   Then press **Home** for yourself → disarmed. The order does not matter: first **Home**,
   then the door works just as well.
5. Use **Approaching** before the door to test the longer entry delay when approaching.
6. Test mode off → everything real again.

**Example – no proof:** Set everyone to **Away without proof** → the profile line still says
"Not away yet: …". That is how it should be: without proof there is no automatic arming.

Time-based automations (time of day) cannot be simulated yet.

The same as actions:

```yaml
action: hauswacht.simulate_presence
target:
  entity_id: alarm_control_panel.hauswacht
data:
  person: person.niklas
  state: away        # home · away · away_no_proof · approaching · real
```

```yaml
action: hauswacht.skip_wait
target:
  entity_id: alarm_control_panel.hauswacht
```

## Siren test in the card

At the very bottom, **collapsed**: "🔊 Siren test (real siren!)". Expanded, it shows every siren
with its last test. "Test …" asks first ("Siren will sound for 3 s now. Really start?"), then
"Heard it? Yes/No".

This is **not a simulation**: the real siren sounds (3 s, low) – which is why it is locked in test
mode and for administrators only. Everything else under [Siren test](sirens.md#siren-test).

## A test run

1. Test mode on.
2. Arm the profile "Night" → the exit delay runs out.
3. Front door **Open** → entry delay with countdown.
4. Disarm at the keypad or alarm panel – or wait: test alarm, push with "[TEST]", no siren.
5. **All real**, test mode off.
