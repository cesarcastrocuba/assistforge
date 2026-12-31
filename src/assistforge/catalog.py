"""The models that a service offers, asked to the service itself, and what it says of each one.

Only the service chosen is asked, with its key and nothing of the person. What it does not say is
``None``: nothing is guessed from the name of a model.
"""

import asyncio
import re
from collections.abc import Iterator
from dataclasses import dataclass, replace
from typing import Any, Final

import httpx2

from assistforge.models import web
from assistforge.replies import ModelFailure, Reason
from assistforge.services import Choice, ServiceName
from assistforge.text import one_line

SECONDS: Final = 20
"""The most a service can take to list its models."""
MOST_MODELS: Final = 500
MOST_LOOKED_AT: Final = 50
"""Models of Ollama that are looked at one by one; the rest have only a name."""
MOST_PAGES: Final = 10
MOST_LETTERS: Final = 200
"""Letters of a name; a longer one is left out, because a cut name would be of no model."""
NOT_CHATS: Final = re.compile(
    r"embed|whisper|tts|dall-e|image|audio|realtime|transcribe|moderation|sora|davinci|babbage"
)
"""Models of OpenAI that do not talk: its list says only the names."""
VERSION: Final = "2023-06-01"
"""The interface of Anthropic that is spoken."""

type Data = dict[str, Any]


@dataclass(frozen=True, slots=True)
class Offered:
    """A model of a service, with what the service says of it."""

    name: str
    """What a ``Choice`` needs."""
    title: str = ""
    """How the service calls it for a person; empty if it is only the name."""
    context: int | None = None
    """The tokens it reads at a time. For a model of this computer, as it is set up now."""
    tools: bool | None = None
    """It can use tools."""
    pictures: bool | None = None
    """It can read pictures."""
    thinks: bool | None = None
    """It can think before it answers, so an ``Effort`` changes something."""


def offered_models(
    service: ServiceName, key: str | None = None, *, address: str = ""
) -> tuple[Offered, ...]:
    """Return the models that ``service`` offers now, as it orders them.

    A model that surely cannot talk, such as one that only makes pictures, is left out. It cannot
    be called inside an event loop.

    Raises:
        AddressError: If the address is not safe to send anything to.
        ModelFailure: If there is no list.
    """
    return asyncio.run(_asked(Choice(service, "any", address), key, _listed))


def look_at(choice: Choice, key: str | None = None) -> Offered | None:
    """Return what the service says of the model chosen; ``None`` if it does not list it.

    It cannot be called inside an event loop.

    Raises:
        ModelFailure: If the service does not say.
    """
    return asyncio.run(_asked(choice, key, _one))


class _Service:
    """Asks one service, with its key in a header: an address can end in the log of a program."""

    def __init__(self, choice: Choice, key: str | None, client: httpx2.AsyncClient) -> None:
        self.choice, self.client = choice, client
        self.root = choice.url.removesuffix("/v1")
        """Where a program of this computer has its own interface."""
        self.headers = {"accept": "application/json"}
        match choice.service:
            case ServiceName.ANTHROPIC:
                self.headers |= {"anthropic-version": VERSION, "x-api-key": key or ""}
            case ServiceName.GOOGLE:
                self.headers["x-goog-api-key"] = key or ""
            case _ if key:
                self.headers["authorization"] = f"Bearer {key}"

    async def get(self, url: str, **params: str | int) -> Data:
        return _data(await self.client.get(url, params=params, headers=self.headers))

    async def post(self, url: str, body: Data) -> Data:
        return _data(await self.client.post(url, json=body, headers=self.headers))


class _NoAnswerError(Exception):
    """The service answered something else."""

    def __init__(self, status: int) -> None:
        super().__init__(status)
        self.status = status


STATUS: Final = {
    401: Reason.KEY,
    402: Reason.CREDIT,
    403: Reason.KEY,
    429: Reason.RATE,
}


async def _asked[T](choice: Choice, key: str | None, ask: Any) -> T:
    async with web() as client:
        client.timeout = httpx2.Timeout(SECONDS)
        try:
            found: T = await ask(_Service(choice, key, client))
        except _NoAnswerError as error:
            raise ModelFailure(STATUS.get(error.status, Reason.REFUSED)) from None
        except httpx2.HTTPError as error:
            raise ModelFailure(Reason.NO_CONNECTION) from error
        except ValueError as error:
            raise ModelFailure(Reason.UNUSABLE) from error
    return found


def _data(answer: httpx2.Response) -> Data:
    if not answer.is_success:
        raise _NoAnswerError(answer.status_code)
    found = answer.json()
    return found if isinstance(found, dict) else {}


async def _listed(service: _Service) -> tuple[Offered, ...]:
    match service.choice.service:
        case ServiceName.ANTHROPIC:
            found = await _anthropic(service)
        case ServiceName.GOOGLE:
            found = await _google(service)
        case ServiceName.OLLAMA:
            found = await _ollama(service)
        case ServiceName.LM_STUDIO:
            found = await _lm_studio(service)
        case ServiceName.OPENAI:
            found = [item for item in await _named(service) if not NOT_CHATS.search(item.name)]
        case ServiceName.OTHER:
            found = await _named(service)
    good = {item.name: item for item in found if _usable(item.name)}
    return tuple(good.values())[:MOST_MODELS]


async def _one(service: _Service) -> Offered | None:
    name = service.choice.model
    if service.choice.service is ServiceName.OLLAMA:
        return await _looked_at(service, name, await _loaded(service))
    return next((item for item in await _listed(service) if item.name == name), None)


def _usable(name: str) -> bool:
    """Return whether a person sees the whole name; nothing hidden goes into a choice."""
    return bool(name) and one_line(name, MOST_LETTERS) == name


def _items(data: Data, key: str) -> Iterator[Data]:
    found = data.get(key)
    return (item for item in (found if isinstance(found, list) else ()) if isinstance(item, dict))


def _inside(data: Data, *keys: str) -> Any:
    found: Any = data
    for key in keys:
        found = found.get(key) if isinstance(found, dict) else None
    return found


def _name(value: object) -> str:
    return value if isinstance(value, str) else ""


def _count(value: object) -> int | None:
    """Return a number of tokens; a service writes 0 for one that it does not know."""
    return value if isinstance(value, int) and value > 0 else None


def _said(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def _title(value: object, name: str) -> str:
    title = one_line(value, MOST_LETTERS) if isinstance(value, str) else ""
    return "" if title == name else title


async def _named(service: _Service) -> list[Offered]:
    """Ask for the list that every service with the interface of OpenAI has: only names."""
    data = await service.get(f"{service.choice.url}/models")
    newest = sorted(
        _items(data, "data"), key=lambda item: _count(item.get("created")) or 0, reverse=True
    )
    return [Offered(_name(item.get("id"))) for item in newest]


async def _anthropic(service: _Service) -> list[Offered]:
    data = await service.get(f"{service.choice.url}/v1/models", limit=1000)
    found = []
    for item in _items(data, "data"):
        name, can = _name(item.get("id")), item.get("capabilities") or {}
        found.append(
            Offered(
                name,
                _title(item.get("display_name"), name),
                context=_count(item.get("max_input_tokens")),
                pictures=_said(_inside(can, "image_input", "supported")),
                thinks=_said(_inside(can, "thinking", "supported")),
            )
        )
    return found


async def _google(service: _Service) -> list[Offered]:
    found, page = list[Offered](), ""
    for _ in range(MOST_PAGES):
        more = {"pageToken": page} if page else {}
        data = await service.get(f"{service.choice.url}/v1beta/models", pageSize=1000, **more)
        for item in _items(data, "models"):
            if "generateContent" not in (item.get("supportedGenerationMethods") or ()):
                continue
            name = _name(item.get("name")).removeprefix("models/")
            found.append(
                Offered(
                    name,
                    _title(item.get("displayName"), name),
                    context=_count(item.get("inputTokenLimit")),
                    thinks=_said(item.get("thinking")),
                )
            )
        if not (page := str(data.get("nextPageToken") or "")):
            break
    return found


async def _lm_studio(service: _Service) -> list[Offered]:
    try:
        data = await service.get(f"{service.root}/api/v1/models")
    except _NoAnswerError as error:
        if error.status in STATUS:
            raise
        return await _named(service)  # one before 0.4.0
    found = []
    for item in _items(data, "models"):
        if item.get("type") != "llm":
            continue
        name, can = _name(item.get("key")), item.get("capabilities") or {}
        loaded = [
            _count(_inside(one, "config", "context_length"))
            for one in _items(item, "loaded_instances")
        ]
        found.append(
            Offered(
                name,
                _title(item.get("display_name"), name),
                context=min((size for size in loaded if size), default=None),
                tools=_said(can.get("trained_for_tool_use")),
                pictures=_said(can.get("vision")),
                thinks=_inside(can, "reasoning") is not None,
            )
        )
    return found


async def _ollama(service: _Service) -> list[Offered]:
    names = [
        _name(item.get("model") or item.get("name"))
        for item in _items(await service.get(f"{service.root}/api/tags"), "models")
    ]
    names = [name.removesuffix(":latest") for name in names if _usable(name)]
    loaded = await _loaded(service)
    looked = await asyncio.gather(
        *(_looked_at(service, name, loaded) for name in names[:MOST_LOOKED_AT])
    )
    rest = [Offered(name) for name in names[MOST_LOOKED_AT:]]
    return [item for item in looked if item] + rest


async def _loaded(service: _Service) -> dict[str, int]:
    """Return the tokens that each model in memory reads at a time."""
    try:
        data = await service.get(f"{service.root}/api/ps")
    except _NoAnswerError:
        return {}
    found = {
        _name(item.get("model")).removesuffix(":latest"): _count(item.get("context_length"))
        for item in _items(data, "models")
    }
    return {name: size for name, size in found.items() if size}


async def _looked_at(service: _Service, name: str, loaded: dict[str, int]) -> Offered | None:
    """Return what Ollama says of a model; ``None`` if it cannot talk."""
    plain = Offered(name, context=loaded.get(name.removesuffix(":latest")))
    try:
        data = await service.post(f"{service.root}/api/show", {"model": name})
    except _NoAnswerError:
        return plain
    found = replace(plain, context=plain.context or _set_up(data))
    can = data.get("capabilities")
    if not isinstance(can, list):  # an old version
        return found
    if "completion" not in can:
        return None
    return replace(found, tools="tools" in can, pictures="vision" in can, thinks="thinking" in can)


def _set_up(data: Data) -> int | None:
    """Return the tokens that a model of Ollama will read at a time, if its settings say it.

    What the model could read at most is not that: Ollama gives it much less if nobody asks.
    """
    if size := _count(data.get("serving_context_length")):
        return size
    set_here = re.search(r"^num_ctx\s+(\d+)", str(data.get("parameters") or ""), re.MULTILINE)
    if set_here:
        return _count(int(set_here[1]))
    if data.get("remote_model"):  # it runs in the cloud, with all that it can read
        sizes = data.get("model_info") or {}
        found = (_count(size) for key, size in sizes.items() if key.endswith(".context_length"))
        return next(found, None)
    return None
