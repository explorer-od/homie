"""CLI entrypoint for `python -m harness.app`."""

import os
import sys

from harness.app.runtime import run_cli

run_cli(sys.argv[1:], os.environ)
