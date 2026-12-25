"""CLI entrypoint for `python -m tests.standins`."""

import sys

from tests.standins.patch import run_standin_cli

run_standin_cli(sys.argv[1:])
