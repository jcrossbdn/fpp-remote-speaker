#!/bin/bash
exec "${SCRIPTDIR:-$(dirname "$0")}/send.sh" show_on "$@"
