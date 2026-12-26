"""All four stand-in patches in one window, so one person can try a whole home (TST-1)."""

import argparse
import asyncio
import sys
from collections.abc import Iterable, Sequence
from typing import TextIO

import aiohttp

from tests.standins.patch import (
    LANGUAGES,
    PRESETS,
    Language,
    StandInError,
    StandInPatch,
    present_answer,
)

HOW = f"type: <{'|'.join(sorted(PRESETS))}> [{'|'.join(LANGUAGES)}] <words>\n"


def _read(line: str) -> tuple[str, Language, str] | None:
    """Split a typed line into the patch, the language (English if unsaid) and the words."""
    name, _, rest = line.strip().partition(" ")
    first, _, after = rest.strip().partition(" ")
    language: Language = "en"
    for known in LANGUAGES:
        if first == known:
            language, rest = known, after
    words = rest.strip()
    return (name, language, words) if name in PRESETS and words else None


async def run_house_async(argv: Sequence[str], *, lines: Iterable[str], out: TextIO) -> None:
    """Pair the four stand-ins and send each typed line from the patch it names."""
    parser = argparse.ArgumentParser(prog="homie-house")
    parser.add_argument("--url", required=True)
    parser.add_argument("--code", action="append", required=True, help="one for each patch")
    args = parser.parse_args(list(argv))
    codes: list[str] = args.code
    if len(codes) != len(PRESETS):
        parser.error(f"give --code {len(PRESETS)} times, one for each patch")
    async with aiohttp.ClientSession() as session:
        patches = {name: StandInPatch(name) for name in sorted(PRESETS)}
        for patch, code in zip(patches.values(), codes, strict=True):
            await patch.pair_http(str(args.url), code, session=session)
        out.write(f"Four patches are paired. {HOW}")
        out.flush()
        for number, line in enumerate(lines, start=1):
            if not line.strip():
                continue
            typed = _read(line)
            if typed is None:
                out.write(HOW)
                out.flush()
                continue
            name, language, words = typed
            patch = patches[name]
            patch.language = language
            patch.hold_talk()
            try:
                answer = await patch.send_over_ws(
                    str(args.url), f"house-{number}", words, session=session
                )
            except (StandInError, aiohttp.ClientError, TypeError):
                out.write(f"{name}: no answer. Is the server running?\n")
                out.flush()
                continue
            finally:
                patch.release_talk()
            out.write(f"{name}: {present_answer(answer, patch.working_parts)}\n")
            out.flush()


def run_house_cli(argv: Sequence[str]) -> None:
    """Command line entry point for `python -m tests.standins.house`."""
    asyncio.run(run_house_async(argv, lines=sys.stdin, out=sys.stdout))


if __name__ == "__main__":
    run_house_cli(sys.argv[1:])
