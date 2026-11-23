#!/bin/sh
set -eu
set +x
mkdir -p reports
rm -f reports/sql-security.json
temporary=$(mktemp -d)
export BUILDX_CONFIG="$temporary/buildx"
trap 'rm -rf "$temporary"' EXIT HUP INT TERM
image='vershina-sql-analyzer:pgspot-0.9.4'
docker build -f infra/lr8/analyzer/Dockerfile -t "$image" .
docker run --rm --network none --read-only --cap-drop ALL \
    --security-opt no-new-privileges --tmpfs /tmp --user "$(id -u):$(id -g)" \
    -v "$PWD:/src:ro" -v "$PWD/reports:/out" "$image"
