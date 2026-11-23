#!/bin/sh
set -eu
set +x
mkdir -p reports
scanner='ghcr.io/gitleaks/gitleaks@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f'
# TeamCity uses server-side checkout without .git: scan the complete snapshot.
# A separate full-history scan is recorded for LR6 using a private local clone.
docker run --rm --network none --read-only --cap-drop ALL \
    --security-opt no-new-privileges --tmpfs /tmp --user "$(id -u):$(id -g)" \
    -v "$PWD:/src:ro" -v "$PWD/reports:/out" "$scanner" \
    dir /src --config /src/.gitleaks.toml --redact=100 --no-banner \
    --report-format json --report-path /out/gitleaks.json --log-level error
echo 'Gitleaks completed: no detected secrets; every finding blocks the build.'
