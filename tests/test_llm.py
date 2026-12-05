"""LLM client wiring, without network calls (the Groq SDK client is replaced by a fake)."""

from types import SimpleNamespace

import httpx
import pytest

from sqlagent.llm import (DEFAULT_GROQ_MODEL, GroqClient, LLMError, LLMResponse, LLMUnavailable,
                          make_llm)

SCHEMA = {"type": "object", "properties": {"sql": {"type": "string"}}, "required": ["sql"],
          "additionalProperties": False}


def fake_completion(content, finish_reason="stop"):
    return SimpleNamespace(
        model="openai/gpt-oss-120b",
        usage=SimpleNamespace(prompt_tokens=1000, completion_tokens=200),
        choices=[SimpleNamespace(finish_reason=finish_reason, message=SimpleNamespace(content=content))],
    )


def groq_with(create):
    client = GroqClient(api_key="test-key")
    client.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    return client


def status_error(code, message):
    import groq

    request = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    response = httpx.Response(code, request=request, json={"error": {"message": message}})
    return groq.APIStatusError(message, response=response, body=None)


def test_make_llm_groq_defaults_model():
    llm = make_llm("groq", "", "test-key")
    assert isinstance(llm, GroqClient) and llm.model == DEFAULT_GROQ_MODEL


def test_make_llm_unknown_provider():
    with pytest.raises(ValueError):
        make_llm("nope", "", "k")


def test_groq_sends_system_strict_schema_and_parses():
    seen = {}

    def create(**kwargs):
        seen.update(kwargs)
        return fake_completion('{"sql": "SELECT 1"}')

    reply = groq_with(create).generate("SYS", [{"role": "user", "content": "q"}], SCHEMA)
    assert reply.data == {"sql": "SELECT 1"}
    assert seen["messages"][0] == {"role": "system", "content": "SYS"}
    assert seen["response_format"]["json_schema"]["strict"] is True
    assert seen["temperature"] == 0
    assert reply.cost_usd == pytest.approx((1000 * 0.15 + 200 * 0.60) / 1e6)


def test_groq_truncation_is_llm_error():
    with pytest.raises(LLMError):
        groq_with(lambda **k: fake_completion('{"sql": "SEL', "length")).generate("s", [], SCHEMA)


def test_groq_schema_failure_is_llm_error():
    def create(**kwargs):
        raise status_error(400, "Failed to generate JSON matching the schema")

    with pytest.raises(LLMError):
        groq_with(create).generate("s", [], SCHEMA)


def test_groq_auth_failure_is_unavailable():
    def create(**kwargs):
        raise status_error(401, "Invalid API Key")

    with pytest.raises(LLMUnavailable):
        groq_with(create).generate("s", [], SCHEMA)


def test_cost_unknown_model_is_zero():
    assert LLMResponse(data={}, model="mystery", input_tokens=10, output_tokens=10).cost_usd == 0
