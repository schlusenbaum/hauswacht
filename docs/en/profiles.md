# Alarm profiles and areas

[Deutsch](../profile.md) | **English**

## Alarm profiles

**Settings page → Profiles → Add alarm profile.** There are no predefined profiles – you add as many as
you need, e.g. "Home", "Night", "Away", "Vacation".

> **Every profile is a way of arming.** "Disarmed" is not a profile but the basic state –
> reached with "Disarm" on the alarm panel, the disarm key on the keypad or the alarm card. A
> profile called "Disarmed" would arm the system. If you add one out of habit (e.g. from other
> alarm integrations), please delete it again.

| Setting | Meaning |
|---|---|
| Name, icon | How the profile appears in the selection list, messages and on the alarm panel |
| Alarm panel button | Optional: Home, Night, Away, Vacation or Custom. Each button belongs to at most one profile (per area) |
| Area | Only with several [areas](#areas) |
| Sensor groups – each sensor triggers alone | Each sensor of these groups triggers on its own (door with entry delay, window instantly …) |
| Excluded sensors | Sensors of these groups that do **not** trigger on their own in this profile (e.g. upstairs hallway motion in "Night"); they still count in trigger rules |
| Trigger rules | In addition: sequences of sensors, see [Trigger rules](trigger-rules.md). The field only appears once trigger rules exist |
| Exit / entry delay | Time to leave, or to disarm after entering (default 30 s each) |
| Alarm reaction time | How long one alarm cycle lasts (default 180 s) |
| Open sensors when arming | refuse · allow after confirmation · bypass automatically. Confirm: "Arm anyway" in the card or push – or at the keypad [the same key once more](control-devices.md#arm-anyway-at-the-keypad) |
| Unavailable sensors when arming | refuse · allow after confirmation · bypass automatically (**experts**). An unavailable sensor (e.g. empty battery) is **monitored again as soon as it reports** – until then it is a gap. "Bypass automatically" arms without asking; the [note on arming](notifications.md#note-on-arming) names it |
| Maximum alarm cycles | How often the alarm may trigger again after an alarm |
| Tamper triggers alarm | Otherwise tampering is only reported |
| Tilted windows allowed | Only with [sensors with tilt position](sensors.md#sensors-with-tilt-position-tilted) (hidden otherwise): a tilted window counts as closed, only opening it fully triggers. **Off** (default): tilted counts as open. Typical: on for "Night", off for "Away" |
| Sirens, tone, volume, silent alarm | Reaction on alarm, see [Sirens](sirens.md) |
| Notify (alarm) | Who gets a push message on an alarm |
| Additional speakers | Announcements of this profile, see [Speech](notifications.md#speech-speakers) |
| Automation | Time and presence, see [below](#automation) |
| Arm by closing the door | see [below](#arm-by-closing-the-door) |

The top of the form shows which sensors are currently armed in this profile.

A profile **without sensor groups and without trigger rules** cannot be armed – so you never get
the impression that the house is protected while nothing is monitored.

**Operating:** profiles with a button via the alarm panel; every profile – also without a button
– via the selection list "Profile" and the button "Arm", or the action `hauswacht.arm`. While
armed, the alarm panel shows profiles without their own button as "custom"; the attribute
`profile_name` names the profile.

The most important values can also be changed on the dashboard, see
[Profile settings on the dashboard](dashboard.md#profile-settings-on-the-dashboard).

## Profile on/off and automation on/off

*From 0.67* ([ADR 0023](../entwicklung/adr/0023-profil-und-automatik-schalter.md), German). At
the very top of the profile there are two switches. Both also exist as a switch entity – for the
dashboard, voice assistants or your own automations (see [reference](reference.md#operation)).

**Profile on/off** – "Do I need this profile at all right now?"

| Profile off means | |
|---|---|
| Arming | **not** possible – neither by hand nor via the action `hauswacht.arm`. Anyone who tries gets the message "The profile … is switched off and cannot be armed" |
| Selection list "Profile" and alarm panel buttons | the profile **disappears** there. A keypad with a key for this profile reports an error |
| Automation | does **not** run (as with automation off) |
| Check-up | does **not** check the profile and shows no warnings for it |
| Settings | are **kept** completely. Switch it back on – and everything is as before |

Two rules protect against mistakes: switching off only works **while the profile is disarmed**
(disarm first). And **at least one profile stays on** – the last one cannot be switched off.

**Automation on/off** – "May the profile switch by itself right now?"

Off means: **nothing** switches this profile by itself – no time (arm and disarm), no schedule,
no "arm when all away", no "On return", no "arm by closing the door". A running
[confirmation window](#confirmation-window) ends at once. **By hand** everything works as usual
– including disarming with PIN, card or keypad. All automation settings are kept.

**Example:** Anna and Ben go on holiday for two weeks, Carla waters the plants. This time "Night"
should not arm every evening at 11 pm. Anna switches **automation off** for "Night" and arms the
profile "Holiday". After the holiday: automation back on – the times are still there.

**Example:** a profile "Party" is only needed twice a year. **Profile off** – then it is no longer
in the selection and on no button until it is needed again.

## Automation

In the profile, expandable under **Automation**. All fields are optional – empty means: off.

**Either time or presence** (*from 0.68*): at the top you choose how the profile is armed
automatically – **not automatically**, **by time or schedule** or **when everyone is away**.
Both in one profile is no longer possible. For both, create two profiles:

- *Example:* "Night" arms by time (22:00–07:00), "Away" arms when Anna and Ben are away. If both
  leave at 06:30, "Night" stays armed until 07:00; afterwards "Away" is armed (see the safety
  rules below).
- A profile from before 0.68 with both keeps working as before. The [check-up](setup-wizard.md)
  warns, and the next time you save you must choose one kind – the settings of the other are
  then removed.
- **On return** is independent of this and works in every profile.

| Setting | Effect |
|---|---|
| Arm at / Disarm at | Time at which the profile is armed or disarmed |
| Or by schedule (helper) | For **different times per weekday**: a schedule helper; start of a time block = armed, end = disarmed, see [below](#different-times-per-weekday-schedule) |
| On these days | Days on which the times apply; empty = every day. Overnight see [below](#times-overnight-and-manual-arming) |
| Arm when all of these persons are away | If all selected persons are surely away, the profile is armed **at once** – if the last person is confirmed away within the confirmation window (*from 0.67*, see [confirmation window](#confirmation-window)) |
| Confirmation window | Default 15 minutes (until 0.66 this field was the "delay" and ran **after** the confirmation). Starts with the last person's first "away". If someone comes back, nothing is switched |
| Only during this time | When "everyone away" may arm: around the clock (default), a time window with days, or a schedule, see [below](#only-during-this-time) (*from 0.75*) |

Safety rules:

- Automatic arming only while the system is disarmed – never on top of another profile.
  *From 0.68:* If everyone is away while another profile is armed (e.g. "Night" until 07:30),
  "Arm when everyone is away" waits. If the other profile ends **by itself** (time, schedule),
  Hauswacht checks again and arms. *Example:* Anna and Ben leave at 06:45; at 07:30 "Night"
  ends, "Away" is armed.
- Whoever **disarms by hand** (app, dashboard, keypad, anywhere) decides deliberately: if
  everyone is away at that moment, the automation does not arm again by itself – only after
  someone comes home and then everyone leaves again. *Example:* On holiday Anna disarms via the
  app so that Carla can water the plants – it stays disarmed.
- Open or failed sensors are **never** confirmed automatically (unless the profile bypasses them
  automatically anyway). If arming fails because of this,
  you get a system message.
- A **running alarm** is never ended automatically. A running entry delay only via
  [On return](#on-return) ("Disarm with door proof", "Disarm, also after arming by hand" or "Let in").
- A person whose location is unknown or unavailable does **not** count as away.
- After a restart, the [behaviour after restart](installation.md#behaviour-after-a-restart)
  applies (default: previous state). *From 0.68* Hauswacht remembers over restart and reload
  **since when** a person has been away and whether “everyone away” has already been handled
  this time (e.g. after disarming by hand). Minimum duration and minimum time away therefore
  continue instead of starting over; if everyone is already away after the start, the system is
  armed right away – unless “handled” was saved. Only entities, profiles and times are stored,
  no locations. *Example:* Anna has been away for 10 minutes, Home Assistant restarts. When she
  comes home afterwards, she counts as “away for 10 minutes and more” – not as “just left”.
  *From 0.70.1* it also counts as a return when she comes home **during** the restart (away
  before, home after the start – also via a short “unknown”). Then “on return” disarms as
  usual, with the minimum time away and “only if armed automatically”.

Phones that are only detected via Wi-Fi (ping by the router) sometimes briefly report "away" in
standby. The proof (with "Hauswacht confirms") or the minimum duration (with "Home Assistant
decides") protects against that – see [three ways per person](#three-ways-per-person).

### Confirmation window

*From 0.67* ([ADR 0022](../entwicklung/adr/0022-anwesenheit-ueberarbeitet.md), German). The
window replaces the former waiting time:

1. The **first "away" signal of the last person who needs proof** opens the window (e.g. their
   Wi-Fi is gone). Persons with "Hauswacht confirms" and "one is enough (after a door)" need
   proof.
2. If this person counts as surely away **within the window** – with proof or after the door,
   depending on the [way](#three-ways-per-person) –, the profile is armed **at once** as soon as
   everyone else is away too.
3. If they only count as away afterwards, the window has **expired**: nothing is armed, and you
   get a system message ("not armed automatically"). If they come back and leave again,
   everything starts over.

While the last person still counts as home (a signal still says "home"), no window runs – but it
starts with the first "away" signal.

**No window with "Home Assistant decides"** (*from 0.67.0b4*): there is no second step – the
value says "away", the minimum duration runs out, done; the minimum duration **is** the
confirmation. Such persons neither open nor limit the window, they simply count as soon as their
minimum duration is over. If Home Assistant decides for **all** ticked persons, the profile hides
the field ("No confirmation window needed"). With mixed persons, it says below the field whom it
applies to.

*Mixed example:* Anna ("Hauswacht confirms") leaves at 8:00, her Wi-Fi is gone (window until
8:15), at 8:06 the app locates her outside – confirmed. Ben ("Home Assistant decides", 60 s) only
leaves at 9:30; at 9:31 he is away → **armed at once**, although Anna's window is long over: she
was confirmed in time.

*Example:* Ben leaves last. At 8:00 his phone loses the Wi-Fi (window until 8:15). At 8:04 the app
locates him 300 m away – proof, **armed at once**. If instead the phone falls asleep on the sofa,
no proof comes; at 8:15 the window expires and nothing happens.

*How long?* As long as the person's slowest signal needs when leaving, plus some buffer. The
[measurement "leaving"](#measured-recommendation-and-what-if) shows how long that is for you.
*From 0.67.0b4* the [check-up](setup-wizard.md#check-up-in-the-assistant-tab-since-0640b3) warns if the window is shorter than the measured
leaving of a person with proof (with the button "set the confirmation window to … min"), and the
[scenario preview](setup-wizard.md#what-happens-if--since-0640b4) "everyone leaves" uses this measured time – if the window is
too short, it shows ❌.

**Where do you set how a person is decided?** Not in the profile, but once per person under
**System → Presence** – it then applies to all profiles and to "On return". So that you see in the
profile what applies (*from 0.67*):

- Next to every name in "arm when all away" the way is shown in small print, e.g. "Ben – Home
  Assistant decides: the person, 'away' after 60 s", "Anna – Hauswacht confirms" or "Leo – one is
  enough (after a door)".
- The button **"How is it decided whether someone is away? Open System → Presence"** below jumps
  straight there. If you have already changed something in the profile, Hauswacht first asks
  whether the unsaved changes may be discarded – so better save first.

> **Update from 0.66:** the former waiting time becomes the confirmation window with the same
> value. The profile now arms **at once after the confirmation**, not only after it ran out – so
> usually earlier than before. **Careful with small values:** "2 minutes" used to mean "2 minutes
> after the confirmation", now it means "the confirmation must come within 2 minutes". With
> "Hauswacht confirms" that is often not enough – the check-up shows it.

Instead of arming automatically, Hauswacht can also just remind you: see
[Reminder "everyone away"](notifications.md#reminder-everyone-away-system-disarmed).

### Only during this time

*From 0.75.* Below "Arm when all of these persons are away" you set **when** "everyone away" may
arm. This is a condition, not a trigger: the profile still arms because everyone left – just not
at any time of day.

| Choice | Effect |
|---|---|
| around the clock | default, as before |
| time window | from–until, plus the days (none ticked = daily). Overnight works, e.g. 22:00–02:00 – the night belongs to the day it starts |
| by schedule | a schedule helper for different times per weekday. Allowed while it is "on". Unknown or unavailable means: not allowed |

*Example:* "Away" with Anna and Ben, time window 08:00–10:00, Mon–Fri.

| What happens | Result |
|---|---|
| Anna and Ben leave on Tuesday at 08:20 | armed as soon as both are surely away |
| Both have been away since 07:40 | armed at 08:00 – Hauswacht checks again when the window starts |
| Both leave on Saturday at 09:00 or on Tuesday at 11:00 | nothing – event `AutoArmOutsideTime` |
| It is 10:00, "Away" is armed | stays armed until someone returns – the end is not a "disarm at" |

Good to know:

- The [confirmation window](#confirmation-window) still counts from leaving, not from the start
  of the time. If both left at 07:40 but Ben is only confirmed away at 08:30 (with a 15-minute
  window), the window expires – as always.
- If the system is disarmed by hand while everyone is away, it stays that way – even if the time
  starts afterwards (see safety rules above).
- If another profile such as "Night" ends by itself while everyone is away but outside the time,
  "Away" waits until the time starts.
- Without start or end the profile cannot be saved. Time window and schedule cannot be combined.

### Times, overnight and manual arming

**Overnight:** if "Disarm at" is before "Arm at" (e.g. arm 23:00, disarm 06:30), the morning
belongs to the night before. Hauswacht then also disarms on the morning **after** an active day.

Example "Night", arm 23:00, disarm 06:30, days Mon–Fri:

| When | What happens |
|---|---|
| Friday 23:00 | armed (Friday is active) |
| Saturday 06:30 | **disarmed** – the night started on Friday |
| Saturday 23:00 | nothing (Saturday is not active) |
| Sunday 06:30 | nothing – Saturday and Sunday are not active |
| Monday 06:30 | disarmed (Monday is active) |

A daytime profile (e.g. arm 07:30, disarm 16:00) only applies on the chosen days.

**Manual arming:** a profile with times can be armed by hand at any time. Then:

- **"Arm at"** does nothing if the system is already armed – Hauswacht never switches over an
  armed profile.
- **"Disarm at"** disarms the profile, no matter who armed it (not during an entry delay or an
  alarm).
- A **different** profile, armed by hand, is not ended by "Disarm at" – the time only applies to
  its own profile.

Example: "Night" armed by hand at 22:00 → 23:00 nothing → 06:30 disarmed.


### Different times per weekday (schedule)

"Arm at" and "Disarm at" apply equally on all selected days. If you need **different times on
different days**, use a Home Assistant **schedule helper** instead of a second profile:

1. Settings → Devices & services → **Helpers** → Create helper → **Schedule**, name e.g. "Night".
2. In the schedule, drag the time blocks per weekday during which the profile should be armed.
3. In the profile under **Automation → Or by schedule (helper)** choose the schedule.

You create the schedule yourself: Home Assistant offers integrations no official way to create
schedules, and Hauswacht does not reach into internal parts that may change with updates. Later
you change the times directly in the schedule – you don't need to open Hauswacht for that.

*Example "Night":*

| Day | Time block in the schedule | What happens |
|---|---|---|
| Mon–Thu | 22:30–24:00 and 0:00–6:00 | 22:30 armed, 6:00 disarmed |
| Fri | 0:00–6:00 | 6:00 disarmed (no block on Friday evening) |
| Sat | 0:30–8:00 | 0:30 armed, 8:00 disarmed |
| Sun | 0:30–8:00 and 22:30–24:00 | 0:30 armed, 8:00 disarmed, 22:30 armed |

A block across midnight is entered in the schedule as two blocks (until 24:00 and from 0:00);
Home Assistant shows it as continuous – Hauswacht does not switch in between.

The same rules apply as for the times:

- **Arming** only from "disarmed"; in **guest mode** nothing is armed. Open sensors are never
  confirmed – you get a message instead.
- **Disarming** only if exactly this profile is armed – never during entry delay or an alarm. If
  you armed the profile by hand, the end of the block still disarms it.
- The automation weekdays do **not** apply to the schedule – the schedule has its own.
- **After a restart** the schedule catches up on nothing: if a block started or ended during the
  restart, the [behaviour after restart](installation.md#behaviour-after-a-restart) applies. This
  way a system disarmed by hand is not armed again by a restart.
- Times and schedule can be combined, but usually only one of them makes sense.

### How Hauswacht knows who is home

#### Three ways per person

*From 0.67* ([ADR 0022](../entwicklung/adr/0022-anwesenheit-ueberarbeitet.md), German). Under
**settings page → System → Presence** you choose in each person's box **how** Hauswacht decides.
*From 0.68* the ways are called **Simple**, **Advanced** and **Special** – the logic is the
same as in 0.67. Start with **Simple**; you only need the other two if Hauswacht should check
for itself:

| Way | Away when … | Home when … | Good for |
|---|---|---|---|
| **Simple – Home Assistant decides** | the chosen entity shows an "away" value – for at least the **minimum duration** | the entity shows a "home" value | presence detection that already works reliably (person, geofence, own automation) |
| **Advanced – Hauswacht confirms** | **all** leaving signals say "away" **and** there is [proof](#away-only-with-proof) | an arriving signal says "home" | several signals that are sometimes wrong on their own (Wi-Fi, ping, location) |
| **Special – one is enough after a door** | an entry door was open, afterwards one of the leaving signals says "away" | an arriving signal says "home" | fast, reliable signals (e.g. the app's Wi-Fi sensor) |

**Default:** for **new installations** it is "Home Assistant decides" with the person itself.
**Existing installations** keep their behaviour on update (mostly "Hauswacht confirms"). The
[check-up](setup-wizard.md) suggests "Home Assistant decides" if a person has a geofence or
template tracker – there "Hauswacht confirms" often gets no proof. *From 0.68* the check-up also
points out persons for whom nothing is chosen – in older installations they silently use
"Advanced".

##### "Home Assistant decides"

Hauswacht follows **exactly one entity** and checks nothing on top – no location, no door, no
accuracy, no frozen location. You know what you are doing.

| Setting | Meaning | Default |
|---|---|---|
| Entity | person, tracker, sensor, binary sensor, helper (`input_boolean`, `input_select` …) or a template | the person itself |
| Invert values (on = away) | *from 0.68*, only for binary sensor, `input_boolean` and switch: tick it if the entity is **on** when the person is away (e.g. a helper "Ben away"). This enters `on` as the "away" value | off (on = home) |
| These values mean "away" | one or more, separated by commas. All other values mean **home** | empty = default per kind (see below) |
| Minimum duration "away" | "away" must stay stable this long before the person counts as away (0 to 1800 seconds). Catches a single outlier. Home applies at once | 60 seconds |
| *Expert:* attribute instead of state | e.g. `in_zones` or an attribute of your own. A list matches if one of its elements matches | empty = state |
| *Expert:* own values for "home" | then only these values mean home, the "away" values away and **everything else "unclear"** (does not count as away) | empty |
| *Expert:* "unknown" and "unavailable" count as away | otherwise they **never** count as away | off, with a warning |

Default per kind if no values are given:

| Kind of entity | home | away |
|---|---|---|
| `person`, `device_tracker` | `home` | any other value – also another zone like "Work" |
| `binary_sensor`, `input_boolean`, `switch` | `on` | `off` |
| everything else (`sensor`, `input_select` …) | – | **you must enter values**, otherwise the person is never away (the page warns) |

The same entity applies to "arm when everyone is away", to [On return](#on-return) (with
"disarm with door proof" the door is still needed) and to
[exit detection](passage.md#detect-going-out-without-a-pin-exit-detection). Below the fields you see
what the entity shows **now** and what that means, and in one sentence "This is how it behaves".

*Examples:*

- **Anna** has the companion app; her person in Home Assistant is reliable. Way: "Home Assistant
  decides", entity: the person, nothing else. If `person.anna` is not `home` for 60 seconds, Anna
  is away.
- **Ben** is detected via Apple Home (geofence, about 100 m). Same approach: the person itself.
  Hauswacht no longer waits for a location that a geofence never delivers.
- **Family with `input_select.anna_status`** ("Home", "Work", "On the road", "Sleeping"): entity
  `input_select.anna_status`, "away" = `Work, On the road`. With the expert option "own values for
  home" = `Home, Sleeping`, an unknown new value counts as "unclear" instead of home.
- **Own automation:** an automation has no state "away" or "here". Let it set a helper, e.g.
  `input_boolean.ben_away` (on = away), and choose the helper with "away" = `on`.

> ⚠️ With this way Hauswacht does not check by itself. If the entity is wrong while the person is
> home, "arm when everyone is away" may arm. That is what the minimum duration is for.

##### Signals with "Hauswacht confirms" and "one is enough"

The basis is the **person** in Home Assistant (`person.…`). In addition you can choose more
**signals** per person – under **Settings page → System → Presence**,
in the person's box. The [homecoming observation](observations.md#additional-signals-per-person) uses
the same signals; you set them in one place only.

Suitable are e.g. the Wi-Fi sensor of the companion app, Bluetooth (Bermuda), a router tracker,
the direction from the Proximity integration (or Places) or any binary sensor (on = home) – such as a
HomeKit variable "Martin home".

| The person counts as … | when … |
|---|---|
| **home** | any signal reports home (the person itself or one of the signals) |
| **away** | **all** signals reliably report "away" **and** there is proof (from 0.61, see [below](#away-only-with-proof)) |
| unknown | otherwise, e.g. a signal is "unavailable" or the proof is missing – this **never** counts as away |

**Direction (Proximity, Places)** counts *from 0.67* **only for arriving** by default: when
leaving it is often "unknown" for minutes because it needs two positions, and that held up "all
must be away". If you want it for leaving too, tick "Leaving" in the table. It counts with two
values only: **"arrived"** = home and **"away from"** = away. **"Towards"** and **"stationary"** are skipped (from 0.60): someone
approaching is not there yet – otherwise a drive in the area that briefly heads towards home
would already count as a return and e.g. trigger "On return". And "stationary" (e.g. at
the office) does not hold up "all away".

**Example:** Anna is "away" according to her person entity, but her Wi-Fi sensor still reports
the home Wi-Fi. Then Anna is home, and "Arm when all of these persons are away" waits. Only when
the Wi-Fi is gone too and there is proof is Anna away.

This way a signal that drops out briefly does not arm right away, and the fastest signal
detects the arrival.

#### Arriving and leaving per signal

*From 0.66.0b1* ([ADR 0021](../entwicklung/adr/0021-anwesenheit-je-person.md), German). Not every
signal is good for both directions. Bluetooth detects coming home quickly, but when leaving it
often still sees through the front door. The app's location notices leaving reliably, but only
after minutes. That is why the box of each person contains a table:

| Column | Meaning |
|---|---|
| **Signal** | the person itself and each of their signals |
| **Arriving** | ticked: the signal counts to detect that the person comes home |
| **Leaving** | ticked: the signal counts to detect that the person is away |
| **Now** | what the signal currently reports: home, away, unknown or direction only |

Below it you choose how **leaving** is detected:

- **all must be away (safe)** – as before: all leaving signals report "away", and there must be
  [proof](#away-only-with-proof). Safe, but the slowest signal always decides.
- **one is enough (after a door)** – fast: an entry door was open, and afterwards **one** of the
  leaving signals reports "away". That is enough, no proof is needed. The time window after the
  door is the same as for "door + signal" (under "More settings", default 5 minutes). If exactly
  that signal comes back to "home", it was a mistake: the person counts as home again. "All away
  with proof" still applies as well – so "one is enough" is never slower.
- **Only after an entry door** (with "one is enough", on by default): if you switch it off, one
  signal reporting "away" is enough even without a door. That is uncertain: if the phone falls
  asleep at night, the person counts as away. That is why a warning appears.

**Arriving** is always "one is enough": as soon as an arriving signal reports "home", the person
is home. Detecting a homecoming quickly never causes a false alarm.

**Leaving takes priority.** A signal that only counts for arriving and simply keeps reporting
"home" (Bluetooth through the door) does not keep the person home when leaving. It counts again
once it was away in between and then reports "home" again.

Above the table, **"What does this count for?"** (*from 0.66.0b3*) shows in which profiles the
person is in "arm when all away" or "On return" and whether the homecoming observation measures
them. If they are in a profile with an [own trigger](#own-trigger-for-all-away), it says that they
do not count in that profile. If they count nowhere, the page warns: then the settings in the
table change nothing.

Below the table, one sentence says **what happens** – it changes as soon as you tick a box. If a
whole column has no tick, the page warns: without an arriving signal the person is never
detected as home, without a leaving signal never as away.

**Example:** Anna has Wi-Fi, ping, Bluetooth and the app's location.

| Signal | Arriving | Leaving |
|---|---|---|
| Anna (person) | ☑ | ☑ |
| Wi-Fi | ☑ | ☑ |
| Ping | ☑ | ☑ |
| Bluetooth | ☑ | ☐ |

Leaving: **one is enough (after a door)**. Anna walks out of the front door in the morning,
40 seconds later her Wi-Fi is gone → Anna is **away**, although ping and Bluetooth still report
"home". Without a new door nothing happens at night when her Wi-Fi falls asleep.

Ben only has ping, and it is wrong more often. For him **all must be away** stays the right
choice.

#### Measured, recommendation and "what if"

*From 0.66.0b5.* If [measurements](observations.md#collect-measurements) are collected and
the person is observed, Hauswacht recalculates the settings on the **last 14 days**. Nothing is
switched and nothing is saved.

- **Below each signal** a small line shows what was measured, e.g. "away after ~40 s · 1 mistake".
  If a signal mostly does not report "away" when leaving (Bluetooth that sees through the door),
  it says "mostly does not report 'away' when leaving – better untick for leaving".
- **Recommendation per person** with the comparison "Now" against "With recommendation": after
  how many seconds or minutes they would have been detected as away and how often probably
  wrongly. Below it, what would have happened without "after a door", with the number of cases at
  night. A button **"Apply recommendation"** switches "detect leaving". It is only saved with
  "Save".
- **"What does this mean for the house?"** – per profile with "arm when all away": how often it
  would have armed in the 14 days and how long after the last person's door. Once as now, once
  with the recommendations. It also says how often someone was back after less than 10 minutes.
  *From 0.67* the profile's [confirmation window](#confirmation-window) counts: if the last person
  would only have been confirmed after it, that does not count as "armed".

Everything changes **immediately** when you tick a box or switch "detect leaving".

How Hauswacht counts:

| Term | Meaning |
|---|---|
| **Departure** | An entry door was open, afterwards all signals of the person were away, and on return a door opened again (or the person is still away) |
| **Mistake** | A signal reports "away" and comes back **without** a door opening – so the person was not outside at all |
| **Probably wrongly "away"** | How often the rule would have counted someone as away although it was a mistake – With "after a door" only mistakes shortly after a door count |

- **Every mistake counts** (*from 0.67*): because Hauswacht arms immediately once everyone is
  confirmed away, even a short Wi-Fi hiccup after someone else's door would have armed if all the
  others were away. Up to 0.66 only mistakes longer than the waiting time counted. Below each
  signal you see how long the longest mistake was, e.g. "2 mistakes (longest ~40 s)". Below that
  it says which confirmation window applies: the shortest of the profiles in which the person is
  in "arm when all away", otherwise the default **15 minutes**.
- A recommendation needs at least **5 departures** in the 14 days. Before that the box still shows
  the **preliminary numbers**, e.g. "Preliminary for Ben – no recommendation yet (4 of 5
  departures in 14 days)", but without the "Apply" button (*from 0.66.0b6*).
- The recommendation **tries all combinations** of leaving signals (*from 0.66.0b6*) and says
  exactly what should change, e.g. "Untick for leaving: Bluetooth". "Apply recommendation" then
  also sets these ticks.
- "One is enough (after a door)" is only recommended if it would **never** have been wrong in the
  14 days and would have detected at least 4 out of 5 departures. Of all combinations that
  manage this, the one that detects the most and is fastest wins.
- If it stays with "all must be away", the **reason** is shown below, e.g. "'One is enough (after
  a door)' with Wi-Fi would have been faster (~52 s), but probably wrong 1×". With "all must be
  away" Hauswacht only suggests unticking signals that **prevent** departures (because they never
  report "away" when leaving).
- If a profile has an [own trigger](#own-trigger-for-all-away), "What does this mean for the
  house?" says: "own trigger – the entity decides here, no recalculation". If no profile arms when
  everyone is away, it says exactly that.
- With **"all must be away"** real operation also needs proof (location). The recalculation cannot
  replay that. It only shows when all leaving signals were away and says "protected by proof" for
  mistakes.
- **Everything is estimated.** Hauswacht does not know for sure who was really outside; it infers
  it from doors and returns.
- It uses the data the homecoming observation stores anyway: only times, no locations. How long
  they are kept is described under [observations](observations.md#collect-measurements).

**If you change nothing, you notice no difference:** all boxes are ticked, leaving is set to
"all must be away" – exactly as before 0.66. The [own trigger](#own-trigger-for-all-away) in the
profile still applies instead of the persons. And the house still only counts as empty when
**all** persons are away – "one is enough" only applies within one person.

#### Own trigger per person

*0.66.0b11 to 0.66.* *From 0.67* the own trigger per person is part of
["Home Assistant decides"](#home-assistant-decides) – with more options (several values,
attribute, minimum duration). A configured trigger is taken over on update; only the minimum
duration is new (default 60 seconds).

#### Hint on contradiction

*From 0.67.* With "Hauswacht confirms" and "one is enough", Hauswacht can say something different
from the person in Home Assistant. Hauswacht no longer accepts that silently:

| Direction | What happens | Consequence |
|---|---|---|
| **Home Assistant says "away", Hauswacht does not** | e.g. a signal is still "unknown" or the proof is missing | nothing arms although everyone is away |
| **Hauswacht says "away", Home Assistant "home"** | a signal says "away" too early | it could arm although someone is there |

A hint appears if the contradiction lasts **longer than the threshold** (default 10 minutes,
adjustable under System → Presence → "Hint on contradiction") and **has a consequence** (the
person is in a profile with "arm when everyone is away" and the system is disarmed) – at most once
per leaving or arriving.

- **Live** it is shown for the person under "Who counts as home right now?" and in the test card.
- The **check-up** shows a review of the last 14 days (how often, longest, most common reason).
  *From 0.72.1:* if you set a person to **"Simple"**, her review disappears right away – she can
  no longer contradict, the old entries are done.
- "Hauswacht away, Home Assistant home" also comes **at once as a message** to the system
  recipients. The other direction only if you switch on "also as a message".
- With "one is enough", "Hauswacht away, Home Assistant home" is intended when leaving (the Wi-Fi
  is gone, the location still lags) and does not count there.

*Example:* according to Home Assistant, Ben's phone has been "not home" since 09:18. But his
direction sensor "Home direction" is "unknown", and Ben ticked it for leaving. At 09:28 Ben's box
says: "Home Assistant has been saying ‘away’ for 10 min, Hauswacht not yet. Reason: ‘Home
direction’ (unknown) currently delivers nothing usable." No locations are stored, only person,
direction, time, duration and the kind of reason.

#### Refresh location when an entry door opens

*From 0.71.* Under System → Presence → **General**. When switched on, Hauswacht asks for fresh
signals of all watched persons as soon as an entry door opens, instead of waiting for the next
update:

- **Ping, router, Bermuda and similar** are updated once.
- **Phones with the Companion app** get a silent message: "send location"; Android also "update
  sensors" (e.g. the Wi-Fi connection).

So "home" when coming back or "away" when leaving arrives sooner – good for the door proof and
"let in", often a shorter entry delay is then enough. At most once per minute per person. Nothing
is stored. iPhones do not always send the location immediately (iOS slows such requests down).
Default: off.

*Example:* Ben opens the front door in the evening, "Night" is armed with "let in". His phone
would have reported after 90 s – thanks to the request it reports after 15 s, Hauswacht lets him in.

#### "Away" only with proof

*From 0.61.* A sleeping phone must not make anybody away. If a phone in the house loses its Wi-Fi
at night, all signals may report "away" – yet the person is there. So someone only counts as
**away** when there is also **proof** that the person is outside:

1. **Door and location:** an entry door opened, and afterwards – at most the time window later
   (default 15 minutes) – the phone was located **outside** the zone "Home". How precise the
   location is does not matter here: the door is the second proof.
2. **Fresh location alone:** the phone is located **outside** right now, the location is
   **fresh** (reported in the last 15 minutes) and **precise enough**. This helps when the door
   opening is missing – e.g. Home Assistant was restarting or it was the patio door without a
   contact.

Anything with coordinates counts as a **location**: the Companion app (GPS), iCloud3, a GPS
tracker, the person itself while located by GPS. **Wi-Fi, ping, router and Bluetooth** have no
coordinates – they only confirm, they are never proof.

**Geofence without coordinates – "counts as location"** (*from 0.65.0b4*, [ADR 0018](../entwicklung/adr/0018-geofence-und-eigener-ausloeser.md), German):
some sources evaluate the phone's **position** but only report "home" or "away" – e.g. presence
from Apple Home, brought into Home Assistant via a template device tracker. Under System →
Presence, in the person's box, such a signal (or a tracker of the person) can be marked under
**"Counts as location (geofence)"**. It then counts like a precise location: "away" (not "home")
is proof as long as its last report is within the time window, and the person counts as "can be
located". Unknown or unavailable locates nothing.

> **Only for position sources.** Never mark Wi-Fi, ping or Bluetooth as a location: they turn
> "away" when the phone sleeps – marked, a sleeping phone would make the person absent, which is
> exactly what "away only with proof" prevents.

*Example:* Anna's tracker comes from Apple Home and reports "not_home" as soon as her iPhone leaves
the geofence – without coordinates. Until now she was never proven away for Hauswacht. Marked as
a location, she counts as away shortly after leaving (fresh location), and "arm when all away"
works.

**Precise enough** – set under settings page → System → Presence → General:

| Setting | "outside" means | Example |
|---|---|---|
| **check precisely** (default, recommended) | further away than the radius of the zone "Home" **plus** the reported inaccuracy | phone in the basement, GPS reports 250 m off with ±300 m inaccuracy → does **not** count |
| **simple** | outside the zone, no matter how inaccurate | the same phone → counts as outside |

**Examples:**

- *Ben drives to work:* front door opens, a minute later the Companion app reports the
  location at the street corner, shortly after the Wi-Fi is gone → **away** (door and location).
- *Leoss phone sleeps in bed:* at 2 am the Wi-Fi drops, the app has not reported a new
  location for hours → **not away** (no proof). "Arm when all away" does not arm. And since he
  was never "away", there can be no false "homecoming" in the morning either.
- *Home Assistant restarts while Anna is out:* no door opening known, but her phone reports a
  fresh, precise location in town → **away** (fresh location).

Once someone is proven away, that stays so until the person is home again – even if the location
falls asleep afterwards. Doors and locations from before the last homecoming do not count.

**Frozen location** (*since 0.64.0b5*): a real location always varies a little. If a location has
reported **exactly the same position outside** the zone "Home" for at least **24 hours**, the
location is faked or the app is stuck. Then it does **not** count as proof, nor as "can be
located" – until it moves again (then immediately again). The
[assistant](setup-wizard.md#what-is-checked) shows a warning about it. A location that sits at home
(e.g. a tablet) is never affected. Hauswacht remembers when the coordinates last changed, even
across a restart – *from 0.67* **without storing the position**: the file only holds a short check
value (8 characters) and the time per tracker. That is enough for "moved or not"; a location cannot
be calculated back from it. An old file with coordinates is converted immediately on the first
start of 0.67.

*Example:* a phone has reported the same position in another town for days via the app, although
the person is at home (faked location). Without this rule the house could be armed while the
Wi-Fi phone is asleep, although the person is there.

**Persons without a location – "also door + signal (uncertain)":** if a person has no location
(e.g. only a Wi-Fi sensor or ping), you can choose **"Proof for 'away': also door + signal
(uncertain)"** for them under settings page → System → Presence, in
the person's box. Then this also counts as proof: an entry door opened, and **afterwards** – at most
the **time window door + signal** later (default 5 minutes, under "More settings", with a
recommendation from the measurement) – a signal of the person changed from "there" to "away".

| What happens (time window 5 minutes) | Result for Leo (Wi-Fi only, "uncertain") |
|---|---|
| Front door opens, 2 minutes later his Wi-Fi is gone | **away** |
| At night his Wi-Fi drops, no door | not away – sleeping phone |
| Anna goes out at 7 am, exactly in the 5 minutes after that Leoss phone falls asleep | **wrongly away** – this is the residual risk |

> **Why "uncertain"?** Hauswacht does not know **who** opened the door. If the phone happens to
> fall asleep shortly after someone else opened the door, the person counts as away. If everyone
> is away then, "arm when all away" arms although the person is home – when they get up, there is
> a false alarm. It does not make a burglary easier. Hence: a warning at the setting, a check hint
> and a short time window. A location stays better (location in the Companion app on "Always").

**Persons without a location and without "door + signal"** (e.g. location switched off in the
Companion app, only a router tracker) **never** count as away. "Arm when all away" waits forever with such a person in the
list – that is the safe side. Hauswacht shows this at the person selection in the profile
("⚠ no location – never counts as away"), under System → Presence and as a
[check hint](overview.md#check-hints). Fix: set the location in the Companion app to
**"Always"** or add a GPS tracker as a signal.

The same applies to the [homecoming observation](observations.md): it counts "away" the same
way, so that measurement and automation match.

**Why not armed?** (*from 0.65.0b4*): under System → Presence, **"Who counts as home right now?"**
shows per person what Hauswacht currently believes – and for "no proof", **what is missing**: no
location (then set one up, mark a geofence signal as location or allow "door + signal"), location
not fresh or not outside, or for "door + signal" the time of the last door and when the signal
dropped (both must come together within the time window). **Refresh** fetches the current state.

#### Own trigger for "all away"

*From 0.65.0b4* ([ADR 0018](../entwicklung/adr/0018-geofence-und-eigener-ausloeser.md), German).
If you already have your own logic (e.g. a switch `input_boolean.all_away` or a person group), you
can choose it in the profile in the block "What switches by itself?" (with "Show all settings", until 0.66 "More settings") → **"Own trigger for 'all
away'"** – a click into the field shows all matching entities sorted by kind, typing filters by name or entity ID –, plus the state that means "all away" (on, off or `not_home` for a person group). The
entity then applies **instead of** the persons: when it shows the state for at least the
**minimum duration** (*from 0.67*, default 60 seconds, adjustable below it), the profile arms
**immediately**; unknown or unavailable never counts as away. The other rules stay (only from
"disarmed", open sensors are never confirmed automatically).

> **Hauswacht then no longer checks itself** whether everyone is really away – not even with
> proof. If the entity is wrong while someone is home, there is a false alarm. The
> [assistant](setup-wizard.md#what-is-checked) shows a warning, and the scenario preview does not
> play through "everyone leaves" for such a profile. "On return" stays with the persons.

**What still counts with an own trigger – and what does not** (*from 0.66.0b3*):

| Setting | Counts for this profile? |
|---|---|
| The entity and its state "all away" | **yes** – only it decides whether everyone is away |
| The trigger's minimum duration (*from 0.67*) | **yes** – the state must stay that long |
| The confirmation window | does not matter – the minimum duration confirms |
| The ticked persons in "arm when all away" | **no** – they are ignored |
| Signals, ticks and "detect leaving" of these persons under System → Presence | **no**, not for "all away" in this profile |
| "Away only with proof" (location, time window, "door + signal") | **no** – the entity needs no proof |
| "On return" in this profile | **yes** – that stays with the persons and their signals |
| Other profiles without an own trigger, homecoming observation | **yes** – persons and signals count there as usual |

So that nobody sets something that has no effect, Hauswacht shows this in three places:

- **In the profile** a note appears below the persons as soon as an own trigger is set, and the
  sentence "This is how it behaves:" names the entity instead of the persons.
- **Under System → Presence** each person shows **"What does this count for?"** – e.g. ""On
  return" in profile Away · homecoming observation" – and below it "Not in profile Night: an own
  trigger decides there …". If the person counts nowhere, a warning appears.
- **In the check-up** of the [assistant](setup-wizard.md#what-is-checked) the tips "persons are
  ignored" (with a suggestion to untick them) and "settings under Presence have no effect" appear.

*Example:* In the profile "Away", `input_boolean.alle_weg` is set as own trigger, and Anna and Ben
are still ticked. Away arms when the switch has been "on" for 15 minutes – whatever Anna's Wi-Fi
says. When Anna comes home, "On return" still works via her signals.

### On return

*New in 0.61. Set only on the [settings page](settings-page.md) → Profiles → profile → section
**"On return"**. If something does not fit (e.g. "disarm with door proof" without an entry
door), the [assistant](setup-wizard.md#hints-while-editing-since-0640b2) shows it while you edit.*

Here you decide what happens when a certain person comes home. It is based on the person state in
Home Assistant (usually the phone) plus the person's [signals](#how-hauswacht-knows-who-is-home).
"Coming home" always means: the person was reliably away before and is home now.

| Setting | Effect | Default |
|---|---|---|
| When someone comes home | One of the five levels below | **Nothing** |
| For these persons | Who triggers "On return". Its own list – independent of "Arm when all of these persons are away". Without a person, any level other than "Nothing" cannot be saved | none |
| Time window phone and door (with "Show all settings") | Only for "Disarm with door proof" and "Let in": how far apart the phone report and the door opening may be. 1–30 minutes. Does **not** delay the alarm, see [What the time window means](#what-the-time-window-means) | 5 minutes |
| Entry delay after approach, approach is valid for (with "Show all settings") | Only for "Disarm with door proof" and "Let in": more time for the phone if the person approached before – see [approach](#approach-extends-the-entry-delay) | off, 15 minutes |

Next to each field there is an **ⓘ**: hovering shows the explanation, tapping (phone, tablet)
expands it. Below the selection, one sentence says **"This is how it behaves:"** – it changes
right away with the level and the time window.

| Level | What happens | What protects against a wrong location | Good for |
|---|---|---|---|
| **Nothing** | Hauswacht does nothing. Disarm only by PIN, card, keypad or app | – | Vacation |
| **Disarm, only if armed automatically** | One of the persons comes home → disarmed. Only if Hauswacht armed the profile **itself** (e.g. "everyone away") and no door has opened yet | coupling to the automation: armed by hand stays armed | like "As before" up to 0.60 |
| **Disarm with door proof** | One of the persons comes home **and** an entry door opens – both within the time window, in any order. Also during the entry delay, no matter how it was armed | two proofs: location **and** door | "Away" – the **recommendation** for most homes |
| **Disarm, also after arming by hand** | One of the persons comes home (away for at least the **minimum time away** before, default 5 minutes) → disarmed at once, no matter how it was armed. No door needed | only the location – hence the warning in the form | if you want convenience and know the risk |
| **Let in (passage)** | An entry door opens and a person's phone reports "home" up to the time window before or while the entry delay is running (away for at least the minimum time away before) → Hauswacht lets them in **without PIN, the profile stays armed** | location **and** door; the rest of the house stays armed | "Night": the others sleep, the system stays on. Details at [let in by phone](passage.md#let-in-by-phone) |

**Example "Night" with let in:** Ben and Anna are asleep, the system is on "Night". Leo
comes home at 1 am. His phone reports "home" in the driveway, a minute later he unlocks the front
door → no alarm, no PIN, "Night" stays armed. A stranger at the same door gets the normal entry
delay and then the alarm.

**Example "Away" with door proof:** everyone is away, Hauswacht armed automatically. Anna comes
back from shopping, her phone reports "home", she opens the front door → disarmed at once.

> **Why is "Disarm, also after arming by hand" not the recommendation?** Here the phone alone is
> enough. Whoever has a person's phone – or a found phone – comes home and the system is off.
> With "Disarm with door proof" a door has to open as well, and only then does the homecoming
> count.

#### Minimum time away

*From 0.68, for "Disarm, also after arming by hand" and "Let in".*

A person must have been **surely away** for this long before their return counts: 0 to 15
minutes, **default and recommendation 5 minutes** (up to 0.67 fixed at 5 minutes). Shorter
"away" phases are often just a location jump – the GPS briefly leaves the home area.

- *Example:* Anna puts out the bin and is back after 3 minutes. With 5 minutes nothing
  happens – the system stays as it is.
- With **0** every return counts, even after a short jump. Below 2 minutes the form shows a
  hint.
- If a return does not disarm because of this, the test card says so, e.g. "Ben is back, but
  was only away for 4 minutes (at least 5)" – and the event `ReturnTooShort` is fired.

**After the update to 0.61** Hauswacht takes over your previous settings: "Disarm on arrival"
(As before / With door proof) with the persons from "Arm when all away", and letting in by phone
from the passage. If **both** were on in a profile, **let in** wins – the profile then stays
armed, the safe side – and you get a notification in Home Assistant.

**"Disarm with door proof" in everyday life**

- *The location comes too late:* Ben opens the front door, the entry delay runs. 20
  seconds later his phone reports "home" → Hauswacht disarms before the alarm comes.
- *The location comes early:* the phone already reports "home" at the street corner. Nothing
  happens yet. Two minutes later the front door opens → disarmed at once.
- *Phantom homecoming:* Leoss phone reports "home" at night although he is out. Without an
  opened door, **nothing** happens.
- *Burglary:* someone opens the door, but nobody has come home → normal entry delay and alarm.

#### Approach extends the entry delay

*From 0.61, only for "Disarm with door proof" and "Let in" – with "Show all settings" (until 0.66 under "More settings").*

Some phones only report "home" once the door is already open – sometimes after 60 or 70 seconds.
With a 30 s entry delay that would mean an alarm. Extending the entry delay for **everyone**
would also give a burglar more time. So Hauswacht uses the **direction** (Proximity integration
or Places, added as a signal of the person under System → Presence):

> If a person from the "On return" list approached in the last **15 minutes** (direction
> "towards") and an entry door then opens, Hauswacht waits **longer** for their phone – e.g. 90 s
> instead of 30 s. Whoever did not approach still only has the normal time.

| Setting | Effect | Default |
|---|---|---|
| Entry delay after approach | seconds in total; 0 = off. Only has an effect when longer than the profile's normal entry delay – it never shortens | 0 (off) |
| Approach is valid for | minutes after "towards" | 15 |

Both fields show a **recommendation from the homecoming observation** with an **"apply"**
button (the persons need to be in the observation for this):

- Extension: longest measured time from "door open" to "home" plus buffer – the same value as the
  [recommendation for "Disarm with door proof"](observations.md#recommendation-for-disarm-with-door-proof).
- Validity: longest time from "towards" to the door plus 5 minutes.

**Example:** entry delay 30 s, after approach 90 s. Ben drives home, Proximity reports
"towards" at 18:02. At 18:06 he opens the front door, his iPhone only reports "home" after 70 s →
disarmed, no alarm. A burglar at 3 am, before whom nobody approached → alarm after 30 s as always.

- The direction **never disarms by itself** and never lets anyone in – it only gives the phone
  more time.
- A door with an instant alarm stays an instant alarm.
- The push message for the entry delay states the extended time; the event `EntryDelayExtended`
  names who approached.

##### Only nearby: maximum distance

*From 0.73 ([ADR 0028](../entwicklung/adr/0028-annaeherung-nur-in-der-naehe.md), German).* The
direction alone says nothing about the distance: whoever is 500 km away and drives 10 km towards
home also "approaches". And at work the direction sensor often jumps between "towards" and "away
from" because of GPS jitter. The longer entry delay would then apply to **whoever** opens the
door – a burglar too.

So an approach only counts if the person is at most the **maximum distance** away **when the
door opens**:

| Setting | Effect | Default |
|---|---|---|
| Approach only counts within | km (0–50, in steps of 0.1). **0 = an approach never counts** | 2 km |

Hauswacht takes the distance in this order:

1. your **own distance sensor**, entered under System → Presence → person → "Distance for
   approaching". It then counts **alone**: if it delivers nothing (unknown, unavailable), the
   distance is unknown – Hauswacht does not silently fall back to Proximity or the location,
2. the **distance sensor of the Proximity integration** (belongs to the direction sensor – found
   automatically),
3. the **location of the person** (distance to the zone "Home"),
4. the **zone** the person is in right now (distance of its centre to "Home") – whoever is in a
   zone further away than the maximum distance does not count.

If no distance is known, **the approach never counts** – and the profile does not even offer the
entry delay after approaching. It is only calculated live, nothing is stored.

*Example 1:* Christian is at work, 15 km away. His direction sensor reports "towards" every few
minutes (GPS jitter). At 10:16 someone opens the front door → 15 km > 2 km, so the **normal** 50 s
entry delay. The check-up reports the restless sensor and advises raising the tolerance in
Proximity (e.g. 100–200 m).

*Example 2:* Anna comes back from holiday, 500 km away. On the motorway she has been
"approaching" for hours. At home it stays at 50 s until she really stands at the door – then she
is 0 km away and gets the 130 s.

*Example 3 – without location:* Ben has no location in his phone, only his car reports "coming
home" via Bluetooth at the garage. Without a distance his approach does not count. Remedy: your
own distance sensor, e.g. a template (Settings → Devices & services → Helpers → Template → Sensor,
unit "km"):

```jinja
{{ 0 if is_state('binary_sensor.bens_car_garage', 'on') else 99 }}
```

Enter this sensor for Ben as "Distance for approaching" – then Ben's approach counts while the car
is at the garage.

There is deliberately no "unlimited": it would reopen the gap. If 2 km is too little, set more,
e.g. 10 km.

> **Residual risk:** if someone breaks in exactly while a person from the list approaches, they
> have the longer time. That is a narrow, rare window.

#### What the time window means

The time window **never delays the alarm**. When the alarm comes is decided by the **entry
delay** alone – exactly as without this feature. The time window only says how far apart the
location and the door opening may be to count as **one** homecoming.

Example with 30 seconds entry delay and 5 minutes time window:

| What happens | Result |
|---|---|
| Phone reports "home", the door opens 2 minutes later | **Disarmed at once** when the door opens, no countdown |
| Phone reports "home", the door opens only 7 minutes later | Too long ago: normal entry delay, alarm after 30 s (unless someone disarms) |
| Door opens, 20 s later the phone reports "home" | **Disarmed** after 20 s (still within the entry delay) |
| Door opens, the phone reports only after 45 s | **Alarm** after 30 s as always; the phone does not end it |
| Door opens, no phone reports (burglar, or you without your phone) | **Alarm** after 30 s as always |

In short: the phone may report up to 5 minutes **before** the door. If it reports **after** the
door, this has to happen within the entry delay.

Precisely:

- **Arriving home** means: the person was reliably away before and is home now. Whoever was home
  all the time does not "arrive home".
- Arrival and door only count while the profile is **armed** or the **entry delay** is running –
  not during the exit delay.
- All **entry doors** (sensors with the role "entry") count as a door. A door that triggers an
  instant alarm is no proof.
- A running **alarm** is never ended.
- After disarming, both proofs expire; they are not collected for later.

**Which entry delay do I need?** If the location only comes after the door opens, the entry
delay has to last that long. The [homecoming observation](observations.md#recommendation-for-disarm-with-door-proof)
calculates this per person and suggests a value.

> **Remaining risk:** whoever has the phone of one of the persons **and** access to the door
> (e.g. phone and key stolen) disarms with it. For "Vacation" better choose **Off**.


### Guest mode

Guests, a babysitter or tradesmen are in the house but have no tracking – to Hauswacht the house
looks empty. So that the automation does not arm then, there is the **guest mode**.

**While it is on,** Hauswacht does **not arm** the area **automatically**: neither by time nor
"when everyone is away" nor "always armed after restart". The reminder "nobody home, not armed"
is not sent. Arming **by hand** (keypad, card, tablet, Alexa) still works; "On return"
works normally. If the automation wants to arm, you get the message "Guest mode on – “Night” was
not armed automatically".

**Switching it on:**

- **Alarm card:** button **👥 Guest mode** → for how long: quickly *until I switch it off*,
  *4 hours*, *until tomorrow 10 am* or *3 days* – or **freely**: choose date and time under "Or
  until:" (suggested is tomorrow at the same hour) and "Apply". The card then shows "Guest mode
  on – until …" and the button "End guest mode". Everyone who may use the card can switch it –
  without a PIN. *From 0.72:* if the system is armed right now, the card adds: it stays armed,
  guest mode applies from the next disarm. (Switching is deliberately not blocked – otherwise
  e.g. a guest mode from the calendar would be refused, and the automation would arm later while
  the guests are there.)
- **Switch** `switch.hauswacht_guest_mode`: on/off for **all** areas, until switched off.
- **Action** `hauswacht.guest_mode` – also with an end time and for single areas:

```yaml
action: hauswacht.guest_mode
target:
  entity_id: alarm_control_panel.hauswacht   # or alarm_control_panel.hauswacht_all
data:
  "on": true
  until: "2026-11-20 12:00:00"   # leave out = until switched off
```

**Areas:** the default is **all areas**. An alarm card with `bereich: granny_flat` switches the
guest mode only for this area – so the granny flat can have guests while the house is armed
automatically as usual.

**Example with a free time:** the in-laws stay until Sunday 6 pm. 👥 Guest mode → Or until:
*Sunday, 18:00* → Apply.

**Example:** on Friday evening the babysitter comes. On the tablet: 👥 Guest mode → *until
tomorrow 10 am*. The parents leave – Hauswacht does not arm "Away", and at 11 pm not "Night"
either. On Saturday at 10 am the guest mode ends by itself, the automation applies again.

Switching on and off is in the logbook (event `GuestMode`) and is sent as a message via the event
"Automation".

## Arm by closing the door

In the profile, expandable under **"Arm by closing the door"**:

| Setting | Meaning |
|---|---|
| Arm as soon as the exit door is closed | on/off (default off) |
| Exit doors | e.g. front and back door |
| Settle time after closing | the door has to stay closed this long after closing (default 5 s, 1–60 s) |

Sequence: arm → exit delay runs → door open, out, door closed → after the settle time the system
is armed without waiting for the full exit delay. If the door opens again during the settle
time, it starts over.

- If the option is on, the **exit doors may be open when arming**. Other open sensors are checked
  as usual.
- If the exit doors are still open at the end of the exit delay, the normal check of the profile
  applies.

## Areas

**Settings page → System → Areas.** For systems whose parts are armed **independently** – e.g. garage
armed while someone is in the house. Without further areas nothing changes.

- The **first area** (default name "House") is the main system. It can be renamed but not
  deleted; its entity IDs stay unchanged. Always-active sensors, homecoming observation,
  reminder "everyone away" and siren test belong to it.
- **Each alarm profile belongs to exactly one area.** The alarm panel buttons are free per area:
  house and garage may both have a button "Away".
- **Sensor groups and trigger rules** are building blocks for all areas. A sensor may appear in
  several areas; only the areas that are currently armed trigger.
- Each further area gets its own device **"Hauswacht &lt;name&gt;"** with alarm panel
  (`alarm_control_panel.hauswacht_garage`), profile selection and buttons.
- **"All areas"** (`alarm_control_panel.hauswacht_all_areas`): a button arms every area with the
  profile assigned to this button there; areas without such a profile stay as they are.
  "Disarm" disarms all areas (during an alarm: end alarm). If one area fails (e.g. window open),
  the others are switched anyway, and the message names what did not work. The most important
  state is shown: alarm > entry delay > exit delay > all disarmed > common armed state;
  differently armed areas show "Armed (custom)", details in the attribute `areas`.
- **User rights** apply either to all areas alike or per area, see
  [Users](users.md#rights).
- **Shared by all areas:** PIN lockout, test mode and sirens. Test mode can only be switched
  while all areas are disarmed; a siren used by two areas at the same time stays on until both
  have ended their alarm.
- **Presence is the same in all areas** (*from 0.66.0b4*): signals per person, home Wi-Fis,
  [arriving and leaving per signal](#arriving-and-leaving-per-signal), "away only with proof" and
  all entry doors apply to every area. Whoever counts as away in the house also counts as away for
  "arm when all away" in the garage. Up to 0.66.0b3 an additional area only saw the person
  entity, not the additional signals. Measuring (homecoming observation) only happens in the
  first area.
- **Notifications** carry the area name in the title, e.g. "Hauswacht: alarm (Garage)".
- An area can only be deleted when no alarm profile belongs to it any more. Its device and
  entities disappear with it.
