from tools.checks.result import Check


def select(word: str) -> dict[str, Check]:
    raise NotImplementedError


def main(argv: list[str] | None = None) -> int:
    raise NotImplementedError
