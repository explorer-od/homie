"""The program that plays tests and tells what happens, run here and not in a program of its own."""

import logging
import subprocess
import sys
import threading

from tellback import reach, record
from tellback.test_support import Play


def test_playing_tests_leaves_everything_around_it_as_it_was(play: Play) -> None:
    def around() -> list[object]:
        root = logging.getLogger()
        trace = [sys.gettrace(), threading.gettrace(), sys.pycache_prefix]
        return [*trace, [*sys.path], [*root.handlers], subprocess.Popen.__init__]

    def mine(*_: object) -> None:
        """Watch, as a debugger does."""

    was = sys.gettrace()
    threading.settrace(mine)
    before = around()
    for program in (record, reach):
        assert len(play(program, "test_shop.py")) > 1
        after = around()
        sys.settrace(was)
        assert after == before
    threading.settrace(None)
