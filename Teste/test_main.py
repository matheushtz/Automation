from typing import AsyncIterator

import httpx
from fastapi.testclient import TestClient

from main import create_app

GATEWAY_TOKEN = "local-test-token"


class EventStream(httpx.AsyncByteStream):
    async def __aiter__(self) -> AsyncIterator[bytes]:
        yield b'data: {"type":"message_stop"}\n\n'

    async def aclose(self) -> None:
        pass


def test_healthcheck_is_available() -> None:
    with TestClient(create_app(gateway_token=GATEWAY_TOKEN)) as client:
        response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_proxy_forwards_auth_stream_and_removes_gateway_token() -> None:
    async def upstream(request: httpx.Request) -> httpx.Response:
        body = await request.aread()
        assert request.url == "https://api.anthropic.com/v1/messages?beta=true"
        assert request.headers["authorization"] == "Bearer claude-session-token"
        assert request.headers["anthropic-version"] == "2023-06-01"
        assert request.headers.get("x-gateway-token") is None
        assert body == b'{"model":"test-model"}'
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            stream=EventStream(),
        )

    transport = httpx.MockTransport(upstream)
    app = create_app(gateway_token=GATEWAY_TOKEN, transport=transport)

    with TestClient(app) as client:
        response = client.post(
            "/v1/messages?beta=true",
            content=b'{"model":"test-model"}',
            headers={
                "authorization": "Bearer claude-session-token",
                "anthropic-version": "2023-06-01",
                "x-gateway-token": GATEWAY_TOKEN,
                "content-type": "application/json",
            },
        )

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/event-stream"
    assert response.text == 'data: {"type":"message_stop"}\n\n'


def test_proxy_rejects_missing_or_invalid_gateway_token() -> None:
    with TestClient(create_app(gateway_token=GATEWAY_TOKEN)) as client:
        missing = client.post("/v1/messages", json={})
        invalid = client.post(
            "/v1/messages",
            json={},
            headers={"x-gateway-token": "wrong-token"},
        )

    assert missing.status_code == 401
    assert invalid.status_code == 401


def test_proxy_does_not_forward_unapproved_paths() -> None:
    with TestClient(create_app(gateway_token=GATEWAY_TOKEN)) as client:
        response = client.post(
            "/v1/unknown",
            json={},
            headers={"x-gateway-token": GATEWAY_TOKEN},
        )

    assert response.status_code == 404


def test_proxy_reports_upstream_connection_failure() -> None:
    async def upstream(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("unavailable")

    app = create_app(
        gateway_token=GATEWAY_TOKEN,
        transport=httpx.MockTransport(upstream),
    )

    with TestClient(app) as client:
        response = client.post(
            "/v1/messages",
            json={},
            headers={"x-gateway-token": GATEWAY_TOKEN},
        )

    assert response.status_code == 502
