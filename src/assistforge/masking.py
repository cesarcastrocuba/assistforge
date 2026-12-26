"""Private data changed for labels before a text leaves the computer, and back afterwards.

Only what the product says is private is changed, such as the name of a client in its own
data, and the e-mail addresses. A name that is nowhere in that data is not known, and nothing
can be changed in a picture: a person has to see what is sent.
"""

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Final

from assistforge.text import folded, visible

_EMAIL: Final = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_KIND: Final = re.compile(r"[A-Z]+(?:_[A-Z]+)*")
_ESCAPED: Final = re.compile(r"\\u([0-9a-fA-F]{4})")
_SPACE: Final = r"(?:\s|\\[nrt])+"
"""Between two words, also as JSON writes it."""


@dataclass(frozen=True, slots=True)
class Private:
    """A value that must not leave the computer."""

    kind: str
    """What the model is told that it is, in capitals: ``CLIENT``, ``ADDRESS``."""
    value: str
    also: tuple[str, ...] = ()
    """Other ways to write it, such as the surname alone."""


def _pattern(value: str) -> str:
    """Return what finds ``value`` as whole words, however it is spaced."""
    words = (re.escape(word).replace('"', r'\\?"') for word in folded(value).split())
    return _SPACE.join(words)


def _readable(text: str) -> str:
    """Return ``text`` with its letters as they are seen, so that no name is hidden in it."""

    def letter(found: re.Match[str]) -> str:
        char = chr(int(found[1], 16))
        return char if ord(char) > 0x7F and unicodedata.category(char)[0] == "L" else found[0]

    return unicodedata.normalize("NFC", visible(_ESCAPED.sub(letter, text)))


class Mask:
    """The private values of a conversation, each with its label: ``[CLIENT_1]``.

    A value has the same label the whole conversation. New e-mail addresses get one as they come.
    """

    def __init__(self, values: Iterable[Private] = (), *, emails: bool = True) -> None:
        """Give each value its label; an empty one is left out.

        Raises:
            ValueError: If a kind is not in capitals.
        """
        self._emails = emails
        self._values = dict[str, str]()
        self._labels = dict[str, str]()
        self._counts = dict[str, int]()
        self._finds: re.Pattern[str] | None = None
        for item in values:
            self._add(item)

    def _add(self, item: Private) -> None:
        if not _KIND.fullmatch(item.kind):
            msg = f"the kind {item.kind!r} is not in capitals, such as CLIENT"
            raise ValueError(msg)
        ways = [
            " ".join(_readable(way).split())
            for way in (item.value, *item.also)
            if _readable(way).strip()
        ]
        new = [way for way in ways if folded(way) not in self._labels]
        if not new:
            return
        self._counts[item.kind] = number = self._counts.get(item.kind, 0) + 1
        label = f"{item.kind}_{number}"
        self._values[label] = ways[0]
        self._labels |= {folded(way): label for way in new}
        longest = sorted(self._labels, key=len, reverse=True)
        choices = "|".join(f"({_pattern(way)})" for way in longest)
        self._order = [self._labels[way] for way in longest]
        self._finds = re.compile(rf"(?<![^\W_])(?:{choices})(?![^\W_])")

    def _own(self) -> re.Pattern[str] | None:
        """Return what finds a label, also as a model may write it back."""
        if not self._values:
            return None
        return re.compile(rf"\[?\b({'|'.join(self._values)})\b\]?", re.IGNORECASE)

    def mask(self, text: str) -> str:
        """Return ``text`` as it can be sent, with a label for each private value."""
        text = _readable(text)
        if self._emails:
            for address in _EMAIL.findall(text):
                self._add(Private("EMAIL", address))
        if own := self._own():  # a label that was already there is not one of ours
            text = own.sub(lambda found: found[1].replace("_", " "), text)
        if self._finds is None:
            return text
        parts, end = list[str](), 0
        for found in self._finds.finditer(folded(text)):
            parts += [text[end : found.start()], f"[{self._order[(found.lastindex or 1) - 1]}]"]
            end = found.end()
        return "".join([*parts, text[end:]])

    def unmask(self, text: str) -> str:
        """Return ``text`` with each value in the place of its label."""
        own = self._own()
        return own.sub(lambda found: self._values[found[1].upper()], text) if own else text

    def unmask_all(self, value: Any) -> Any:
        """Return a value of JSON with every text in it unmasked."""
        if isinstance(value, str):
            return self.unmask(value)
        if isinstance(value, dict):
            return {self.unmask(str(key)): self.unmask_all(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self.unmask_all(item) for item in value]
        return value
