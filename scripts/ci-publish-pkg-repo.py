#!/usr/bin/env python3
"""Merge one FreeBSD pkg into packages.ehws catalogue without downloading All/.

Reads dist/repo-entry.json (solo packagesite line) + dist/<stem>-*.pkg,
fetches only packagesite.pkg + data.pkg (~1KB), merges, uploads:
  - the new .pkg
  - packagesite.pkg / data.pkg / meta.conf
  - deletes older All/<stem>-*.pkg objects only
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

try:
    import zstandard as zstd
except ImportError:
    zstd = None  # type: ignore


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=True, text=True, **kw)


def aws_base() -> list[str]:
    endpoint = os.environ.get(
        "PKG_S3_ENDPOINT", "https://s3-seaweedfs.ehws.generic.business"
    )
    return ["aws", "--endpoint-url", endpoint]


def configure_aws() -> None:
    os.environ.setdefault("AWS_REQUEST_CHECKSUM_CALCULATION", "when_required")
    os.environ.setdefault("AWS_RESPONSE_CHECKSUM_VALIDATION", "when_required")
    os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
    run(aws_base() + ["configure", "set", "default.s3.addressing_style", "path"])


def zstd_decompress(data: bytes) -> bytes:
    if zstd is not None:
        return zstd.ZstdDecompressor().decompress(data)
    # CLI fallback (apt install zstd)
    p = subprocess.run(
        ["zstd", "-dc"], input=data, check=True, capture_output=True
    )
    return p.stdout


def zstd_compress(data: bytes) -> bytes:
    if zstd is not None:
        return zstd.ZstdCompressor(level=19).compress(data)
    p = subprocess.run(
        ["zstd", "-19", "-c"], input=data, check=True, capture_output=True
    )
    return p.stdout


def tar_member_bytes(archive: bytes, name: str) -> bytes:
    import io

    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as tf:
        m = tf.extractfile(name)
        if m is None:
            raise SystemExit(f"missing {name} in archive")
        return m.read()


def make_tzst(member_name: str, content: bytes) -> bytes:
    import io

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:") as tf:
        info = tarfile.TarInfo(name=member_name)
        info.size = len(content)
        tf.addfile(info, io.BytesIO(content))
    return zstd_compress(buf.getvalue())


def s3_download(bucket: str, key: str) -> bytes | None:
    with tempfile.NamedTemporaryFile(delete=False) as tmp:
        path = tmp.name
    try:
        r = subprocess.run(
            aws_base()
            + ["s3", "cp", f"s3://{bucket}/{key}", path, "--only-show-errors"],
            capture_output=True,
            text=True,
        )
        if r.returncode != 0:
            return None
        return Path(path).read_bytes()
    finally:
        Path(path).unlink(missing_ok=True)


def s3_upload(path: Path, bucket: str, key: str) -> None:
    run(
        aws_base()
        + ["s3", "cp", str(path), f"s3://{bucket}/{key}", "--only-show-errors"]
    )


def s3_list(bucket: str, prefix: str) -> list[str]:
    r = run(
        aws_base() + ["s3", "ls", f"s3://{bucket}/{prefix}"],
        capture_output=True,
    )
    keys: list[str] = []
    for line in (r.stdout or "").splitlines():
        parts = line.split()
        if len(parts) >= 4:
            keys.append(parts[-1])
    return keys


def s3_rm(bucket: str, key: str) -> None:
    run(aws_base() + ["s3", "rm", f"s3://{bucket}/{key}", "--only-show-errors"])


def load_packagesite_lines(blob: bytes | None) -> list[dict]:
    if not blob:
        return []
    raw = tar_member_bytes(zstd_decompress(blob), "packagesite.yaml")
    out: list[dict] = []
    for line in raw.decode().splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def load_data_packages(blob: bytes | None) -> dict:
    if not blob:
        return {"groups": [], "expired_packages": [], "packages": []}
    raw = tar_member_bytes(zstd_decompress(blob), "data")
    return json.loads(raw)


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(f"usage: {sys.argv[0]} <stem> <new.pkg>")
    stem, pkg_path_s = sys.argv[1], sys.argv[2]
    pkg_path = Path(pkg_path_s)
    if not pkg_path.is_file():
        raise SystemExit(f"missing package: {pkg_path}")

    repo_root = Path(__file__).resolve().parent.parent
    entry_path = repo_root / "dist" / "repo-entry.json"
    meta_path = repo_root / "dist" / "meta.conf"
    if not entry_path.is_file():
        raise SystemExit(f"missing {entry_path} (run ci-solo-repo-entry.sh on FreeBSD)")
    if not meta_path.is_file():
        raise SystemExit(f"missing {meta_path}")

    new_entry = json.loads(entry_path.read_text().strip().splitlines()[0])
    if new_entry.get("name") != stem:
        raise SystemExit(
            f"repo-entry name {new_entry.get('name')!r} != stem {stem!r}"
        )

    bucket = os.environ.get("PKG_S3_BUCKET", "ehws-freebsd-packages")
    abi = os.environ.get("ABI", "FreeBSD:15:amd64")
    prefix = f"{abi}/latest"
    pkg_name = pkg_path.name
    remote_pkg_key = f"{prefix}/All/{pkg_name}"

    configure_aws()

    print(f"Fetching catalogue metadata from s3://{bucket}/{prefix}/ …")
    old_ps = s3_download(bucket, f"{prefix}/packagesite.pkg")
    old_data = s3_download(bucket, f"{prefix}/data.pkg")

    entries = [
        e for e in load_packagesite_lines(old_ps) if e.get("name") != stem
    ]
    entries.append(new_entry)
    entries.sort(key=lambda e: (e.get("name") or "", e.get("version") or ""))

    data_obj = load_data_packages(old_data)
    data_obj["packages"] = [
        e for e in data_obj.get("packages", []) if e.get("name") != stem
    ]
    data_obj["packages"].append(new_entry)
    data_obj["packages"].sort(
        key=lambda e: (e.get("name") or "", e.get("version") or "")
    )

    ps_yaml = ("\n".join(json.dumps(e, separators=(",", ":")) for e in entries) + "\n").encode()
    data_json = json.dumps(data_obj, separators=(",", ":")).encode()

    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        ps_out = td_path / "packagesite.pkg"
        data_out = td_path / "data.pkg"
        ps_out.write_bytes(make_tzst("packagesite.yaml", ps_yaml))
        data_out.write_bytes(make_tzst("data", data_json))

        print(f"Uploading package s3://{bucket}/{remote_pkg_key}")
        s3_upload(pkg_path, bucket, remote_pkg_key)
        print("Uploading packagesite.pkg / data.pkg / meta.conf")
        s3_upload(ps_out, bucket, f"{prefix}/packagesite.pkg")
        s3_upload(data_out, bucket, f"{prefix}/data.pkg")
        s3_upload(meta_path, bucket, f"{prefix}/meta.conf")
        # pkg also serves plain "meta" (same contents)
        s3_upload(meta_path, bucket, f"{prefix}/meta")

    # Drop older versions of this stem only (never touch siblings).
    print(f"Pruning old {stem}-*.pkg objects …")
    for name in s3_list(bucket, f"{prefix}/All/{stem}-"):
        if not name.endswith(".pkg"):
            continue
        if name == pkg_name:
            continue
        key = f"{prefix}/All/{name}"
        print(f"  rm s3://{bucket}/{key}")
        s3_rm(bucket, key)

    print(
        f"Published {stem}: "
        f"https://packages.ehws.generic.business/{prefix}/All/{pkg_name}"
    )
    print(f"Catalogue now has {len(entries)} package(s):")
    for e in entries:
        print(f"  - {e.get('name')}-{e.get('version')}")


if __name__ == "__main__":
    main()
