"""Somebody speaks Marathi or Hindi.

Scenario: languages
Title: {text}
"""

from harness.app.scenarios.conftest import House


def test_har3_marathi_is_answered_in_marathi(family: House) -> None:
    """In Marathi.

    Kind: works
    """
    answer = family.say("साखर संपली", "kitchen", language="mr")
    assert (answer.status, answer.spoken) == ("done", "साखर यादीत जोडले.")
    assert family.kept("shopping") == ["साखर"]


def test_har3_hindi_is_answered_in_hindi(family: House) -> None:
    """In Hindi.

    Kind: works
    """
    answer = family.say("चाय खत्म हो गई", "kitchen", language="hi")
    assert (answer.status, answer.spoken) == ("done", "चाय सूची में जोड़ दिया.")
    assert family.kept("shopping") == ["चाय"]


def test_har3_words_of_another_language_are_not_guessed(family: House) -> None:
    """The patch says Hindi, and the speaker uses English (023 R3 uses the matched phrase).

    Kind: works
    """
    answer = family.say("Sugar is over", "kitchen", language="hi")
    assert (answer.status, answer.language) == ("done", "en")
    assert family.kept("shopping") == ["Sugar"]


def test_har3_too_long_a_thing_is_not_saved(family: House) -> None:
    """What they name is longer than one line.

    Kind: denied
    """
    answer = family.say("साखर " * 60 + "संपली", "kitchen", language="mr")
    assert answer.status == "failed"
    assert family.kept("shopping") == []
