#!/usr/bin/python3
"""fpp-remote-speaker helper.

Started and stopped by fppd through callbacks.sh (scripts/daemon.sh). It:

* finds the master this remote syncs to (MultiSync's masterIP) and asks it
  directly whether the show is playing, falling back to this FPP's own
  /api/fppd/status if there is no master or it can't be reached;
* takes button presses from the "Remote Speaker - Button Press" FPP command
  (commands/send.sh drops a request file and sends SIGUSR1);
* turns the Si4703 FM receiver on and off over USB serial, at the volume of
  the current time window;
* optionally mirrors that state into this FPP's volume (0 = off) for status
  displays, and loops a "button ready" effect while the speaker can be used;
* records every press (kept N days) and daily totals (kept a year) under
  plugindata/fpp-remote-speaker/.

Everything FPP-side goes through the HTTP API and FPP commands.
"""

import fcntl
import glob
import json
import logging
import logging.handlers
import os
import pwd
import re
import signal
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime

REPO = "fpp-remote-speaker"
MEDIADIR = os.environ.get("MEDIADIR", "/home/fpp/media")
LOGDIR = os.environ.get("LOGDIR", os.path.join(MEDIADIR, "logs"))
CONFIG_FILE = os.path.join(MEDIADIR, "config", "plugin." + REPO)
DATADIR = os.path.join(MEDIADIR, "plugindata", REPO)
REQDIR = os.path.join(DATADIR, "requests")
PIDFILE = os.path.join(DATADIR, "daemon.pid")
STATE_FILE = os.path.join(DATADIR, "state.json")
PRESS_FILE = os.path.join(DATADIR, "presses.jsonl")
TOTALS_FILE = os.path.join(DATADIR, "totals.json")
API = os.environ.get("RS_FPP_API", "http://127.0.0.1/api")

POLL_SECONDS = 1.0
REQUEST_MAX_AGE = 15        # a press older than this (helper was down) is not acted on
TOTALS_DAYS = 366
RECEIVER_MAX_LEVEL = 15     # Si4703 volume range in the sketch is 0..15
STARTUP_WAIT = 10           # seconds to wait for the sketch after opening the port (as v1)
REPLY_WAIT = 5              # seconds to wait for the reply to each command
MASTER_TIMEOUT = 1.5        # seconds to wait for the master before using our own status
MASTER_RETRY = 5            # seconds between retries while the master is unreachable
MASTER_HOLD = 20            # a master that was playing is assumed still playing this long if it stops answering
HOST_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9.-]{0,252})(:[0-9]{1,5})?$")

DEFAULTS = {
    "RSEnabled": "1",
    "RSOffMode": "songs",
    "RSOffSongs": "1",
    "RSMinRemaining": "30",
    "RSIgnoreShorter": "0",
    "RSOffSeconds": "300",
    "RSShowStopGrace": "5",
    "RSReceiverEnabled": "1",
    "RSSerialPort": "",
    "RSSerialBaud": "9600",
    "RSTuneFreq": "",
    "RSFreqUnits": "10",
    "RSMirrorVolume": "1",
    "RSButtonEffect": "",
    "RSDonationEffect": "",
    "RSHistoryDays": "30",
    "RSDebug": "0",
    "RSMasterHost": "",
    # "start-end@volume" windows, comma separated. Plain text on purpose: FPP
    # before 10 wraps every plugin setting in double quotes, so a value
    # containing quotes (JSON) would corrupt the config file.
    "RSVolumeSchedule": "17:00-22:00@95,22:00-00:00@60",
}

log = logging.getLogger(REPO)


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------

def setup_logging():
    os.makedirs(LOGDIR, exist_ok=True)
    handler = logging.handlers.WatchedFileHandler(os.path.join(LOGDIR, "plugin-%s.log" % REPO))
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)


try:
    _FPP = pwd.getpwnam("fpp")
    FPP_UID, FPP_GID = _FPP.pw_uid, _FPP.pw_gid
except KeyError:
    FPP_UID = FPP_GID = None


def give_to_fpp(path):
    """Files here are read (and cleared) by the web page, which runs as fpp."""
    if FPP_UID is not None and os.geteuid() == 0:
        try:
            os.chown(path, FPP_UID, FPP_GID)
        except OSError:
            pass


def ensure_dir(path):
    os.makedirs(path, exist_ok=True)
    give_to_fpp(path)


def write_json_atomic(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, separators=(",", ":"), sort_keys=True)
    os.chmod(tmp, 0o644)
    give_to_fpp(tmp)
    os.replace(tmp, path)


def to_int(value, default, lo, hi):
    try:
        v = int(float(str(value).strip()))
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, v))


def effect_key(name):
    """FPP lists running effects without .eseq; settings may have it."""
    name = str(name or "").strip()
    return name[:-5] if name.lower().endswith(".eseq") else name


def parse_duration(text):
    """'0:45', '1:30', '45' (seconds) or blank -> seconds (0 = off); None if invalid."""
    s = str(text or "").strip()
    if not s:
        return 0
    parts = s.split(":")
    if len(parts) > 3 or not all(p.strip().isdigit() for p in parts):
        return None
    secs = 0
    for p in parts:
        secs = secs * 60 + int(p)
    return min(secs, 3600)


def parse_dial_mhz(text):
    """FM frequency as on a dial ("104.1"). Also accepts the forms people type
    from the sketch's presets ("1041" = 100 kHz steps, "10410" = 10 kHz
    steps). Returns MHz rounded to 0.01, or None if it isn't an FM frequency."""
    s = str(text or "").strip().lower().replace("mhz", "").replace("fm", "").strip()
    try:
        v = float(s)
    except ValueError:
        return None
    for scale in (1, 10, 100):
        mhz = v / scale
        if 76.0 <= mhz <= 108.0:
            return round(mhz, 2)
    return None


def hhmm_to_minutes(text):
    """'17:30' / '1730' / 1730 -> minutes after midnight; '24:00' -> 1440."""
    s = str(text).strip().replace(":", "")
    if not s.isdigit() or len(s) > 4:
        raise ValueError("bad time %r" % text)
    s = s.zfill(4)
    h, m = int(s[:2]), int(s[2:])
    if h > 24 or m > 59 or (h == 24 and m):
        raise ValueError("bad time %r" % text)
    return h * 60 + m


# --------------------------------------------------------------------------
# configuration (our own config/plugin.<repoName> file, written by FPP's UI)
# --------------------------------------------------------------------------

def parse_plugin_config(path):
    values = {}
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line or line[0] in ";#" or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                val = val.strip()
                if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
                    val = val[1:-1]
                values[key.strip()] = val
    except FileNotFoundError:
        pass
    return values


class Config:
    def __init__(self):
        self.mtime = None
        self.raw = dict(DEFAULTS)
        self.windows = []
        self.load(force=True)

    def load(self, force=False):
        try:
            mtime = os.stat(CONFIG_FILE).st_mtime_ns
        except FileNotFoundError:
            mtime = 0
        if not force and mtime == self.mtime:
            return False
        self.mtime = mtime
        raw = dict(DEFAULTS)
        raw.update(parse_plugin_config(CONFIG_FILE))
        self.raw = raw

        self.enabled = raw["RSEnabled"] == "1"
        self.off_mode = "seconds" if raw["RSOffMode"] == "seconds" else "songs"
        self.off_songs = to_int(raw["RSOffSongs"], 1, 1, 20)
        self.min_remaining = to_int(raw["RSMinRemaining"], 30, 0, 600)
        self.ignore_shorter = parse_duration(raw["RSIgnoreShorter"])
        if self.ignore_shorter is None:
            log.warning("ignoring 'Don't Count Sequences Shorter Than' value %r: use m:ss, e.g. 0:45",
                        raw["RSIgnoreShorter"])
            self.ignore_shorter = 0
        self.off_seconds = to_int(raw["RSOffSeconds"], 300, 10, 3600)
        self.grace = to_int(raw["RSShowStopGrace"], 5, 0, 120)
        self.receiver_enabled = raw["RSReceiverEnabled"] == "1"
        self.master_host = raw["RSMasterHost"].strip()
        if self.master_host.lower().startswith("http://"):
            self.master_host = self.master_host[7:]
        self.master_host = self.master_host.rstrip("/")
        if self.master_host and not HOST_RE.match(self.master_host):
            log.error("ignoring master FPP address %r: use a host name or IP, optionally with :port", self.master_host)
            self.master_host = ""
        self.serial_port = raw["RSSerialPort"].strip()
        # Settings can be written by anyone on the LAN (FPP has no login by
        # default), and this runs as root: only ever open a serial device.
        if self.serial_port and not re.match(
                r"^/dev/(serial/by-(id|path)/[A-Za-z0-9._:+@-]+|tty(ACM|USB|AMA|S)[0-9]+)$", self.serial_port):
            log.error("ignoring serial port %r: not a serial device path", self.serial_port)
            self.serial_port = ""
        self.serial_baud = to_int(raw["RSSerialBaud"], 9600, 1200, 1000000)
        self.tune_value = None
        self.tune_mhz = parse_dial_mhz(raw["RSTuneFreq"])
        if self.tune_mhz is not None:
            # The sketch's "f" command takes a whole number. v1 sent MHz x 100
            # (10 kHz steps: 104.1 MHz -> f10410), which is the default; the
            # other choice is 100 kHz steps (104.1 MHz -> f1041).
            step = 100 if raw["RSFreqUnits"] == "100" else 10
            self.tune_value = int(round(self.tune_mhz * 1000 / step))
        elif raw["RSTuneFreq"].strip():
            log.warning("ignoring tune frequency %r: enter it as on an FM dial, e.g. 104.1", raw["RSTuneFreq"])
        self.mirror_volume = raw["RSMirrorVolume"] == "1"
        self.button_effect = raw["RSButtonEffect"].strip()
        self.donation_effect = raw["RSDonationEffect"].strip()
        self.history_days = to_int(raw["RSHistoryDays"], 30, 1, 365)
        self.debug = raw["RSDebug"] == "1"
        log.setLevel(logging.DEBUG if self.debug else logging.INFO)
        self.windows = self._parse_windows(raw["RSVolumeSchedule"])
        log.info("settings loaded: show status from %s, %d time window(s), off after %s, receiver %s",
                 ("master " + self.master_host) if self.master_host else "the master found automatically",
                 len(self.windows),
                 ("%d song(s)" % self.off_songs) if self.off_mode == "songs" else ("%ds" % self.off_seconds),
                 (self.serial_port or "no port set") if self.receiver_enabled else "disabled")
        return True

    @staticmethod
    def _parse_windows(text):
        text = (text or "").strip()
        if text and text[0] in "[{":
            try:                            # JSON, as saved by 2.0 test builds
                items = json.loads(text)
            except ValueError:
                log.error("volume schedule %r is not valid; no time windows active", text)
                return []
            if isinstance(items, dict):
                items = items.get("windows")
        else:                               # 17:00-22:00@95,22:00-00:00@60
            items = []
            for part in filter(None, (p.strip() for p in text.split(","))):
                span, _, vol = part.partition("@")
                start, _, end = span.partition("-")
                items.append({"start": start, "end": end, "volume": vol})
        windows = []
        for item in items if isinstance(items, list) else []:
            try:
                start = hhmm_to_minutes(item["start"])
                end = hhmm_to_minutes(item["end"])
                vol = to_int(item.get("volume"), 0, 0, 100)
            except (KeyError, TypeError, ValueError) as e:
                log.warning("skipping bad time window %r: %s", item, e)
                continue
            windows.append({"start": start % 1440, "end": end % 1440, "volume": vol})
        return windows

    def window_at(self, when):
        """First window containing `when` (datetime); end is exclusive.
        start > end runs past midnight; start == end means all day."""
        now = when.hour * 60 + when.minute
        for w in self.windows:
            s, e = w["start"], w["end"]
            if s == e or (s < e and s <= now < e) or (s > e and (now >= s or now < e)):
                return w
        return None


# --------------------------------------------------------------------------
# FPP HTTP API
# --------------------------------------------------------------------------

class FPP:
    def __init__(self):
        self.last_error = None
        self.timeout = 2.0

    def _request(self, path, body=None, base=API, timeout=None):
        data = None
        headers = {}
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(base + path, data=data, headers=headers,
                                     method="POST" if body is not None else "GET")
        with urllib.request.urlopen(req, timeout=timeout or self.timeout) as r:
            raw = r.read(1 << 20)
        try:
            return json.loads(raw.decode("utf-8", "replace"))
        except ValueError:
            return raw.decode("utf-8", "replace")

    def status(self):
        """This FPP's own status (on a remote: what it is playing in sync)."""
        try:
            st = self._request("/fppd/status")
            if self.last_error:
                log.info("FPP status is readable again")
            self.last_error = None
            return st
        except (urllib.error.URLError, OSError, ValueError) as e:
            if self.last_error != str(e):
                log.warning("cannot read FPP status: %s", e)
            self.last_error = str(e)
            return None

    def get(self, path):
        """GET one of this FPP's API endpoints; None on failure."""
        try:
            return self._request(path)
        except (urllib.error.URLError, OSError, ValueError) as e:
            log.debug("GET %s failed: %s", path, e)
            return None

    def master_status(self, host):
        """The master's status, read straight from it over the network. Does
        not depend on this remote having the show's sequence or audio files.
        Raises on any failure so the caller can fall back."""
        st = self._request("/fppd/status", base="http://%s/api" % host, timeout=MASTER_TIMEOUT)
        if not isinstance(st, dict) or "status_name" not in st:
            raise ValueError("unexpected reply (is %s an FPP?)" % host)
        return st

    def command(self, name, *args):
        try:
            self._request("/command", {"command": name, "args": [str(a) for a in args]})
            log.debug("FPP command %s %s", name, list(args))
            return True
        except (urllib.error.URLError, OSError, ValueError) as e:
            log.warning("FPP command %s failed: %s", name, e)
            return False


# --------------------------------------------------------------------------
# Si4703 FM receiver over serial (arduino/si4703_serial_radio sketch)
# --------------------------------------------------------------------------

class Receiver(threading.Thread):
    """Owns the serial port. The main loop only sets the wanted level; this
    thread (re)connects, waits for the sketch to boot, tunes, and keeps the
    receiver at the wanted level."""

    def __init__(self):
        super().__init__(name="receiver", daemon=True)
        self.lock = threading.Lock()
        self.wake = threading.Event()
        self.stopping = False
        self.port = ""
        self.baud = 9600
        self.enabled = False
        self.tune_value = None
        self.tune_sent = None       # last "f" command sent, e.g. "f10410"
        self._rx = b""
        self._need_init = False
        self.station = None         # what the sketch reports it tuned to
        self.wanted = 0
        self.sent = None
        self.reported = None
        self.connected = False
        self.error = None
        self.config_gen = 0
        try:
            import serial  # noqa: F401  (python3-serial)
            self.serial_mod = serial
        except ImportError:
            self.serial_mod = None

    def configure(self, cfg):
        with self.lock:
            changed = (self.port, self.baud, self.enabled, self.tune_value) != \
                (cfg.serial_port, cfg.serial_baud, cfg.receiver_enabled, cfg.tune_value)
            self.port, self.baud = cfg.serial_port, cfg.serial_baud
            self.enabled, self.tune_value = cfg.receiver_enabled, cfg.tune_value
            if changed:
                self.config_gen += 1
        self.wake.set()

    def set_level(self, level):
        with self.lock:
            self.wanted = max(0, min(RECEIVER_MAX_LEVEL, int(level)))
        self.wake.set()

    def stop(self):
        self.stopping = True
        self.wake.set()

    def snapshot(self):
        with self.lock:
            return {
                "enabled": self.enabled,
                "port": self.port,
                "connected": self.connected,
                "level": self.reported if self.reported is not None else self.sent,
                "wanted": self.wanted,
                "error": self.error,
                "tuneSent": self.tune_sent,
                "station": self.station,
            }

    def _set_error(self, msg):
        with self.lock:
            if msg != self.error and msg:
                log.warning("FM receiver: %s", msg)
            self.error = msg

    def run(self):
        while not self.stopping:
            with self.lock:
                port, baud, enabled, gen = self.port, self.baud, self.enabled, self.config_gen
            if not enabled:
                self._set_error(None)
                self.wake.wait(5)
                self.wake.clear()
                continue
            if self.serial_mod is None:
                self._set_error("python3-serial is not installed")
                self.wake.wait(30)
                self.wake.clear()
                continue
            if not port:
                self._set_error("no serial port selected")
                self.wake.wait(5)
                self.wake.clear()
                continue
            try:
                self._session(port, baud, gen)
            except Exception as e:  # serial errors, unplugged cable, ...
                self._set_error("%s: %s" % (port, e))
            with self.lock:
                self.connected = False
                self.sent = None
            if not self.stopping:
                self.wake.wait(5)
                self.wake.clear()

    # The serial protocol below matches plugin v1's radioCommand(), which is
    # what the deployed Arduino sketch was built against:
    #  - commands end with a carriage return ("\r");
    #  - after opening the port (which restarts most Arduinos) wait up to 10 s
    #    for the sketch's first JSON line ({"radio":"ready"});
    #  - send one command at a time and wait for its one-line JSON reply
    #    before sending the next (v1 waited up to 10 s);
    #  - start-up order: tune ("f" + MHz x 100 by default), then "v0";
    #  - volume is only sent when it changes.
    def _session(self, port, baud, gen):
        ser = self.serial_mod.Serial(port, baud, timeout=0.2)
        self._rx = b""
        try:
            log.info("FM receiver: opened %s at %d baud; waiting for the sketch to start", port, baud)
            if self._wait_json(ser, STARTUP_WAIT) is None:
                log.info("FM receiver: no start-up message from the sketch after %ds; carrying on", STARTUP_WAIT)
            with self.lock:
                self.connected = True
                self.error = None
            self._init_radio(ser)
            while not self.stopping:
                with self.lock:
                    if gen != self.config_gen:
                        return  # settings changed: reconnect with the new ones
                    wanted = self.wanted
                if self._need_init:
                    self._init_radio(ser)
                elif wanted != self.sent:
                    self._command(ser, "v%d" % wanted)
                    with self.lock:
                        self.sent = wanted
                for line in self._read_lines(ser):
                    self._handle_line(line)
                if not self._rx:
                    self.wake.wait(0.3)
                    self.wake.clear()
        finally:
            try:
                ser.close()
            except Exception:
                pass

    def _init_radio(self, ser):
        """Tune (if a station is set), then send the current level, as v1 did."""
        self._need_init = False
        with self.lock:
            tune = self.tune_value
            wanted = self.wanted
            self.sent = None
        if tune:
            cmd = "f%d" % tune
            with self.lock:
                self.tune_sent = cmd
                self.station = None   # filled in by the sketch's reply
            log.info("FM receiver: tuning with %s", cmd)
            self._command(ser, cmd)
        self._command(ser, "v%d" % wanted)
        with self.lock:
            self.sent = wanted

    def _command(self, ser, cmd):
        """Send one command and wait for its JSON reply (or time out)."""
        ser.flush()
        ser.write((cmd + "\r").encode("ascii"))
        ser.flush()
        log.debug("FM receiver <- %s", cmd)
        if self._wait_json(ser, REPLY_WAIT) is None:
            log.warning("FM receiver: no reply to %s within %ds", cmd, REPLY_WAIT)

    def _read_lines(self, ser):
        """Complete lines received so far (the sketch ends lines with \r\n)."""
        chunk = ser.read(128)
        if chunk:
            self._rx += chunk
        lines = []
        while b"\n" in self._rx:
            line, self._rx = self._rx.split(b"\n", 1)
            lines.append(line.decode("ascii", "replace").strip())
        return lines

    def _wait_json(self, ser, seconds):
        """Read until a line containing a JSON object arrives; handle it and
        return it. None on timeout."""
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline and not self.stopping:
            for line in self._read_lines(ser):
                is_json = "{" in line and "}" in line
                self._handle_line(line)
                if is_json:
                    return line
        return None

    def _handle_line(self, line):
        if not line:
            return
        log.debug("FM receiver -> %s", line)
        try:
            msg = json.loads(line[line.index("{"):line.rindex("}") + 1])
        except ValueError:
            return
        if not isinstance(msg, dict):
            return
        if msg.get("radio") == "ready" and self.connected:
            # The sketch started again on its own (reset, brown-out): it is back
            # on its default station at volume 0, so tune and restore.
            log.info("FM receiver restarted; tuning and restoring volume")
            self._need_init = True
        if "station" in msg:
            station = str(msg["station"]).strip()
            with self.lock:
                self.station = station
            log.info("FM receiver reports it is tuned to %s", station)
        if "volume" in msg:
            with self.lock:
                self.reported = to_int(msg["volume"], None, 0, RECEIVER_MAX_LEVEL)

    def silence_now(self):
        """Best effort on shutdown: leave the speaker quiet."""
        with self.lock:
            port, enabled = self.port, self.enabled
        if not (enabled and port and self.serial_mod and self.connected):
            return
        self.set_level(0)
        time.sleep(0.5)


# --------------------------------------------------------------------------
# press history
# --------------------------------------------------------------------------

class History:
    def __init__(self):
        self.totals = {}
        self.last_purge = 0
        try:
            with open(TOTALS_FILE) as f:
                data = json.load(f)
            if isinstance(data, dict):
                self.totals = data
        except (OSError, ValueError):
            pass

    def record(self, when, kind, result, song=""):
        entry = {"t": round(when, 3), "kind": kind, "result": result}
        if song:
            entry["song"] = song
        new = not os.path.exists(PRESS_FILE)
        with open(PRESS_FILE, "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.write(json.dumps(entry, separators=(",", ":")) + "\n")
            fcntl.flock(f, fcntl.LOCK_UN)
        if new:
            os.chmod(PRESS_FILE, 0o644)
            give_to_fpp(PRESS_FILE)
        day = datetime.fromtimestamp(when).strftime("%Y-%m-%d")
        t = self.totals.setdefault(day, {})
        key = kind if kind == "donation" else ("started" if result == "started" else "ignored")
        if kind == "press":
            t["presses"] = t.get("presses", 0) + 1
        t[key] = t.get(key, 0) + 1
        write_json_atomic(TOTALS_FILE, self.totals)

    def clear(self):
        self.totals = {}
        for path in (PRESS_FILE, TOTALS_FILE):
            try:
                os.remove(path)
            except FileNotFoundError:
                pass
        log.info("press history cleared from the plugin page")

    def purge(self, days, force=False):
        now = time.time()
        if not force and now - self.last_purge < 3600:
            return
        self.last_purge = now
        cutoff = now - days * 86400
        if os.path.exists(PRESS_FILE):
            with open(PRESS_FILE, "r+") as f:
                fcntl.flock(f, fcntl.LOCK_EX)
                lines = f.readlines()
                keep = []
                for line in lines:
                    try:
                        if json.loads(line)["t"] >= cutoff:
                            keep.append(line)
                    except (ValueError, KeyError, TypeError):
                        pass
                if len(keep) != len(lines):
                    f.seek(0)
                    f.writelines(keep)
                    f.truncate()
                    log.info("removed %d press record(s) older than %d days", len(lines) - len(keep), days)
                fcntl.flock(f, fcntl.LOCK_UN)
        oldest = datetime.fromtimestamp(now - TOTALS_DAYS * 86400).strftime("%Y-%m-%d")
        stale = [d for d in self.totals if d < oldest]
        if stale:
            for d in stale:
                del self.totals[d]
            write_json_atomic(TOTALS_FILE, self.totals)


# --------------------------------------------------------------------------
# the speaker itself
# --------------------------------------------------------------------------

class Speaker:
    def __init__(self, cfg, fpp, receiver, history):
        self.cfg, self.fpp, self.receiver, self.history = cfg, fpp, receiver, history
        self.on = False
        self.on_since = None
        self.mode = None            # "songs" | "seconds" | "test"
        self.songs_played = 0
        self.off_at = None
        self.volume = 0
        self.last_off_reason = "startup"
        self.last_playing = 0.0     # monotonic time the show was last seen playing
        self.show_playing = False
        self.song_key = ""
        self.song_key_seen = False
        self.song_length = None        # seconds, once FPP reports it
        self.count_pending_since = None
        self.song_name = ""
        self.last_elapsed = None
        self.seconds_remaining = None
        self.fpp_online = False
        self.show_source = "local"  # "master" | "local" | "local-fallback"
        self.master_error = None
        self.master_retry_at = 0.0
        self.master_ok_at = 0.0
        self.local_mode = ""
        self.master_host = ""        # the master in use: override or discovered
        self.master_auto = False
        self.last_master_host = ""
        self.discovered_master = ""
        self.discovered_name = ""
        self.discover_at = 0.0
        self.volume_retry_at = 0.0
        self.window = None
        self.effect_running = None  # name of the effect we started
        self.effect_assert = 0.0
        self.effects_checked = -1e9
        self.running_effects = None
        self.fpp_volume_set = None
        self.last_press = None
        self.state_written = None

    # ----- inputs -----

    def discover_master(self):
        """Ask this FPP which master it is syncing to. A remote records the
        sender of the MultiSync packets it receives (masterIP in
        /api/fppd/multiSyncStats); it is empty until the master has played
        something since this FPP started."""
        now = time.monotonic()
        ip = name = ""
        stats = self.fpp.get("/fppd/multiSyncStats")
        if isinstance(stats, dict):
            ip = str(stats.get("masterIP") or "").strip()
            name = str(stats.get("masterHostname") or "").strip()
            if ip and not HOST_RE.match(ip):
                ip = name = ""
        if ip != self.discovered_master:
            if ip:
                log.info("found the master through MultiSync: %s%s", ip, " (%s)" % name if name else "")
            elif self.discovered_master:
                log.info("MultiSync no longer reports a master")
        self.discovered_master, self.discovered_name = ip, name
        # Re-check now and then in case the master's address changes; more
        # often while none is known yet.
        self.discover_at = now + (60 if ip else 5)

    def read_status(self):
        """Pick where the show status comes from:
        1. a master address typed in Settings (override), else
        2. on a remote, the master FPP found through MultiSync, else
        3. this FPP's own status (a player, or a remote with no master yet).
        Falls back to 3 while the master does not answer."""
        now = time.monotonic()
        local = self.fpp.status()
        self.local_mode = str(local.get("mode_name", "")) if isinstance(local, dict) else ""

        host, auto = self.cfg.master_host, False
        if not host and self.local_mode == "remote":
            if now >= self.discover_at:
                self.discover_master()
            host, auto = self.discovered_master, True
        self.master_host, self.master_auto = host, auto
        if host != self.last_master_host:
            self.master_retry_at = 0.0       # new master: try it straight away
            self.last_master_host = host

        if not host:
            self.master_error = None
            self.show_source = "local"
            return local
        if now < self.master_retry_at:       # master failed recently
            self.show_source = "local-fallback"
            return local
        try:
            st = self.fpp.master_status(host)
            if self.show_source != "master":
                log.info("reading show status from the master at %s%s", host,
                         " (found automatically)" if auto else " (address set in Settings)")
            self.master_error = None
            self.show_source = "master"
            self.master_ok_at = now
            return st
        except (urllib.error.URLError, OSError, ValueError) as e:
            msg = str(getattr(e, "reason", e))
            if msg != self.master_error:
                log.warning("master %s not reachable (%s); using this FPP's own status", host, msg)
            self.master_error = msg
            self.show_source = "local-fallback"
            # Don't wait on a dead master every second (that would delay
            # button presses); retry in a while, and re-ask MultiSync in case
            # the master's address changed.
            self.master_retry_at = time.monotonic() + MASTER_RETRY
            if auto:
                self.discover_at = 0.0
            return local

    def poll_fpp(self):
        st = self.read_status()
        now = time.monotonic()
        if (self.show_source == "local-fallback" and self.show_playing
                and now - self.master_ok_at < MASTER_HOLD and not self._local_playing(st)):
            # The master was playing a moment ago and has only stopped
            # answering (network blip, Wi-Fi). Don't let this remote's own idle
            # status switch the speaker off yet.
            self.last_playing = now
            return
        self.fpp_online = st is not None
        playing = False
        key = name = ""
        elapsed = remaining = None
        if isinstance(st, dict):
            seq = str(st.get("current_sequence") or "").strip()
            song = str(st.get("current_song") or "").strip()
            playing = bool(seq or song) and str(st.get("status_name", "")).startswith("playing")
            key = seq or song
            name = song or seq
            elapsed = to_int(st.get("seconds_elapsed"), None, 0, 10**7)
            remaining = to_int(st.get("seconds_remaining"), None, 0, 10**7)
        if playing:
            self.last_playing = now
            new_song = key != self.song_key or (
                elapsed is not None and self.last_elapsed is not None and elapsed + 2 < self.last_elapsed)
            if new_song:
                self.song_length = None
            self.song_key, self.song_name = key, name
            self.last_elapsed = elapsed
            # Length of the current sequence, as FPP reports it. FPP can show
            # 0 left for a moment right after a sequence starts, so it is only
            # trusted once played + left adds up to something.
            if elapsed is not None and remaining is not None and elapsed + remaining > 0:
                self.song_length = elapsed + remaining
            if new_song and self.song_key_seen:
                self.on_song_change(name)
            self.song_key_seen = True
            self.settle_pending_count(now)
        self.show_playing = playing
        self.seconds_remaining = remaining if playing else None

    @staticmethod
    def _local_playing(st):
        return isinstance(st, dict) and str(st.get("status_name", "")).startswith("playing") and bool(
            str(st.get("current_sequence") or "").strip() or str(st.get("current_song") or "").strip())

    def show_active(self):
        """Playing now, or stopped for less than the grace period (song gap)."""
        if self.show_playing:
            return True
        return self.last_playing > 0 and time.monotonic() - self.last_playing <= self.cfg.grace

    # ----- events -----

    def on_song_change(self, new_name):
        log.debug("song changed to %s", new_name)
        self.count_pending_since = None
        if not (self.on and self.mode == "songs"):
            return
        if self.songs_played >= self.cfg.off_songs:
            # They have heard their songs: off as soon as anything else starts,
            # including a short in-between sequence.
            self.turn_off("played %d song(s)" % self.cfg.off_songs)
        else:
            # Count it once its length is known (it may be too short to count).
            self.count_pending_since = time.monotonic()
            self.settle_pending_count(self.count_pending_since)

    def is_short(self, length):
        limit = self.cfg.ignore_shorter
        return bool(limit and length is not None and length < limit)

    def settle_pending_count(self, now):
        """Count the sequence that just started as a song, unless it is shorter
        than "Don't Count Sequences Shorter Than". If FPP doesn't report a
        length within a few seconds, count it."""
        if self.count_pending_since is None:
            return
        if not (self.on and self.mode == "songs"):
            self.count_pending_since = None
            return
        if self.song_length is None and now - self.count_pending_since < 5:
            return
        self.count_pending_since = None
        if self.is_short(self.song_length):
            log.debug("not counting %s (%ds, shorter than %ds)", self.song_name,
                      self.song_length, self.cfg.ignore_shorter)
            return
        self.songs_played += 1
        log.debug("counting %s as song %d of %d", self.song_name, self.songs_played, self.cfg.off_songs)

    def press(self, when, simulated=False):
        """A button press. simulated=True is the plugin page's Press Button:
        same rules and same result, but not kept in the history or totals."""
        cfg = self.cfg
        window = cfg.window_at(datetime.fromtimestamp(when))
        if not cfg.enabled:
            result = "ignored-disabled"
        elif not self.show_active():
            result = "ignored-show-idle"
        elif window is None:
            result = "ignored-outside-schedule"
        elif self.on:
            result = "ignored-already-on"
        else:
            result = "started"
            if cfg.off_mode == "songs":
                played = 1 if self.show_playing else 0
                if played and self.is_short(self.song_length):
                    played = 0  # a short in-between sequence: their songs start with the next one
                if (played and cfg.min_remaining > 0 and self.seconds_remaining is not None
                        and self.seconds_remaining < cfg.min_remaining):
                    played = 0  # nearly over: give them the next song too
                self.turn_on("songs", window["volume"], songs_played=played)
            else:
                self.turn_on("seconds", window["volume"], seconds=cfg.off_seconds)
        self.last_press = {"t": when, "result": result, "simulated": simulated}
        if simulated:
            log.info("test press from the plugin page: %s (not recorded)", result)
            return
        log.debug("button press: %s", result)
        self.history.record(when, "press", result, self.song_name if self.show_playing else "")

    def donation(self, when):
        log.debug("donation sensor triggered")
        self.history.record(when, "donation", "recorded")
        if self.cfg.donation_effect:
            self.fpp.command("Effect Start", self.cfg.donation_effect, 0, "false", "true", "false")

    def test_on(self, seconds):
        w = self.cfg.window_at(datetime.now())
        vol = w["volume"] if w else max([x["volume"] for x in self.cfg.windows] or [80])
        log.info("test: speaker on for %ds at %d%%", seconds, vol)
        self.turn_on("test", vol, seconds=seconds)

    def show_on(self):
        """Operator override: on now, and stays on until the show stops,
        ignoring the songs/seconds limit and the allowed time windows."""
        if not self.show_active():
            log.info("On Until Show Ends ignored: the show is not playing")
            if not self.on:
                self.last_off_reason = "On Until Show Ends needs the show to be playing"
            return
        w = self.cfg.window_at(datetime.now())
        vol = w["volume"] if w else max([x["volume"] for x in self.cfg.windows] or [80])
        log.info("speaker on until the show ends (operator override)")
        self.turn_on("show", vol)

    # ----- state changes -----

    def turn_on(self, mode, volume, songs_played=0, seconds=None):
        self.on = True
        self.on_since = time.time()
        self.mode = mode
        self.songs_played = songs_played
        self.off_at = time.time() + seconds if seconds else None
        self.volume = volume
        log.info("speaker ON (%s) at %d%%", mode, volume)
        self.apply_outputs()

    def turn_off(self, reason):
        if self.on:
            log.info("speaker OFF: %s", reason)
        self.on = False
        self.on_since = None
        self.mode = None
        self.off_at = None
        self.songs_played = 0
        self.last_off_reason = reason
        self.apply_outputs()

    def tick(self):
        """Time-based rules, run every poll."""
        cfg = self.cfg
        self.window = cfg.window_at(datetime.now())
        if not self.on:
            return
        if self.off_at and time.time() >= self.off_at:
            self.turn_off("time is up")
        elif self.mode != "test" and not self.show_active():
            self.turn_off("the show stopped")
        elif self.mode == "show":
            # Override: only the show stopping (above) turns it off. Still
            # follow the window volume while inside one.
            if self.window is not None and self.window["volume"] != self.volume:
                self.volume = self.window["volume"]
                log.info("volume changed to %d%% for the new time window", self.volume)
                self.apply_outputs()
        elif self.mode != "test" and self.window is None:
            self.turn_off("the allowed time window ended")
        elif self.mode != "test" and self.window["volume"] != self.volume:
            self.volume = self.window["volume"]
            log.info("volume changed to %d%% for the new time window", self.volume)
            self.apply_outputs()

    def apply_outputs(self):
        pct = self.volume if self.on else 0
        # Same mapping as v1: floor(pct * 15 / 100), so 95% -> 14, 60% -> 9.
        self.receiver.set_level(pct * RECEIVER_MAX_LEVEL // 100)
        self.sync_fpp_volume()
        self.update_effect()

    def sync_fpp_volume(self):
        """Retry the mirrored volume if FPP was not reachable when it changed."""
        pct = self.volume if self.on else 0
        if self.cfg.mirror_volume and pct != self.fpp_volume_set and time.monotonic() >= self.volume_retry_at:
            if self.fpp.command("Volume Set", pct):
                self.fpp_volume_set = pct
            else:
                self.volume_retry_at = time.monotonic() + 10

    def refresh_running_effects(self, now):
        """Names of the effects FPP is running, whoever started them (every
        few seconds; None if FPP didn't answer)."""
        if now - self.effects_checked < 3:
            return
        self.effects_checked = now
        r = self.fpp.get("/fppd/effects")
        if isinstance(r, dict) and isinstance(r.get("runningEffects"), list):
            self.running_effects = {effect_key(e.get("name")) for e in r["runningEffects"] if isinstance(e, dict)}
        else:
            self.running_effects = None

    def update_effect(self):
        """The button-ready effect runs while the speaker can be turned on:
        button enabled, speaker off, show playing (counting the short gap
        between songs) and inside an allowed window. Otherwise it is stopped,
        even if something other than this plugin started it."""
        cfg = self.cfg
        name = effect_key(cfg.button_effect)
        want = name if (name and cfg.enabled and not self.on and self.show_active()
                        and self.window is not None) else None
        now = time.monotonic()
        self.refresh_running_effects(now)

        if self.effect_running and self.effect_running != want:
            self.fpp.command("Effect Stop", self.effect_running)
            if self.running_effects is not None:
                self.running_effects.discard(self.effect_running)
            self.effect_running = None
        if name and want is None and self.running_effects and name in self.running_effects:
            log.info("stopping %s: it was started elsewhere, but the speaker can't be turned on right now", name)
            self.fpp.command("Effect Stop", name)
            self.running_effects.discard(name)

        missing = self.running_effects is not None and want not in self.running_effects
        if want and (self.effect_running != want or missing or now - self.effect_assert > 30):
            # loop, background, and only if it is not already running: safe to
            # repeat, and it brings the effect back if something stopped it.
            if self.fpp.command("Effect Start", want, 0, "true", "true", "true"):
                self.effect_running = want
                if self.running_effects is not None:
                    self.running_effects.add(want)
            self.effect_assert = now

    def shutdown(self):
        self.fpp.timeout = 0.7   # daemon.sh gives us 3 seconds in total
        self.volume_retry_at = 0.0  # try the mirrored volume once more
        self.turn_off("helper stopped")
        if self.effect_running:
            self.fpp.command("Effect Stop", self.effect_running)
            self.effect_running = None

    # ----- state for the web page (written only when it changes) -----

    def write_state(self):
        rx = self.receiver.snapshot()
        w = self.window
        state = {
            "pid": os.getpid(),
            "fppOnline": self.fpp_online,
            # The helper's own clock decides the allowed times; the page uses
            # this to draw "now" in the FPP's time and spot a wrong time zone.
            "utcOffset": time.localtime().tm_gmtoff,
            "tzName": time.strftime("%Z"),
            "showSource": self.show_source,
            "masterHost": self.master_host,
            "masterName": self.discovered_name if self.master_auto else "",
            "masterAuto": self.master_auto,
            "localMode": self.local_mode,
            "masterError": self.master_error,
            "song": self.song_name if self.show_playing else "",
            "showPlaying": self.show_playing,
            "enabled": self.cfg.enabled,
            "window": None if w is None else {
                "start": "%02d:%02d" % divmod(w["start"], 60),
                "end": "%02d:%02d" % divmod(w["end"], 60),
                "volume": w["volume"]},
            "speakerOn": self.on,
            "onSince": self.on_since,
            "mode": self.mode,
            "volume": self.volume if self.on else 0,
            "songsPlayed": self.songs_played,
            "songsLimit": self.cfg.off_songs,
            "ignoreShorter": self.cfg.ignore_shorter,
            "offAt": self.off_at,
            "lastOffReason": self.last_off_reason,
            "buttonEffect": self.effect_running,
            "receiver": rx,
            "lastPress": self.last_press,
        }
        if state != self.state_written:
            write_json_atomic(STATE_FILE, dict(state, written=time.time()))
            self.state_written = state


# --------------------------------------------------------------------------
# main loop
# --------------------------------------------------------------------------

wake = threading.Event()
stopping = False


def on_signal(signum, frame):
    global stopping
    if signum in (signal.SIGTERM, signal.SIGINT):
        stopping = True
    wake.set()


def take_requests():
    """Requests from commands/send.sh (and the page's Clear button), oldest first."""
    out = []
    for path in sorted(glob.glob(os.path.join(REQDIR, "*.json"))):
        try:
            with open(path) as f:
                req = json.load(f)
        except (OSError, ValueError):
            req = None
        try:
            os.remove(path)
        except OSError:
            pass
        if isinstance(req, dict):
            out.append(req)
    return out


def acquire_pidfile():
    fd = os.open(PIDFILE, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return None
    os.ftruncate(fd, 0)
    os.write(fd, str(os.getpid()).encode())
    give_to_fpp(PIDFILE)
    return fd


def main():
    setup_logging()
    ensure_dir(DATADIR)
    ensure_dir(REQDIR)
    pid_fd = acquire_pidfile()
    if pid_fd is None:
        log.info("another copy is already running; exiting")
        return 0

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)
    signal.signal(signal.SIGUSR1, on_signal)

    cfg = Config()
    fpp = FPP()
    receiver = Receiver()
    receiver.configure(cfg)
    receiver.start()
    history = History()
    history.purge(cfg.history_days, force=True)
    speaker = Speaker(cfg, fpp, receiver, history)
    log.info("helper started (pid %d)", os.getpid())

    speaker.poll_fpp()
    speaker.tick()
    speaker.apply_outputs()      # start from a known state: speaker off

    try:
        while not stopping:
            if cfg.load():
                receiver.configure(cfg)
                speaker.tick()
                speaker.apply_outputs()
            speaker.poll_fpp()
            speaker.tick()
            for req in take_requests():
                action = req.get("action")
                when = req.get("time")
                when = float(when) if isinstance(when, (int, float)) else time.time()
                stale = time.time() - when > REQUEST_MAX_AGE
                if action == "clear":
                    history.clear()
                    speaker.last_press = None
                elif action == "press":
                    simulated = req.get("simulated") is True
                    if not stale:
                        speaker.press(when, simulated=simulated)
                    elif not simulated:
                        history.record(when, "press", "missed-helper-not-running")
                elif action == "donation":
                    if stale:
                        history.record(when, "donation", "recorded")
                    else:
                        speaker.donation(when)
                elif action == "off" and not stale:
                    speaker.turn_off("Remote Speaker - Off command")
                elif action == "test_on" and not stale:
                    speaker.test_on(to_int(req.get("arg"), 30, 5, 600))
                elif action == "show_on" and not stale:
                    speaker.show_on()
            speaker.update_effect()
            speaker.sync_fpp_volume()
            history.purge(cfg.history_days)
            speaker.write_state()
            wake.wait(POLL_SECONDS)
            wake.clear()
    except Exception:
        log.exception("helper crashed")
        raise
    finally:
        try:
            speaker.shutdown()
            receiver.silence_now()
            receiver.stop()
            if os.path.exists(STATE_FILE):
                os.remove(STATE_FILE)
        except Exception:
            log.exception("error while stopping")
        log.info("helper stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
