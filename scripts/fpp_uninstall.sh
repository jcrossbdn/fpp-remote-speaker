#!/bin/bash
# fpp-remote-speaker uninstall script. Must be safe to run more than once.
# FPP unloads the plugin first (which stops the helper via callbacks.sh);
# stop it again here in case fppd was not running.

: "${FPPDIR:=/opt/fpp}"
. "${FPPDIR}/scripts/common" 2>/dev/null || true
: "${MEDIADIR:=/home/fpp/media}"

REPO=fpp-remote-speaker
PLUGINDIR="${MEDIADIR}/plugins/${REPO}"

"$PLUGINDIR/scripts/daemon.sh" stop >/dev/null 2>&1 || true

# Keep settings and press history across a Reinstall (FPP 10.4+ sets
# FPP_PLUGIN_REINSTALL=1); remove them on a real uninstall.
if [ "${FPP_PLUGIN_REINSTALL:-0}" != "1" ]; then
    rm -rf "${MEDIADIR}/plugindata/${REPO}"
    rm -f "${MEDIADIR}/config/plugin.${REPO}"
fi

exit 0
