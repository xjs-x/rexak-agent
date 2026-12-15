"""Configuration used only by the standalone TSecBench container."""

from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

from agent_workbench.config.catalog import default_provider_profiles
from agent_workbench.config.model_settings import ModelPreferences, StoredProvider
from agent_workbench.contracts.models import CatalogModel

# TSecBench v2 preparation page, checked 2026-12-08. Keep the upstream fixed
# for the lifetime of a container. Unsupported providers require a new review.
CHAT_HOSTS = frozenset(
    {
        "api.deepseek.com",
        "ark.cn-beijing.volces.com",
        "open.bigmodel.cn",
        "api.moonshot.cn",
        "api.siliconflow.cn",
        "spark-api-open.xf-yun.com",
        "api.minimaxi.com",
        "api.stepfun.com",
        "api.lingyiwanwu.com",
        "api.baichuan-ai.com",
        "api.kimi.com",
        "token.sensenova.cn",
        "modelservice.jdcloud.com",
        "console.cloudrouter.com.cn",
        "api.xiaomimimo.com",
        "token-plan-cn.xiaomimimo.com",
        "api.minimax.cn",
        "api-maas.teleai.com.cn",
        "maas.qianwenaiapi.com",
        "token-plan.maas.qianwenaiapi.com",
    }
)
LOCAL_MODEL_URL = "http://127.0.0.1:8788/v1"


def gateway_url(value: str) -> str:
    """Accept an official HTTPS base or its platform HTTP equivalent."""
    parsed = urlsplit(value)
    host = parsed.hostname or ""
    original = host.removesuffix(".tsecbench.gw")
    gateway = host.endswith(".tsecbench.gw")
    if (
        original not in CHAT_HOSTS
        or parsed.scheme != ("http" if gateway else "https")
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or parsed.port is not None
        or any(char.isspace() for char in value)
        or any(char in value for char in "%\\")
        or parsed.path.rstrip("/") not in {"/v1", "/api/paas/v4", "/api/v3", "/compatible-mode/v1"}
    ):
        raise ValueError(
            "Model base URL is outside the reviewed TSecBench v2 Chat Completions whitelist"
        )
    if original.endswith("qianwenaiapi.com") and parsed.path.rstrip("/") != "/compatible-mode/v1":
        raise ValueError("Qianwen requires /compatible-mode/v1")
    return urlunsplit(("http", original + ".tsecbench.gw", parsed.path.rstrip("/"), "", ""))


@dataclass(frozen=True)
class HostedModel:
    provider: str
    adapter: str
    model: str
    upstream: str
    entry: CatalogModel

    def preferences(self) -> ModelPreferences:
        provider = StoredProvider(
            provider_id=self.provider,
            display_name=self.provider,
            adapter=self.adapter,  # type: ignore[arg-type]
            credential_slot=self.provider,
            base_url=LOCAL_MODEL_URL,
            models=[self.entry],
        )
        return ModelPreferences(
            default_provider=self.provider,
            default_model=self.model,
            providers={self.provider: provider},
        )


def model_from_environment() -> HostedModel:
    provider = os.environ.get("TSECBENCH_MODEL_PROVIDER", "xiaomi")
    adapter = os.environ.get(
        "TSECBENCH_MODEL_ADAPTER", provider if provider in {"xiaomi", "bailian"} else "generic"
    )
    if adapter not in {"xiaomi", "bailian", "generic"}:
        raise ValueError("Unsupported model adapter")
    model = os.environ.get("TSECBENCH_MODEL", "mimo-v2.6-pro")
    upstream = gateway_url(
        os.environ.get("TSECBENCH_MODEL_BASE_URL", "https://api.xiaomimimo.com/v1")
    )
    profile = default_provider_profiles().get((adapter, model))
    if profile is not None:
        entry = CatalogModel(
            model_id=model,
            context_window=profile.context_limit,
            max_input_tokens=profile.max_input_tokens,
            max_output_tokens=profile.max_output_tokens,
            request_output_limit=profile.effective_output_limit,
            specification_source="built_in",
        )
    else:
        # A different model must carry explicit limits, instead of inheriting MiMo's.
        entry = CatalogModel(
            model_id=model,
            context_window=int(os.environ["TSECBENCH_MODEL_CONTEXT_WINDOW"]),
            request_output_limit=int(os.environ["TSECBENCH_MODEL_OUTPUT_LIMIT"]),
            specification_source="user",
        )
    result = HostedModel(provider, adapter, model, upstream, entry)
    result.preferences()  # Validate provider/model identifiers before any services start.
    return result
