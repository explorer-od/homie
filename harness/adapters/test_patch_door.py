"""The encrypted door for patches, with real connections (020 R4)."""

import asyncio
import hashlib
import os
import signal
import socket
import ssl
import stat
from collections.abc import Awaitable, Callable
from contextlib import suppress
from pathlib import Path
from typing import Any

import aiohttp
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.adapters.web import patch_door
from harness.adapters.web.http_server import HttpAuthError, WebCallbacks, build_web_app
from harness.ports.errors import StorageCorruptError, StorageError

KEY = "a-main-key-for-tests-only"
PAIR = {"format": "homie.pair/1", "code": "CODE-123", "label": "Fridge", "parts": ["screen"]}
HTTP_OK, HTTP_FORBIDDEN, HTTP_NOT_FOUND = 200, 403, 404
GOOD = "token-1"
EARLY_YEAR, LAST_YEAR = 2020, 9999


def free_port() -> int:
    with socket.socket() as found:
        found.bind(("127.0.0.1", 0))
        return int(found.getsockname()[1])


class House:
    """A harness that remembers everything that reached it."""

    def __init__(self, folder: Path) -> None:
        folder.mkdir(exist_ok=True)
        self.identity = patch_door.open_identity(folder, KEY)
        self.port, self.patch_port = free_port(), free_port()
        self.reached: list[str] = []
        self.stopped = False

    def pair(self, asked: Pair, _source: str) -> tuple[str, str]:
        """Take any code."""
        self.reached.append(asked.code)
        return "patch-1", GOOD

    def verify(self, token: str, _source: str) -> object:
        """Know one token."""
        self.reached.append(token)
        if token != GOOD:
            raise HttpAuthError(401, "unauthorized")
        return "patch-1"

    def request(self, _caller: object, asked: Request) -> Answer:
        """Say that it is done."""
        self.reached.append(asked.text)
        return Answer(format="homie.answer/1", request_id=asked.request_id, status="done")

    def stop(self) -> None:
        """Remember that the server said goodbye."""
        self.stopped = True

    async def serve(self, page_dir: Path) -> None:
        """Open both doors until a signal comes."""
        callbacks = WebCallbacks(
            pair=self.pair,
            verify=self.verify,
            on_hello=lambda caller, _hello: caller,
            on_request=self.request,
            on_stop=self.stop,
            on_approval=lambda _c, _a: pytest.fail("no approvals here"),
            waiting=lambda _caller: [],
        )
        await patch_door.serve_both(
            build_web_app(callbacks, page_dir=page_dir),
            patch_door.Places("127.0.0.1", self.port, self.patch_port),
            self.identity,
        )

    def address(self, path: str) -> str:
        """Where a patch finds this path."""
        return f"https://127.0.0.1:{self.patch_port}{path}"


def visit(house: House, page_dir: Path, steps: Callable[[], Awaitable[None]]) -> None:
    """Start the house, do the steps, and stop it as a person would: with a signal."""

    async def whole() -> None:
        serving = asyncio.create_task(house.serve(page_dir))
        try:
            for _ in range(200):
                with suppress(OSError):
                    _, writer = await asyncio.open_connection("127.0.0.1", house.patch_port)
                    writer.close()
                    break
                assert not serving.done(), "the server ended by itself"
                await asyncio.sleep(0.02)
            await steps()
        finally:
            if not serving.done():
                os.kill(os.getpid(), signal.SIGTERM)
            await asyncio.wait_for(serving, 10)

    asyncio.run(whole())


@pytest.fixture
def house(tmp_path: Path) -> House:
    (tmp_path / "index.html").write_text("the phone page")
    return House(tmp_path / "data")


def pinned(house: House) -> aiohttp.Fingerprint:
    """What a patch does: no certificate authority, only the fingerprint it was given."""
    return aiohttp.Fingerprint(bytes.fromhex(house.identity.fingerprint))


def test_har3_a_patch_pairs_and_talks_through_the_encrypted_door(
    house: House, tmp_path: Path
) -> None:
    async def steps() -> None:
        async with aiohttp.ClientSession() as patch:
            async with patch.post(house.address("/pair"), json=PAIR, ssl=pinned(house)) as made:
                token = (await made.json())["token"]
            headers = {"Authorization": f"Bearer {token}"}
            async with patch.ws_connect(
                house.address("/ws"), headers=headers, ssl=pinned(house)
            ) as line:
                hello = Hello(format="homie.hello/1", working_parts=["screen"])
                await line.send_str(hello.model_dump_json())
                asked = Request(format="homie.request/1", request_id="r-1", text="milk", held=True)
                await line.send_str(asked.model_dump_json())
                assert (await line.receive_json(timeout=5))["request_id"] == "r-1"

    visit(house, tmp_path, steps)
    assert house.reached[0] == "CODE-123"
    assert "milk" in house.reached
    assert house.stopped


def test_har3_a_copy_with_the_same_name_is_refused_before_anything_is_sent(
    house: House, tmp_path: Path
) -> None:
    """The copy runs the same program with the same certificate name, and only its key differs."""
    copy = House(tmp_path / "copy")
    assert copy.identity.fingerprint != house.identity.fingerprint

    async def steps() -> None:
        async with aiohttp.ClientSession() as patch:
            with pytest.raises(aiohttp.ServerFingerprintMismatch):
                await patch.post(copy.address("/pair"), json=PAIR, ssl=pinned(house))

    visit(copy, tmp_path, steps)
    assert copy.reached == []


def test_har3_unencrypted_words_on_the_door_reach_nobody(house: House, tmp_path: Path) -> None:
    async def steps() -> None:
        async with aiohttp.ClientSession() as patch:
            with pytest.raises(aiohttp.ClientError):
                await patch.post(f"http://127.0.0.1:{house.patch_port}/pair", json=PAIR)

    visit(house, tmp_path, steps)
    assert house.reached == []


def test_har3_an_old_encryption_is_refused(house: House, tmp_path: Path) -> None:
    async def steps() -> None:
        old = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        old.check_hostname, old.verify_mode = False, ssl.CERT_NONE
        old.set_ciphers("ALL:@SECLEVEL=0")
        old.minimum_version = old.maximum_version = ssl.TLSVersion.TLSv1_1
        with pytest.raises((ssl.SSLError, ConnectionError)):
            await asyncio.open_connection("127.0.0.1", house.patch_port, ssl=old)

    visit(house, tmp_path, steps)
    assert house.identity.context.minimum_version == ssl.TLSVersion.TLSv1_2


def test_har3_the_door_offers_a_patch_only_what_a_patch_needs(house: House, tmp_path: Path) -> None:
    async def steps() -> None:
        async with aiohttp.ClientSession() as somebody:

            async def status(path: str, **more: Any) -> int:
                async with somebody.get(house.address(path), ssl=pinned(house), **more) as got:
                    return got.status

            assert await status("/health") == HTTP_OK
            # A patch calls the address from its setup text, which no list of hosts holds.
            assert await status("/health", headers={"Host": "192.0.2.7:8443"}) == HTTP_OK
            for path in ("/", "/index.html", "/session", "/activity", "/lists"):
                assert await status(path) == HTTP_NOT_FOUND, path
            # Only a browser names an origin, and no browser belongs at this door.
            browser = {"Origin": f"https://127.0.0.1:{house.patch_port}"}
            assert await status("/health", headers=browser) == HTTP_FORBIDDEN
            page = await somebody.get(f"http://127.0.0.1:{house.port}/")
            assert await page.text() == "the phone page"

    visit(house, tmp_path, steps)


def test_har3_the_fingerprint_stays_after_a_restart_and_is_the_certificates(tmp_path: Path) -> None:
    first = patch_door.open_identity(tmp_path, KEY)
    (made,) = tmp_path.iterdir()
    before = made.read_bytes()

    assert patch_door.open_identity(tmp_path, KEY).fingerprint == first.fingerprint
    assert made.read_bytes() == before
    assert stat.S_IMODE(made.stat().st_mode) == stat.S_IRUSR | stat.S_IWUSR
    certificate = x509.load_pem_x509_certificate(before)
    whole = certificate.public_bytes(serialization.Encoding.DER)
    assert first.fingerprint == hashlib.sha256(whole).hexdigest()
    assert "homie" in certificate.subject.rfc4514_string().lower()
    # A patch has no clock before it has connected, so the dates may never refuse it.
    assert certificate.not_valid_before_utc.year <= EARLY_YEAR
    assert certificate.not_valid_after_utc.year == LAST_YEAR


def test_har3_another_main_key_does_not_open_the_identity(tmp_path: Path) -> None:
    patch_door.open_identity(tmp_path, KEY)
    (made,) = tmp_path.iterdir()
    before = made.read_bytes()

    with pytest.raises(StorageCorruptError) as refused:
        patch_door.open_identity(tmp_path, KEY + "-other")

    assert made.read_bytes() == before, "a new identity would make every patch refuse its Homie"
    assert KEY not in str(refused.value)
    assert KEY.encode() not in before


def test_har3_an_identity_that_was_damaged_or_put_there_is_refused(tmp_path: Path) -> None:
    patch_door.open_identity(tmp_path, KEY)
    (made,) = tmp_path.iterdir()
    good = made.read_bytes()
    bare = ec.generate_private_key(ec.SECP256R1()).private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    certificate = good[good.index(b"-----BEGIN CERTIFICATE") :]
    for bad in (b"", good[:60], certificate, bare + certificate):
        made.write_bytes(bad)
        with pytest.raises(StorageCorruptError):
            patch_door.open_identity(tmp_path, KEY)
        assert made.read_bytes() == bad


def test_har3_a_folder_that_cannot_be_used_is_named_and_left_clean(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(StorageError):
        patch_door.open_identity(tmp_path / "gone", KEY)

    def full(_handle: int) -> None:
        raise OSError("no space left")

    monkeypatch.setattr(os, "fsync", full)
    with pytest.raises(StorageError):
        patch_door.open_identity(tmp_path, KEY)
    assert list(tmp_path.iterdir()) == []


def test_har3_two_starts_at_once_agree_on_one_identity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The other start finishes while this one is still writing."""
    real, other = os.fsync, list[str]()

    def slow(handle: int) -> None:
        monkeypatch.setattr(os, "fsync", real)
        other.append(patch_door.open_identity(tmp_path, KEY).fingerprint)
        real(handle)

    monkeypatch.setattr(os, "fsync", slow)
    assert patch_door.open_identity(tmp_path, KEY).fingerprint == other[0]
    assert len(list(tmp_path.iterdir())) == 1


def test_har3_what_an_identity_says_of_itself_holds_no_secret(tmp_path: Path) -> None:
    identity = patch_door.open_identity(tmp_path, KEY)
    assert repr(identity) == f"DoorIdentity(fingerprint='{identity.fingerprint}')"
