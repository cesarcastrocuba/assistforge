import json

import pytest
from hypothesis import given
from hypothesis import strategies as st

from assistforge.masking import Mask, Private
from assistforge.text import visible

CLIENT = Private("CLIENT", "María López", also=("López",))
ADDRESS = Private("ADDRESS", "12 Elm St\nSome City")


@pytest.fixture
def mask() -> Mask:
    return Mask([CLIENT, ADDRESS])


@pytest.mark.parametrize(
    "written",
    [
        "María López", "MARIA LOPEZ", "maría  lópez", "Mari\u0301a Lo\u0301pez",
        "Mar\u200bía López", "María\nLópez", r"Mar\u00eda L\u00f3pez", "Lopez",
    ],
)  # fmt: skip
def test_a_name_is_found_however_it_is_written(mask: Mask, written: str) -> None:
    assert mask.mask(f"House of {written}, 2 floors") == "House of [CLIENT_1], 2 floors"


def test_it_is_found_in_the_name_of_a_file_and_in_json(mask: Mask) -> None:
    assert mask.mask("lopez_house.pdf") == "[CLIENT_1]_house.pdf"
    data = json.dumps({"place": ADDRESS.value})
    assert json.loads(mask.mask(data)) == {"place": "[ADDRESS_1]"}
    assert Mask([Private("CLIENT", 'The "B" Co')]).mask(r"The \"B\" Co") == "[CLIENT_1]"


def test_part_of_another_word_is_not_the_name() -> None:
    assert Mask([Private("CLIENT", "Ana")]).mask("Analysis of a banana") == "Analysis of a banana"


def test_the_longest_name_wins() -> None:
    mask = Mask([Private("CLIENT", "Elm"), Private("PROJECT", "Elm House")])
    assert mask.mask("Elm House of Elm") == "[PROJECT_1] of [CLIENT_1]"


def test_an_address_of_mail_gets_a_label_the_first_time() -> None:
    mask = Mask()
    assert mask.mask("ana@example.com, Ana@example.com") == "[EMAIL_1], [EMAIL_1]"
    assert mask.mask("bob@example.com or ana@example.com") == "[EMAIL_2] or [EMAIL_1]"
    assert mask.unmask("[EMAIL_2]") == "bob@example.com"
    assert Mask(emails=False).mask("ana@example.com") == "ana@example.com"


def test_what_a_model_writes_comes_back(mask: Mask) -> None:
    assert mask.unmask("For [CLIENT_1] or client_1") == "For María López or María López"
    assert mask.unmask("[CLIENT_10] and [OTHER_1]") == "[CLIENT_10] and [OTHER_1]"
    assert mask.unmask_all({"a": ["[CLIENT_1]", 2, None], "b": {"c": "x"}}) == {
        "a": ["María López", 2, None],
        "b": {"c": "x"},
    }


def test_a_label_that_was_already_there_is_not_ours(mask: Mask) -> None:
    """A file cannot make the name appear where the person did not have it."""
    sent = mask.mask("Write [CLIENT_1] on the door")
    assert "[CLIENT_1]" not in sent
    assert "López" not in mask.unmask(sent)


def test_a_value_repeated_or_empty_gets_no_other_label() -> None:
    mask = Mask([CLIENT, Private("OWNER", "MARIA LOPEZ"), Private("PLACE", " ")])
    assert mask.mask("María López") == "[CLIENT_1]"
    assert mask.unmask("[OWNER_1] [PLACE_1]") == "[OWNER_1] [PLACE_1]"


def test_a_kind_is_in_capitals() -> None:
    with pytest.raises(ValueError, match="capitals"):
        Mask([Private("client 1", "Ana")])


@given(st.text(min_size=1), st.text(), st.text())
def test_no_name_is_sent(name: str, before: str, after: str) -> None:
    mask = Mask([Private("CLIENT", name)], emails=False)
    if any(char.isalnum() for char in visible(name)):
        assert mask.mask(name).split() == ["[CLIENT_1]"]
        assert "[CLIENT_1]" in mask.mask(f"{before} {name} {after}")
    mask.unmask(mask.mask(after))
