"""The one outside library of the page, fetched at a fixed version and checked before it is used."""

import base64
import hashlib
import io
import tarfile
import urllib.request
from pathlib import Path

VERSION = "0.187.0"
ADDRESS = f"https://registry.npmjs.org/three/-/three-{VERSION}.tgz"
DIGEST = "sha512-Qiu7R+Cmh8CstZsY1uJOSWnVlfo7ZtNLV7mF8Jltk3LB3AtDu9cRZlcnRKkAk8Y4z6KKw35z7Y7Urd7jWY8etA=="
FILES = {
    "package/LICENSE": "LICENSE.txt",
    "package/build/three.core.js": "three.core.js",
    "package/build/three.module.js": "three.module.js",
    "package/examples/jsm/geometries/RoundedBoxGeometry.js": "RoundedBoxGeometry.js",
}
TIMEOUT_S = 60


class WrongLibraryError(Exception):
    """The file that came is not the one that was approved."""


def check(data: bytes, digest: str = DIGEST) -> None:
    """Refuse anything but the exact file that was approved."""
    found = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
    if found != digest:
        raise WrongLibraryError(f"three.js {VERSION} is not the approved file: it has {found}")


def unpack(data: bytes, out: Path) -> None:
    """Take the few files the page needs. The modules then load the library from beside them."""
    out.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for inside, name in FILES.items():
            text = archive.extractfile(inside).read().decode("utf-8")
            (out / name).write_text(
                text.replace("from 'three'", "from './three.module.js'"), encoding="utf-8"
            )


def libraries(kept: Path, out: Path) -> None:
    """Fetch the library once, keep it, and put its files into the page."""
    archive = kept / f"three-{VERSION}.tgz"
    if not archive.is_file():
        kept.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(ADDRESS, timeout=TIMEOUT_S) as answer:
            data = answer.read()
        check(data)
        archive.write_bytes(data)
    data = archive.read_bytes()
    check(data)
    unpack(data, out)
