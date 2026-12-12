#!/bin/sh
# Start the dashboard as an unprivileged user.
# When started as root (the default), make sure the data volume belongs to
# PUID:PGID - existing ./reolink_data folders created by older root-based
# images are fixed up automatically - then drop privileges.
set -e

PUID="${PUID:-1000}"
PGID="${PGID:-1000}"

if [ "$(id -u)" = "0" ]; then
    mkdir -p /appdata
    chown -R "$PUID:$PGID" /appdata
    exec setpriv --reuid="$PUID" --regid="$PGID" --clear-groups "$@"
fi

# Already running as a non-root user (e.g. `user:` set in compose).
exec "$@"
