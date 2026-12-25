from tools.checks.result import Context, Result


def check_specs(context: Context) -> Result:
    raise NotImplementedError


def check_claims(context: Context) -> Result:
    raise NotImplementedError
