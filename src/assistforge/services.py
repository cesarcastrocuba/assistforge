"""The services a model can be asked from, and what is safe to send to each address."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Final
from urllib.parse import urlsplit

THIS_COMPUTER: Final = frozenset({"localhost", "127.0.0.1", "::1"})


class ServiceName(StrEnum):
    """Who runs the model."""

    ANTHROPIC = "anthropic"
    GOOGLE = "google"
    OPENAI = "openai"
    LM_STUDIO = "lm-studio"
    """Models on this computer."""
    OLLAMA = "ollama"
    """Models on this computer, except those whose name ends in ``cloud``."""
    OTHER = "other"
    """Any service with the Chat Completions interface of OpenAI, at its own address."""


ADDRESSES: Final = {
    ServiceName.ANTHROPIC: "https://api.anthropic.com",
    ServiceName.GOOGLE: "https://generativelanguage.googleapis.com",
    ServiceName.OPENAI: "https://api.openai.com/v1",
}
"""Those that have one address and need a key."""
USUAL_ADDRESSES: Final = {
    ServiceName.LM_STUDIO: "http://localhost:1234/v1",
    ServiceName.OLLAMA: "http://localhost:11434/v1",
}


class Effort(StrEnum):
    """How much a model thinks before it answers: more takes longer and uses more tokens."""

    NONE = "none"
    """As little as the model can."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class AddressError(ValueError):
    """The address is not safe to send anything to."""


def _safe(address: str) -> bool:
    try:
        parts = urlsplit(address)
        host, _ = parts.hostname, parts.port
    except ValueError:
        return False
    plain = parts.scheme == "http" and host in THIS_COMPUTER
    return bool(host) and not parts.username and (plain or parts.scheme == "https")


@dataclass(frozen=True, slots=True)
class Choice:
    """The model that a person chose, and where it answers."""

    service: ServiceName
    model: str
    address: str = ""
    """Only for a service without an address of its own; empty for its usual one."""
    effort: Effort | None = None
    """``None`` for what the model does by itself."""

    def __post_init__(self) -> None:
        """Refuse a choice that would send something to the wrong place, or in the clear.

        Raises:
            AddressError: If the address is not https nor of this computer, or is not needed.
            ValueError: If the model has no name.
        """
        if not self.model.strip():
            msg = "the model has no name"
            raise ValueError(msg)
        if self.service in ADDRESSES and self.address:
            msg = f"{self.service} has its own address"
            raise AddressError(msg)
        if not _safe(self.url):
            msg = f"the address {self.url!r} is not https, nor of this computer"
            raise AddressError(msg)

    @property
    def url(self) -> str:
        """Return the address where it answers."""
        fixed = ADDRESSES.get(self.service)
        return fixed or (self.address or USUAL_ADDRESSES.get(self.service, "")).rstrip("/")

    @property
    def needs_key(self) -> bool:
        """Return whether the service always asks for a key."""
        return self.service in ADDRESSES

    @property
    def runs_here(self) -> bool:
        """Return whether nothing leaves this computer, as far as its address and name say."""
        return urlsplit(self.url).hostname in THIS_COMPUTER and not self.model.endswith("cloud")
