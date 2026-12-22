import hmac
import os
from contextlib import asynccontextmanager
from typing import AsyncIterator

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse

ANTHROPIC_API_URL = "https://api.anthropic.com"
GATEWAY_HEADER = "x-gateway-token"
HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
}
ALLOWED_ENDPOINTS = {
    "/v1/messages": {"POST"},
    "/v1/messages/count_tokens": {"POST"},
    "/v1/models": {"GET"},
}


def create_app(
    gateway_token: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        token = gateway_token or os.getenv("GATEWAY_TOKEN")
        if not token or not token.strip():
            raise RuntimeError("GATEWAY_TOKEN must be configured before starting the gateway.")

        app.state.gateway_token = token.strip()
        app.state.http_client = httpx.AsyncClient(
            transport=transport,
            timeout=httpx.Timeout(connect=20, read=None, write=60, pool=20),
        )
        try:
            yield
        finally:
            await app.state.http_client.aclose()

    app = FastAPI(title="Claude Code Gateway", lifespan=lifespan)

    @app.get("/healthz")
    async def healthcheck() -> dict[str, str]:
        return {"status": "ok"}

    @app.api_route("/v1/{api_path:path}", methods=["GET", "POST"])
    async def proxy(api_path: str, request: Request) -> StreamingResponse:
        supplied_token = request.headers.get(GATEWAY_HEADER, "")
        if not hmac.compare_digest(
            supplied_token.encode("utf-8"),
            request.app.state.gateway_token.encode("utf-8"),
        ):
            raise HTTPException(status_code=401, detail="Invalid gateway token.")

        path = f"/v1/{api_path}"
        allowed_methods = ALLOWED_ENDPOINTS.get(path)
        if allowed_methods is None:
            raise HTTPException(status_code=404, detail="Endpoint is not available through this gateway.")
        if request.method not in allowed_methods:
            raise HTTPException(status_code=405, detail="Method is not allowed for this endpoint.")

        connection_headers = {
            value.strip().lower()
            for value in request.headers.get("connection", "").split(",")
            if value.strip()
        }
        excluded_headers = HOP_BY_HOP_HEADERS | connection_headers | {
            "host",
            "content-length",
            GATEWAY_HEADER,
        }
        upstream_headers = {
            name: value
            for name, value in request.headers.items()
            if name.lower() not in excluded_headers
        }

        client: httpx.AsyncClient = request.app.state.http_client
        try:
            upstream_request = client.build_request(
                request.method,
                f"{ANTHROPIC_API_URL}{path}",
                params=request.query_params,
                headers=upstream_headers,
                content=request.stream() if request.method == "POST" else None,
            )
            upstream_response = await client.send(upstream_request, stream=True)
        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=502,
                detail="Could not connect to the Anthropic API.",
            ) from exc

        response_headers = {
            name: value
            for name, value in upstream_response.headers.items()
            if name.lower() not in HOP_BY_HOP_HEADERS
        }

        async def response_body() -> AsyncIterator[bytes]:
            try:
                async for chunk in upstream_response.aiter_raw():
                    yield chunk
            finally:
                await upstream_response.aclose()

        return StreamingResponse(
            response_body(),
            status_code=upstream_response.status_code,
            headers=response_headers,
        )

    return app


app = create_app()
