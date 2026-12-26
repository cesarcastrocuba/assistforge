"""What a product adds to the engine: its tools, its instructions, its texts and its rules.

A pack holds no logic of the product. Each tool is a thin connector to an operation that the
product also has without AI, so that nothing is lost when AI is off or not installed.
"""

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from importlib.metadata import EntryPoint, entry_points
from typing import Any, Final

from assistforge.masking import Private
from assistforge.passages import Passage
from assistforge.scope import Scope

ENTRY_POINT_GROUP: Final = "assistforge.packs"
PACK_API: Final = 1
"""The version of what a pack is; one written for another version is not loaded."""


class Effect(StrEnum):
    """What a tool can do. There is none that changes something by itself, on purpose."""

    READS = "reads"
    """It reads or calculates, and leaves everything as it was."""
    PROPOSES = "proposes"
    """It leaves something that does nothing until a person accepts it."""


@dataclass(frozen=True, slots=True)
class Tool:
    """A function that a model can use; its name, types and docstring tell the model how."""

    function: Callable[..., Any] = field(repr=False)
    title: str
    """What it does, for a person."""
    effect: Effect = Effect.READS
    gives_data: bool = True
    """Whether what it gives is data; its numbers then have a source. Not so for an example."""
    documents: bool = False
    """Whether what it gives was read in documents, which nobody has checked for this use."""
    ideas: frozenset[str] = frozenset()
    """The arguments that are ideas of the model to try, not values it takes for true."""

    @property
    def name(self) -> str:
        """Return the name the model calls it by."""
        return str(getattr(self.function, "__name__", ""))


@dataclass(frozen=True, slots=True)
class Skill:
    """A job that a person can ask for by its name."""

    name: str
    does: str
    """What it does, in a few words for a person."""
    prompt: str
    """What the model is asked."""

    def asked(self, more: str = "") -> str:
        """Return the question, with what the person adds."""
        return f"{self.prompt}\n{more.strip()}".strip()


def _none(*_: Any) -> tuple[Any, ...]:
    return ()


@dataclass(frozen=True, slots=True)
class Pack:
    """What one product or kind of document adds. ``host`` is what the product hands over."""

    name: str
    scope: Scope
    """What it answers about; without one there is no pack."""
    instructions: str = ""
    skills: tuple[Skill, ...] = ()
    tools: Callable[[Any], Sequence[Tool]] = field(default=_none, repr=False)
    passages: Callable[[Any], Iterable[Passage]] = field(default=_none, repr=False)
    """Texts to search in."""
    private: Callable[[Any], Iterable[Private]] = field(default=_none, repr=False)
    """The values that must not leave the computer."""
    pack_api: int = PACK_API


class PackError(RuntimeError):
    """A pack cannot be used; the message says why."""


def _found() -> dict[str, EntryPoint]:
    found = dict[str, EntryPoint]()
    for point in entry_points(group=ENTRY_POINT_GROUP):
        if found.setdefault(point.name, point).value != point.value:
            msg = f"two packs are called {point.name!r}: {found[point.name].value}, {point.value}"
            raise PackError(msg)
    return found


def pack_names() -> tuple[str, ...]:
    """Return the names of the packs installed, without loading any.

    Raises:
        PackError: If two have the same name.
    """
    return tuple(sorted(_found()))


def load_pack(name: str) -> Pack:
    """Return an installed pack.

    Raises:
        PackError: If it is not installed, it cannot be loaded or it is for another version.
    """
    if (point := _found().get(name)) is None:
        msg = f"the pack {name!r} is not installed"
        raise PackError(msg)
    try:
        pack = point.load()
    except Exception as error:  # whatever fails in it, the product goes on without it
        msg = f"the pack {name!r} cannot be loaded: {error}"
        raise PackError(msg) from error
    if not isinstance(pack, Pack) or pack.name != name:
        msg = f"{point.value} is not the pack {name!r}"
        raise PackError(msg)
    if pack.pack_api != PACK_API:
        msg = f"the pack {name!r} is for version {pack.pack_api} of packs, not {PACK_API}"
        raise PackError(msg)
    return pack
