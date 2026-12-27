"""The same house over the network: homie's web server and its encrypted store, each run played as a patch would."""

import asyncio
import atexit
import json
import shutil
import tempfile
import threading
from collections.abc import Coroutine
from pathlib import Path

import aiohttp
from aiohttp import web

from docs.walkthrough.record.house import House, cut, runtime
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.adapters.web.http_server import build_web_app
from harness.ports.errors import StorageFullError
from harness.ports.storage import AppendRequest, PutIfRequest, WriteOutcome

ENOUGH_S = 20
UNREADABLE = "[]"
"""Homie answers this once, as “invalid”. So everything before that answer belongs to the message before it."""

LOOP = asyncio.new_event_loop()
threading.Thread(target=LOOP.run_forever, daemon=True).start()


def wait[T](work: Coroutine[object, object, T]) -> T:
    """Do network work, and wait for it."""
    return asyncio.run_coroutine_threadsafe(work, LOOP).result(ENOUGH_S)


class Kept(SqlCipherStore):
    """Homie's encrypted store. It can be full, and it remembers which settings were saved, so they can be compared."""

    def __init__(self, folder: Path) -> None:
        """Open the store in a new folder."""
        super().__init__(folder, "a-key-for-tests-only")
        self.fail_full = False
        self._kv: dict[str, dict[tuple[str, str], str]] = {}
        self._erased: set[str] = set()

    def _room(self) -> None:
        if self.fail_full:
            raise StorageFullError("storage is full")

    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome:
        """Add one entry."""
        self._room()
        return super().append_entry(home_id, request, deadline_s=deadline_s)

    def put_kv(
        self, home_id: str, namespace: str, key: str, value: str, *, deadline_s: float
    ) -> None:
        """Save one setting."""
        self._room()
        super().put_kv(home_id, namespace, key, value, deadline_s=deadline_s)
        self._kv.setdefault(home_id, {})[namespace, key] = value

    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        """Save one setting if nobody changed it."""
        self._room()
        if saved := super().put_kv_if(home_id, request, deadline_s=deadline_s):
            self._kv.setdefault(home_id, {})[request.namespace, request.key] = request.value
        return saved

    def delete_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> bool:
        """Delete one setting."""
        self._kv.get(home_id, {}).pop((namespace, key), None)
        return super().delete_kv(home_id, namespace, key, deadline_s=deadline_s)

    def erase_home(self, home_id: str, *, deadline_s: float) -> bool:
        """Erase one home for good."""
        self._kv.pop(home_id, None)
        self._erased.add(home_id)
        return super().erase_home(home_id, deadline_s=deadline_s)


class ServerHouse(House):
    """A house whose patches reach homie over HTTP and WebSocket."""

    server: web.AppRunner | None = None
    address = ""

    def new_store(self) -> Kept:
        """An encrypted file for each home, in a folder of its own."""
        folder = Path(tempfile.mkdtemp(prefix="homie-walkthrough-"))
        atexit.register(shutil.rmtree, folder, ignore_errors=True)
        return Kept(folder)

    def open(self) -> None:
        """Start the web server. One that runs is stopped first."""
        runtime.build_web_app = build_web_app
        wait(self._serve(self.rt.web_app()))

    async def _serve(self, app: web.Application) -> None:
        if self.server:
            await self.server.cleanup()
        self.server = web.AppRunner(app)
        await self.server.setup()
        site = web.TCPSite(self.server, "127.0.0.1", 0)
        await site.start()
        self.address = "http://127.0.0.1:{}".format(self.server.addresses[0][1])

    @staticmethod
    def _from(source: str) -> aiohttp.ClientSession:
        """A connection from another address of this computer, because homie slows down one address at a time."""
        own = f"127.0.0.{source.rsplit('.', 1)[1]}"
        return aiohttp.ClientSession(connector=aiohttp.TCPConnector(local_addr=(own, 0)))

    def post_pair(self, code: str, label: str, parts: list[str], source: str = "10.0.0.5") -> dict:
        """`POST /pair`."""
        message = {"format": "homie.pair/1", "code": code, "label": label, "parts": parts}
        status, body = wait(self._post(message, source))
        if "token" in body:
            self.tokens[label] = body["token"]
            body = {**body, "token": cut(body["token"])}
        return {"http": status, "body": body}

    async def _post(self, message: dict, source: str) -> tuple[int, dict]:
        async with (
            self._from(source) as session,
            session.post(f"{self.address}/pair", json=message) as answer,
        ):
            return answer.status, await answer.json()

    def socket(self, who: str, *messages: dict | str, source: str = "10.0.0.5") -> dict:
        """One open line: each message goes out, and every answer to it comes back."""
        return wait(self._talk(self.tokens.get(who, who), messages, source))

    async def _talk(self, token: str, messages: tuple[dict | str, ...], source: str) -> dict:
        sent: list[dict] = []
        header = {"Authorization": f"Bearer {token}"}
        async with self._from(source) as session:
            try:
                async with session.ws_connect(f"{self.address}/ws", headers=header) as line:
                    for message in messages:
                        raw = message if isinstance(message, str) else json.dumps(message)
                        await line.send_str(raw)
                        await line.send_str(UNREADABLE)
                        while True:
                            got = await line.receive()
                            if got.type is not aiohttp.WSMsgType.TEXT:
                                return {"http": 101, "sent": sent, "closed": "unauthorized"}
                            answer = json.loads(got.data)
                            if answer.get("request_id") == "invalid":
                                break
                            sent.append(answer)
            except aiohttp.WSServerHandshakeError as refused:
                return {"http": refused.status, "body": {}}
        return {"http": 101, "sent": sent}
