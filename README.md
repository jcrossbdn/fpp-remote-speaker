# Remote Speaker for FPP

Lets visitors turn on a speaker by pressing a button. The speaker plays the
show's audio from an Si4703 FM receiver (driven by an Arduino over USB), tuned
to the show's own broadcast.

The speaker turns on only when:

- the show is playing. The plugin finds the master this remote syncs to and
  asks it directly;
- the time is inside one of the allowed windows on the **Schedule** tab; and
- it isn't already on.

It turns off again after a set number of songs (or seconds), when the show
stops, or when the allowed window ends. Each window has its own volume.

Requires FPP 8.4 or later (built for FPP 10; on FPP 8 and 9, restart FPPD after installing).

## What's new in 2.0

- Uses FPP's own **GPIO Inputs** page for the button (pull-up, debounce, works
  on the Pi 5). The plugin no longer reads the GPIO pin itself.
- Finds the **master FPP** automatically through MultiSync and asks it directly
  whether the show is playing, so the remote no longer needs matching sequence
  or audio files.
- Controls the **Si4703 receiver** directly: `v0`–`v15` over serial, and it
  restores the volume if the Arduino restarts.
- New page with live status, a schedule editor, settings, press history with
  charts, and setup help. It works in light and dark themes and on phones.
- Follows the current FPP plugin rules: started and stopped by fppd (no systemd
  unit), one log file, settings in `config/plugin.fpp-remote-speaker`,
  dependencies declared, and a privacy disclosure.

## Setup

1. **Install.** Use Content Setup → Plugin Manager. The plugin isn't in the
   public list yet, so paste this into the "install from URL" box:
   `https://raw.githubusercontent.com/jcrossbdn/fpp-remote-speaker/master/pluginInfo.json`
2. **Button.** Wire a push button between a GPIO pin and ground. Then on
   Input/Output Setup → GPIO Inputs, add a trigger for that pin:
   - Pull Up
   - 100 ms debounce or more
   - Falling edge runs the command **Remote Speaker - Button Press**

   The original build used header pin 37 (`P1-37`).
3. **Receiver.** Flash `arduino/si4703_serial_radio/si4703_serial_radio.ino`,
   plug the Arduino in, and pick its port under Settings → FM Receiver.
4. **Master.** Nothing to set. Run this FPP in Remote mode with MultiSync on.
   FPP records which master sends it sync packets (`masterIP` in
   `/api/fppd/multiSyncStats`), and the plugin asks that master directly what's
   playing, so this remote doesn't need the show's `.fseq` or audio files.
   - The master is found the first time it plays after this FPP starts.
   - If the master stops answering, the speaker stays on for up to 20 seconds.
     After that the plugin uses this FPP's own status and looks the master up
     again.
   - *Master Address Override* under Settings → Show Detection is only for
     following a different FPP.
5. **Schedule.** Add your allowed windows and volumes on the Schedule tab.
6. **Optional extras:**
   - A *Button-Ready Effect* that loops while the speaker can be turned on.
   - A second GPIO trigger for the donation box, which runs
     **Remote Speaker - Donation**.

## FPP commands

| Command | What it does |
|---|---|
| Remote Speaker - Button Press | A visitor pressed the button. |
| Remote Speaker - Donation | The donation sensor fired. It's recorded, and the thank-you effect plays if one is set. |
| Remote Speaker - Off | Turns the speaker off now. |
| Remote Speaker - On Until Show Ends | Turns it on and keeps it on until the show stops, ignoring the song/time limit and the allowed times. The next show uses the normal rules. |
| Remote Speaker - Test On (seconds) | Turns it on for a few seconds, ignoring the show and the schedule. |

## Files

| Where | What |
|---|---|
| `config/plugin.fpp-remote-speaker` | Settings |
| `plugindata/fpp-remote-speaker/presses.jsonl` | One line per press. Kept 30 days by default, then purged. |
| `plugindata/fpp-remote-speaker/totals.json` | Daily totals, kept for a year |
| `logs/plugin-fpp-remote-speaker.log` | Runtime log. Individual presses are only logged when Debug Logging is on. |

You can delete the press history from the Activity tab.

## How it works

`callbacks.sh` starts `bin/remote_speaker.py` when fppd loads the plugin, and
stops it when fppd unloads the plugin. The helper:

- finds the master from `/api/fppd/multiSyncStats` and reads the master's
  `/api/fppd/status` once a second, falling back to this FPP's own status;
- gets button presses from the plugin's FPP commands, through a request file
  and a signal;
- drives the receiver over serial;
- uses the FPP commands `Volume Set` (to mirror the speaker state into this
  FPP's volume, for status displays), `Effect Start` and `Effect Stop`.
