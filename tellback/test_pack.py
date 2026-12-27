"""What is packed small must come out as it was."""

from tellback.data import Data
from tellback.pack import pack, unpack

LONG = "a sentence that is longer than it is worth to write twice"


def test_what_is_packed_comes_out_as_it_was() -> None:
    item = {"$type": "Item", "says": LONG, "many": [1, True, None, 1.0, "1"]}
    rows = [{"n": n, "yes": bool(n % 2), "item": item} for n in range(9)]
    told: Data = {
        "rows": rows,
        "again": rows,
        "one": [item],
        "few": [{"n": 1}],
        "empty": [{}, [], ""],
    }
    packed = pack(told)
    assert unpack(packed) == told
    assert str(packed).count(LONG) == 1


def test_one_and_true_stay_apart() -> None:
    told = [[1, 2, 3], [True, 2, 3], [1.0, 2, 3]] * 2
    out = unpack(pack(told))
    assert [type(row[0]) for row in out] == [int, bool, float] * 2
