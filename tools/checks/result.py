"""What a check reports. Every refusal says what is wrong, which rule and how to fix it."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Finding:
    rule: str
    where: str
    problem: str
    fix: str

    def __str__(self) -> str:
        return f"{self.where}: {self.problem}\n    rule {self.rule}. Fix: {self.fix}"


@dataclass(frozen=True)
class Result:
    name: str
    findings: tuple[Finding, ...] = ()
    examined: str = ""
    not_applicable: str = ""

    @property
    def passed(self) -> bool:
        return not self.findings

    def __str__(self) -> str:
        if self.findings:
            head = f"FAILED  {self.name}"
            return "\n".join([head, *(f"  {f}" for f in self.findings)])
        if self.not_applicable:
            return f"n/a     {self.name}: {self.not_applicable}"
        return f"passed  {self.name}: {self.examined}"


@dataclass(frozen=True)
class Context:
    root: Path
    base: str | None = None


Check = Callable[[Context], Result]
