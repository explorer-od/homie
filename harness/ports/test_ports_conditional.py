"""Tests for the storage port's conditional setting write (PRT-1, PRT-2).

Two processes that each read a setting, change it and write it back lose one change unless
the write happens only over the value that was read. The shared store tests must refuse a
store whose conditional write gets any part of that wrong.
"""

import pytest

from harness.ports.errors import HomeErasedError, PortTimeoutError, StorageFullError
from harness.ports.storage import FakeStore, PutIfRequest
from harness.ports.test_shared import run_store_contract_tests

ON_TIME = 1.0


class _Broken(FakeStore):
    def _holds(self, home_id: str, request: PutIfRequest) -> bool:
        stored = self._kv.get(home_id, {}).get((request.namespace, request.key))
        return stored == request.expected

    def _set(self, home_id: str, request: PutIfRequest) -> None:
        self._kv.setdefault(home_id, {})[request.namespace, request.key] = request.value


class _WritesOverAnyValue(_Broken):
    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        self.put_kv(home_id, request.namespace, request.key, request.value, deadline_s=deadline_s)
        return True


class _TakesEmptyForAbsent(_Broken):
    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        stored = self.get_kv(home_id, request.namespace, request.key, deadline_s=deadline_s)
        if (stored or "") != (request.expected or ""):
            return False
        self.put_kv(home_id, request.namespace, request.key, request.value, deadline_s=deadline_s)
        return True


class _AnswersNoAfterWriting(_Broken):
    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        if self._holds(home_id, request):
            self.put_kv(
                home_id, request.namespace, request.key, request.value, deadline_s=deadline_s
            )
        return False


class _AnswersYesWithoutWriting(_Broken):
    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        self._guard(deadline_s, writing=True)
        self._live(home_id)
        return self._holds(home_id, request)


class _OneValueForAllHomes(_Broken):
    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        self._guard(deadline_s, writing=True)
        self._live(home_id)
        shared = self._kv.setdefault("every-home", {})
        if shared.get((request.namespace, request.key)) != request.expected:
            return False
        shared[request.namespace, request.key] = request.value
        self._set(home_id, request)
        return True


class _IgnoresTheNamespace(_Broken):
    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        self._guard(deadline_s, writing=True)
        self._live(home_id)
        found = [v for (_, k), v in self._kv.get(home_id, {}).items() if k == request.key]
        if (found[-1] if found else None) != request.expected:
            return False
        self._set(home_id, request)
        return True


class _WritesIntoAnErasedHome(_Broken):
    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        self._guard(deadline_s, writing=True)
        if not self._holds(home_id, request):
            return False
        self._set(home_id, request)
        return True


class _HasNoDeadline(_Broken):
    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        self._live(home_id)
        if not self._holds(home_id, request):
            return False
        self._set(home_id, request)
        del deadline_s
        return True


BROKEN_CONDITIONAL_STORES: dict[str, type[_Broken]] = {
    "writes over any value": _WritesOverAnyValue,
    "takes an empty value for no value": _TakesEmptyForAbsent,
    "answers no after writing": _AnswersNoAfterWriting,
    "answers yes without writing": _AnswersYesWithoutWriting,
    "keeps one value for all homes": _OneValueForAllHomes,
    "ignores the namespace": _IgnoresTheNamespace,
    "writes into an erased home": _WritesIntoAnErasedHome,
    "has no deadline": _HasNoDeadline,
}


@pytest.mark.parametrize("name", sorted(BROKEN_CONDITIONAL_STORES))
def test_prt1_the_shared_store_tests_refuse_a_broken_conditional_write(name: str) -> None:
    with pytest.raises((AssertionError, pytest.fail.Exception)):
        run_store_contract_tests(BROKEN_CONDITIONAL_STORES[name])


def test_prt1_prt2_a_setting_is_written_only_over_the_value_the_writer_read() -> None:
    store = FakeStore()
    first = PutIfRequest("ns", "index", expected=None, value="[a]")
    assert store.put_kv_if("home-a", first, deadline_s=ON_TIME)
    # A second writer that read "no value" too is told no and changes nothing.
    second = PutIfRequest("ns", "index", expected=None, value="[b]")
    assert not store.put_kv_if("home-a", second, deadline_s=ON_TIME)
    assert store.get_kv("home-a", "ns", "index", deadline_s=ON_TIME) == "[a]"
    merged = PutIfRequest("ns", "index", expected="[a]", value="[a, b]")
    store.fail_full = True
    with pytest.raises(StorageFullError):
        store.put_kv_if("home-a", merged, deadline_s=ON_TIME)
    store.fail_full = False
    store.fail_timeout = True
    with pytest.raises(PortTimeoutError):
        store.put_kv_if("home-a", merged, deadline_s=ON_TIME)
    store.fail_timeout = False
    assert store.get_kv("home-a", "ns", "index", deadline_s=ON_TIME) == "[a]"
    assert store.put_kv_if("home-a", merged, deadline_s=ON_TIME)
    assert store.get_kv("home-a", "ns", "index", deadline_s=ON_TIME) == "[a, b]"
    assert store.get_kv("home-b", "ns", "index", deadline_s=ON_TIME) is None
    store.erase_home("home-a", deadline_s=ON_TIME)
    with pytest.raises(HomeErasedError):
        store.put_kv_if("home-a", PutIfRequest("ns", "index", None, "[c]"), deadline_s=ON_TIME)
