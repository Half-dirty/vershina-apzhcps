#!/bin/sh
set -eu
python /app/docker/wait_database.py
exec "$@"
