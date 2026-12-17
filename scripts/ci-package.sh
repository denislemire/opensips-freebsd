#!/bin/sh
# Build in a private work tree so CI never changes the executor's ports tree.
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
revision=fb0c87a9427309fc7b554507df9a57426379bee5
mkdir -p "$work/ports" "$root/dist"
curl -fsSL --retry 3 "https://codeload.github.com/freebsd/freebsd-ports/tar.gz/$revision" -o "$work/ports.tar.gz"
tar -xf "$work/ports.tar.gz" -C "$work/ports" --strip-components 1

port() {
    make -C "$root/net/opensips" PORTSDIR="$work/ports" DISTDIR="$work/distfiles" \
        WRKDIRPREFIX="$work/work" PACKAGES="$work/packages" BATCH=yes "$@"
}

version=$(port -V DISTVERSION)
port package
package="$work/packages/All/opensips-$version.pkg"
test "$(pkg query -F "$package" '%n-%v %q')" = "opensips-$version FreeBSD:16:amd64"
sudo env IGNORE_OSVERSION=yes pkg add "$package"
opensips -V > "$work/version"
cat "$work/version"
grep -F "version: opensips $version" "$work/version"
cp "$package" "$root/dist/"
