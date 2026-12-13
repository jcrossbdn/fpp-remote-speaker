#!/bin/bash
# fppd plugin callbacks.
#   --list                     -> which callback types this plugin wants
#   --type lifecycle startup   -> fppd loaded the plugin (boot, install, update)
#   --type lifecycle shutdown  -> fppd is unloading it (stop, uninstall)
# Having this script also lets FPP register commands/descriptions.json live
# on install, without restarting fppd.

: "${MEDIADIR:=/home/fpp/media}"
HERE="${MEDIADIR}/plugins/fpp-remote-speaker"

case "$1" in
    --list)
        echo "lifecycle"
        ;;
    --type)
        if [ "$2" = "lifecycle" ]; then
            case "$3" in
                startup)  "$HERE/scripts/daemon.sh" start ;;
                shutdown) "$HERE/scripts/daemon.sh" stop ;;
            esac
        fi
        ;;
esac
exit 0
