# Remote Speaker for FPP

Lets visitors turn on a speaker by pressing a button. The speaker plays the
show's audio from an Si4703 FM receiver (driven by an Arduino over USB), tuned
to the show's own broadcast, so the sound is always in step with the lights.

The speaker turns on only when:

- the show is playing (the plugin asks the master FPP directly);
- the time is inside one of the allowed windows on the **Schedule** tab; and
- it isn't already on.

It turns off again after a set number of songs (or seconds), when the show
stops, or when the allowed window ends. Each window has its own volume.

## Requirements

- FPP 8.4 or later. It's built for FPP 10. On FPP 8 and 9, click **Restart
  FPPD** after installing or updating.
- This FPP running in **Remote** mode with MultiSync, like your other remotes.
- An Si4703 FM receiver on an Arduino running the bundled sketch, plugged in
  by USB.
- A push button wired to a GPIO pin. A donation-box sensor is optional.

## Installing

Use Content Setup → Plugin Manager. The plugin isn't in the public list yet,
so paste this into the "install from URL" box:

`https://raw.githubusercontent.com/jcrossbdn/fpp-remote-speaker/master/pluginInfo.json`

To update later, push to GitHub and click **Update** on the plugin in the
Plugin Manager. After an update, press Ctrl+F5 on the plugin page so the
browser loads the new page script.

## Setting up

### 1. Wire the button

Connect a normally-open push button between a GPIO pin and ground. The
original build uses header pin 37 (`P1-37`, GPIO26) for the music button and
pin 35 (`P1-35`, GPIO19) for the donation box. Pin 35 is also an audio (I2S)
pin, so pick another one if you add an I2S sound card.

### 2. Map it to the plugin's command

On Input/Output Setup → GPIO Inputs, add a trigger for the pin:

- Pull: **Pull Up** (the button pulls the pin to ground)
- Debounce: **100 ms** or more
- Falling: command **Remote Speaker - Button Press**

For the donation box, add a second trigger that runs
**Remote Speaker - Donation**.

### 3. Connect the FM receiver

Flash `arduino/si4703_serial_radio/si4703_serial_radio.ino` to the Arduino
that drives the Si4703, plug it into a USB port, and choose it under
**Settings → FM Receiver → Serial Port**.

- The plugin talks to it exactly as plugin v1 did:
  - commands end with a carriage return;
  - it waits for the sketch's start-up message, then sends one command at a
    time, waiting for each JSON reply;
  - it tunes with `f` + MHz × 100 (104.1 → `f10410`), then sets the volume with
    `v0`–`v15`. A window's volume maps to `floor(percent × 15 / 100)`, and the
    plugin sends `v0` when the speaker is off.
- If the Arduino restarts, the plugin sets the volume (and the station, if
  you set **Tune To**) again.

### 4. The master

Nothing to set. FPP records which master sends this remote its sync packets,
and the plugin asks that master directly what's playing. So this remote
doesn't need the show's `.fseq` or audio files.

- The master is found the first time it plays after this FPP starts.
- If the master stops answering, the speaker stays on for up to 20 seconds.
  After that the plugin uses this FPP's own status and looks the master up
  again.
- **Master Address Override** is only for following a different FPP than the
  one MultiSync reports.

### 5. Set the allowed times

On the **Schedule** tab, add the windows when visitors may turn the speaker
on, and the volume for each.

- A window that ends before it starts runs past midnight (22:00–02:00).
- One that starts and ends at the same time covers the whole day.
- Where windows overlap, the first one in the list wins.

### 6. Optional: light the button

Choose a **Button-Ready Effect** under Settings → Lights. The plugin loops it
while the speaker can be turned on. It stops the effect while the speaker is
playing, when the show stops, and outside the allowed times, even if something
else started it.

## The plugin page

- **Status:** the speaker, the show (with the song from the master), the
  allowed times and the FM receiver, live. The buttons:
  - **Press Button** tests the button. It follows the same rules as the real
    button, but isn't recorded in the Activity history or totals.
  - **On Until Show Ends** keeps the speaker on until the show stops.
  - **Test 30s** turns it on for 30 seconds, ignoring the show and the
    schedule.
  - **Off** turns it off now.
- **Schedule:** the allowed time windows and their volumes, with a 24-hour bar.
- **Settings:** all options, saved as you change them.
- **Activity:** presses per day for the last 30 days, recent presses and their
  results, and **Delete History**.
- **Setup:** a short version of the setup steps above.

## FPP commands

These can be used from GPIO triggers, playlists, schedules or MQTT like any
other FPP command.

| Command | What it does |
|---|---|
| Remote Speaker - Button Press | A visitor pressed the button. Recorded in the history. |
| Remote Speaker - Donation | The donation sensor fired. Recorded, and the thank-you effect plays if one is set. |
| Remote Speaker - Off | Turns the speaker off now. |
| Remote Speaker - On Until Show Ends | Turns it on and keeps it on until the show stops, ignoring the song/time limit and the allowed times. The next show uses the normal rules. |
| Remote Speaker - Test On (seconds) | Turns it on for a few seconds, ignoring the show and the schedule. |

## Settings reference

### Button & Turn-off Rules

| Setting | Default | What it does |
|---|---|---|
| Button Enabled | on | When off, presses are recorded but never turn the speaker on. |
| Turn Speaker Off After | Songs | After a number of songs, or after a fixed time. |
| Songs to Play | 1 | Songs per press. The song playing when the button is pressed counts as the first. |
| Short-Song Bonus | 30 s | If the current song has less than this left, it doesn't count, so the visitor also hears the next one. 0 turns this off. |
| Don't Count Sequences Shorter Than | 0 (off) | Short in-between sequences (intros, interludes) shorter than the chosen time (0:05 to 3:00) don't count as songs. Once the visitor has heard their songs, the speaker still turns off when the next sequence starts, short or not. |
| Play For | 300 s | How long the speaker stays on per press, in Seconds mode. |

### Show Detection

| Setting | Default | What it does |
|---|---|---|
| Master Address Override | blank | Leave blank to use the master found through MultiSync. |
| Show-Stopped Grace Period | 5 s | How long the show must be stopped before the speaker turns off, so the gap between songs doesn't cut it off. |

### FM Receiver

| Setting | Default | What it does |
|---|---|---|
| Control FM Receiver | on | Send volume commands to the Arduino sketch. |
| Serial Port | none | The Arduino's USB port. Reload the page after plugging it in. |
| Baud Rate | 9600 | Must match `Serial.begin()` in the sketch. |
| Tune To (FM dial) | blank | Optional. The show's station as on a dial, e.g. 104.1, sent each time the receiver connects. `1041` or `10410` are also understood. The field shows the exact command it will send. |
| Sketch Frequency Units | MHz × 100 | How the sketch's `f` command expects it: MHz × 100 (104.1 = `f10410`, what plugin v1 sent) or MHz × 10 (`f1041`). |
| Mirror State to FPP Volume | on | Sets this FPP's volume to 0 while the speaker is off and to the window's volume while on, for status displays. |

### Lights

| Setting | Default | What it does |
|---|---|---|
| Button-Ready Effect | none | Looped while the speaker can be turned on. |
| Donation Thank-You Effect | none | Played once by the Donation command. |

### History & Logging

| Setting | Default | What it does |
|---|---|---|
| Keep Press Times For | 30 days | Each press is deleted after this long. Daily totals are kept for a year. |
| Debug Logging | off | Writes detailed state changes, including each press, to the log. |

## Files and privacy

| Where | What |
|---|---|
| `config/plugin.fpp-remote-speaker` | Settings |
| `plugindata/fpp-remote-speaker/presses.jsonl` | One line per press: the time and the result. Kept 30 days by default. |
| `plugindata/fpp-remote-speaker/totals.json` | Daily totals, kept for a year |
| `logs/plugin-fpp-remote-speaker.log` | Runtime log. Individual presses only appear when Debug Logging is on. |

You can delete the press history from the Activity tab. The plugin talks only
to this FPP, to the master FPP it syncs to, and to the receiver plugged into
this device. The FM receiver only receives; nothing is broadcast.

## Troubleshooting

### "The Remote Speaker helper is not running"

Click **Restart FPPD**. If it still isn't running, check
`plugin-fpp-remote-speaker.log` under Content Setup → File Manager → Logs.

### Show shows "Waiting to hear from the master"

The master is found from its sync packets, which it only sends while
playing. It's found within a few seconds of the first song. Check that this
FPP is in Remote mode and the master has MultiSync on.

### "Outside allowed times" when it shouldn't be

The allowed times follow this FPP's clock and time zone, not your browser's.
A freshly imaged FPP is often on UTC. The **Allowed Times** card shows the
FPP's time and warns when its time zone differs from your browser's. Set the
time zone in FPP Settings, then click **Restart FPPD**.

### The receiver doesn't tune to the station

The **FM Receiver** card on the Status tab shows the command sent (e.g.
`f1041`) and the station the Arduino reports back. If the reported station
is wrong, for example 1041.0 MHz or 10.4 MHz, change **Sketch Frequency
Units**. The receiver re-tunes within about 10 seconds.

### FM receiver "Not connected"

Check the Serial Port setting and the USB cable, then reload the page. The
status shows the exact error from the port.

### Button does nothing

Look at the **Last Press** card and the **Activity** tab. Each press shows
why it was ignored: show not playing, outside allowed times, already on, or
button disabled. If nothing appears at all, check the GPIO Inputs trigger.

### The page looks out of date after an update

Press Ctrl+F5 to reload the page script.

## How it works

`callbacks.sh` starts `bin/remote_speaker.py` when fppd loads the plugin, and
stops it when fppd unloads the plugin. The helper:

- finds the master from `/api/fppd/multiSyncStats` and reads the master's
  `/api/fppd/status` once a second, falling back to this FPP's own status;
- gets button presses from the plugin's FPP commands, through a request file
  and a signal;
- drives the receiver over serial;
- uses the FPP commands `Volume Set`, `Effect Start` and `Effect Stop`.

The help page you may be reading inside FPP is this README, shown with
[Parsedown](https://parsedown.org) (MIT licence, `help/Parsedown.php`).
