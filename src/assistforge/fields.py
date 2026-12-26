"""Types for the arguments of a tool: short texts with nothing hidden in them."""

from typing import Annotated, Final

from pydantic import AfterValidator, Field

from assistforge.text import visible

MAX_WORD: Final = 200
MAX_LINE: Final = 1000


def _line(text: str) -> str:
    line = " ".join(text.split())
    if visible(line) != line:
        msg = "characters that cannot be seen are not accepted"
        raise ValueError(msg)
    return line


Word = Annotated[str, Field(max_length=MAX_WORD), AfterValidator(_line)]
"""A name or another short value; it is always one line."""
Line = Annotated[str, Field(max_length=MAX_LINE), AfterValidator(_line)]
"""A longer one, such as a reason."""
