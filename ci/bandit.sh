#!/bin/sh
# Scan public checked-out Python sources only; never mount credentials.
set -eu
set +x
mkdir -p reports
# The checkout directory is reused across branches. Remove only our known
# generated artifacts before the first runner so skipped steps cannot publish
# stale tests or a receipt from an earlier build.
rm -f reports/bandit.json reports/gitleaks.json reports/tests.xml \
    reports/stage-deployment.json reports/revision.txt reports/image.txt reports/image-id.txt \
    reports/sql-security.json reports/prod-deployment.json \
    reports/schema-comparison.json reports/database-backup.json \
    reports/backup-verification.json reports/schema-migration.json reports/protocol-tests.xml
scanner='ghcr.io/pycqa/bandit/bandit@sha256:e4719e136e3a4fa8d19cfb0e58e292b253d3202b4a32e7433c98df963391210e'
result=0
docker run --rm --network none --read-only --cap-drop ALL \
    --security-opt no-new-privileges --tmpfs /tmp --user "$(id -u):$(id -g)" \
    -v "$PWD:/src:ro" -v "$PWD/reports:/out" -w /src "$scanner" \
    -r club config scripts infra ci manage.py -f json -o /out/bandit.json -q || result=$?
[ "$result" -le 1 ] || { echo 'Bandit could not complete the scan'; exit "$result"; }
# Bandit has LOW/MEDIUM/HIGH, so HIGH is its maximum severity.
docker run --rm --network none --read-only --cap-drop ALL \
    --security-opt no-new-privileges --user "$(id -u):$(id -g)" \
    -v "$PWD/reports:/out:ro" --entrypoint python "$scanner" -c '
import json,sys
report=json.load(open("/out/bandit.json"))
counts={level:sum(row["issue_severity"]==level for row in report["results"]) for level in ("LOW","MEDIUM","HIGH")}
print("Bandit findings:",counts,"; scan errors:",len(report["errors"]))
sys.exit(1 if counts["HIGH"] or report["errors"] else 0)
'
