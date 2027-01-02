"""What the owner sets up from the command line: the main key and the items of a home."""

import argparse
import json
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from contracts.generated.homie_item_1 import Item
from harness.app.keys import ConfigError, create_key_file
from harness.registry.registry import AmbiguousItemError, Registry, runs_if_chosen


def set_up(env: Mapping[str, str]) -> None:
    """Make the main key file if it isn't there yet."""
    path = env.get("HOMIE_MASTER_KEY_FILE", "").strip()
    if not path:
        raise ConfigError("HOMIE_MASTER_KEY_FILE must say where the key goes")
    if create_key_file(Path(path)):
        sys.stdout.write(
            f"Made a new main key at {path}. Keep a copy somewhere else: "
            "without it the stored data cannot be read.\n"
        )
    else:
        sys.stdout.write(f"A main key already exists at {path}. It was not changed.\n")


def say_patch_door(port: int, fingerprint: str) -> None:
    """Show what a patch must be told to know its own Homie (020 R4)."""
    sys.stdout.write(f"PATCH_DOOR port={port} fingerprint={fingerprint}\n")
    sys.stdout.flush()


def _say_facts(item: Item) -> None:
    """Show the owner what each tool may do, as they switch it on (R5)."""
    for ability in item.abilities:
        if ability.action == "tool.call":
            sys.stdout.write(
                f"ABILITY {ability.id} about={ability.about} effect={ability.effect} "
                f"leaves={ability.leaves} receiver={ability.receiver or 'none'} "
                f"undo={ability.undo}\n"
            )


def _catalog(paths: Sequence[Path]) -> list[Item]:
    """Validate the complete startup selection before touching any home."""
    items: dict[str, Item] = {}
    for path in paths:
        try:
            item = Item.model_validate(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            raise ConfigError(f"HOMIE_SWITCH_ON: {path} is not a readable item") from None
        if item.id in items:
            raise ConfigError(f"HOMIE_SWITCH_ON: duplicate item {item.id}")
        if len({ability.id for ability in item.abilities}) != len(item.abilities):
            raise ConfigError(f"HOMIE_SWITCH_ON: {path} has two abilities with one ID")
        items[item.id] = item
    return list(items.values())


def switch_on(registry: Registry, home_id: str, paths: Sequence[Path]) -> None:
    """Apply startup item settings without silently enabling changed or disabled items (REG-1)."""
    for item in _catalog(paths):
        previous = registry.digest(home_id, item.id)
        was_enabled = registry.is_enabled(home_id, item.id)
        current = registry.install(home_id, item)
        if not previous:
            _say_facts(item)
            registry.switch_on(home_id, item.id)
        elif previous == current and was_enabled:
            registry.switch_on(home_id, item.id)
        else:
            _say_facts(item)


def _read_item(parser: argparse.ArgumentParser, raw_path: str) -> Item:
    """Read and check an item file, refusing it by name without echoing its contents."""
    try:
        text = Path(raw_path).read_text(encoding="utf-8")
    except OSError:
        parser.error(f"--install: cannot read {raw_path}")
    try:
        return Item.model_validate(json.loads(text))
    except ValueError:
        parser.error(f"--install: not a homie.item/1 item: {raw_path}")


def _ask_unasked(
    registry: Registry, home_id: str, item: Item, ask: Callable[[str], str] | None
) -> None:
    """Ask the owner about undoable home-local MCP changes (R11); no answer means ask every time."""
    if item.kind != "mcp":
        return
    shown = registry.choice_digest(home_id, item.id)
    for ability in item.abilities:
        if not runs_if_chosen(ability):
            continue
        sys.stdout.write(
            f"NOTE {ability.id} claims an undoable home change; Homie cannot check this claim "
            "and undo may not take it back.\n"
        )
        reply = ask(f"Run {ability.id} without asking? [y/N]: ") if ask is not None else ""
        if reply.strip().lower() in ("y", "yes"):
            registry.set_unasked(home_id, item.id, ability.id, digest=shown, unasked=True)


def owner_change(
    parser: argparse.ArgumentParser,
    args: argparse.Namespace,
    registry: Registry,
    home: str,
    *,
    ask: Callable[[str], str] | None = None,
) -> None:
    """Install an item switched off (REG-1) and/or switch one on, for one home."""
    if args.issue_codes:
        parser.error("--install or --switch-on runs on its own; start the server separately")
    home_id = str(args.home).strip() or home
    if not home_id:
        parser.error("--home is needed for --install and --switch-on (or HOMIE_BOOTSTRAP_HOME)")
    if args.install:
        item = _read_item(parser, args.install)
        try:
            registry.install(home_id, item)
        except AmbiguousItemError:
            parser.error(f"--install: two abilities with one ID in {args.install}")
        sys.stdout.write(f"INSTALLED home={home_id} item={item.id} state=off\n")
    if args.switch_on:
        found = registry.find(home_id, args.switch_on)
        if found is None or not registry.switch_on(home_id, args.switch_on):
            parser.error(f"--switch-on: no item {args.switch_on} is installed in home {home_id}")
        _say_facts(found)
        _ask_unasked(registry, home_id, found, ask)
        sys.stdout.write(f"SWITCHED_ON home={home_id} item={args.switch_on}\n")
    sys.stdout.flush()
