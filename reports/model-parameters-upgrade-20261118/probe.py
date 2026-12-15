"""Read-only Bailian compatibility probe for an in-memory warehouse catalog."""

import asyncio
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from langchain.agents import create_agent
from langchain_core.tools import tool

from agent_workbench.config.model_settings import (
    model_secret_path,
    preferences_path,
    read_preferences,
)
from agent_workbench.config.settings import get_settings
from agent_workbench.models.provider import (
    ModelBinding,
    build_chat_model,
    resolve_provider_profile,
)

MODEL = "deepseek-v4.1-flash-1017"


@tool
def lookup_shelf(shelf: str) -> str:
    """Return the label of a shelf in the synthetic warehouse catalog."""
    return {"ORCHID": "MAPLE-6042"}.get(shelf.upper(), "unknown")


async def run_mode(profile, idle_timeout, thinking):
    endpoint = urlsplit(profile.base_url)
    receipts = []
    limit = 8192 if thinking else 1024
    result = {"requested_thinking": thinking, "requests": receipts}
    model = build_chat_model(
        ModelBinding(
            profile.model_copy(update={"model_name": MODEL, "request_output_limit": limit}),
            request_timeout_seconds=idle_timeout,
            extra={"extra_body": {"enable_thinking": thinking}},
        ),
        streaming=True,
    )

    async def request_hook(request):
        if (
            request.url.scheme != "https" or request.url.host != endpoint.hostname
            or request.url.port not in (None, 443)
            or request.url.path != endpoint.path + "/chat/completions"
            or request.method != "POST"
        ):
            raise RuntimeError("Unexpected model request destination")
        body = json.loads(request.content)
        receipts.append({
            "model": body.get("model"), "enable_thinking": body.get("enable_thinking"),
            "max_completion_tokens": body.get("max_completion_tokens"),
            "max_tokens": body.get("max_tokens"), "tools": [
                entry["function"]["name"] for entry in body.get("tools", [])
            ],
        })

    async def response_hook(response):
        receipts[-1]["status"] = response.status_code

    client = model.root_async_client._client
    client.event_hooks["request"].append(request_hook)
    client.event_hooks["response"].append(response_hook)
    try:
        agent = create_agent(model, tools=[lookup_shelf])
        outcome = await agent.ainvoke({"messages": [{
            "role": "user", "content": "Use lookup_shelf to find the label for ORCHID. Reply with the label only.",
        }]})
        messages = outcome["messages"]
        result.update(
            tool_selected=any(call["name"] == "lookup_shelf" for message in messages
                              for call in getattr(message, "tool_calls", ())),
            label_verified=str(messages[-1].content).strip().endswith("MAPLE-6042"),
            model_turns=[{
                "finish_reason": message.response_metadata.get("finish_reason"),
                "usage": message.usage_metadata,
                "reasoning_field_present": bool(message.additional_kwargs.get("reasoning_content")),
            } for message in messages if hasattr(message, "usage_metadata")],
        )
    except Exception as exc:
        result.update(error_type=type(exc).__name__, error_status=getattr(exc, "status_code", None))
    finally:
        await client.aclose()
    return result


async def main():
    settings = get_settings()
    existing = resolve_provider_profile("bailian", "deepseek-v4.1-flash", settings)
    endpoint = urlsplit(existing.base_url)
    allowed = {"dashscope.aliyuncs.com", "dashscope-intl.aliyuncs.com", "dashscope-us.aliyuncs.com"}
    workspace = re.fullmatch(r"ws-[a-z0-9]+\.[a-z0-9-]+\.maas\.aliyuncs\.com", endpoint.hostname or "")
    if endpoint.scheme != "https" or endpoint.port not in (None, 443) or (
        endpoint.hostname not in allowed and not workspace
    ):
        raise RuntimeError("Existing endpoint does not match the Bailian allowlist")
    prefs = read_preferences(settings)
    result = {
        "preferences_file_exists": preferences_path(settings).is_file(),
        "saved_default_provider": prefs.default_provider,
        "saved_default_model": prefs.default_model,
        "separate_model_secret_file_exists": model_secret_path(settings).is_file(),
        "model": MODEL,
        "modes": [await run_mode(existing, settings.model_request_timeout_seconds, thinking)
                  for thinking in (True, False)],
    }
    Path(__file__).with_name("probe.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
