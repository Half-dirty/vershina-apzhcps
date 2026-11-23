#!/bin/sh
# Requires the separately approved, restricted STAGE delivery key.
set -eu
set +x
case "${BUILD_BRANCH:?}" in dev|refs/heads/dev|'<default>') :;; *) echo 'STAGE delivery skipped for this branch'; exit 0;; esac
tag="ci-${BUILD_NUMBER:?}-${BUILD_REVISION:?}"
image="nkuznetsov241326/vershina:$tag"
key=/run/vershina-deploy/stage
known=/run/vershina-deploy/known_hosts
[ -r "$key" ] && [ -r "$known" ] || { echo 'Restricted STAGE access is not configured'; exit 1; }
remote() {
    ssh -T -i "$key" -o BatchMode=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$known" -o ConnectTimeout=15 lab@192.168.26.52 "$@"
}
# Pull the immutable published tag from Docker Hub before transfer. STAGE does
# not receive persistent Docker Hub credentials.
docker pull "$image"
docker save "$image" | gzip -c | remote "load $tag"
mkdir -p reports
remote "deploy $tag $BUILD_REVISION" > reports/stage-deployment.json
cat reports/stage-deployment.json
