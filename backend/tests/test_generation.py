from unittest.mock import Mock

import httpx
import pytest

from app.core.config import Settings
from app.services.generation.generator import (
    GeneratedPoint,
    Generation,
    GenerationContext,
    GenerationError,
    JsonHttpGenerator,
    OllamaGenerator,
    get_generator,
    validate_generation,
)

CONTEXT = GenerationContext(
    text="Father, strengthen our community in love and faith.",
    scripture_references=["Acts 2:47"],
    guide_title="Guide 0",
)


def generation(text="A fresh, original prayer point.", references=None):
    return Generation(
        items=[GeneratedPoint(text=text, scripture_references=references or [])]
    )


def test_validate_generation_accepts_a_distinct_grounded_item():
    result = validate_generation(generation(references=["Acts 2:47"]), [CONTEXT])
    assert result.items[0].scripture_references == ["Acts 2:47"]


def test_validate_generation_rejects_wrong_item_count():
    with pytest.raises(GenerationError):
        validate_generation(generation(), [CONTEXT, CONTEXT])


def test_validate_generation_rejects_verbatim_context_copy():
    with pytest.raises(GenerationError):
        validate_generation(generation(text=CONTEXT.text), [CONTEXT])


def test_validate_generation_rejects_duplicate_items():
    with pytest.raises(GenerationError):
        validate_generation(
            Generation(
                items=[
                    GeneratedPoint(text="Same idea, different words.", scripture_references=[]),
                    GeneratedPoint(text="same idea,   different words.", scripture_references=[]),
                ]
            ),
            [CONTEXT, CONTEXT],
        )


def test_validate_generation_rejects_scripture_absent_from_context():
    with pytest.raises(GenerationError):
        validate_generation(generation(references=["John 3:16"]), [CONTEXT])


def test_get_generator_rejects_missing_configuration():
    with pytest.raises(GenerationError):
        get_generator(Settings(_env_file=None))


def test_json_http_generator_sends_contexts_and_hides_provider_errors(monkeypatch):
    settings = Settings(
        _env_file=None,
        ai_provider="json_http",
        ai_extraction_endpoint="https://gateway.example/generate",
        ai_model="configured-model",
        ai_api_key="test-only",
    )
    response = httpx.Response(
        200,
        json=generation(references=["Acts 2:47"]).model_dump(),
        request=httpx.Request("POST", settings.ai_extraction_endpoint),
    )
    request = Mock(return_value=response)
    monkeypatch.setattr(httpx, "post", request)
    result = get_generator(settings).generate([CONTEXT], "Healing")
    assert result.items[0].scripture_references == ["Acts 2:47"]
    assert request.call_args.kwargs["json"]["topic"] == "Healing"
    assert request.call_args.kwargs["json"]["contexts"][0]["guide_title"] == "Guide 0"
    assert request.call_args.kwargs["follow_redirects"] is False
    request.return_value = httpx.Response(
        500, text="private-provider-response", request=response.request
    )
    with pytest.raises(GenerationError) as error:
        get_generator(settings).generate([CONTEXT], None)
    assert "private-provider-response" not in str(error.value)


def test_ollama_generator_calls_native_chat_api_and_captures_usage(monkeypatch):
    settings = Settings(
        _env_file=None,
        ai_provider="ollama",
        ai_extraction_endpoint="https://ollama.example.com",
        ai_model="qwen2.5:3b",
        ai_api_key="test-only-key",
    )
    body = f"```json\n{generation(references=['Acts 2:47']).model_dump_json()}\n```"
    response = httpx.Response(
        200,
        json={
            "message": {"role": "assistant", "content": body},
            "prompt_eval_count": 40,
            "eval_count": 12,
        },
        request=httpx.Request("POST", "https://ollama.example.com/api/chat"),
    )
    request = Mock(return_value=response)
    monkeypatch.setattr(httpx, "post", request)
    generator = get_generator(settings)
    assert isinstance(generator, OllamaGenerator)
    result = generator.generate([CONTEXT], None)
    assert result.items[0].scripture_references == ["Acts 2:47"]
    assert request.call_args.args[0] == "https://ollama.example.com/api/chat"
    assert request.call_args.kwargs["headers"]["x-api-key"] == "test-only-key"
    assert request.call_args.kwargs["json"]["format"] == "json"
    assert generator.last_usage == {"prompt_eval_count": 40, "eval_count": 12}
    request.return_value = httpx.Response(
        200,
        json={"message": {"role": "assistant", "content": "not json"}},
        request=response.request,
    )
    with pytest.raises(GenerationError):
        generator.generate([CONTEXT], None)


def test_get_generator_picks_adapter_by_provider():
    base = {
        "_env_file": None,
        "ai_extraction_endpoint": "https://gateway.example",
        "ai_model": "m",
        "ai_api_key": "k",
    }
    assert isinstance(get_generator(Settings(**base, ai_provider="json_http")), JsonHttpGenerator)
    assert isinstance(get_generator(Settings(**base, ai_provider="ollama")), OllamaGenerator)
