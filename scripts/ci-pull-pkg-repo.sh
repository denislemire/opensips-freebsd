#!/bin/sh
# Download existing FreeBSD pkg repo All/ from SeaweedFS (Linux job).
# Empty bucket / missing prefix is OK — leaves an empty All/ for assemble.
set -eu

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUCKET="${PKG_S3_BUCKET:-ehws-freebsd-packages}"
ENDPOINT="${PKG_S3_ENDPOINT:-https://s3-seaweedfs.ehws.generic.business}"
ABI="${ABI:-FreeBSD:15:amd64}"
PREFIX="${ABI}/latest"
DEST="${REPO_ROOT}/pkgrepo-existing/${PREFIX}/All"

rm -rf "${REPO_ROOT}/pkgrepo-existing"
mkdir -p "${DEST}"

export AWS_REQUEST_CHECKSUM_CALCULATION=when_required
export AWS_RESPONSE_CHECKSUM_VALIDATION=when_required
export AWS_DEFAULT_REGION="${AWS_DEFAULT_REGION:-us-east-1}"
aws configure set default.s3.addressing_style path

echo "Pulling s3://${BUCKET}/${PREFIX}/All/ -> ${DEST}/"
# Do not fail the pipeline when the prefix is empty / new.
if ! aws --endpoint-url "${ENDPOINT}" s3 sync \
  "s3://${BUCKET}/${PREFIX}/All/" \
  "${DEST}/" \
  --only-show-errors; then
  echo "WARN: s3 sync pull returned non-zero (empty prefix is OK)" >&2
fi

ls -la "${DEST}" || true
echo "Pulled $(find "${DEST}" -name '*.pkg' 2>/dev/null | wc -l | tr -d ' ') existing package(s)"
