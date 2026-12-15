"""Stream Chat Completions through the platform gateway without changing payloads."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

import httpx
from deploy.tsecbench.configuration import gateway_url
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse

RESPONSE_HEADERS = {"content-type", "retry-after", "x-request-id", "request-id", "cache-control"}


def create_app(upstream: str, *, transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    target = gateway_url(upstream) + "/chat/completions"

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with httpx.AsyncClient(
            transport=transport,
            trust_env=False,
            follow_redirects=False,
            timeout=httpx.Timeout(1800, connect=15),
        ) as client:
            app.state.client = client
            yield

    app = FastAPI(lifespan=lifespan)

    @app.get("/health")
    async def health():
        return {"service": "rexak-tsecbench-model-gateway"}

    @app.post("/v1/chat/completions")
    async def completions(request: Request):
        if request.url.query:
            return JSONResponse({"error": "Query parameters are unsupported"}, status_code=400)
        headers = {
            key: value
            for key, value in request.headers.items()
            if key.lower() in {"authorization", "content-type", "accept"}
        }
        if "authorization" not in headers:
            return JSONResponse({"error": "Authorization required"}, status_code=401)
        client: httpx.AsyncClient = app.state.client
        try:
            outgoing = client.build_request(
                "POST", target, headers=headers, content=request.stream()
            )
            response = await client.send(outgoing, stream=True)
        except httpx.TimeoutException:
            return JSONResponse({"error": "Platform model gateway timeout"}, status_code=504)
        except httpx.TransportError:
            return JSONResponse({"error": "Platform model gateway unavailable"}, status_code=502)

        async def body():
            try:
                async for chunk in response.aiter_bytes():
                    yield chunk
            finally:
                await response.aclose()

        return StreamingResponse(
            body(),
            status_code=response.status_code,
            headers={
                key: value
                for key, value in response.headers.items()
                if key.lower() in RESPONSE_HEADERS
            },
        )

    return app


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        create_app(os.environ["TSECBENCH_MODEL_UPSTREAM"]),
        host="127.0.0.1",
        port=8788,
        access_log=False,
    )
