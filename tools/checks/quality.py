import sys

from tools.checks.result import Context, Result

PYTHON = sys.executable


def check_tidy(context: Context) -> Result:
    raise NotImplementedError


def check_size(context: Context) -> Result:
    raise NotImplementedError


def check_tests(context: Context) -> Result:
    raise NotImplementedError
