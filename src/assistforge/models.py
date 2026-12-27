"""The model of each service, with its key and its address and no other.

The library of a service is loaded only when a model of that service is asked, so a product
can install one of them and not the rest.
"""

import os
from collections.abc import Callable
from typing import Final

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
from pydantic_ai.settings import ModelSettings

from assistforge.replies import Reason
from assistforge.services import Choice, ServiceName

SECONDS: Final = 180
"""The most a service on the internet can take for each thing it writes."""
SECONDS_HERE: Final = 1200
"""A model on this computer can be much slower: without a graphics card, some words a second."""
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


def _patience(choice: Choice) -> ModelSettings:
    """Return how long to wait. What was slow on this computer is not asked again from zero."""
    if choice.runs_here:
        return ModelSettings(timeout=SECONDS_HERE, max_retries=0)
    return ModelSettings(timeout=SECONDS)


def _anthropic(choice: Choice, key: str, client: httpx2.AsyncClient) -> Model:
    from pydantic_ai.models.anthropic import AnthropicModel
    from pydantic_ai.providers.anthropic import AnthropicProvider

    provider = AnthropicProvider(base_url=choice.url, api_key=key, http_client=client)
    return AnthropicModel(choice.model, provider=provider, settings=_patience(choice))


def _google(choice: Choice, key: str, client: httpx2.AsyncClient) -> Model:
    from pydantic_ai.models.google import GoogleModel
    from pydantic_ai.providers.google import GoogleProvider

    provider = GoogleProvider(base_url=choice.url, api_key=key, http_client=client)
    return GoogleModel(choice.model, provider=provider, settings=_patience(choice))


def _openai(choice: Choice, key: str, client: httpx2.AsyncClient) -> Model:
    from pydantic_ai.models.openai import OpenAIResponsesModel, OpenAIResponsesModelSettings
    from pydantic_ai.providers.openai import OpenAIProvider

    provider = OpenAIProvider(base_url=choice.url, api_key=key, http_client=client)
    # OpenAI keeps no copy of the conversation to continue it.
    private = OpenAIResponsesModelSettings(openai_store=False, timeout=SECONDS)
    return OpenAIResponsesModel(choice.model, provider=provider, settings=private)


def _ollama(choice: Choice, key: str, client: httpx2.AsyncClient) -> Model:
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.ollama import OllamaProvider

    provider = OllamaProvider(base_url=choice.url, api_key=key, http_client=client)
    return OpenAIChatModel(choice.model, provider=provider, settings=_patience(choice))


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
        choice.model, provider=provider, profile=common, settings=_patience(choice)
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
