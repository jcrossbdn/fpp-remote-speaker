#!/bin/bash
# Start, stop or query the fpp-remote-speaker helper process.
#   daemon.sh start | stop | status
# Called from callbacks.sh (fppd plugin load/unload), preStop.sh and the
# uninstall script. Returns quickly: start backgrounds the helper, and stop
# waits at most 3 seconds (it returns as soon as the helper has exited).

export PATH=/usr/sbin:/usr/bin:/sbin:/bin
: "${MEDIADIR:=/home/fpp/media}"

REPO=fpp-remote-speaker
PLUGINDIR="${MEDIADIR}/plugins/${REPO}"
DATADIR="${MEDIADIR}/plugindata/${REPO}"
PIDFILE="${DATADIR}/daemon.pid"
DAEMON="${PLUGINDIR}/bin/remote_speaker.py"

running_pid() {
    local pid
    [ -r "$PIDFILE" ] || return 1
    pid=$(cat "$PIDFILE" 2>/dev/null)
    case "$pid" in ''|*[!0-9]*) return 1 ;; esac
    # Make sure the pid is really ours, not a recycled number.
    if [ -r "/proc/$pid/cmdline" ] && tr '\0' ' ' < "/proc/$pid/cmdline" | grep -q "remote_speaker.py"; then
        echo "$pid"
        return 0
    fi
    return 1
}

case "$1" in
    start)
        if running_pid >/dev/null; then
            exit 0
        fi
        mkdir -p "$DATADIR"
        # The helper writes its own log (and reopens it after FPP rotates it),
        # so its stdout/stderr are not needed.
        export MEDIADIR
        export LOGDIR="${LOGDIR:-${MEDIADIR}/logs}"
        setsid /usr/bin/python3 "$DAEMON" </dev/null >/dev/null 2>&1 &
        exit 0
        ;;
    stop)
        pid=$(running_pid) || exit 0
        kill -TERM "$pid" 2>/dev/null || exit 0
        for _ in $(seq 1 30); do
            kill -0 "$pid" 2>/dev/null || exit 0
            sleep 0.1
        done
        kill -KILL "$pid" 2>/dev/null || true
        exit 0
        ;;
    status)
        if pid=$(running_pid); then
            echo "running $pid"
            exit 0
        fi
        echo "stopped"
        exit 1
        ;;
    *)
        echo "usage: $0 start|stop|status" >&2
        exit 2
        ;;
esac
