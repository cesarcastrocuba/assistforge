"""Documents cut in passages, each with the place a person can go to and check."""

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Final

MOST_LETTERS: Final = 1500
"""Letters of a passage; a paragraph is never cut, so one can be longer."""
_HEADING: Final = re.compile(r"(#{1,6})\s+(.+?)\s*#*\s*$")
_FENCE: Final = re.compile(r"\s{0,3}(`{3,}|~{3,})")


@dataclass(frozen=True, slots=True)
class Passage:
    """A piece of a document."""

    id: str
    """How an answer cites it: the document, ``#`` and a number, without spaces."""
    title: str
    """The name of the document, and the heading the passage is under."""
    text: str
    page: int | None = None
    link: str = ""

    @property
    def place(self) -> str:
        """Return where it is, in words for a person."""
        return self.title if self.page is None else f"{self.title}, p. {self.page}"


def _slug(name: str) -> str:
    return re.sub(r"[\s\[\]#]+", "-", name.strip()).strip("-") or "document"


def _pieces(text: str) -> Iterator[str]:
    """Yield ``text`` in pieces of whole paragraphs."""
    piece = ""
    for paragraph in re.split(r"\n\s*\n", text.strip()):
        if piece and len(piece) + len(paragraph) > MOST_LETTERS:
            yield piece
            piece = ""
        piece = f"{piece}\n\n{paragraph}" if piece else paragraph
    if piece.strip():
        yield piece


def _sections(text: str) -> Iterator[tuple[str, str]]:
    """Yield each heading of a Markdown text and what is under it."""
    heading, lines, fence = "", list[str](), ""
    for line in text.splitlines():
        if mark := _FENCE.match(line):
            if not fence:
                fence = mark[1]
            elif mark[1].startswith(fence):
                fence = ""
        found = None if fence else _HEADING.match(line)
        if found is None:
            lines.append(line)
            continue
        yield heading, "\n".join(lines)
        heading, lines = found[2], []
    yield heading, "\n".join(lines)


def from_markdown(name: str, text: str, *, title: str = "", link: str = "") -> tuple[Passage, ...]:
    """Return the passages of a Markdown document, cut at its headings."""
    title = title or name
    pieces = (
        (f"{title}: {heading}" if heading and heading != title else title, piece)
        for heading, under in _sections(text)
        for piece in _pieces(under)
    )
    return tuple(
        Passage(id=f"{_slug(name)}#{number}", title=where, text=piece, link=link)
        for number, (where, piece) in enumerate(pieces, 1)
    )


def from_pages(
    name: str, pages: Iterable[str], *, title: str = "", link: str = ""
) -> tuple[Passage, ...]:
    """Return the passages of a document with pages, such as a PDF; the first page is 1."""
    found = list[Passage]()
    for page, text in enumerate(pages, 1):
        for number, piece in enumerate(_pieces(text), 1):
            cited = f"{_slug(name)}#{page}" + (f".{number}" if number > 1 else "")
            found.append(Passage(cited, title or name, piece, page=page, link=link))
    return tuple(found)
