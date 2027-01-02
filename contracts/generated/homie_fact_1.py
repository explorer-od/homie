"""Stub for red commit (008/T01)."""


class Fact:
    """Placeholder until homie.fact/1 schema is generated."""

    def __init__(self, **_kwargs: object) -> None:
        raise NotImplementedError

    @classmethod
    def model_validate(cls, _data: object) -> "Fact":
        raise NotImplementedError
