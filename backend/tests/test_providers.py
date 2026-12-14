import logging

import httpx

from app.ai.providers import CaimexProvider, ProviderError
from app.config import Settings


def _settings():
    return Settings(
        caimex_api_key="sk-or-test-secret",
        caimex_base_url="https://api.caimex.ai/v1",
        caimex_model="caimex/auto",
    )


def test_caimex_chat_uses_documented_endpoint_cost_header_and_retries():
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        assert request.headers["Authorization"] == "Bearer sk-or-test-secret"
        assert request.url.path == "/v1/chat/completions"
        assert "Idempotency-Key" in request.headers
        if calls["n"] == 1:
            return httpx.Response(503, json={"error": {"message": "unavailable"}})
        return httpx.Response(
            200,
            headers={"x-caimex-cost-usd": "0.0125"},
            json={"model": "caimex/auto", "choices": [{"message": {"content": "hello"}}], "usage": {"prompt_tokens": 4, "completion_tokens": 1}},
        )

    provider = CaimexProvider(_settings(), transport=httpx.MockTransport(handler), sleep=lambda _seconds: None)
    result = provider.chat([{"role": "user", "content": "Hi"}])
    assert calls["n"] == 2
    assert result.content == "hello"
    assert result.cost_usd is not None and str(result.cost_usd) == "0.0125"
    provider.close()


def test_caimex_does_not_retry_auth_failures_or_log_the_key(caplog):
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(401, json={"error": {"message": "Invalid or inactive API key sk-or-test-secret"}})

    provider = CaimexProvider(_settings(), transport=httpx.MockTransport(handler), sleep=lambda _seconds: None)
    caplog.set_level(logging.DEBUG)
    try:
        provider.chat([{"role": "user", "content": "Hi"}])
        assert False, "expected an error"
    except ProviderError as exc:
        assert exc.status == 401
        assert "sk-or-test-secret" not in str(exc)
    assert calls["n"] == 1
    assert "sk-or-test-secret" not in caplog.text
    provider.close()


def test_caimex_stream_reads_usage_cost():
    body = "\n".join(
        [
            'data: {"model":"caimex/auto","choices":[{"delta":{"content":"Hello"}}]}',
            "",
            'data: {"choices":[{"delta":{}}],"usage":{"prompt_tokens":2,"completion_tokens":1,"cost":0.004}}',
            "",
            "data: [DONE]",
            "",
        ]
    )

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=body, headers={"content-type": "text/event-stream"})

    provider = CaimexProvider(_settings(), transport=httpx.MockTransport(handler), sleep=lambda _seconds: None)
    chunks = list(provider.stream([{"role": "user", "content": "Hi"}]))
    assert "".join(chunk.delta for chunk in chunks) == "Hello"
    assert any(chunk.cost_usd is not None and str(chunk.cost_usd) == "0.004" for chunk in chunks)
    provider.close()
