#!/bin/sh
# Sync assembled FreeBSD pkg repo to SeaweedFS (Linux job).
# Expects a full merged tree in pkgrepo-publish/ (assemble must include siblings).
set -eu

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STAGE="${REPO_ROOT}/pkgrepo-publish"
BUCKET="${PKG_S3_BUCKET:-ehws-freebsd-packages}"
ENDPOINT="${PKG_S3_ENDPOINT:-https://s3-seaweedfs.ehws.generic.business}"
ABI="${ABI:-FreeBSD:15:amd64}"
PREFIX="${ABI}/latest"

test -d "${STAGE}/${PREFIX}"
test -n "$(find "${STAGE}/${PREFIX}/All" -name '*.pkg' 2>/dev/null | head -1)"

export AWS_REQUEST_CHECKSUM_CALCULATION=when_required
export AWS_RESPONSE_CHECKSUM_VALIDATION=when_required
export AWS_DEFAULT_REGION="${AWS_DEFAULT_REGION:-us-east-1}"
aws configure set default.s3.addressing_style path

echo "Publishing ${STAGE}/${PREFIX}/ -> s3://${BUCKET}/${PREFIX}/"
aws --endpoint-url "${ENDPOINT}" s3 sync \
  "${STAGE}/${PREFIX}/" \
  "s3://${BUCKET}/${PREFIX}/" \
  --delete \
  --only-show-errors

echo "Published: https://packages.ehws.generic.business/${PREFIX}/"
ls -la "${STAGE}/${PREFIX}/All"
