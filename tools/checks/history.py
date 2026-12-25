from tools.checks.result import Context, Result


def check_red(context: Context) -> Result:
    raise NotImplementedError


def check_weakened(context: Context) -> Result:
    raise NotImplementedError


class GitError(Exception):
    pass
