from tools.checks.result import Context, Result


def check_workflows(context: Context) -> Result:
    raise NotImplementedError


def drift(wanted: dict[str, object], actual: dict[str, object]) -> list[str]:
    raise NotImplementedError
