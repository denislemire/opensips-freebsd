#!/bin/sh
# Build a single-package packagesite entry for the new .pkg (FreeBSD only).
# Does NOT download sibling packages — pkg repo runs against this one file.
# Usage: ci-solo-repo-entry.sh <path-to.pkg>
set -eu

PKG="${1:?path to .pkg required}"
test -f "${PKG}"

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT_DIR="${REPO_ROOT}/dist"
SOLO="$(mktemp -d "${TMPDIR:-/tmp}/ehws-solo-repo.XXXXXX")"
cleanup() { rm -rf "${SOLO}"; }
trap cleanup EXIT

mkdir -p "${SOLO}/All" "${OUT_DIR}"
cp -a "${PKG}" "${SOLO}/All/"

(
  cd "${SOLO}"
  pkg repo .
)

# One NDJSON line — the catalogue record for this package.
zstd -dc "${SOLO}/packagesite.pkg" | tar xOf - packagesite.yaml > "${OUT_DIR}/repo-entry.json"
test -s "${OUT_DIR}/repo-entry.json"
cp -a "${SOLO}/meta.conf" "${OUT_DIR}/meta.conf"

echo "Solo repo entry:"
cat "${OUT_DIR}/repo-entry.json"
echo
