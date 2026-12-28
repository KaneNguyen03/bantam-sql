import hashlib
import io
import json
import os
import shutil
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, BinaryIO

from bantam_data.sources import (
    FILES,
    HARBOR_REPO,
    PACKAGES,
    SEEDS,
    TRAIN,
    File,
    Package,
    Seed,
    ZipMember,
)

USER_AGENT = "bantam-sql-fetch"
CHUNK = 1 << 20
MANIFEST_TYPES = ",".join(
    [
        "application/vnd.oci.image.index.v1+json",
        "application/vnd.docker.distribution.manifest.list.v2+json",
        "application/vnd.oci.image.manifest.v1+json",
        "application/vnd.docker.distribution.manifest.v2+json",
    ]
)


class FetchError(Exception):
    pass


def data_root() -> Path:
    default = Path(__file__).resolve().parents[4] / ".data"
    return Path(os.environ.get("BANTAM_DATA", default))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def open_url(url: str, headers: dict[str, str] | None = None) -> BinaryIO:
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, **(headers or {})}
    )
    response: BinaryIO = urllib.request.urlopen(request, timeout=120)
    return response


def check(path: Path, sha256: str, size: int | None = None) -> None:
    if size is not None and path.stat().st_size != size:
        raise FetchError(f"{path.name}: {path.stat().st_size} bytes, pinned {size}")
    actual = sha256_file(path)
    if actual != sha256:
        raise FetchError(f"{path.name}: SHA-256 {actual}, pinned {sha256}")


def download(url: str, target: Path, headers: dict[str, str] | None = None) -> str:
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    digest = hashlib.sha256()
    with open_url(url, headers) as response, partial.open("wb") as out:
        for block in iter(lambda: response.read(CHUNK), b""):
            digest.update(block)
            out.write(block)
    partial.replace(target)
    return digest.hexdigest()


def fetch_file(pin: File, root: Path) -> Path:
    target = root / pin.name
    if not target.exists():
        download(pin.url, target)
    check(target, pin.sha256, pin.size)
    return target


class RemoteFile(io.RawIOBase):
    def __init__(self, url: str, size: int) -> None:
        self.url, self.size, self.position = url, size, 0

    def seekable(self) -> bool:
        return True

    def readable(self) -> bool:
        return True

    def seek(self, offset: int, whence: int = 0) -> int:
        base = {0: 0, 1: self.position, 2: self.size}[whence]
        self.position = base + offset
        return self.position

    def tell(self) -> int:
        return self.position

    def readinto(self, buffer: Any) -> int:
        wanted = min(len(buffer), self.size - self.position)
        if wanted <= 0:
            return 0
        last = self.position + wanted - 1
        with open_url(self.url, {"Range": f"bytes={self.position}-{last}"}) as response:
            data = response.read()
        if len(data) != wanted:
            raise FetchError(f"range read of {self.url} returned {len(data)} bytes")
        buffer[:wanted] = data
        self.position += wanted
        return wanted


def fetch_zip_member(pin: ZipMember, root: Path) -> Path:
    target = root / pin.name
    if not target.exists():
        remote = io.BufferedReader(RemoteFile(pin.archive, pin.archive_size), CHUNK)
        with zipfile.ZipFile(remote) as archive:
            info = archive.getinfo(pin.member)
            if f"{info.CRC:08x}" != pin.crc32:
                raise FetchError(
                    f"{pin.member}: CRC-32 {info.CRC:08x}, pinned {pin.crc32}"
                )
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(info))
    check(target, pin.sha256, pin.size)
    return target


def fetch_small(root: Path) -> dict[str, Path]:
    paths = {pin.name: fetch_file(pin, root) for pin in FILES}
    paths[TRAIN.name] = fetch_zip_member(TRAIN, root)
    return paths


def extract(archive: zipfile.ZipFile, member: str, target: Path) -> str:
    target.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    with archive.open(member) as source, target.open("wb") as out:
        for block in iter(lambda: source.read(CHUNK), b""):
            digest.update(block)
            out.write(block)
    return digest.hexdigest()


def verify(observed: str, pinned: str | None, what: str, discover: bool) -> None:
    if discover:
        return
    if pinned is None:
        raise FetchError(f"{what}: no SHA-256 pinned")
    if observed != pinned:
        raise FetchError(f"{what}: SHA-256 {observed}, pinned {pinned}")


def fetch_package(pin: Package, root: Path, discover: bool) -> dict[str, Any]:
    zipped = root / "packages" / f"{pin.name}.zip"
    observed = download(pin.url, zipped)
    if zipped.stat().st_size != pin.size:
        raise FetchError(
            f"{pin.name}: {zipped.stat().st_size} bytes, pinned {pin.size}"
        )
    verify(observed, pin.sha256, pin.name, discover)
    report: dict[str, Any] = {"package": pin.name, "sha256": observed, "databases": {}}
    with tempfile.TemporaryDirectory(dir=root) as scratch:
        archive = zipfile.ZipFile(zipped)
        if pin.inner:
            inner = Path(scratch) / "inner.zip"
            extract(archive, pin.inner, inner)
            archive.close()
            zipped.unlink()
            archive = zipfile.ZipFile(inner)
        with archive:
            for name, pinned in pin.databases.items():
                target = root / "databases" / pin.name / f"{name}.sqlite"
                digest = extract(archive, f"{pin.prefix}{name}/{name}.sqlite", target)
                verify(digest, pinned, f"{pin.name}/{name}", discover)
                report["databases"][name] = digest
    zipped.unlink(missing_ok=True)
    return report


def registry_token() -> str:
    url = (
        "https://auth.docker.io/token?service=registry.docker.io"
        f"&scope=repository:{HARBOR_REPO}:pull"
    )
    with open_url(url) as response:
        token: str = json.load(response)["token"]
    return token


def registry(path: str, token: str, accept: str | None = None) -> BinaryIO:
    headers = {"Authorization": f"Bearer {token}"}
    if accept:
        headers["Accept"] = accept
    return open_url(f"https://registry-1.docker.io/v2/{HARBOR_REPO}/{path}", headers)


def seed_layer(seed: Seed, token: str) -> str:
    with registry(f"manifests/{seed.tag}", token, MANIFEST_TYPES) as response:
        manifest = json.load(response)
    if "manifests" in manifest:
        amd64 = [
            m
            for m in manifest["manifests"]
            if m.get("platform", {}).get("architecture") == "amd64"
        ]
        with registry(f"manifests/{amd64[0]['digest']}", token, MANIFEST_TYPES) as r:
            manifest = json.load(r)
    layer: str = manifest["layers"][-1]["digest"]
    return layer


def fetch_seed(seed: Seed, root: Path, token: str, discover: bool) -> str:
    layer = seed_layer(seed, token)
    if layer != seed.layer:
        raise FetchError(f"{seed.tag}: seed layer {layer}, pinned {seed.layer}")
    blob = root / "packages" / f"{seed.database}.layer"
    blob.parent.mkdir(parents=True, exist_ok=True)
    with registry(f"blobs/{layer}", token) as response, blob.open("wb") as out:
        shutil.copyfileobj(response, out, CHUNK)
    verify(sha256_file(blob), layer.removeprefix("sha256:"), seed.tag, False)
    target = root / "databases" / "minidev-2026" / f"{seed.database}.sqlite"
    target.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(blob) as tar:
        member = next(m for m in tar.getmembers() if m.name.endswith("/seed.sqlite"))
        source = tar.extractfile(member)
        if source is None:
            raise FetchError(f"{seed.tag}: seed.sqlite is not a file")
        with source, target.open("wb") as out:
            shutil.copyfileobj(source, out, CHUNK)
    blob.unlink()
    digest = sha256_file(target)
    check_seed(seed, digest, discover)
    return digest


def check_seed(seed: Seed, digest: str, discover: bool) -> None:
    if f"-{seed.database}-{digest[:12]}-" not in seed.tag:
        raise FetchError(
            f"{seed.tag}: seed.sqlite SHA-256 {digest} does not match its tag"
        )
    verify(digest, seed.sha256, seed.tag, discover)


def fetch_databases(root: Path, discover: bool) -> dict[str, Any]:
    token = registry_token()
    seeds = {seed.database: fetch_seed(seed, root, token, discover) for seed in SEEDS}
    packages = [fetch_package(pin, root, discover) for pin in PACKAGES]
    return {"minidev-2026": seeds, "packages": packages}
