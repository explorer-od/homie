"""Somebody speaks Marathi or Hindi.

Scenario: languages
Title: {text}
Who: somebody in the kitchen
Where: hardware/kitchen
Starts: Says “{text}” to the patch
Wish: be understood and answered in their own language
"""

from harness.app.scenarios.conftest import House


def test_har3_marathi_is_answered_in_marathi(family: House) -> None:
    """In Marathi.

    Kind: works
    Ends: The patch says “{spoken}”
    """
    answer = family.say("साखर संपली", "kitchen", language="mr")
    assert (answer.status, answer.spoken) == ("done", "साखर यादीत जोडले.")
    assert family.shopping_list() == ["साखर"]


def test_har3_hindi_is_answered_in_hindi(family: House) -> None:
    """In Hindi.

    Kind: works
    Ends: The patch says “{spoken}”
    """
    answer = family.say("चाय खत्म हो गई", "kitchen", language="hi")
    assert (answer.status, answer.spoken) == ("done", "चाय सूची में जोड़ दिया.")
    assert family.shopping_list() == ["चाय"]


def test_har3_words_of_another_language_are_not_guessed(family: House) -> None:
    """The patch says Hindi, but the words are English.

    Kind: refused
    Ends: The patch says “{spoken}”
    """
    answer = family.say("Sugar is over", "kitchen", language="hi")
    assert answer.status == "unsupported"
    assert family.shopping_list() == []


def test_har3_too_long_a_thing_is_not_saved(family: House) -> None:
    """What they name is longer than one line.

    Kind: denied
    Ends: The patch says “{spoken}”
    """
    answer = family.say("साखर " * 60 + "संपली", "kitchen", language="mr")
    assert answer.status == "failed"
    assert family.shopping_list() == []
