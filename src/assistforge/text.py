"""Texts as they are seen: nothing hidden in what a model reads or writes.

A character that no screen shows can carry an instruction to a model, or make a terminal draw
something that is not there. Whoever writes the text, a person has to see all of it.
"""

import unicodedata


def visible(text: str) -> str:
    """Return ``text`` without control, format and unassigned characters; its lines stay."""
    return "".join(
        char for char in text if char in "\n\t" or not unicodedata.category(char).startswith("C")
    )


def one_line(text: str, most: int | None = None) -> str:
    """Return what is seen of ``text`` in one line, cut to ``most`` letters."""
    return " ".join(visible(text).split())[:most].strip()


def folded(text: str) -> str:
    """Return ``text`` in small letters without accents, each letter in its own place.

    The result has as many letters as ``text``, so a position in one is the same in the other.
    """

    def plain(char: str) -> str:
        low = unicodedata.normalize("NFD", char)[0].lower()
        return low if len(low) == 1 else char

    return "".join(plain(char) for char in text)
