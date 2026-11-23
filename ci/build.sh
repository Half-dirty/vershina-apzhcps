#!/bin/sh
# Run on the private TEST agent. Production databases are never used by tests.
set -eu
set +x
: "${BUILD_NUMBER:?BUILD_NUMBER is required}"
: "${BUILD_BRANCH:?BUILD_BRANCH is required}"
: "${BUILD_REVISION:?BUILD_REVISION is required}"
# The VCS root's default branch is refs/heads/dev. Some TeamCity views/API calls
# denote its logical name as <default>; preserve the same publication rule.
case "$BUILD_BRANCH" in
    '<default>'|refs/heads/dev) BUILD_BRANCH=dev;;
    refs/heads/prod) BUILD_BRANCH=prod;;
esac
case "$BUILD_NUMBER" in *[!0-9]*|'') exit 2;; esac
BUILD_ID=${BUILD_ID:-$BUILD_NUMBER}
case "$BUILD_ID" in *[!0-9]*|'') exit 2;; esac
case "$BUILD_REVISION" in *[!0-9a-f]*|'') exit 2;; esac
image="nkuznetsov241326/vershina:ci-${BUILD_ID}-${BUILD_REVISION}"
prefix="vershina-ci-${BUILD_ID}"
temporary=$(mktemp -d)
# Docker Hub credentials stay mounted read-only; Buildx writes only temporary
# builder metadata into this independently writable directory.
BUILDX_CONFIG="$temporary/buildx"
export BUILDX_CONFIG
cleanup() {
    docker rm -f "${prefix}-tests" "${prefix}-protocol" "${prefix}-db" >/dev/null 2>&1 || true
    docker network rm "$prefix" >/dev/null 2>&1 || true
    rm -f "$temporary/database.env" "$temporary/tests.env"
    rm -rf "$temporary/buildx"
    rmdir "$temporary" 2>/dev/null || true
}
trap cleanup EXIT HUP INT TERM
mkdir -p reports
password=$(head -c 32 /dev/urandom | base64 | tr -d '\n')
secret=$(head -c 48 /dev/urandom | base64 | tr -d '\n')
umask 077
printf 'POSTGRES_DB=vershina\nPOSTGRES_USER=ci\nPOSTGRES_PASSWORD=%s\n' "$password" > "$temporary/database.env"
printf 'POSTGRES_DB=vershina\nPOSTGRES_USER=ci\nPOSTGRES_PASSWORD=%s\nPOSTGRES_HOST=%s-db\nDB_ENGINE=postgresql\nDJANGO_SECRET_KEY=%s\nDJANGO_ALLOWED_HOSTS=testserver,localhost\nAPP_ENV=CI\nAPP_VERSION=%s\n' "$password" "$prefix" "$secret" "$BUILD_REVISION" > "$temporary/tests.env"
unset password secret
docker build --tag "$image" .
docker network create "$prefix" >/dev/null
docker run -d --name "${prefix}-db" --network "$prefix" --env-file "$temporary/database.env" postgres:16 >/dev/null
attempt=0
until docker exec "${prefix}-db" pg_isready -U ci -d vershina >/dev/null 2>&1; do
    attempt=$((attempt+1))
    [ "$attempt" -le 40 ] || { echo 'CI database did not become ready'; exit 1; }
    sleep 2
done
# The image contains the same source and dependency set that will be delivered.
test_result=0
docker run --name "${prefix}-tests" --network "$prefix" --env-file "$temporary/tests.env" --entrypoint python "$image" -m pytest --tb=no -p no:cacheprovider --junitxml=/tmp/tests.xml || test_result=$?
docker cp "${prefix}-tests:/tmp/tests.xml" reports/tests.xml
[ "$test_result" -eq 0 ] || exit "$test_result"
# The restricted delivery boundary has its own refusal tests. Its source is
# mounted read-only and its temporary files stay inside this networkless check.
protocol_result=0
docker run --name "${prefix}-protocol" --network none --read-only --cap-drop ALL \
    --security-opt no-new-privileges --tmpfs /tmp \
    -e VERSHINA_PROTOCOL_TEMP=/tmp/cd-protocol-tests \
    -v "$PWD/infra:/app/infra:ro" --entrypoint python "$image" \
    -m pytest -p no:django -p no:cacheprovider -c /dev/null /app/infra/cd/tests \
    --tb=short --junitxml=/tmp/protocol-tests.xml || protocol_result=$?
docker cp "${prefix}-protocol:/tmp/protocol-tests.xml" reports/protocol-tests.xml
[ "$protocol_result" -eq 0 ] || exit "$protocol_result"
printf '%s\n' "$BUILD_REVISION" > reports/revision.txt
printf '%s\n' "$image" > reports/image.txt
case "$BUILD_BRANCH" in
    dev|prod)
        docker push "$image"
        docker tag "$image" "nkuznetsov241326/vershina:$BUILD_BRANCH"
        docker push "nkuznetsov241326/vershina:$BUILD_BRANCH"
        printf 'Published branch %s\n' "$BUILD_BRANCH"
        ;;
    *) printf 'Built and tested branch %s; registry publication skipped\n' "$BUILD_BRANCH";;
esac
docker image inspect "$image" --format '{{.Id}}' > reports/image-id.txt
