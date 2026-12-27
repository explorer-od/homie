"""What the page borrows from others: fetched once, at fixed versions, and checked before every use."""

import base64
import hashlib
import io
import tarfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path

REGISTRY = "https://registry.npmjs.org"
TIMEOUT_S = 60


class WrongLibraryError(Exception):
    """The file that came is not the one that was approved."""


@dataclass(frozen=True)
class Library:
    """One package: where it comes from, its checksum and the few files the page needs."""

    name: str
    version: str
    digest: str
    folder: str
    files: dict[str, str]

    @property
    def archive(self) -> str:
        """The file name of the package."""
        return f"{self.name.rsplit('/', maxsplit=1)[-1]}-{self.version}.tgz"


def _faces(family: str, letters: tuple[str, ...], weights: tuple[int, ...]) -> dict[str, str]:
    names = [f"{family}-{script}-{weight}-normal.woff2" for script in letters for weight in weights]
    return {f"package/files/{name}": name for name in names} | {
        "package/LICENSE": f"{family}-LICENSE.txt"
    }


LIBRARIES = (
    Library(
        "three",
        "0.187.0",
        "Qiu7R+Cmh8CstZsY1uJOSWnVlfo7ZtNLV7mF8Jltk3LB3AtDu9cRZlcnRKkAk8Y4z6KKw35z7Y7Urd7jWY8etA==",
        "lib/three",
        {
            "package/LICENSE": "LICENSE.txt",
            "package/build/three.core.js": "three.core.js",
            "package/build/three.module.js": "three.module.js",
            "package/examples/jsm/geometries/RoundedBoxGeometry.js": "RoundedBoxGeometry.js",
        },
    ),
    Library(
        "@fontsource/anek-devanagari",
        "6.0.0",
        "k0Mf5SLm3KFRzpeVlIS2NLfnNkO0Vq55Z324ClqxqqRYWIuv2iYegqtkQvleluxjkvSf/Vx3DYN/DAz9HuTJOg==",
        "lib/fonts",
        _faces("anek-devanagari", ("latin", "devanagari"), (400, 500, 600, 700, 800)),
    ),
    Library(
        "@fontsource/fira-code",
        "6.0.0",
        "M+pzb7bq4KASXRbFUkd5wDbDZmgiHwfGIh/+A8GYO+eh36FQ+SYM5rf2pd4m4rvkPYrwZ2jF0wo9TfdG34Kbig==",
        "lib/fonts",
        _faces("fira-code", ("latin",), (400, 500, 600)),
    ),
)


def check(library: Library, data: bytes) -> None:
    """Refuse anything but the exact file that was approved."""
    found = base64.b64encode(hashlib.sha512(data).digest()).decode()
    if found != library.digest:
        raise WrongLibraryError(
            f"{library.name} {library.version} is not the approved file: sha512 {found}"
        )


def _unpack(library: Library, data: bytes, out: Path) -> None:
    folder = out / library.folder
    folder.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for inside, name in library.files.items():
            found = archive.extractfile(inside)
            if found is None:
                raise WrongLibraryError(f"{library.name} has no file {inside}")
            content = found.read()
            if name.endswith(
                ".js"
            ):  # the browser finds the library beside the file that asks for it
                content = content.replace(b"from 'three'", b"from './three.module.js'")
            (folder / name).write_bytes(content)


def libraries(kept: Path, out: Path) -> list[str]:
    """Put the files into the page. Returns what had to be fetched: nothing, after the first time."""
    fetched = []
    kept.mkdir(parents=True, exist_ok=True)
    for library in LIBRARIES:
        archive = kept / library.archive
        if not archive.is_file():
            address = f"{REGISTRY}/{library.name}/-/{library.archive}"
            with urllib.request.urlopen(address, timeout=TIMEOUT_S) as answer:
                data = answer.read()
            check(library, data)
            archive.write_bytes(data)
            fetched.append(f"{library.name} {library.version}")
        data = archive.read_bytes()
        check(library, data)
        _unpack(library, data, out)
    return fetched
