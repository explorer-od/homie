"""The mark that says which main key wrote a data folder (APP-1)."""

from collections.abc import Iterable

from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.app.keys import ConfigError
from harness.front_door.door import SYSTEM_HOME
from harness.ports.errors import StorageCorruptError
from harness.ports.storage import StorePort
from harness.records.service import RecordsService

KEY_MARK_NAMESPACE = "key_mark"
KEY_MARK = "main_key"
KEY_CHECK_S = 2.0
WRONG_KEY = "HOMIE_MASTER_KEY does not open the data already in HOMIE_DATA_DIR"
UNPROVED_KEY = (
    "HOMIE_MASTER_KEY cannot be checked against the data already in HOMIE_DATA_DIR: "
    "name one of its homes with HOMIE_BOOTSTRAP_HOME or --issue-code"
)


def check_key_mark(records: RecordsService, store: StorePort, homes: Iterable[str]) -> None:
    """Refuse to start when the main key does not open the data already stored (APP-1).

    The first start writes a key mark, so a later start with another key is refused before
    any home is touched. An earlier version's folder has no mark: the key must open the
    homes this start names before the mark is written, or nothing changes.
    """
    try:
        if records.get_kv(SYSTEM_HOME, KEY_MARK_NAMESPACE, KEY_MARK) is None:
            _prove_key(store, homes)
            records.put_kv(SYSTEM_HOME, KEY_MARK_NAMESPACE, KEY_MARK, "1")
    except StorageCorruptError:
        raise ConfigError(WRONG_KEY) from None


def _prove_key(store: StorePort, homes: Iterable[str]) -> None:
    if isinstance(store, SqlCipherStore) and not store.check_key(
        [home for home in homes if home], deadline_s=KEY_CHECK_S
    ):
        raise ConfigError(UNPROVED_KEY)
