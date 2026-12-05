"""LLM clients. Every call returns the parsed JSON plus tokens and latency, for the cost metrics.

- GroqClient: Groq (OpenAI-style chat API, strict JSON-schema output). Used for development.
- ClaudeClient: Anthropic Messages API, structured JSON output.
- ScriptedLLM: returns pre-set replies; used by tests and to check the scoring pipeline
  without an API key.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Callable, Protocol

# USD per million tokens (input, output). Anthropic: list prices checked 2026-12-05.
# Groq: from Groq's public pricing as last known; treat as an estimate and re-check.
PRICES = {
    "gpt-oss-120b": (0.15, 0.60),
    "gpt-oss-20b": (0.075, 0.30),
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}
DEFAULT_MODEL = "claude-opus-5-5"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"


class LLMError(RuntimeError):
    """The model answered but the answer is unusable (refusal, truncation, bad JSON).
    Counts against the agent: it is scored as giving up."""


class LLMUnavailable(RuntimeError):
    """The API could not be reached or rejected the request (no key, network, 4xx/5xx).
    Not the agent's fault: the scoring run stops instead of recording a result."""


@dataclass
class LLMResponse:
    data: dict
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_s: float = 0.0
    raw_text: str = ""

    @property
    def cost_usd(self) -> float:
        """At Anthropic list price. Providers name models differently (APInex: 'claude-opus-5.5')
        and charge their own rates, so for them this is an estimate, not the bill."""
        name = self.model.split("/")[-1].replace(".", "-")
        price_in, price_out = PRICES.get(name, (0.0, 0.0))
        return (self.input_tokens * price_in + self.output_tokens * price_out) / 1_000_000


class LLM(Protocol):
    model: str

    def generate(self, system: str, messages: list[dict], schema: dict) -> LLMResponse: ...


class ClaudeClient:
    """Claude via the official SDK. JSON is guaranteed by output_config.format (structured outputs)."""

    def __init__(self, model: str = DEFAULT_MODEL, api_key: str | None = None, effort: str = "medium",
                 max_tokens: int = 16000, base_url: str | None = None):
        import anthropic

        self._anthropic = anthropic
        self.base_url = base_url or None
        options = {"base_url": self.base_url} if self.base_url else {}
        if api_key:
            options["api_key"] = api_key
        # No key given: the SDK falls back to ANTHROPIC_API_KEY or an `ant auth login` profile.
        try:
            self.client = anthropic.Anthropic(**options)
        except anthropic.AnthropicError as exc:
            raise LLMUnavailable(f"no Anthropic credentials: set LLM_API_KEY in .env ({exc})") from exc
        self.model = model
        self.effort = effort
        self.max_tokens = max_tokens

    def generate(self, system: str, messages: list[dict], schema: dict) -> LLMResponse:
        kwargs = dict(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,
            messages=messages,
            output_config={"effort": self.effort,
                           "format": {"type": "json_schema", "schema": schema}},
        )
        if self.model in ("claude-opus-5-5", "claude-sonnet-5-5") and not self.base_url:
            # Only on Anthropic's own API: third-party providers may not support this beta.
            # Server-side fallback: if a safety classifier declines, the API retries on the
            # recommended fallback model in the same call instead of returning a refusal.
            kwargs.update(betas=["server-side-fallback-2026-07-01"], fallbacks="default")

        start = time.perf_counter()
        try:
            response = self.client.beta.messages.create(**kwargs)
        except self._anthropic.APIStatusError as exc:
            raise LLMUnavailable(f"API error {exc.status_code}: {exc.message}") from exc
        except self._anthropic.APIConnectionError as exc:
            raise LLMUnavailable(f"connection error: {exc}") from exc
        except TypeError as exc:
            if "authentication" not in str(exc).lower():
                raise
            # The SDK raises TypeError at request time when it finds no credentials at all.
            raise LLMUnavailable("no Anthropic credentials found: set LLM_API_KEY in .env "
                                 "(or ANTHROPIC_API_KEY in the environment)") from exc
        latency = time.perf_counter() - start

        usage = response.usage
        meta = dict(model=response.model, input_tokens=usage.input_tokens or 0,
                    output_tokens=usage.output_tokens or 0, latency_s=latency)
        if response.stop_reason == "refusal":
            raise LLMError("model refused the request")
        if response.stop_reason == "max_tokens":
            raise LLMError("response truncated at max_tokens")
        text = next((b.text for b in response.content if b.type == "text"), "")
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise LLMError(f"response was not valid JSON: {text[:200]!r}") from exc
        return LLMResponse(data=data, raw_text=text, **meta)


class GroqClient:
    """Groq via the official `groq` SDK. JSON is enforced with response_format json_schema (strict),
    which Groq supports on the gpt-oss models. Rate limits (429) are retried by the SDK with backoff."""

    def __init__(self, model: str = DEFAULT_GROQ_MODEL, api_key: str | None = None,
                 reasoning_effort: str = "medium", max_tokens: int = 8000, max_retries: int = 6):
        import groq

        self._groq = groq
        try:
            self.client = groq.Groq(api_key=api_key or None, max_retries=max_retries)
        except groq.GroqError as exc:
            raise LLMUnavailable(f"no Groq credentials: set LLM_API_KEY in .env ({exc})") from exc
        self.model = model
        self.reasoning_effort = reasoning_effort
        self.max_tokens = max_tokens

    def generate(self, system: str, messages: list[dict], schema: dict) -> LLMResponse:
        kwargs = dict(
            model=self.model,
            messages=[{"role": "system", "content": system}, *messages],
            max_completion_tokens=self.max_tokens,
            temperature=0,
            response_format={"type": "json_schema",
                             "json_schema": {"name": "reply", "strict": True, "schema": schema}},
        )
        if "gpt-oss" in self.model:
            kwargs["reasoning_effort"] = self.reasoning_effort

        start = time.perf_counter()
        try:
            response = self.client.chat.completions.create(**kwargs)
        except self._groq.APIStatusError as exc:
            if exc.status_code == 400 and "json" in str(exc.message).lower():
                # Groq returns 400 when the model's output fails the schema: the model's fault.
                raise LLMError(f"output did not match the JSON schema: {exc.message}") from exc
            raise LLMUnavailable(f"API error {exc.status_code}: {exc.message}") from exc
        except self._groq.APIConnectionError as exc:
            raise LLMUnavailable(f"connection error: {exc}") from exc
        latency = time.perf_counter() - start

        choice = response.choices[0]
        usage = response.usage
        meta = dict(model=response.model, input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
                    output_tokens=getattr(usage, "completion_tokens", 0) or 0, latency_s=latency)
        if choice.finish_reason == "length":
            raise LLMError("response truncated at max_tokens")
        text = choice.message.content or ""
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise LLMError(f"response was not valid JSON: {text[:200]!r}") from exc
        return LLMResponse(data=data, raw_text=text, **meta)


@dataclass
class ScriptedLLM:
    """Test double. `reply(system, messages) -> dict` decides each answer."""

    reply: Callable[[str, list[dict]], dict]
    model: str = "scripted"
    calls: list = field(default_factory=list)

    def generate(self, system: str, messages: list[dict], schema: dict) -> LLMResponse:
        self.calls.append((system, messages))
        data = self.reply(system, messages)
        return LLMResponse(data=data, model=self.model, raw_text=json.dumps(data),
                           input_tokens=len(system) // 4, output_tokens=len(json.dumps(data)) // 4)


def make_llm(provider: str, model: str, api_key: str | None, base_url: str | None = None) -> LLM:
    provider = (provider or "anthropic").lower()
    if provider == "groq":
        return GroqClient(model=model or DEFAULT_GROQ_MODEL, api_key=api_key or None)
    if provider == "anthropic":
        return ClaudeClient(model=model or DEFAULT_MODEL, api_key=api_key or None, base_url=base_url or None)
    raise ValueError(f"LLM provider {provider!r} is not implemented; use 'groq' or 'anthropic'.")
