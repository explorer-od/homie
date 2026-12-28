"""The admin's choice to let an outside tool's change run without asking (REG-3)."""

import contextlib
import json
from collections.abc import Callable

import pytest

from contracts.generated.homie_item_1 import Item
from harness.ports.clock import FakeClock
from harness.ports.errors import StorageFullError
from harness.ports.storage import FakeStore, PutIfRequest
from harness.records.service import RecordsService
from harness.registry import registry as registry_module
from harness.registry.registry import Registry, RegistryBusyError

HOME, OTHER = "home-alpha", "home-beta"
TOOL, ADD, TICK = "demo.shop", "demo.shop.add", "demo.shop.tick"


def _ability(ability_id: str) -> dict[str, object]:
    return {
        "id": ability_id,
        "action": "tool.call",
        "about": "home",
        "effect": "changes",
        "leaves": "no",
        "undo": "yes",
    }


def _item(kind: str = "mcp", version: str = "1.0.0") -> Item:
    return Item.model_validate(
        {
            "format": "homie.item/1",
            "id": TOOL,
            "kind": kind,
            "version": version,
            "title": "Shop",
            "abilities": [_ability(ADD), _ability(TICK)],
        }
    )


def _shown(registry: Registry, home: str = HOME) -> str:
    """The digest of the version a set-up screen would show."""
    return registry.choice_digest(home, TOOL)


def _installed(item: Item) -> Registry:
    registry = Registry(RecordsService(FakeStore(), FakeClock(100.0)))
    for home in (HOME, OTHER):
        registry.install(home, item)
        assert registry.switch_on(home, TOOL)
    return registry


def test_reg3_every_ability_is_asked_about_until_the_admin_chooses() -> None:
    registry = _installed(_item())
    assert not registry.runs_unasked(HOME, TOOL, ADD)
    assert registry.set_unasked(HOME, TOOL, ADD, digest=_shown(registry), unasked=True)
    assert registry.runs_unasked(HOME, TOOL, ADD)
    assert not registry.runs_unasked(HOME, TOOL, TICK)
    assert not registry.runs_unasked(OTHER, TOOL, ADD)


def test_reg3_the_choice_can_be_taken_back_one_ability_at_a_time() -> None:
    registry = _installed(_item())
    for ability in (ADD, TICK):
        assert registry.set_unasked(HOME, TOOL, ability, digest=_shown(registry), unasked=True)
    assert registry.set_unasked(HOME, TOOL, ADD, digest=_shown(registry), unasked=False)
    assert not registry.runs_unasked(HOME, TOOL, ADD)
    assert registry.runs_unasked(HOME, TOOL, TICK)


def test_reg3_the_choice_stays_when_the_same_item_is_installed_at_the_next_start() -> None:
    registry = _installed(_item())
    registry.set_unasked(HOME, TOOL, ADD, digest=_shown(registry), unasked=True)
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    assert registry.runs_unasked(HOME, TOOL, ADD)


def test_reg3_a_changed_item_asks_again_even_when_changed_back() -> None:
    registry = _installed(_item())
    registry.set_unasked(HOME, TOOL, ADD, digest=_shown(registry), unasked=True)
    for version in ("1.0.1", "1.0.0"):
        registry.install(HOME, _item(version=version))
        registry.switch_on(HOME, TOOL)
        assert not registry.runs_unasked(HOME, TOOL, ADD)


def test_reg3_a_removed_item_asks_again_when_it_comes_back() -> None:
    registry = _installed(_item())
    registry.set_unasked(HOME, TOOL, ADD, digest=_shown(registry), unasked=True)
    assert registry.remove(HOME, TOOL)
    assert not registry.runs_unasked(HOME, TOOL, ADD)
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    assert not registry.runs_unasked(HOME, TOOL, ADD)


def test_reg3_a_tool_that_is_switched_off_runs_nothing_unasked() -> None:
    registry = _installed(_item())
    registry.set_unasked(HOME, TOOL, ADD, digest=_shown(registry), unasked=True)
    registry.switch_off(HOME, TOOL)
    assert not registry.runs_unasked(HOME, TOOL, ADD)


@pytest.mark.parametrize(
    ("kind", "item_id", "ability"),
    [("mcp", "demo.none", ADD), ("mcp", TOOL, "demo.shop.none"), ("skill", TOOL, ADD)],
)
def test_reg3_only_a_change_of_an_installed_outside_tool_can_be_chosen(
    kind: str, item_id: str, ability: str
) -> None:
    registry = _installed(_item(kind))
    assert not registry.set_unasked(HOME, item_id, ability, digest=_shown(registry), unasked=True)
    assert not registry.runs_unasked(HOME, item_id, ability)


def test_reg3_no_choice_is_kept_for_an_item_whose_stored_bytes_were_changed() -> None:
    records = RecordsService(FakeStore(), FakeClock(100.0))
    registry = Registry(records)
    registry.install(HOME, _item())
    raw = records.get_kv(HOME, "registry", TOOL)
    assert raw
    records.put_kv(HOME, "registry", TOOL, raw.replace('"Shop"', '"Other shop"'))
    assert not registry.set_unasked(HOME, TOOL, ADD, digest=_shown(registry), unasked=True)
    assert not registry.runs_unasked(HOME, TOOL, ADD)


class _AlwaysBeaten(FakeStore):
    """A store where somebody else always writes the item first."""

    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        if request.namespace == "registry":
            return False
        return super().put_kv_if(home_id, request, deadline_s=deadline_s)


def test_reg3_a_choice_that_cannot_be_saved_is_reported_and_not_made() -> None:
    registry = Registry(RecordsService(_AlwaysBeaten(), FakeClock(100.0)))
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    with pytest.raises(RegistryBusyError):
        registry.set_unasked(HOME, TOOL, ADD, digest=_shown(registry), unasked=True)
    assert not registry.runs_unasked(HOME, TOOL, ADD)


def _written_by_hand(ability: dict[str, object], digest: str = "") -> bool:
    """Whether a choice written straight into the item's record is followed."""
    records = RecordsService(FakeStore(), FakeClock(100.0))
    registry = Registry(records)
    registry.install(HOME, Item.model_validate(_item().model_dump() | {"abilities": [ability]}))
    registry.switch_on(HOME, TOOL)
    raw = records.get_kv(HOME, "registry", TOOL)
    assert raw
    saved = json.loads(raw)
    saved["unasked"] = {"digest": digest or saved["digest"], "abilities": [ADD]}
    records.put_kv(HOME, "registry", TOOL, json.dumps(saved))
    return registry.runs_unasked(HOME, TOOL, ADD)


def test_reg3_a_choice_made_for_other_bytes_does_not_count() -> None:
    assert _written_by_hand(_ability(ADD))
    assert not _written_by_hand(_ability(ADD), digest="old")


def test_reg3_the_choice_is_for_the_version_the_admin_was_shown() -> None:
    registry = _installed(_item())
    shown = _shown(registry)
    registry.install(HOME, _item(version="1.0.1"))
    registry.switch_on(HOME, TOOL)
    assert not registry.set_unasked(HOME, TOOL, ADD, digest=shown, unasked=True)
    assert not registry.runs_unasked(HOME, TOOL, ADD)


class _Meanwhile(FakeStore):
    """A store where something else happens just before a setting is written, once."""

    meanwhile: Callable[[], object] | None = None

    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        happens, self.meanwhile = self.meanwhile, None
        if happens:
            happens()
        return super().put_kv_if(home_id, request, deadline_s=deadline_s)


@pytest.mark.parametrize(("version", "kept"), [("1.0.0", True), ("1.0.1", False)])
def test_reg3_a_replacement_while_the_choice_is_saved_is_asked_about(
    version: str, *, kept: bool
) -> None:
    store = _Meanwhile()
    records = RecordsService(store, FakeClock(100.0))
    registry = Registry(records)
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    shown = _shown(registry)
    # What another process would write, behind this registry's back.
    theirs = RecordsService(FakeStore(), FakeClock(100.0))
    Registry(theirs).install(HOME, _item(version=version))
    other = theirs.get_kv(HOME, "registry", TOOL)
    assert other
    store.meanwhile = lambda: records.put_kv(HOME, "registry", TOOL, other)
    # A reinstall of the same bytes is what the admin was shown; a replacement is not.
    assert registry.set_unasked(HOME, TOOL, ADD, digest=shown, unasked=True) == kept
    registry.switch_on(HOME, TOOL)
    assert registry.runs_unasked(HOME, TOOL, ADD) == kept


def test_reg3_a_choice_taken_back_during_an_install_stays_taken_back() -> None:
    store = _Meanwhile()
    records = RecordsService(store, FakeClock(100.0))
    registry = Registry(records)
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    registry.set_unasked(HOME, TOOL, ADD, digest=_shown(registry), unasked=True)
    raw = records.get_kv(HOME, "registry", TOOL)
    assert raw
    taken_back = json.loads(raw)
    taken_back["unasked"]["abilities"] = []
    # Another process takes the choice back between the install's read and its write.
    store.meanwhile = lambda: records.put_kv(HOME, "registry", TOOL, json.dumps(taken_back))
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    assert not registry.runs_unasked(HOME, TOOL, ADD)


@pytest.mark.parametrize(
    "facts",
    [
        {"leaves": "yes"},
        {"leaves": "unstated"},
        {"effect": "looks"},
        {"effect": "unstated"},
        {"undo": "no"},
        {"about": "person"},
        {"receiver": "demoshop"},
    ],
)
def test_reg3_only_a_change_that_stays_home_and_can_be_undone_is_chosen(
    facts: dict[str, str],
) -> None:
    item = Item.model_validate(_item().model_dump() | {"abilities": [_ability(ADD) | facts]})
    registry = _installed(item)
    assert not registry.set_unasked(HOME, TOOL, ADD, digest=_shown(registry), unasked=True)
    assert not registry.runs_unasked(HOME, TOOL, ADD)


def test_reg3_a_choice_saved_for_something_that_leaves_is_not_followed() -> None:
    """An earlier record, or a tampered one, fails closed when it is read."""
    assert _written_by_hand(_ability(ADD))
    assert not _written_by_hand(_ability(ADD) | {"leaves": "yes"})


class _Full(FakeStore):
    """A disk that fills up while an item's record is written."""

    full = False

    def put_kv(
        self, home_id: str, namespace: str, key: str, value: str, *, deadline_s: float
    ) -> None:
        if self.full and namespace == "registry":
            raise StorageFullError("full")
        super().put_kv(home_id, namespace, key, value, deadline_s=deadline_s)

    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        if self.full and request.namespace == "registry":
            raise StorageFullError("full")
        return super().put_kv_if(home_id, request, deadline_s=deadline_s)


@pytest.mark.parametrize("version", ["1.0.0", "1.0.1"])
def test_reg3_an_install_that_fails_keeps_the_choice_as_it_was(version: str) -> None:
    store = _Full()
    records = RecordsService(store, FakeClock(100.0))
    registry = Registry(records)
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    registry.set_unasked(HOME, TOOL, ADD, digest=_shown(registry), unasked=True)
    store.full = True
    with pytest.raises(StorageFullError):
        registry.install(HOME, _item(version=version))
    assert Registry(records).runs_unasked(HOME, TOOL, ADD)


def test_reg3_an_install_that_cannot_keep_the_choice_says_so() -> None:
    store = _Meanwhile()
    records = RecordsService(store, FakeClock(100.0))
    registry = Registry(records)
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    registry.set_unasked(HOME, TOOL, ADD, digest=_shown(registry), unasked=True)

    def someone_writes_first() -> None:
        raw = records.get_kv(HOME, "registry", TOOL)
        assert raw
        records.put_kv(HOME, "registry", TOOL, raw + " ")
        store.meanwhile = someone_writes_first

    store.meanwhile = someone_writes_first
    with pytest.raises(RegistryBusyError):
        registry.install(HOME, _item())


def test_reg3_a_removal_while_the_same_item_is_installed_still_asks_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Another owner process does not share this one's lock.
    monkeypatch.setattr(registry_module, "_CHANGES", contextlib.nullcontext())
    store = _Meanwhile()
    records = RecordsService(store, FakeClock(100.0))
    registry = Registry(records)
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    registry.set_unasked(HOME, TOOL, ADD, digest=_shown(registry), unasked=True)
    # Another process removes the item between the install's read and its write.
    store.meanwhile = lambda: Registry(records).remove(HOME, TOOL)
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    assert not registry.runs_unasked(HOME, TOOL, ADD)


class _NoCleanUp(FakeStore):
    """A store that, once told to, takes no new version of an item's record."""

    full = False
    beaten = False

    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        if request.namespace == "registry" and self.full:
            raise StorageFullError("full")
        if request.namespace == "registry" and self.beaten:
            return False
        return super().put_kv_if(home_id, request, deadline_s=deadline_s)


@pytest.mark.parametrize("trouble", ["full", "beaten"])
def test_reg3_a_removal_stands_even_if_the_choice_cannot_be_cleared(trouble: str) -> None:
    store = _NoCleanUp()
    registry = Registry(RecordsService(store, FakeClock(100.0)))
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    registry.set_unasked(HOME, TOOL, ADD, digest=_shown(registry), unasked=True)
    setattr(store, trouble, True)
    assert registry.remove(HOME, TOOL)
    assert registry.find(HOME, TOOL) is None
    setattr(store, trouble, False)
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    assert not registry.runs_unasked(HOME, TOOL, ADD)


def test_reg3_an_old_screen_cannot_choose_for_a_reinstalled_copy() -> None:
    registry = _installed(_item())
    shown = _shown(registry)
    assert registry.remove(HOME, TOOL)
    registry.install(HOME, _item())
    assert not registry.set_unasked(HOME, TOOL, ADD, digest=shown, unasked=True)


def test_reg3_there_is_nothing_to_choose_for_an_item_that_is_not_installed() -> None:
    registry = _installed(_item())
    assert registry.remove(HOME, TOOL)
    assert registry.choice_digest(HOME, TOOL) == ""
    assert not registry.set_unasked(HOME, TOOL, ADD, digest="", unasked=True)
