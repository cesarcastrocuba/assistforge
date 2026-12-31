"""The models of a service are asked to it, and nothing that it does not say is made up."""

import json
from collections.abc import Callable
from typing import Any

import httpx2
import pytest

from assistforge.catalog import MOST_LOOKED_AT, Offered, look_at, offered_models
from assistforge.replies import ModelFailure, Reason
from assistforge.services import AddressError, Choice, ServiceName

type Answers = dict[str, Any]
"""What a service answers at each path: a number is a status without a list."""
type Service = Callable[[Answers], list[httpx2.Request]]


@pytest.fixture
def service(monkeypatch: pytest.MonkeyPatch) -> Service:
    """Make every service answer what a test says, and return what it was sent."""

    def answers(given: Answers) -> list[httpx2.Request]:
        sent: list[httpx2.Request] = []

        async def answer(_: object, request: httpx2.Request) -> httpx2.Response:
            sent.append(request)
            found = given.get(request.url.path, 404)
            if callable(found):
                found = found(request)
            if isinstance(found, int):
                return httpx2.Response(found, json={"error": "the secret"})
            if isinstance(found, str):
                return httpx2.Response(200, text=found)
            return httpx2.Response(200, json=found)

        monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", answer)
        return sent

    return answers


def _names(found: tuple[Offered, ...]) -> list[str]:
    return [item.name for item in found]


SHOWN = {
    "small": {
        "capabilities": ["completion", "tools", "thinking"],
        "parameters": "num_ctx    16384",
    },
    "eyes": {
        "capabilities": ["completion", "vision"],
        "parameters": 'stop "num_ctx 9"',
        "model_info": {"llama.context_length": 131072},
    },
    "set": {"capabilities": ["completion"], "serving_context_length": 8192},
    "far:cloud": {
        "capabilities": ["completion", "tools"],
        "remote_model": "far",
        "model_info": {"far.context_length": 262144},
    },
    "numbers": {"capabilities": ["embedding"]},
    "old": {"parameters": None},
}


def _ollama() -> Answers:
    def show(request: httpx2.Request) -> Any:
        return SHOWN.get(json.loads(request.content)["model"], 404)

    tags = [{"name": f"{name}:latest"} for name in ("small", "eyes", "set", "numbers", "old")]
    return {
        "/api/tags": {"models": [*tags, {"model": "far:cloud"}, {"model": "gone"}]},
        "/api/ps": {"models": [{"model": "eyes:latest", "context_length": 4096}]},
        "/api/show": show,
    }


def test_ollama_says_what_is_installed_and_how_it_is_set_up(service: Service) -> None:
    sent = service(_ollama())
    assert offered_models(ServiceName.OLLAMA) == (
        Offered("small", context=16384, tools=True, pictures=False, thinks=True),
        Offered("eyes", context=4096, tools=False, pictures=True, thinks=False),
        Offered("set", context=8192, tools=False, pictures=False, thinks=False),
        Offered("old"),
        Offered("far:cloud", context=262144, tools=True, pictures=False, thinks=False),
        Offered("gone"),
    )
    assert {request.url.host for request in sent} == {"localhost"}
    assert not any("authorization" in request.headers for request in sent)


def test_one_model_of_ollama_is_looked_at_alone(service: Service) -> None:
    sent = service(_ollama())
    seen = look_at(Choice(ServiceName.OLLAMA, "eyes:latest"))
    assert seen is not None
    assert seen.context == 4096  # as it is in memory now, not what the model could read
    assert [request.url.path for request in sent] == ["/api/ps", "/api/show"]
    service({"/api/show": SHOWN["set"]})  # one before it said what is in memory
    assert look_at(Choice(ServiceName.OLLAMA, "set")) == Offered(
        "set", context=8192, tools=False, pictures=False, thinks=False
    )


def test_ollama_with_very_many_models_is_asked_a_few(service: Service) -> None:
    many = [{"model": f"m{number}"} for number in range(MOST_LOOKED_AT + 5)]
    sent = service({"/api/tags": {"models": many}, "/api/show": SHOWN["small"]})
    assert len(offered_models(ServiceName.OLLAMA)) == len(many)
    assert sum(request.url.path == "/api/show" for request in sent) == MOST_LOOKED_AT


def test_lm_studio_says_the_context_of_what_is_loaded(service: Service) -> None:
    can = {"vision": True, "trained_for_tool_use": True, "reasoning": {"default": "on"}}
    loaded = [{"config": {"context_length": size}} for size in (8192, 4096)]
    given = [
        {"type": "llm", "key": "g/gemma", "display_name": "Gemma", "loaded_instances": loaded,
         "max_context_length": 262144, "capabilities": can},
        {"type": "llm", "key": "idle", "display_name": "idle", "loaded_instances": [],
         "max_context_length": 4096},
        {"type": "embedding", "key": "numbers"},
    ]  # fmt: skip
    service({"/api/v1/models": {"models": given}})
    gemma = Offered("g/gemma", "Gemma", context=4096, tools=True, pictures=True, thinks=True)
    assert offered_models(ServiceName.LM_STUDIO) == (gemma, Offered("idle", thinks=False))
    assert look_at(Choice(ServiceName.LM_STUDIO, "g/gemma")) == gemma
    assert look_at(Choice(ServiceName.LM_STUDIO, "another")) is None


def test_an_old_lm_studio_says_only_the_names(service: Service) -> None:
    service({"/v1/models": {"data": [{"id": "small"}]}})
    assert offered_models(ServiceName.LM_STUDIO) == (Offered("small"),)
    service({"/api/v1/models": 401, "/v1/models": {"data": [{"id": "small"}]}})
    with pytest.raises(ModelFailure) as failed:
        offered_models(ServiceName.LM_STUDIO)
    assert failed.value.reason is Reason.KEY


def test_anthropic(service: Service) -> None:
    yes, no = {"supported": True}, {"supported": False}
    given = {"id": "claude-x", "display_name": "Claude X", "max_input_tokens": 200_000}
    can = {"image_input": yes, "thinking": no}
    models = [given | {"capabilities": can}, {"id": "claude-y", "max_input_tokens": 0}]
    [request] = [service({"/v1/models": {"data": models}})]
    assert offered_models(ServiceName.ANTHROPIC, "secret") == (
        Offered("claude-x", "Claude X", context=200_000, pictures=True, thinks=False),
        Offered("claude-y"),
    )
    assert request[0].headers["x-api-key"] == "secret"
    assert request[0].headers["anthropic-version"]


def test_google_has_pages_and_models_that_do_not_talk(service: Service) -> None:
    talks = {"supportedGenerationMethods": ["generateContent"]}

    def pages(request: httpx2.Request) -> Any:
        if request.url.params.get("pageToken"):
            return {"models": [talks | {"name": "models/gemini-b", "displayName": "gemini-b"}]}
        first = {"name": "models/gemini-a", "displayName": "Gemini A", "inputTokenLimit": 1000}
        embeds = {"name": "models/numbers", "supportedGenerationMethods": ["embedContent"]}
        return {"models": [talks | first | {"thinking": True}, embeds], "nextPageToken": "two"}

    sent = service({"/v1beta/models": pages})
    assert offered_models(ServiceName.GOOGLE, "secret") == (
        Offered("gemini-a", "Gemini A", context=1000, thinks=True),
        Offered("gemini-b"),
    )
    assert "secret" not in str(sent[0].url)
    assert sent[0].headers["x-goog-api-key"] == "secret"


def test_openai_goes_from_new_to_old_without_what_does_not_talk(service: Service) -> None:
    given = [("gpt-1", 1), ("text-embedding-9", 5), ("gpt-3", 3), ("gpt-image-2", 4), ("gpt-2", 2)]
    data = [{"id": name, "created": when} for name, when in given]
    [request] = [service({"/v1/models": {"data": data}})]
    assert _names(offered_models(ServiceName.OPENAI, "secret")) == ["gpt-3", "gpt-2", "gpt-1"]
    assert request[0].headers["authorization"] == "Bearer secret"


def test_another_service_is_asked_at_its_address(service: Service) -> None:
    sent = service({"/api/v1/models": {"data": [{"id": "image-and-words"}]}})
    address = "https://ai.example.com/api/v1/"
    assert _names(offered_models(ServiceName.OTHER, address=address)) == ["image-and-words"]
    assert str(sent[0].url) == "https://ai.example.com/api/v1/models"
    with pytest.raises(AddressError):
        offered_models(ServiceName.OTHER, "secret", address="http://ai.example.com/v1")
    assert len(sent) == 1


def test_a_name_that_is_not_seen_whole_is_left_out(service: Service) -> None:
    names = ["good", "good", "bad\u200b", "bad\nname", "x" * 201, "", None, 7]
    service({"/v1/models": {"data": [{"id": name} for name in names] + ["text"]}})
    found = offered_models(ServiceName.OTHER, address="https://ai.example.com/v1")
    assert _names(found) == ["good"]


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (401, Reason.KEY),
        (403, Reason.KEY),
        (402, Reason.CREDIT),
        (429, Reason.RATE),
        (404, Reason.REFUSED),
        (307, Reason.REFUSED),
        ("<html>", Reason.UNUSABLE),
    ],
)
def test_a_service_without_a_list_says_why_and_not_its_words(
    answer: Any, reason: Reason, service: Service
) -> None:
    service({"/v1/models": answer})
    with pytest.raises(ModelFailure) as failed:
        offered_models(ServiceName.OPENAI, "secret")
    assert failed.value.reason is reason
    assert "secret" not in str(failed.value)


@pytest.mark.parametrize("answer", [[], {}, {"data": None}, {"data": {"id": "x"}}])
def test_a_list_of_another_shape_has_no_models(answer: Any, service: Service) -> None:
    service({"/v1/models": answer})
    assert offered_models(ServiceName.OPENAI, "secret") == ()


def test_a_service_that_is_not_running() -> None:
    with pytest.raises(ModelFailure) as failed:
        offered_models(ServiceName.OLLAMA, address="http://localhost:9/v1")
    assert failed.value.reason is Reason.NO_CONNECTION
