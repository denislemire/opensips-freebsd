#!/bin/sh
# Merge newly built .pkg into existing All/ and rebuild packagesite (FreeBSD).
# Usage: ci-assemble-pkg-repo.sh <portname-stem> [new.pkg ...]
# Example: ci-assemble-pkg-repo.sh opensips dist/opensips-4.0.0.pkg
set -eu

STEM="${1:?portname stem required (e.g. opensips)}"
shift

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ABI="${ABI:-FreeBSD:15:amd64}"
PREFIX="${ABI}/latest"
EXISTING="${REPO_ROOT}/pkgrepo-existing/${PREFIX}/All"
PUBLISH="${REPO_ROOT}/pkgrepo-publish/${PREFIX}"

if [ "$#" -eq 0 ]; then
  echo "usage: $0 <stem> <new.pkg> [more.pkg ...]" >&2
  exit 1
fi

for pkg in "$@"; do
  test -f "${pkg}"
done

rm -rf "${REPO_ROOT}/pkgrepo-publish"
mkdir -p "${PUBLISH}/All"

if [ -d "${EXISTING}" ]; then
  find "${EXISTING}" -name '*.pkg' -type f -exec cp -a {} "${PUBLISH}/All/" \;
fi

# Replace prior versions of this package only — keep siblings (kubelogin, etc.).
rm -f "${PUBLISH}/All/${STEM}"-*.pkg
for pkg in "$@"; do
  cp -a "${pkg}" "${PUBLISH}/All/"
done

(
  cd "${PUBLISH}"
  pkg repo .
)

echo "Assembled pkg repo:"
ls -la "${PUBLISH}" "${PUBLISH}/All"
