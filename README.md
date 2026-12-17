# OpenSIPS FreeBSD port (4.0)

Out-of-tree FreeBSD port for [OpenSIPS](https://www.opensips.org/) **4.0.3**,
built on EhWS CircleCI (`freebsd.pkg-large-demand` / `freebsd-16-current`) and stored
as a `.pkg` artifact.

Maintainer: Denis Lemire `<denis@lemire.name>`

## Layout

```
net/opensips/          FreeBSD port (OPTIONS / make config / make menuconfig)
  Makefile
  distinfo
  pkg-descr
  pkg-message
  pkg-plist
  files/
    Makefile.conf      OpenSIPS module exclude/include template
    opensips.in        rc.d script (sysrc / service opensips)
    opensips.cfg.sample
scripts/ci-package.sh  CI helper: pinned ports tree + make package
.circleci/config.yml
```

## Configure modules

On a FreeBSD system with a ports tree Mk infrastructure:

```sh
cd net/opensips
make menuconfig    # or: make config
make package BATCH=yes USE_PACKAGE_DEPENDS=yes
```

Default OPTIONS: **DOCS HTTP MYSQL PGSQL TLS**.

TLS pulls in `proto_tls`, `proto_wss`, `tls_mgm`, and `tls_openssl` (base OpenSSL).

## Install / rc.conf

### From EhWS pkg repo (FreeBSD 16 amd64)

```sh
# /usr/local/etc/pkg/repos/ehws.conf
ehws: {
  url: "https://packages.ehws.generic.business/${ABI}/latest",
  enabled: yes,
  priority: 10,
  signature_type: "NONE"
}
```

```sh
sudo pkg update
sudo pkg install opensips
sysrc opensips_enable=YES
service opensips start
```

On `main`, CI publishes to the shared FreeBSD 16 amd64 `latest` catalog.
It preserves other packages in that catalog and leaves FreeBSD 15 unchanged.
The catalog is unsigned. Enable it only if you trust the internal HTTPS server.

### From a local artifact

```sh
pkg add ./dist/opensips-*.pkg
sysrc opensips_enable=YES
# optional:
# sysrc opensips_shmem_size=64 opensips_pkmem_size=8
service opensips start
```

Config lives at `/usr/local/etc/opensips/opensips.cfg` (from the `.sample`).

## CircleCI

Uses the EhWS KubeVirt FreeBSD machine executor:

| Field | Value |
|-------|--------|
| Image | `freebsd-16-current` |
| Resource class | `freebsd.pkg-large-demand` |

Every branch builds the package against a pinned Ports Collection, verifies
its version and ABI, installs it and checks `opensips -V`. Download the tested
package from the `opensips-freebsd-packages` artifacts. Only the publish job
on `main` uses the `ehws-1password-secrets` context. It runs in the shared
`denislemire/ehws-freebsd-16-latest` serial group.

## Notes

- Upstream `packaging/freebsd` is historical; this port follows the last
  official FreeBSD `net/opensips` (3.0.2, deleted 2020) patterns, refreshed
  for 4.0 OPTIONS and module names.
- The distfile comes from the upstream [4.0.3 tag](https://github.com/OpenSIPS/opensips/tree/4.0.3).
