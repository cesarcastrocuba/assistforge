"""Search in texts, with or without AI: whole questions work, and each result has its place.

It is the full-text index of SQLite, in memory, which comes with Python. Nothing is sent
anywhere, and the same texts always give the same results in the same order.
"""

import re
import sqlite3
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from threading import Lock
from typing import Final
from weakref import finalize

from assistforge.packs import Effect, Tool
from assistforge.passages import Passage
from assistforge.text import folded

_WORD: Final = re.compile(r"[^\W_]+")
_CITED: Final = re.compile(r"\[([^\[\]\s]+#\d+(?:\.\d+)?)\]")
_COMMON: Final = frozenset(
    """
    a about an and any are as at be been but by can could did do does for from had has have how i
    if in into is it its just like me my need no not of on or our please should so some tell than
    that the their them then there these they this those to up us use want was we were what when
    where which who why will with would you your
    al algo ante como con cual cuales cuando de del desde donde el ella en entre era es esa ese
    eso esta estan este esto estos fue ha hacer hacia hago hasta hay la las le lo los mas me mi
    mis muy ni o para pero por porque puede puedo que quien quiero se ser si sin sobre son su sus
    te tu un una uno unos y ya
    """.split()  # noqa: SIM905 - easier to read and change than a list
)
"""Words of any question in English and Spanish, which say nothing of what it is about."""


@dataclass(frozen=True, slots=True)
class Hit:
    """A passage that was found; a higher score is a better one."""

    passage: Passage
    score: float


def _query(question: str, *, typing: bool) -> str:
    """Return what the index is asked: any of the words that matter."""
    words = list(dict.fromkeys(_WORD.findall(folded(question))))
    words = [word for word in words if word not in _COMMON] or words
    asked = [f'"{word}"' for word in words]
    if asked and typing:
        asked[-1] += "*"
    return " OR ".join(asked)


class Index:
    """The passages of some documents, ready to search. Any thread can use it."""

    def __init__(self, passages: Iterable[Passage]) -> None:
        """Read the passages.

        Raises:
            ValueError: If two have the same id: a citation would be of either.
        """
        self._passages = tuple(passages)
        if len({item.id for item in self._passages}) != len(self._passages):
            msg = "two passages have the same id"
            raise ValueError(msg)
        self._lock = Lock()
        self._base = sqlite3.connect(":memory:", check_same_thread=False)
        finalize(self, self._base.close)
        self._base.execute(
            "CREATE VIRTUAL TABLE found USING fts5"
            "(title, text, tokenize = 'porter unicode61 remove_diacritics 2')"
        )
        self._base.executemany(
            "INSERT INTO found (rowid, title, text) VALUES (?, ?, ?)",
            ((row, item.title, item.text) for row, item in enumerate(self._passages)),
        )

    def __len__(self) -> int:
        """Return how many passages it has."""
        return len(self._passages)

    def search(self, question: str, *, most: int = 5, typing: bool = False) -> tuple[Hit, ...]:
        """Return the best passages for a question or some words, the best first.

        A passage does not need every word. With ``typing``, the last word may be unfinished.
        """
        if not (asked := _query(question, typing=typing)):
            return ()
        with self._lock:
            rows = self._base.execute(
                "SELECT rowid, bm25(found, 4.0, 1.0) AS score FROM found "
                "WHERE found MATCH ? ORDER BY score, rowid LIMIT ?",
                (asked, most),
            ).fetchall()
        return tuple(Hit(self._passages[row], -score) for row, score in rows)


NOTHING: Final = "Nothing was found."


def written(hits: Sequence[Hit]) -> str:
    """Return the passages as a model reads them, each with the id to cite it by."""
    return "\n\n".join(
        f"[{hit.passage.id}] {hit.passage.place}\n{hit.passage.text}" for hit in hits
    )


def search_tool(index: Index, *, name: str = "search", description: str) -> Tool:
    """Return the tool that lets a model search ``index``.

    ``description`` says what the documents are, for the model to know when to search.
    """

    def search(question: str) -> str:
        return written(index.search(question)) or NOTHING

    search.__name__ = name
    search.__doc__ = f"{description} Cite each passage you use by its id, in brackets."
    return Tool(search, title=description, effect=Effect.READS, documents=True)


@dataclass(frozen=True, slots=True)
class Citations:
    """What an answer cites."""

    ids: tuple[str, ...] = ()
    """The passages that the model was given."""
    unknown: tuple[str, ...] = ()
    """Those it was not given: it made them up."""


def check_citations(answer: str, given: Iterable[str]) -> Citations:
    """Return what ``answer`` cites, against the texts in ``given`` that ``written`` made.

    It says that a passage exists and was read, not that it says what the answer says.
    """
    known = {cited for text in given for cited in _CITED.findall(text)}
    cited = tuple(dict.fromkeys(_CITED.findall(answer)))
    return Citations(
        ids=tuple(item for item in cited if item in known),
        unknown=tuple(item for item in cited if item not in known),
    )
