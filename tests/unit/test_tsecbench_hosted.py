"""Regression coverage for the isolated hosted configuration and streaming proxy."""

import gzip
import io
import json
import os
from types import SimpleNamespace

import httpx
import pytest
from deploy.tsecbench import export_image
from deploy.tsecbench.configuration import gateway_url, model_from_environment
from deploy.tsecbench.gateway import create_app


def test_default_model_preserves_existing_xiaomi_profile(monkeypatch):
    for key in tuple(os.environ):
        if key.startswith("TSECBENCH_MODEL"):
            monkeypatch.delenv(key)
    model = model_from_environment()
    assert model.provider == "xiaomi"
    assert model.model == "mimo-v2.6-pro"
    assert model.upstream == "http://api.xiaomimimo.com.tsecbench.gw/v1"
    assert model.entry.context_window == 1_048_576
    assert model.entry.request_output_limit == 131_072
    providers = model.preferences().providers
    assert providers is not None
    assert providers["xiaomi"].base_url == "http://127.0.0.1:8788/v1"


@pytest.mark.parametrize(
    "value",
    [
        "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "https://workspace.cn-beijing.maas.aliyuncs.com/compatible-mode/v1",
        "https://api.xiaomimimo.com.evil.test/v1",
        "http://api.xiaomimimo.com/v1",
        "https://user:secret@api.xiaomimimo.com/v1",
        "https://api.xiaomimimo.com/v1?token=secret",
        "http://127.0.0.1/v1",
        "https://api.xiaomimimo.com/v1/../admin",
        "https://api.xiaomimimo.com:443/v1",
    ],
)
def test_gateway_rejects_unsupported_destinations(value):
    with pytest.raises(ValueError):
        gateway_url(value)


def test_gateway_url_is_idempotent():
    url = "https://token-plan-cn.xiaomimimo.com/v1"
    converted = gateway_url(url)
    assert gateway_url(converted) == converted


def test_other_models_require_explicit_limits(monkeypatch):
    monkeypatch.setenv("TSECBENCH_MODEL", "another-model")
    monkeypatch.delenv("TSECBENCH_MODEL_CONTEXT_WINDOW", raising=False)
    with pytest.raises(KeyError):
        model_from_environment()
    monkeypatch.setenv("TSECBENCH_MODEL_CONTEXT_WINDOW", "64000")
    monkeypatch.setenv("TSECBENCH_MODEL_OUTPUT_LIMIT", "8000")
    assert model_from_environment().entry.request_output_limit == 8000


class Chunks(httpx.AsyncByteStream):
    def __init__(self, chunks):
        self.chunks = chunks
        self.closed = False

    async def __aiter__(self):
        for chunk in self.chunks:
            yield chunk

    async def aclose(self):
        self.closed = True


@pytest.mark.parametrize(
    "status,content_type,chunks",
    [
        (200, "text/event-stream", [b'data: {"choices":[]}\n\n', b"data: [DONE]\n\n"]),
        (429, "application/json", [b'{"error":{"message":"rate limited"}}']),
    ],
)
async def test_proxy_preserves_payload_status_stream_and_retry_header(status, content_type, chunks):
    calls = []
    stream = Chunks(chunks)

    async def upstream(request):
        calls.append((str(request.url), request.headers["authorization"], await request.aread()))
        return httpx.Response(
            status, headers={"content-type": content_type, "retry-after": "7"}, stream=stream
        )

    app = create_app("https://api.xiaomimimo.com/v1", transport=httpx.MockTransport(upstream))
    payload = json.dumps({"model": "mimo-v2.6-pro", "messages": [], "stream": True}).encode()
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://local") as client,
    ):
        response = await client.post(
            "/v1/chat/completions",
            content=payload,
            headers={"authorization": "Bearer synthetic-key", "content-type": "application/json"},
        )
        assert response.status_code == status
        assert response.content == b"".join(chunks)
        assert response.headers["retry-after"] == "7"
        assert (await client.get("/v1/models")).status_code == 404
        assert (await client.post("/v1/chat/completions?url=http://evil.test")).status_code == 400
    assert calls == [
        (
            "http://api.xiaomimimo.com.tsecbench.gw/v1/chat/completions",
            "Bearer synthetic-key",
            payload,
        )
    ]
    assert stream.closed


@pytest.mark.parametrize("exception,status", [(httpx.ConnectError, 502), (httpx.ReadTimeout, 504)])
async def test_proxy_reports_transport_failure_without_exception_secrets(exception, status):
    async def upstream(_request):
        raise exception("secret must not appear")

    app = create_app("https://api.xiaomimimo.com/v1", transport=httpx.MockTransport(upstream))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://local") as client,
    ):
        response = await client.post(
            "/v1/chat/completions", content=b"{}", headers={"authorization": "Bearer synthetic"}
        )
        assert response.status_code == status
        assert "secret must not appear" not in response.text


async def test_proxy_decodes_compressed_upstream_without_stale_encoding_header():
    payload = b'{"choices":[{"message":{"content":"synthetic"}}]}'

    async def upstream(_request):
        return httpx.Response(
            200,
            headers={"content-type": "application/json", "content-encoding": "gzip"},
            stream=Chunks([gzip.compress(payload)]),
        )

    app = create_app("https://api.xiaomimimo.com/v1", transport=httpx.MockTransport(upstream))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://local") as client,
    ):
        response = await client.post(
            "/v1/chat/completions", content=b"{}", headers={"authorization": "Bearer synthetic"}
        )
        assert response.content == payload
        assert "content-encoding" not in response.headers


@pytest.mark.parametrize("exit_code", [0, 1])
def test_image_export_preserves_binary_bytes_and_cleans_failed_export(
    tmp_path, monkeypatch, exit_code
):
    payload = bytes(range(256)) * 100
    process = SimpleNamespace(
        stdout=io.BytesIO(payload), wait=lambda: exit_code, poll=lambda: exit_code
    )
    monkeypatch.setattr(export_image.subprocess, "Popen", lambda *_args, **_kwargs: process)
    output = tmp_path / "agent.tar.gz"
    if exit_code:
        with pytest.raises(RuntimeError):
            export_image.export_image("synthetic:latest", output)
        assert not output.exists()
    else:
        result = export_image.export_image("synthetic:latest", output)
        assert gzip.decompress(output.read_bytes()) == payload
        assert result["bytes"] == output.stat().st_size
        with pytest.raises(FileExistsError):
            export_image.export_image("synthetic:latest", output)
    assert not output.with_name(output.name + ".partial").exists()
