"""Compares what the checked-out homie did with what is expected of it."""

from dataclasses import dataclass

STATES = ("passed", "changed", "failed", "known fault", "fixed")
MISSING = "nothing"


@dataclass(frozen=True)
class Verdict:
    """What the comparison says about one run."""

    state: str
    why: str = ""
    step: int | None = None


def shown(value: object) -> str:
    """A value as a reader sees it."""
    if value is None or value in ("", []):
        return MISSING
    if isinstance(value, list):
        return "; ".join(shown(x) for x in value)
    if isinstance(value, dict):
        said = [f"{key}: {shown(x)}" for key, x in value.items() if x not in ("", [], None, False)]
        return ", ".join(said) or MISSING
    return f"“{value}”" if isinstance(value, str) else str(value)


def found(promise: dict, now: dict) -> object:
    """The value a promise speaks of."""
    if "noted" in promise or "not_noted" in promise:
        return now["noted"]
    if "stored" in promise:
        return now["stored"]
    try:
        return now["answers"][promise["answer"]].get(promise["field"])
    except IndexError:
        return None


def kept(promise: dict, now: dict) -> bool:
    """Whether homie did what the promise says."""
    is_ = found(promise, now)
    if "noted" in promise:
        return promise["noted"] in is_
    if "not_noted" in promise:
        return promise["not_noted"] not in is_
    if "stored" in promise:
        return is_ == promise["stored"]
    if "not" in promise:
        return is_ != promise["not"]
    return is_ == promise["is"]


def broken(promise: dict, now: dict) -> str:
    """Why a promise is not kept, in words."""
    is_ = shown(found(promise, now))
    if "noted" in promise or "not_noted" in promise:
        return f"{promise['says']}. What was noted: {is_}."
    if "stored" in promise:
        return f"Expected on the list: {shown(promise['stored'])}. It was: {is_}."
    if "not" in promise:
        return f"The answer's {promise['field']} must not be {shown(promise['not'])}, and it is."
    return f"Expected {promise['field']}: {shown(promise['is'])}. It was: {is_}."


def _step(before: dict, now: dict) -> tuple[int | None, str]:
    """The first call that differs, and what stood there before."""
    old, new = before.get("steps", []), now.get("steps", [])
    for number in range(max(len(old), len(new))):
        was = old[number] if number < len(old) else None
        is_ = new[number] if number < len(new) else None
        if was != is_:
            if was is None:
                return number, f"The run goes on with {is_}."
            if is_ is None:
                return number, f"The run ends before {was}."
            return number, f"Expected {was}, and {is_} ran."
    return None, ""


def _difference(before: dict, now: dict) -> str:
    """The first thing a person would notice."""
    for number, (was, is_) in enumerate(
        zip(before["answers"], now["answers"], strict=False), start=1
    ):
        if was != is_:
            keys = [k for k in {**was, **is_} if was.get(k) != is_.get(k)]
            which = f"Answer {number}, " if len(before["answers"]) > 1 else "The answer's "
            return (
                f"{which}{keys[0]} was {shown(was.get(keys[0]))} and is {shown(is_.get(keys[0]))}."
            )
    if len(before["answers"]) != len(now["answers"]):
        return (
            f"There were {len(before['answers'])} answers, and now there are {len(now['answers'])}."
        )
    for key, name in (("stored", "On the list"), ("noted", "Noted besides")):
        if before.get(key, []) != now.get(key, []):
            return f"{name} it was: {shown(before.get(key))}. Now: {shown(now.get(key))}."
    return ""


def judge(before: dict, stated: list[dict], now: dict) -> Verdict:
    """passed, changed, failed, known fault or fixed, and where the run first differs."""
    if "broken" in now:
        return Verdict("failed", f"The run stopped with an error. {now['broken']}")
    step, words = _step(before, now)
    differs = " ".join(x for x in (_difference(before, now), words) if x)
    for promise in stated:
        if "fault" not in promise and not kept(promise, now):
            return Verdict("failed", broken(promise, now), step)
    faults = [promise for promise in stated if "fault" in promise]
    gone = [promise["fault"] for promise in faults if kept(promise, now)]
    if gone:
        return Verdict(
            "fixed", f"This known fault no longer shows: {gone[0]} {differs}".strip(), step
        )
    if differs:
        return Verdict("changed", differs, step)
    if faults:
        return Verdict("known fault", faults[0]["fault"])
    return Verdict("passed")
