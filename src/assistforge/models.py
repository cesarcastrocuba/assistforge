"""The model of each service, with its key and its address and no other.

The library of a service is loaded only when a model of that service is asked, so a product
can install one of them and not the rest.
"""

import os
from collections.abc import Callable
from typing import TYPE_CHECKING, Final, cast

import httpx2
from pydantic_ai.exceptions import (
    ModelAPIError,
    ModelAuthenticationError,
    ModelConnectionError,
    ModelNotFoundError,
    ModelQuotaExceededError,
    ModelRateLimitError,
    UsageLimitExceeded,
)
from pydantic_ai.models import Model
from pydantic_ai.settings import ModelSettings, ThinkingLevel

from assistforge.replies import Reason
from assistforge.services import Choice, Effort, ServiceName

if TYPE_CHECKING:
    from pydantic_ai.models.openai import OpenAIChatModelSettings

SECONDS: Final = 180
"""The most a service on the internet can take for each thing it writes."""
SECONDS_HERE: Final = 1200
"""A model on this computer can be much slower: without a graphics card, some words a second."""
SECONDS_THINKING: Final = 600
"""A service on the internet, if it is asked to think more than a little."""
THINKS: Final[dict[Effort, ThinkingLevel]] = {
    Effort.NONE: False,
    Effort.LOW: "low",
    Effort.MEDIUM: "medium",
    Effort.HIGH: "high",
}
"""Each effort as the library calls it; it writes it as each service wants."""
THINKING: Final[dict[ThinkingLevel, int]] = {"low": 2000, "medium": 8000, "high": 16_000}
"""Tokens that each effort adds to what the model can write: what it thinks is counted there too."""
MOST_WRITTEN: Final = 20_000
"""Of an answer and what was thought for it. The library of Anthropic refuses a longer one."""
NO_KEY: Final = "none"
"""What a service on this computer gets as its key: it asks for none."""

# The library looks for its own new versions on the internet each day and prints a notice: not here,
# where nothing is sent but the question, and only to the service chosen.
os.environ["PYDANTIC_AI_NO_VERSION_CHECK"] = os.environ["PYDANTIC_AI_NO_BANNER"] = "1"

type MakeModel = Callable[[httpx2.AsyncClient], Model]


def web() -> httpx2.AsyncClient:
    """Return a client that follows no redirection: a key goes only to the address chosen."""
    return httpx2.AsyncClient(timeout=SECONDS, follow_redirects=False)


def make_model(choice: Choice, key: str | None) -> MakeModel:
    """Return what builds the model chosen; nothing is sent yet.

    The address is always given: an environment variable of another program cannot change it.
    What it returns raises ``ImportError`` if the library of the service is not installed.
    """

    def make(client: httpx2.AsyncClient) -> Model:
        match choice.service:
            case ServiceName.ANTHROPIC:
                return _anthropic(choice, key or NO_KEY, client)
            case ServiceName.GOOGLE:
                return _google(choice, key or NO_KEY, client)
            case ServiceName.OPENAI:
                return _openai(choice, key or NO_KEY, client)
            case ServiceName.OLLAMA:
                return _ollama(choice, key or NO_KEY, client)
            case ServiceName.LM_STUDIO | ServiceName.OTHER:
                return _like_openai(choice, key or NO_KEY, client)

    return make


def _settings(choice: Choice) -> ModelSettings:
    """Return how long to wait and how much to think.

    What was slow on this computer is not asked again from zero.
    """
    chosen = ModelSettings()
    if choice.effort is not None:
        chosen["thinking"] = THINKS[choice.effort]
    if choice.runs_here:
        return chosen | ModelSettings(timeout=SECONDS_HERE, max_retries=0)
    longer = choice.effort in {Effort.MEDIUM, Effort.HIGH}
    return chosen | ModelSettings(timeout=SECONDS_THINKING if longer else SECONDS)


def writing(model: Model, answer: int) -> ModelSettings:
    """Return the most that ``model`` can write for an answer of ``answer`` tokens."""
    effort = (model.settings or ModelSettings()).get("thinking", False)
    most = min(answer + THINKING.get(effort, 0), MOST_WRITTEN)
    return ModelSettings(max_tokens=max(answer, most))


def _anthropic(choice: Choice, key: str, client: httpx2.AsyncClient) -> Model:
    from pydantic_ai.models.anthropic import AnthropicModel
    from pydantic_ai.providers.anthropic import AnthropicProvider

    provider = AnthropicProvider(base_url=choice.url, api_key=key, http_client=client)
    return AnthropicModel(choice.model, provider=provider, settings=_settings(choice))


def _google(choice: Choice, key: str, client: httpx2.AsyncClient) -> Model:
    from pydantic_ai.models.google import GoogleModel
    from pydantic_ai.providers.google import GoogleProvider

    provider = GoogleProvider(base_url=choice.url, api_key=key, http_client=client)
    return GoogleModel(choice.model, provider=provider, settings=_settings(choice))


def _openai(choice: Choice, key: str, client: httpx2.AsyncClient) -> Model:
    from pydantic_ai.models.openai import OpenAIResponsesModel, OpenAIResponsesModelSettings
    from pydantic_ai.providers.openai import OpenAIProvider

    provider = OpenAIProvider(base_url=choice.url, api_key=key, http_client=client)
    # OpenAI keeps no copy of the conversation to continue it.
    private = OpenAIResponsesModelSettings(openai_store=False)
    return OpenAIResponsesModel(
        choice.model, provider=provider, settings=_settings(choice) | private
    )


def _asked_effort(choice: Choice) -> OpenAIChatModelSettings:
    """Return the settings with the effort written as it is.

    The library sends it only to the models that it knows, and one of this computer can have any
    name.
    """
    asked = cast("OpenAIChatModelSettings", _settings(choice))
    if choice.effort is not None:
        asked["openai_reasoning_effort"] = choice.effort.value
    return asked


def _ollama(choice: Choice, key: str, client: httpx2.AsyncClient) -> Model:
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.ollama import OllamaProvider

    provider = OllamaProvider(base_url=choice.url, api_key=key, http_client=client)
    return OpenAIChatModel(choice.model, provider=provider, settings=_asked_effort(choice))


def _like_openai(choice: Choice, key: str, client: httpx2.AsyncClient) -> Model:
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.profiles.openai import OpenAIModelProfile
    from pydantic_ai.providers.openai import OpenAIProvider

    provider = OpenAIProvider(base_url=choice.url, api_key=key, http_client=client)
    # What every service with the interface of OpenAI understands, not only OpenAI.
    common = OpenAIModelProfile(
        openai_chat_supports_max_completion_tokens=False,
        openai_supports_strict_tool_definition=False,
    )
    return OpenAIChatModel(
        choice.model, provider=provider, profile=common, settings=_asked_effort(choice)
    )


REASONS: Final[tuple[tuple[type[Exception], Reason], ...]] = (
    (UsageLimitExceeded, Reason.TOO_MUCH_WORK),
    (ModelAuthenticationError, Reason.KEY),
    (ModelNotFoundError, Reason.MODEL),
    (ModelQuotaExceededError, Reason.CREDIT),
    (ModelRateLimitError, Reason.RATE),
    (ModelConnectionError, Reason.NO_CONNECTION),
    (httpx2.HTTPError, Reason.NO_CONNECTION),
    (ModelAPIError, Reason.REFUSED),
    (ImportError, Reason.NOT_INSTALLED),
)
"""The reason of each failure, a class before its base."""


def reason(error: Exception) -> Reason:
    """Return why a model gave no answer."""
    found = (why for kind, why in REASONS if isinstance(error, kind))
    return next(found, Reason.UNUSABLE)
