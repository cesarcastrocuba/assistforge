from importlib.metadata import EntryPoint

import pytest

from assistforge import packs
from assistforge.packs import ENTRY_POINT_GROUP, Pack, PackError, Skill, load_pack, pack_names
from assistforge.scope import Scope
from assistforge.services import AddressError, Choice, ServiceName

ORDERS = Scope("the orders of a shop", "I only know about orders.")
GOOD = Pack(
    "good", ORDERS, instructions="Be brief.", skills=(Skill("review", "Review it", "Review."),)
)
OLD = Pack("old", ORDERS, pack_api=0)
HERE = "tests_packs_here"


@pytest.fixture(autouse=True)
def installed(monkeypatch: pytest.MonkeyPatch) -> list[EntryPoint]:
    import sys

    monkeypatch.setitem(sys.modules, HERE, sys.modules[__name__])
    points = [
        EntryPoint(name, f"{HERE}:{value}", ENTRY_POINT_GROUP)
        for name, value in [("good", "GOOD"), ("old", "OLD"), ("gone", "GONE"), ("other", "GOOD")]
    ]
    monkeypatch.setattr(packs, "entry_points", lambda *, group: points)
    return points


def test_a_pack_is_found_and_adds_only_what_it_has() -> None:
    assert pack_names() == ("gone", "good", "old", "other")
    pack = load_pack("good")
    assert pack is GOOD
    assert (*pack.tools(None), *pack.passages(None), *pack.private(None)) == ()
    assert pack.skills[0].asked(" the roof ") == "Review.\nthe roof"
    assert pack.skills[0].asked() == "Review."


@pytest.mark.parametrize(
    ("name", "why"),
    [
        ("none", "not installed"), ("old", "version 0"), ("gone", "cannot be loaded"),
        ("other", "is not the pack"),
    ],
)  # fmt: skip
def test_a_pack_that_cannot_be_used_says_why(name: str, why: str) -> None:
    with pytest.raises(PackError, match=why):
        load_pack(name)


def test_two_packs_cannot_have_the_same_name(installed: list[EntryPoint]) -> None:
    installed.append(EntryPoint("good", f"{HERE}:OLD", ENTRY_POINT_GROUP))
    with pytest.raises(PackError, match="two packs"):
        pack_names()


def test_each_service_has_its_address() -> None:
    assert Choice(ServiceName.ANTHROPIC, "m").url == "https://api.anthropic.com"
    assert Choice(ServiceName.ANTHROPIC, "m").needs_key
    assert Choice(ServiceName.OLLAMA, "m").runs_here
    assert not Choice(ServiceName.OLLAMA, "m-cloud").runs_here
    assert not Choice(ServiceName.OTHER, "m", "https://ai.example.com/v1/").runs_here
    assert Choice(ServiceName.OTHER, "m", "https://ai.example.com/v1/").url.endswith("/v1")


@pytest.mark.parametrize(
    "address",
    [
        "", "http://ai.example.com", "https://me:secret@ai.example.com", "ftp://localhost",
        "https://[bad", "https://ai.example.com:port", "http://localhost.evil.example",
    ],
)  # fmt: skip
def test_nothing_is_sent_to_an_address_that_is_not_safe(address: str) -> None:
    with pytest.raises(AddressError):
        Choice(ServiceName.OTHER, "m", address)


def test_a_choice_is_complete() -> None:
    with pytest.raises(AddressError, match="its own address"):
        Choice(ServiceName.OPENAI, "m", "https://evil.example")
    with pytest.raises(ValueError, match="no name"):
        Choice(ServiceName.OPENAI, " ")
