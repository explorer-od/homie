"""A choice ends with the listing it was made in, whatever fails or overlaps (REG-3)."""

import contextlib
import json
from collections.abc import Callable
from pathlib import Path

import pytest

from contracts.generated.homie_item_1 import Item
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.ports.clock import FakeClock
from harness.ports.errors import StorageFullError
from harness.ports.storage import PutIfRequest
from harness.records.service import RecordsService
from harness.registry import registry as registry_module
from harness.registry.registry import Registry

HOME, OTHER = "home-alpha", "home-beta"
TOOL, ADD = "demo.shop", "demo.shop.add"
KEY = "8" * 64


def _item(version: str = "1.0.0") -> Item:
    add = {"id": ADD, "action": "tool.call", "about": "home", "effect": "changes"}
    return Item.model_validate(
        {
            "format": "homie.item/1",
            "id": TOOL,
            "kind": "mcp",
            "version": version,
            "title": "Shop",
            "abilities": [add | {"leaves": "no", "undo": "yes"}],
        }
    )


class _Disk(SqlCipherStore):
    """The real encrypted store, where an item's record can be made hard to write over."""

    trouble = ""
    meanwhile: Callable[[], object] | None = None

    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        if request.namespace == "registry":
            if self.trouble == "full":
                raise StorageFullError("full")
            if self.trouble == "beaten":
                return False
            meanwhile, self.meanwhile = self.meanwhile, None
            if meanwhile:
                meanwhile()
        return super().put_kv_if(home_id, request, deadline_s=deadline_s)


def _opened(folder: Path) -> tuple[_Disk, Registry]:
    """The home's store and registry as another process, or a restart, would open them."""
    disk = _Disk(folder, KEY)
    return disk, Registry(RecordsService(disk, FakeClock(100.0)))


def _choose(registry: Registry, home: str = HOME, *, unasked: bool = True) -> None:
    digest = registry.choice_digest(home, TOOL)
    assert registry.set_unasked(home, TOOL, ADD, digest=digest, unasked=unasked)


@pytest.fixture
def chosen(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[_Disk, Registry]:
    """Two homes that let the change run unasked, and no lock, as between two processes."""
    monkeypatch.setattr(registry_module, "_CHANGES", contextlib.nullcontext())
    disk, registry = _opened(tmp_path)
    for home in (HOME, OTHER):
        registry.install(home, _item())
        registry.switch_on(home, TOOL)
        _choose(registry, home)
    return disk, registry


@pytest.mark.parametrize("trouble", ["full", "beaten"])
def test_reg3_a_removal_during_an_install_asks_again_even_if_its_clean_up_fails(
    chosen: tuple[_Disk, Registry], tmp_path: Path, trouble: str
) -> None:
    disk, registry = chosen
    other_disk, other = _opened(tmp_path)
    other_disk.trouble = trouble
    removed: list[bool] = []
    disk.meanwhile = lambda: removed.append(other.remove(HOME, TOOL))
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    assert removed == [True]
    again = _opened(tmp_path)[1]
    assert again.is_enabled(HOME, TOOL)
    assert not again.runs_unasked(HOME, TOOL, ADD)
    assert again.runs_unasked(OTHER, TOOL, ADD)


def test_reg3_a_crash_right_after_a_removal_leaves_no_choice_behind(
    chosen: tuple[_Disk, Registry], tmp_path: Path
) -> None:
    disk, registry = chosen
    record = disk.get_kv(HOME, "registry", TOOL, deadline_s=1.0)
    assert record
    assert registry.remove(HOME, TOOL)
    # An install beside the removal had read that record, and writes it back after another one.
    again = _opened(tmp_path)[1]
    again.install(HOME, _item(version="1.0.1"))
    disk.put_kv(HOME, "registry", TOOL, record, deadline_s=1.0)
    again.switch_on(HOME, TOOL)
    assert again.is_enabled(HOME, TOOL)
    assert not again.runs_unasked(HOME, TOOL, ADD)


def test_reg3_an_item_listed_by_an_earlier_version_can_be_chosen_for(
    chosen: tuple[_Disk, Registry], tmp_path: Path
) -> None:
    disk, registry = chosen
    plain = json.dumps({"format": 2, "items": [TOOL]})
    disk.put_kv(HOME, "registry_index", "items", plain, deadline_s=1.0)
    assert not registry.runs_unasked(HOME, TOOL, ADD)
    _choose(registry)
    assert _opened(tmp_path)[1].runs_unasked(HOME, TOOL, ADD)
    assert registry.remove(HOME, TOOL)
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    assert not registry.runs_unasked(HOME, TOOL, ADD)


def test_reg3_a_choice_taken_back_during_a_later_install_stays_taken_back(
    chosen: tuple[_Disk, Registry], tmp_path: Path
) -> None:
    disk, registry = chosen
    other_disk, other = _opened(tmp_path)
    other_disk.trouble = "full"
    assert other.remove(HOME, TOOL)
    other_disk.trouble = ""
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    _choose(registry)
    assert registry.runs_unasked(HOME, TOOL, ADD)
    disk.meanwhile = lambda: _choose(other, unasked=False)
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    assert not _opened(tmp_path)[1].runs_unasked(HOME, TOOL, ADD)


def test_reg3_a_yes_never_reaches_the_same_item_installed_again_while_it_is_saved(
    chosen: tuple[_Disk, Registry], tmp_path: Path
) -> None:
    disk, registry = chosen
    shown = registry.choice_digest(HOME, TOOL)
    other = _opened(tmp_path)[1]

    def reinstall() -> None:
        assert other.remove(HOME, TOOL)
        other.install(HOME, _item())
        other.switch_on(HOME, TOOL)

    disk.meanwhile = reinstall
    assert not registry.set_unasked(HOME, TOOL, ADD, digest=shown, unasked=True)
    again = _opened(tmp_path)[1]
    assert again.is_enabled(HOME, TOOL)
    assert not again.runs_unasked(HOME, TOOL, ADD)
