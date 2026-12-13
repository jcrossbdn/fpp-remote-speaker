#!/bin/bash
# Stop the helper before fppd stops (the lifecycle shutdown callback does the
# same; stopping twice is harmless). Worst case 3 seconds, usually instant.
: "${MEDIADIR:=/home/fpp/media}"
"${MEDIADIR}/plugins/fpp-remote-speaker/scripts/daemon.sh" stop
exit 0
