"""How the pages look, and what is refused."""

from pathlib import Path

import pytest

from tellback.look import contrast, css, look


def test_without_a_file_the_look_is_the_usual_one(tmp_path: Path) -> None:
    whole, bad = look(tmp_path / "look.toml")
    assert bad == []
    assert whole["base"] == "light"
    assert "--main: #2456c9" in css(whole)
    assert css(whole).startswith("color-scheme: light; ")


def test_a_project_changes_only_the_lines_that_it_writes(tmp_path: Path) -> None:
    file = tmp_path / "look.toml"
    file.write_text('base = "dark"\n[text]\nsize = 18\nfont = "Georgia, serif"\n', "utf-8")
    whole, bad = look(file)
    assert bad == []
    said = css(whole)
    assert "color-scheme: dark" in said
    assert "--size: 18px" in said
    assert "--font: Georgia, serif" in said
    assert "--page: #12161d" in said


@pytest.mark.parametrize(
    ("line", "why"),
    [
        ('base = "blue"', "base is 'blue'. Fix: use one of: light, dark"),
        ("text.size = 40", "text.size is 40. Fix: use a number from 12 to 24"),
        ("text.size = true", "text.size is True. Fix: use a number from 12 to 24"),
        ('colours.light.ink = "red"', "colours.light.ink is 'red'. Fix: write it like"),
        ('text.font = "x; }"', "text.font is 'x; }'. Fix: use only font names"),
        ('text = "big"', "text is 'big'. Fix: it holds settings of its own"),
        ('text = "}"', "text is '}'. Fix: use only font names"),
        ("sound = 1", "there is no setting sound. Choose from: base, text, colours"),
        ('colours.light.ink = "#eeeeee"', "ink on page is hard to read (1.2, needs 4.5)"),
        ("base = ", "look.toml can't be read"),
    ],
)
def test_a_wrong_line_is_named_with_what_to_do(tmp_path: Path, line: str, why: str) -> None:
    file = tmp_path / "look.toml"
    file.write_text(f"{line}\n", "utf-8")
    _, bad = look(file)
    assert why in bad[0]


@pytest.mark.parametrize("base", ["light", "dark"])
def test_both_looks_that_come_with_it_can_be_read(tmp_path: Path, base: str) -> None:
    file = tmp_path / "look.toml"
    file.write_text(f'base = "{base}"\n[shape]\nround = 4\n', "utf-8")
    whole, bad = look(file)
    assert bad == []
    assert "--round: 4px" in css(whole)
    assert {f"tone_{n}" for n in range(1, 7)} <= set(whole["colours"][base])


def test_black_and_white_are_as_far_apart_as_colours_can_be() -> None:
    most = 21
    assert round(contrast("#000000", "#ffffff"), 6) == most
    assert round(contrast("#ffffff", "#000000"), 6) == most


@pytest.mark.parametrize(
    ("line", "why"),
    [
        ('colours.light.on_main = "#2456c9"', "on_main on main is hard to read (1.0, needs 4.5)"),
        ('colours.light.tone_2 = "#eeeeee"', "tone_2 on box is hard to see (1.2, needs 3)"),
        ("shape.round = 90", "shape.round is 90. Fix: use a number from 0 to 24"),
    ],
)
def test_a_wrong_tone_or_shape_is_named_with_what_to_do(
    tmp_path: Path, line: str, why: str
) -> None:
    file = tmp_path / "look.toml"
    file.write_text(line, "utf-8")
    _, bad = look(file)
    assert why in bad[0]
