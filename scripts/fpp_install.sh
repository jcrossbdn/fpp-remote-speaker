#!/bin/bash
# fpp-remote-speaker install script.
# Runs as root after FPP clones the plugin (and again on Update / Reinstall),
# so every step here must be safe to repeat.
set -e

: "${FPPDIR:=/opt/fpp}"
. "${FPPDIR}/scripts/common"    # sets MEDIADIR, LOGDIR, CFGDIR

REPO=fpp-remote-speaker
PLUGINDIR="${MEDIADIR}/plugins/${REPO}"
DATADIR="${MEDIADIR}/plugindata/${REPO}"
PLUGIN_LOG="${LOGDIR}/plugin-${REPO}.log"

log() { echo "$(date '+%Y-%m-%d %H:%M:%S') install: $*" >> "$PLUGIN_LOG"; echo "$*"; }

# Data directory for press history and live state. Owned by fpp so the web
# page (which runs as fpp) can read it and clear the history.
mkdir -p "$DATADIR/requests"
chown fpp:fpp "$DATADIR" "$DATADIR/requests"
chmod 0755 "$DATADIR" "$DATADIR/requests"

chmod 0755 "$PLUGINDIR/callbacks.sh" "$PLUGINDIR"/commands/*.sh \
           "$PLUGINDIR"/scripts/*.sh "$PLUGINDIR/bin/remote_speaker.py"

# python3-serial is declared in pluginInfo.json "dependencies", which FPP 10+
# installs before this script runs. Older FPP ignores that block, so install
# it here only if it is missing (never upgrades anything already installed).
if ! /usr/bin/python3 -c 'import serial' 2>/dev/null; then
    log "python3-serial is missing; installing it"
    if ! DEBIAN_FRONTEND=noninteractive apt-get install -y --no-upgrade python3-serial >> "$PLUGIN_LOG" 2>&1; then
        apt-get update >> "$PLUGIN_LOG" 2>&1 || true
        DEBIAN_FRONTEND=noninteractive apt-get install -y --no-upgrade python3-serial >> "$PLUGIN_LOG" 2>&1 ||
            log "WARNING: could not install python3-serial; the FM receiver cannot be controlled until it is."
    fi
fi

log "installed $(git -C "$PLUGINDIR" rev-parse --short HEAD 2>/dev/null || echo unknown)"

# No restartFlag on FPP 10+: this plugin ships a callbacks script, so FPP
# loads its commands and starts its helper live right after this script
# (guidelines 2.8). FPP before 10 can't load plugins live, so ask for a
# restart there; fppd then starts the helper through callbacks.sh.
if [ ! -d "${FPPDIR}/www/api/controllers" ] || ! grep -q "plugin/{PluginName}/{action}\|handlePluginLifecycle" "${FPPDIR}/src/httpAPI.cpp" 2>/dev/null; then
    setSetting restartFlag 1 2>/dev/null || true
fi
exit 0
