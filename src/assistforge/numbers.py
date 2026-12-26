"""Where each number of an answer comes from."""

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

_NUMBER: Final = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)*")
"""A comma is of the number only between thousands: in a file it also separates values."""


class Origin(StrEnum):
    """Who gave a text."""

    PERSON = "person"
    """The person who asks wrote it."""
    TOOL = "tool"
    """A tool of the product read or calculated it."""
    DOCUMENT = "document"
    """It was read in a file or found by a search: nobody has checked it for this use."""


@dataclass(frozen=True, slots=True)
class Source:
    """A text that a number can come from."""

    text: str
    origin: Origin = Origin.TOOL


@dataclass(frozen=True, slots=True)
class Traced:
    """The numbers of an answer that a person should look at."""

    unknown: tuple[str, ...] = ()
    """No source has them: the model invented, rounded or calculated them."""
    from_documents: tuple[str, ...] = ()
    """Only a document has them."""


def _numbers(text: str) -> Iterator[tuple[str, str]]:
    """Yield each number as written, and as compared: 1,200.50 is 1200.5."""
    for found in _NUMBER.findall(text):
        plain = found.replace(",", "")
        yield found, plain.rstrip("0").rstrip(".") if plain.count(".") == 1 else plain


def _known(source: Source) -> Iterator[str]:
    yield from (plain for _, plain in _numbers(source.text))
    if source.origin is Origin.DOCUMENT:  # ``1,250`` in a table is one number or two
        yield from (plain for _, plain in _numbers(source.text.replace(",", " ")))


def trace_numbers(text: str, sources: Iterable[Source]) -> Traced:
    """Return the numbers of ``text`` with no source, or with a document as the only one.

    Each one is given once, in order. One digit alone is not looked at: it counts or orders
    things. A number in a source may still be used for something else: this finds what was
    invented or rounded, not every error.
    """
    sure, read = set[str](), set[str]()
    for source in sources:
        (read if source.origin is Origin.DOCUMENT else sure).update(_known(source))
    unknown, documents = dict[str, None](), dict[str, None]()
    for written, plain in _numbers(text):
        if len(plain) > 1 and plain not in sure:
            (documents if plain in read else unknown)[written] = None
    return Traced(unknown=tuple(unknown), from_documents=tuple(documents))
