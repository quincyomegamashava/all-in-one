"""OpenAI-compatible providers.

Caimex is the primary provider (https://api.caimex.ai/):
POST {base}/chat/completions, GET {base}/models, Bearer auth.
Non-streaming cost is the x-caimex-cost-usd header. Streams report usage.cost.
Retry 429, 502 and 503. Do not retry 400, 401, 402, 403 or 422 unchanged.

Media Studio voiceovers will later call the documented Caimex audio endpoint
through this adapter. That phase is not implemented here.
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from decimal import Decimal

import httpx

from app.config import Settings, get_settings

log = logging.getLogger("app.ai")

RETRYABLE = {429, 502, 503}
Sleep = Callable[[float], None]


class ProviderError(Exception):
    def __init__(self, message: str, *, status: int | None = None, retryable: bool = False, code: str = "ai_unavailable"):
        super().__init__(message)
        self.status = status
        self.retryable = retryable
        self.code = code


@dataclass
class ChatResult:
    content: str
    model: str
    tokens_in: int
    tokens_out: int
    cost_usd: Decimal | None


@dataclass
class StreamChunk:
    delta: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: Decimal | None = None
    model: str = ""


def _decimal(value) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except Exception:
        return None


def _safe_provider_message(status: int, body: str, secret: str) -> str:
    if secret and secret in body:
        body = ""
    messages = {
        401: "The AI provider rejected the API key.",
        402: "The AI provider budget or balance is exhausted.",
        403: "The AI provider refused this model for the current key.",
        429: "The AI provider is rate limiting requests.",
    }
    if status in messages:
        return messages[status]
    if status in RETRYABLE:
        return "The AI provider is temporarily unavailable."
    return "The AI provider rejected the request."


class OpenAICompatibleProvider:
    name = "openai_compatible"

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        default_model: str,
        cost_header: str | None = None,
        timeout: float = 60.0,
        sleep: Sleep = time.sleep,
        transport: httpx.BaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.default_model = default_model
        self.cost_header = cost_header
        self.timeout = timeout
        self.sleep = sleep
        self._client = httpx.Client(timeout=timeout, transport=transport)

    def close(self) -> None:
        self._client.close()

    def _headers(self, idempotency: str | None) -> dict[str, str]:
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        if idempotency:
            headers["Idempotency-Key"] = idempotency
        return headers

    def _request(self, method: str, path: str, payload: dict | None, *, idempotent: bool) -> httpx.Response:
        delays = (1.0, 2.0, 4.0)
        key = str(uuid.uuid4()) if idempotent else None
        last: httpx.Response | None = None
        for attempt in range(4):
            try:
                kwargs = {"headers": self._headers(key)}
                if payload is not None:
                    kwargs["json"] = payload
                response = self._client.request(method, f"{self.base_url}{path}", **kwargs)
            except httpx.TransportError as exc:
                log.warning("ai transport error on %s attempt %s", path, attempt + 1)
                if attempt == 3:
                    raise ProviderError("The AI provider could not be reached.", retryable=True) from exc
                self.sleep(delays[attempt])
                continue
            if response.status_code in RETRYABLE and attempt < 3:
                log.info("ai retryable status %s on %s", response.status_code, path)
                self.sleep(delays[attempt])
                last = response
                continue
            if response.status_code >= 400:
                message = _safe_provider_message(response.status_code, response.text, self.api_key)
                retryable = response.status_code in RETRYABLE
                code = "ai_provider_budget" if response.status_code == 402 else "ai_unavailable"
                raise ProviderError(message, status=response.status_code, retryable=retryable, code=code)
            return response
        message = _safe_provider_message(last.status_code if last else 503, "", self.api_key)
        raise ProviderError(message, status=last.status_code if last else 503, retryable=True)

    def chat(self, messages: list[dict], *, model: str | None = None, temperature: float = 0.2, response_format: dict | None = None) -> ChatResult:
        payload: dict = {
            "model": model or self.default_model,
            "messages": messages,
            "temperature": temperature,
        }
        if response_format:
            payload["response_format"] = response_format
        response = self._request("POST", "/chat/completions", payload, idempotent=True)
        data = response.json()
        content = data["choices"][0]["message"].get("content") or ""
        usage = data.get("usage") or {}
        cost = None
        if self.cost_header:
            cost = _decimal(response.headers.get(self.cost_header))
        if cost is None:
            cost = _decimal(usage.get("cost"))
        return ChatResult(
            content=content,
            model=str(data.get("model") or payload["model"]),
            tokens_in=int(usage.get("prompt_tokens") or 0),
            tokens_out=int(usage.get("completion_tokens") or 0),
            cost_usd=cost,
        )

    def stream(self, messages: list[dict], *, model: str | None = None, temperature: float = 0.4) -> Iterator[StreamChunk]:
        payload = {"model": model or self.default_model, "messages": messages, "temperature": temperature, "stream": True}
        delays = (1.0, 2.0, 4.0)
        response: httpx.Response | None = None
        for attempt in range(4):
            try:
                response = self._client.send(
                    self._client.build_request(
                        "POST",
                        f"{self.base_url}/chat/completions",
                        headers=self._headers(None),
                        json=payload,
                    ),
                    stream=True,
                )
            except httpx.TransportError as exc:
                if attempt == 3:
                    raise ProviderError("The AI provider could not be reached.", retryable=True) from exc
                self.sleep(delays[attempt])
                continue
            if response.status_code in RETRYABLE and attempt < 3:
                response.close()
                self.sleep(delays[attempt])
                continue
            if response.status_code >= 400:
                body = response.read().decode("utf-8", errors="replace")
                response.close()
                message = _safe_provider_message(response.status_code, body, self.api_key)
                raise ProviderError(message, status=response.status_code, retryable=response.status_code in RETRYABLE)
            break
        assert response is not None
        model_name = payload["model"]
        try:
            for line in response.iter_lines():
                if not line or not line.startswith("data:"):
                    continue
                raw = line[5:].strip()
                if raw == "[DONE]":
                    break
                try:
                    event = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if event.get("model"):
                    model_name = event["model"]
                choices = event.get("choices") or []
                delta = ""
                if choices:
                    piece = (choices[0].get("delta") or {}).get("content")
                    if piece:
                        delta = piece
                usage = event.get("usage") or {}
                yield StreamChunk(
                    delta=delta,
                    tokens_in=int(usage.get("prompt_tokens") or 0),
                    tokens_out=int(usage.get("completion_tokens") or 0),
                    cost_usd=_decimal(usage.get("cost")),
                    model=model_name,
                )
        finally:
            response.close()

    def list_models(self) -> list[dict]:
        response = self._request("GET", "/models", None, idempotent=False)
        data = response.json()
        return list(data.get("data") or [])


class CaimexProvider(OpenAICompatibleProvider):
    name = "caimex"

    def __init__(self, settings: Settings | None = None, **kwargs):
        settings = settings or get_settings()
        super().__init__(
            base_url=settings.caimex_base_url,
            api_key=settings.caimex_api_key,
            default_model=settings.caimex_model or "caimex/auto",
            cost_header="x-caimex-cost-usd",
            **kwargs,
        )


class MockProvider:
    """Deterministic provider for tests and for running the app without a key."""

    name = "mock"

    def chat(self, messages: list[dict], *, model: str | None = None, temperature: float = 0.2, response_format: dict | None = None) -> ChatResult:
        content = answer_from_messages(messages, json_mode=bool(response_format))
        return ChatResult(content=content, model="mock", tokens_in=12, tokens_out=24, cost_usd=Decimal("0"))

    def stream(self, messages: list[dict], *, model: str | None = None, temperature: float = 0.4) -> Iterator[StreamChunk]:
        text = answer_from_messages(messages, json_mode=False)
        step = 24
        for index in range(0, len(text), step):
            yield StreamChunk(delta=text[index : index + step], model="mock")
        yield StreamChunk(tokens_in=12, tokens_out=max(1, len(text) // 4), cost_usd=Decimal("0"), model="mock")

    def list_models(self) -> list[dict]:
        return [{"id": "mock", "zdr": True}]


def answer_from_messages(messages: list[dict], *, json_mode: bool) -> str:
    blob = "\n".join(str(item.get("content") or "") for item in messages)
    last_user = ""
    for item in reversed(messages):
        if item.get("role") == "user":
            last_user = str(item.get("content") or "")
            break
    question = last_user.split("<context>", 1)[0]
    if json_mode:
        name = "Project"
        for line in blob.splitlines():
            if line.startswith("PROJECT_NAME:"):
                name = line.split(":", 1)[1].strip() or name
        payload = {
            "summary": f"{name} can move forward in small phases. This analysis was produced by the mock provider.",
            "feasibility": {"score": 7, "reasons": ["The scope is concrete enough to phase.", "Dates and tasks can be tracked in All-In-One."]},
            "complexity": {"level": "Medium", "reasons": ["Several workstreams, one delivery owner."]},
            "recommended_stack": ["Next.js", "FastAPI", "PostgreSQL"],
            "phases": [{"name": "Foundation", "goals": ["Ship the core loop"], "tasks": ["Confirm scope", "Track the first tasks"]}],
            "risks": [{"risk": "Scope grows before the first delivery", "likelihood": "Medium", "mitigation": "Keep Phase 1 limited to the acceptance list."}],
            "improvements": ["Write the next three tasks before adding a new module."],
            "monetization": ["Package the delivery as a fixed freelance milestone."],
            "cost_reduction": ["Use the mock provider until a Caimex budget is set."],
        }
        return json.dumps(payload)
    if "overdue" in question.lower():
        lines = []
        for line in blob.splitlines():
            if line.startswith("TASK ") and "overdue=yes" in line:
                parts = dict(part.split("=", 1) for part in line[5:].split(" | ") if "=" in part)
                title = parts.get("title", "Task")
                task_id = parts.get("id", "")
                lines.append(f"- {title} [task:{task_id}]")
        if not lines:
            return "No overdue tasks are in the current context."
        return "These tasks are overdue:\n" + "\n".join(lines)
    projects = [line for line in blob.splitlines() if line.startswith("PROJECT ")]
    if projects:
        noun = "project" if len(projects) == 1 else "projects"
        return f"I can see {len(projects)} {noun} in your current context. Ask about overdue tasks, deadlines, or a specific project."
    return "I don't have matching projects or tasks in the current context yet."


class FallbackProvider:
    def __init__(self, primary, fallback):
        self.primary = primary
        self.fallback = fallback
        self.name = getattr(primary, "name", "primary")

    def chat(self, *args, **kwargs) -> ChatResult:
        try:
            return self.primary.chat(*args, **kwargs)
        except ProviderError as exc:
            if exc.retryable and self.fallback is not None:
                log.info("ai primary failed, trying fallback")
                return self.fallback.chat(*args, **kwargs)
            raise

    def stream(self, *args, **kwargs) -> Iterator[StreamChunk]:
        try:
            yield from self.primary.stream(*args, **kwargs)
        except ProviderError as exc:
            if exc.retryable and self.fallback is not None:
                log.info("ai primary stream failed, trying fallback")
                yield from self.fallback.stream(*args, **kwargs)
                return
            raise

    def list_models(self) -> list[dict]:
        return self.primary.list_models()


def build_provider(settings: Settings | None = None, **kwargs):
    settings = settings or get_settings()
    primary = _one(settings.ai_provider, settings, **kwargs)
    fallback_name = (settings.ai_fallback_provider or "").strip()
    if fallback_name and fallback_name != settings.ai_provider:
        try:
            fallback = _one(fallback_name, settings, **kwargs)
        except ProviderError:
            fallback = None
        if fallback is not None:
            return FallbackProvider(primary, fallback)
    return primary


def _one(name: str, settings: Settings, **kwargs):
    if name == "mock":
        return MockProvider()
    if name == "caimex":
        if not settings.caimex_api_key:
            raise ProviderError(
                "AI is not configured on the server.",
                code="ai_not_configured",
            )
        return CaimexProvider(settings, **kwargs)
    if name == "openai_compatible":
        if not settings.openai_compatible_api_key or not settings.openai_compatible_base_url:
            raise ProviderError(
                "The OpenAI-compatible provider is not configured on the server.",
                code="ai_not_configured",
            )
        return OpenAICompatibleProvider(
            base_url=settings.openai_compatible_base_url,
            api_key=settings.openai_compatible_api_key,
            default_model=settings.openai_compatible_model or "gpt-4o-mini",
            **kwargs,
        )
    raise ProviderError(f"Unknown AI provider '{name}'.", code="ai_not_configured")


def provider_status(settings: Settings | None = None) -> dict:
    settings = settings or get_settings()
    name = settings.ai_provider
    if name == "mock":
        configured = True
        model = "mock"
    elif name == "caimex":
        configured = bool(settings.caimex_api_key)
        model = settings.caimex_model or "caimex/auto"
    elif name == "openai_compatible":
        configured = bool(settings.openai_compatible_api_key and settings.openai_compatible_base_url)
        model = settings.openai_compatible_model
    else:
        configured = False
        model = ""
    return {"provider": name, "configured": configured, "model": model}
