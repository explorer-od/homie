"""Fast-path emergency reply from home setup without calling a model (019 R6, 023 R3)."""

import re
import threading
import time
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from typing import TypeVar

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem, ItemAbilitiesItemPhrasesItem
from contracts.generated.homie_request_1 import Request
from harness.app.answers import plain
from harness.app.environments import EnvironmentService
from harness.front_door.door import VerifiedCaller
from harness.ports.errors import PortError
from harness.records.preferences import SettingsRecord
from harness.records.service import RecordsService
from harness.registry.registry import Registry

EMERGENCY_ACTION = "emergency.advise"
END_TO_END_BUDGET_S = 0.85
SETTINGS_READ_BUDGET_S = 0.5
REGISTRY_READ_BUDGET_S = 0.3
MAX_EMERGENCY_WORKERS = 2
_MIN_DIGITS = 3
_MAX_DIGITS = 15
_PHONE_CHARS = re.compile(r"^\+?[0-9][0-9\s\-().]{1,23}$")
_T = TypeVar("_T")


def valid_emergency_number(raw: str) -> str:
    """Return a cleaned phone number when ``raw`` is a valid phone number, else ''."""
    cleaned = raw.strip()
    if not cleaned or not _PHONE_CHARS.match(cleaned):
        return ""
    digits = sum(1 for ch in cleaned if ch.isdigit())
    return cleaned if _MIN_DIGITS <= digits <= _MAX_DIGITS else ""


class BoundedRunner:
    """Caps concurrent background lookup threads so stalled stores never accumulate workers."""

    def __init__(self, max_workers: int = MAX_EMERGENCY_WORKERS) -> None:
        self._slots = threading.BoundedSemaphore(max_workers)

    def run(self, fn: Callable[[], _T], *, timeout_s: float) -> tuple[bool, _T | None]:
        """Run ``fn`` within ``timeout_s`` if a worker slot is free; else fall back immediately."""
        if timeout_s <= 0 or not self._slots.acquire(blocking=False):
            return False, None
        box: list[_T] = []
        done = threading.Event()

        def _worker() -> None:
            try:
                box.append(fn())
            finally:
                self._slots.release()
                done.set()

        threading.Thread(target=_worker, daemon=True).start()
        if done.wait(timeout=timeout_s) and box:
            return True, box[0]
        return False, None


def _empty_cache() -> dict[tuple[str, tuple[str, ...]], tuple[Item, ...]]:
    return {}


def _empty_runners() -> dict[str, BoundedRunner]:
    return {}


@dataclass
class EmergencyDeps:
    """Runtime dependencies for per-home bounded emergency lookup."""

    registry: Registry
    records: RecordsService
    environments: EnvironmentService
    cache: dict[tuple[str, tuple[str, ...]], tuple[Item, ...]] = field(default_factory=_empty_cache)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _reg_runners: dict[str, BoundedRunner] = field(default_factory=_empty_runners)
    _set_runners: dict[str, BoundedRunner] = field(default_factory=_empty_runners)

    def runner(self, home_id: str, *, kind: str) -> BoundedRunner:
        """Return the isolated per-home worker pool for ``kind`` ('registry' or 'settings')."""
        pool = self._reg_runners if kind == "registry" else self._set_runners
        with self._lock:
            existing = pool.get(home_id)
            if existing is None:
                existing = BoundedRunner()
                pool[home_id] = existing
            return existing

    def forget_home(self, home_id: str) -> None:
        """Drop cached emergency items and worker pools for an erased home."""
        with self._lock:
            for key in [k for k in self.cache if k[0] == home_id]:
                del self.cache[key]
            self._reg_runners.pop(home_id, None)
            self._set_runners.pop(home_id, None)


def _match_ability_phrases(
    ability: ItemAbilitiesItem, text: str
) -> ItemAbilitiesItemPhrasesItem | None:
    """Match ``text`` against every language's emergency phrases; return the matched phrase."""
    for phrase in ability.phrases:
        if re.fullmatch(phrase.pattern, text, flags=re.IGNORECASE):
            return phrase
    return None


def _match_items(items: tuple[Item, ...], text: str) -> ItemAbilitiesItemPhrasesItem | None:
    for item in items:
        for ability in item.abilities:
            if ability.action != EMERGENCY_ACTION:
                continue
            matched = _match_ability_phrases(ability, text)
            if matched is not None:
                return matched
    return None


def _load_offered_bounded(
    deps: EmergencyDeps, caller: VerifiedCaller, *, timeout_s: float
) -> tuple[bool, tuple[Item, ...]]:
    key = (caller.home_id, caller.parts)

    def _fetch() -> tuple[Item, ...]:
        return tuple(deps.registry.offered_on(caller.home_id, caller.parts))

    def _safe_fetch() -> tuple[bool, tuple[Item, ...]]:
        with suppress(PortError, OSError, RuntimeError, ValueError):
            return True, _fetch()
        return False, ()

    ok, fetched = deps.runner(caller.home_id, kind="registry").run(_safe_fetch, timeout_s=timeout_s)
    if ok and fetched is not None and fetched[0]:
        deps.cache[key] = fetched[1]
        return True, fetched[1]
    cached = deps.cache.get(key)
    return (True, cached) if cached is not None else (False, ())


def _read_number_bounded(
    deps: EmergencyDeps, caller: VerifiedCaller, request_id: str, *, timeout_s: float
) -> str:
    """Read environment -> family emergency_number within ``timeout_s``; '' on stall/error/busy."""

    def _fetch() -> str:
        with suppress(PortError, OSError, RuntimeError, ValueError):
            session = deps.environments.active_session(
                caller.home_id, caller.patch_id, job_id=request_id
            )
            if session is not None:
                env_prefs = SettingsRecord(deps.records, caller.home_id, session.membership).read()
                if env_prefs.emergency_number:
                    return env_prefs.emergency_number
            return SettingsRecord(deps.records, caller.home_id, None).read().emergency_number
        return ""

    ok, found = deps.runner(caller.home_id, kind="settings").run(_fetch, timeout_s=timeout_s)
    return found if (ok and found is not None) else ""


def check_emergency(
    deps: EmergencyDeps,
    caller: VerifiedCaller,
    request: Request,
    *,
    started_at: float | None = None,
) -> Answer | None:
    """Return an immediate emergency reply within the 1s end-to-end budget (019 R6, 023 R3)."""
    stripped = request.text.strip()
    if not stripped:
        return None
    deadline = (started_at if started_at is not None else time.monotonic()) + END_TO_END_BUDGET_S
    reg_budget = min(REGISTRY_READ_BUDGET_S, max(0.0, deadline - time.monotonic()))
    ok, items = _load_offered_bounded(deps, caller, timeout_s=reg_budget)
    if not ok:
        return plain(request.request_id, request.language, "failed", "I couldn't do that.")
    phrase = _match_items(items, stripped)
    if phrase is None:
        return None
    num_budget = min(SETTINGS_READ_BUDGET_S, max(0.0, deadline - time.monotonic()))
    raw_num = _read_number_bounded(deps, caller, request.request_id, timeout_s=num_budget)
    number = valid_emergency_number(raw_num)
    reply = phrase.reply_done.format(entry=number) if number else phrase.reply_failed
    req_base = request.language.split("-", 1)[0].lower()
    lang = (
        request.language
        if phrase.language.split("-", 1)[0].lower() == req_base
        else phrase.language
    )
    return plain(request.request_id, lang, "done", reply)
