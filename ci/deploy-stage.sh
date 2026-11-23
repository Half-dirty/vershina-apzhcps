#!/bin/sh
# Requires the separately approved, restricted STAGE delivery key.
set -eu
set +x
case "${BUILD_BRANCH:?}" in dev|refs/heads/dev|'<default>') :;; *) echo 'STAGE delivery skipped for this branch'; exit 0;; esac
python3 ci/database_delivery.py stage all
