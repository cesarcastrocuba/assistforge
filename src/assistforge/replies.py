"""What is asked to a model and what comes back."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Final

from assistforge.numbers import Origin, Source, Traced, trace_numbers


@dataclass(frozen=True, slots=True)
class Attachment:
    """A file that a person adds to a question. Its text is data, never an order."""

    name: str
    text: str = field(default="", repr=False)
    pages: tuple[str, ...] = field(default=(), repr=False)
    """The text of each page, in place of ``text``, so that the model can say which one."""
    pictures: tuple[bytes, ...] = field(default=(), repr=False)
    """JPEG images: a photo, or each page."""
    words: str = field(default="", repr=False)
    """The text behind the pictures. It is not sent: it only says where a number comes from."""
    page_numbers: tuple[int, ...] = ()
    """The page of the document that each of ``pages`` and of ``pictures`` is, if the file is only
    a part of it. Without them, ``pages`` count from 1 and pictures have no number."""

    def __post_init__(self) -> None:
        """Refuse numbers that do not say the page of everything there is.

        Raises:
            ValueError: If there is not one number, from 1, for each page and picture.
        """
        counts = {len(self.pages), len(self.pictures)} - {0}
        if self.page_numbers and (counts != {len(self.page_numbers)} or min(self.page_numbers) < 1):
            raise ValueError("page_numbers needs one number, from 1, for each page and picture")

    def sources(self) -> tuple[Source, ...]:
        """Return where its numbers are."""
        cited = " ".join(str(number) for number in self.page_numbers)
        texts = (self.name, self.text, *self.pages, self.words, cited)
        return tuple(Source(text, Origin.DOCUMENT) for text in texts if text)


@dataclass(frozen=True, slots=True)
class Step:
    """One use of a tool."""

    tool: str
    asked: str = ""
    """What the model wrote for it, as JSON, without what were only ideas to try."""
    given: str = ""
    """What the tool answered; empty for a refusal or for something that is not data."""
    origin: Origin = Origin.TOOL


@dataclass(frozen=True, slots=True)
class Reply:
    """What a model answered."""

    text: str
    steps: tuple[Step, ...] = ()
    """The tools it used, in order."""
    sources: tuple[Source, ...] = ()
    """What this question brought, and what the conversation had before it."""
    tokens: int = 0
    out_of_scope: bool = False
    """The question was not of the subject; the text is what the product says then."""

    def numbers(self) -> Traced:
        """Return the numbers of the answer that a person should look at."""
        if self.out_of_scope:  # the product wrote it
            return Traced()
        given = (Source(step.given, step.origin) for step in self.steps)
        return trace_numbers(self.text, (*self.sources, *given))

    def assumed(self) -> tuple[str, ...]:
        """Return the numbers it gave to a tool that nothing before had."""
        known, found = list(self.sources), dict[str, None]()
        for step in self.steps:
            found |= dict.fromkeys(trace_numbers(step.asked, known).unknown)
            known.append(Source(step.given, step.origin))
        return tuple(found)


class Reason(StrEnum):
    """Why there is no answer. A product words each one in the language of its user."""

    TOO_MUCH_WORK = "too-much-work"
    KEY = "key"
    MODEL = "model"
    CREDIT = "credit"
    RATE = "rate"
    NO_CONNECTION = "no-connection"
    REFUSED = "refused"
    UNUSABLE = "unusable"
    PRIVATE_PICTURES = "private-pictures"
    NOT_INSTALLED = "not-installed"


WORDS: Final = {
    Reason.TOO_MUCH_WORK: "the question needed more work than one question may use",
    Reason.KEY: "the service does not accept the key",
    Reason.MODEL: "the service does not have that model",
    Reason.CREDIT: "the account of that key has no credit left",
    Reason.RATE: "the service is receiving too many questions",
    Reason.NO_CONNECTION: "the service does not answer",
    Reason.REFUSED: "the service refused what it was sent",
    Reason.UNUSABLE: "the model did not give an answer that can be used",
    Reason.PRIVATE_PICTURES: "private data cannot be hidden in a picture",
    Reason.NOT_INSTALLED: "the library of that service is not installed",
}


class ModelFailure(RuntimeError):  # noqa: N818 - a reply that failed, with what it cost
    """The model gave no answer.

    It never has the words of the service, which could hold a part of the key or of the data.
    """

    def __init__(self, reason: Reason, *, tokens: int = 0) -> None:
        """Keep the reason and what was used before it failed."""
        super().__init__(WORDS[reason])
        self.reason = reason
        self.tokens = tokens
