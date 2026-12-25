from tools.checks.result import Context, Result


def check_scope(context: Context) -> Result:
    raise NotImplementedError


def check_security(context: Context) -> Result:
    raise NotImplementedError
