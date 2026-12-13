#!/bin/bash
# Hands an FPP command to the fpp-remote-speaker helper.
#   send.sh <press|donation|off|test_on|show_on> [arg]
# fppd waits for this script, so it only drops a small request file and
# signals the helper; it never waits on the helper itself.
# fppd runs command scripts with only MEDIADIR, FPPDIR and SCRIPTDIR set.

export PATH=/usr/sbin:/usr/bin:/sbin:/bin
: "${MEDIADIR:=/home/fpp/media}"
REPO=fpp-remote-speaker
DATADIR="${MEDIADIR}/plugindata/${REPO}"
REQDIR="${DATADIR}/requests"
LOGFILE="${MEDIADIR}/logs/plugin-${REPO}.log"

action="$1"
arg="${2:-}"
case "$action" in
    press|donation|off|show_on) arg="" ;;
    test_on) case "$arg" in ''|*[!0-9]*) arg=30 ;; esac ;;
    *) echo "unknown action" >&2; exit 1 ;;
esac

mkdir -p "$REQDIR" || exit 1
now=$(date +%s.%N)
tmp="${REQDIR}/.${now}-${action}.tmp"
printf '{"action":"%s","time":%s,"arg":"%s"}\n' "$action" "$now" "$arg" > "$tmp" &&
    mv "$tmp" "${REQDIR}/${now}-${action}.json"

if out=$("${MEDIADIR}/plugins/${REPO}/scripts/daemon.sh" status); then
    kill -USR1 "${out#running }" 2>/dev/null
else
    echo "$(date '+%Y-%m-%d %H:%M:%S') WARNING command '${action}' received but the helper is not running; it will be recorded when the helper starts" >> "$LOGFILE"
fi
exit 0
