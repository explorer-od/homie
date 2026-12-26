"""REG-1, REG-4: separate owner processes change one encrypted store's registry at once.

Each child process opens its own SqlCipherStore on the shared data folder and pauses just
before a chosen write until the test lets it go, so the changes overlap for certain.
"""

import hashlib
import json
import subprocess
import sys
import time
import uuid
from pathlib import Path

from contracts.generated.homie_item_1 import Item
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.ports.clock import FakeClock
from harness.ports.storage import StoredEntry
from harness.records.service import RecordsService
from harness.registry.registry import Registry

ROOT = Path(__file__).resolve().parents[2]
KEY = "two-owner-processes-key-0042"
ALPHA = "home-alpha"
BETA = "home-beta"
# argv: data folder, key, home, action, argument, pause ("none", "first" or "membership":
# before the first write that is not the item's own record), mark file, go file.
CHILD = """
import json, sys, time
from pathlib import Path
from contracts.generated.homie_item_1 import Item
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.ports.clock import FakeClock
from harness.records.service import RecordsService
from harness.registry.registry import Registry

data_dir, key, home, action, argument, pause, mark, go = sys.argv[1:9]
real = SqlCipherStore(Path(data_dir), key)
WRITES = {"put_kv", "put_kv_if", "delete_kv", "append_entry", "edit_entry"}


def hold():
    Path(mark).touch()
    deadline = time.monotonic() + 30
    while not Path(go).exists():
        if time.monotonic() > deadline:
            sys.exit(3)
        time.sleep(0.01)


class PausingStore:
    waiting = pause != "none"

    def __getattr__(self, name):
        attr = getattr(real, name)
        if name not in WRITES:
            return attr

        def write(home_id, *args, **kwargs):
            own_record = name == "put_kv" and args[0] == "registry"
            if PausingStore.waiting and not (pause == "membership" and own_record):
                PausingStore.waiting = False
                hold()
            return attr(home_id, *args, **kwargs)

        return write


registry = Registry(RecordsService(PausingStore(), FakeClock(100.0)))
if action == "install":
    print(json.dumps(registry.install(home, Item.model_validate_json(argument))))
else:
    print(json.dumps(getattr(registry, action)(home, argument)))
"""


def _item(item_id: str, title: str = "Demo Tool") -> Item:
    return Item(
        format="homie.item/1",
        id=item_id,
        kind="skill",
        version="1.0.0",
        title=title,
        needs_parts=["mic"],
    )


def _fresh(data_dir: Path) -> Registry:
    """A registry over a store opened anew, as a later start would see the folder."""
    return Registry(RecordsService(SqlCipherStore(data_dir, KEY), FakeClock(100.0)))


def _start(
    data_dir: Path, tag: str, call: tuple[str, str, str], pause: str
) -> subprocess.Popen[str]:
    """Start one owner process for (home, action, argument), named by tag."""
    mark, go = data_dir.parent / f"{tag}.mark", data_dir.parent / "go"
    args = [str(data_dir), KEY, *call, pause, str(mark), str(go)]
    return subprocess.Popen(
        [sys.executable, "-c", CHILD, *args],
        cwd=ROOT,
        env={"PATH": ""},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def _wait_paused(data_dir: Path, procs: list[subprocess.Popen[str]]) -> None:
    deadline = time.monotonic() + 30
    while len(list(data_dir.parent.glob("*.mark"))) < len(procs):
        for proc in procs:
            assert proc.poll() is None, proc.communicate()[1]
        assert time.monotonic() < deadline
        time.sleep(0.01)


def _release(data_dir: Path, procs: list[subprocess.Popen[str]]) -> list[object]:
    (data_dir.parent / "go").touch()
    results: list[object] = []
    for proc in procs:
        out, err = proc.communicate(timeout=30)
        assert proc.returncode == 0, err
        results.append(json.loads(out))
    for path in [*data_dir.parent.glob("*.mark"), data_dir.parent / "go"]:
        path.unlink()
    return results


def _run(data_dir: Path, call: tuple[str, str, str]) -> object:
    """Run one owner process to the end without pausing and return its answer."""
    return _release(data_dir, [_start(data_dir, "alone", call, "none")])[0]


def _installing(home: str, item: Item) -> tuple[str, str, str]:
    return (home, "install", item.model_dump_json())


def _write_old_way(data_dir: Path, home: str, item: Item, *, enabled: bool) -> None:
    """Store one item as the previous version did: its record and an index listing it."""
    records = RecordsService(SqlCipherStore(data_dir, KEY), FakeClock(100.0))
    canonical = json.dumps(item.model_dump(), sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    record = {"item": item.model_dump(), "digest": digest, "enabled": enabled}
    records.put_kv(home, "registry", item.id, json.dumps({**record, "ask_each_time": False}))
    records.put_kv(home, "registry_index", "items", json.dumps([item.id]))


def _state(
    registry: Registry, home: str, item_ids: list[str]
) -> list[tuple[str, str | None, bool]]:
    found = [(i, registry.find(home, i)) for i in item_ids]
    return [(i, None if f is None else f.title, registry.is_enabled(home, i)) for i, f in found]


def test_reg1_two_owner_processes_installing_at_once_both_keep_their_items(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    _write_old_way(data_dir, ALPHA, _item("legacy.skill"), enabled=True)
    _fresh(data_dir).install(BETA, _item("beta.skill"))
    assert _fresh(data_dir).switch_on(BETA, "beta.skill")

    procs = [
        _start(data_dir, "first", _installing(ALPHA, _item("first.skill")), "membership"),
        _start(data_dir, "second", _installing(ALPHA, _item("second.skill")), "membership"),
    ]
    _wait_paused(data_dir, procs)
    first, second = _release(data_dir, procs)
    assert isinstance(first, str)
    assert isinstance(second, str)
    assert first == _fresh(data_dir).digest(ALPHA, "first.skill")
    assert second == _fresh(data_dir).digest(ALPHA, "second.skill")

    ids = ["legacy.skill", "first.skill", "second.skill", "beta.skill"]
    alpha = [("legacy.skill", "Demo Tool", True), ("first.skill", "Demo Tool", False)]
    alpha += [("second.skill", "Demo Tool", False), ("beta.skill", None, False)]
    assert _state(_fresh(data_dir), ALPHA, ids) == alpha
    assert _run(data_dir, (ALPHA, "switch_on", "second.skill")) is True
    reopened = _fresh(data_dir)
    assert [i.id for i in reopened.offered_on(ALPHA, ("mic",))] == ["legacy.skill", "second.skill"]
    assert not reopened.is_enabled(ALPHA, "first.skill")
    beta = [(i, None, False) for i in ids[:3]] + [("beta.skill", "Demo Tool", True)]
    assert _state(reopened, BETA, ids) == beta


def test_reg4_removal_switch_and_install_from_separate_processes_all_survive(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    setup = _fresh(data_dir)
    for item_id in ("gone.skill", "kept.skill", "swap.skill"):
        setup.install(ALPHA, _item(item_id))
    assert setup.switch_on(ALPHA, "kept.skill")
    setup.install(BETA, _item("gone.skill"))

    procs = [
        _start(data_dir, "remove", (ALPHA, "remove", "gone.skill"), "first"),
        _start(data_dir, "install", _installing(ALPHA, _item("new.skill")), "membership"),
    ]
    _wait_paused(data_dir, procs)
    removed, installed = _release(data_dir, procs)
    assert removed is True
    assert installed == _fresh(data_dir).digest(ALPHA, "new.skill")

    # One process switches an item on from what it read; meanwhile another installs a
    # changed version, which is a new item and so stays off (REG-1).
    switching = [_start(data_dir, "switch", (ALPHA, "switch_on", "swap.skill"), "first")]
    _wait_paused(data_dir, switching)
    changed = _item("swap.skill", title="Changed")
    assert _run(data_dir, _installing(ALPHA, changed)) == _fresh(data_dir).digest(
        ALPHA, "swap.skill"
    )
    assert _release(data_dir, switching) == [True]

    ids = ["gone.skill", "kept.skill", "swap.skill", "new.skill"]
    after = [("gone.skill", None, False), ("kept.skill", "Demo Tool", True)]
    after += [("swap.skill", "Changed", False), ("new.skill", "Demo Tool", False)]
    assert _state(_fresh(data_dir), ALPHA, ids) == after
    assert _fresh(data_dir).remove(ALPHA, "gone.skill") is False
    assert _state(_fresh(data_dir), BETA, ids[:1]) == [("gone.skill", "Demo Tool", False)]
    # Installing the removed item again in another process brings it back, off.
    _run(data_dir, _installing(ALPHA, _item("gone.skill")))
    assert _state(_fresh(data_dir), ALPHA, ids[:1]) == [("gone.skill", "Demo Tool", False)]


class _ReadSpy(RecordsService):
    """Records service that notes each collection read."""

    def __init__(self, data_dir: Path) -> None:
        super().__init__(SqlCipherStore(data_dir, KEY), FakeClock(100.0))
        self.reads: list[str] = []

    def read(self, home_id: str, collection: str) -> list[StoredEntry]:
        self.reads.append(home_id)
        return super().read(home_id, collection)


def _write_collection_way(data_dir: Path, home: str, item: Item) -> None:
    """Store one switched-on item as the collection version did: record, entry and switch."""
    records = RecordsService(SqlCipherStore(data_dir, KEY), FakeClock(100.0))
    canonical = json.dumps(item.model_dump(), sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    install_id = uuid.uuid4().hex
    record = {"item": item.model_dump(), "digest": digest, "enabled": False}
    record |= {"ask_each_time": False, "install_id": install_id}
    records.put_kv(home, "registry", item.id, json.dumps(record))
    members = "registry/installed-items: a name longer than the 64 characters any item may give"
    records.add(home, members, item.id, dedupe=False, receipt_id=f"registry:{item.id}:0")
    switch = json.dumps({"install_id": install_id, "on": True})
    records.put_kv(home, "registry_switch", item.id, switch)


def test_reg4_two_owner_processes_upgrading_one_collection_listing_keep_every_item(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    _write_collection_way(data_dir, ALPHA, _item("listed.skill"))
    _write_collection_way(data_dir, BETA, _item("beta.skill"))
    procs = [
        _start(data_dir, "first", _installing(ALPHA, _item("first.skill")), "membership"),
        _start(data_dir, "second", _installing(ALPHA, _item("second.skill")), "membership"),
    ]
    _wait_paused(data_dir, procs)
    _release(data_dir, procs)
    records = _ReadSpy(data_dir)
    reopened = Registry(records)
    ids = ["listed.skill", "first.skill", "second.skill", "beta.skill"]
    alpha = [("listed.skill", "Demo Tool", True), ("first.skill", "Demo Tool", False)]
    alpha += [("second.skill", "Demo Tool", False), ("beta.skill", None, False)]
    assert _state(reopened, ALPHA, ids) == alpha
    assert records.reads == []
    assert _run(data_dir, (ALPHA, "remove", "listed.skill")) is True
    assert _state(Registry(records), ALPHA, ids[:1]) == [("listed.skill", None, False)]
    assert _state(Registry(records), BETA, ids[3:]) == [("beta.skill", "Demo Tool", True)]
    assert set(records.reads) == {BETA}
