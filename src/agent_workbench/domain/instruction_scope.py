"""把用户原文中的目标应用到任务；模型回复和工具内容不能调用此入口。"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Iterable
from urllib.parse import urlsplit
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agent_workbench.contracts.enums import CommandKind
from agent_workbench.contracts.events import EventType
from agent_workbench.contracts.identity import ScopeRule, ScopeSnapshot
from agent_workbench.domain.run_state import bump_control_version
from agent_workbench.domain.scope import (
    METADATA_HOSTS,
    ScopeViolation,
    parse_target,
    validate_scope,
)
from agent_workbench.observability.events import append_event
from agent_workbench.persistence.tables import CommandRow, RunRow, SessionRow

_TARGET = re.compile(
    r"https?://[^\s<>\"'`，。；）)]+"
    r"|(?P<wildcard>(?<![\w.@/\\-])\*\.(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}(?::[0-9]{1,5})?(?:/[^\s<>\"'`，。；）)]*)?)(?![\w:])"
    r"|(?P<bare>(?<![\w.@/\\-])(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    r"[a-z]{2,63}:[0-9]{1,5}(?:/[^\s<>\"'`，。；）)]*)?)(?![\w:])"
    r"|(?P<bare_domain>(?<![\w.@/\\-])(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    r"[a-z]{2,63}(?:/[^\s<>\"'`，。；）)]*)?)(?![\w.:@])"
    r"|(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])", re.I
)
_EXCLUSION = re.compile(
    r"不要|禁止|不允许|不可|不能|不得|切勿|严禁|勿|排除|跳过|不测试|不访问|而不是|并非|不是"
    r"|例如|比如|示例|样例|例子|参考|参照|仿照|写法|附件|文件|源码|脚本",
    re.I,
)
_TARGET_CONTEXT = re.compile(r"目标|靶场|授权|测试|访问|连接|扫描", re.I)
_EXPLICIT_TARGET_LABEL = re.compile(r"目标|靶场|域名", re.I)
_NON_DOMAIN_TLDS = frozenset({
    "py", "js", "ts", "tsx", "jsx", "json", "md", "txt", "yaml", "yml", "log",
    "xml", "css", "scss", "sh", "bash", "ps1", "cmd", "bat", "exe", "dll", "php", "go",
    "bin", "tar", "gz", "png", "jpg", "jpeg", "gif", "svg", "pdf", "doc",
    "docx", "csv", "sql", "db", "env", "ini", "toml", "lock", "pyc", "cfg", "conf",
})


def instruction_targets(texts: Iterable[str]) -> list[tuple[str, bool]]:
    """提取用户指令中的目标主机及是否显式包含子域（仅 `*.domain` 开启子域）。"""
    targets: dict[str, bool] = {}
    for text in texts:
        for match in _TARGET.finditer(text):
            prefix = re.split(r"[\n，。；;]", text[: match.start()])[-1][-80:]
            if _EXCLUSION.search(prefix):
                continue
            raw = match.group().rstrip(".,;!?，。；！？”)}")
            include_subdomains = False
            has_target_context = bool(_TARGET_CONTEXT.search(prefix))
            explicit_label = bool(_EXPLICIT_TARGET_LABEL.search(prefix))
            if match.group("wildcard"):
                if not has_target_context:
                    continue
                raw = raw[2:]  # strip leading "*."
                include_subdomains = True
            elif match.group("bare") or match.group("bare_domain"):
                # Labelled targets and standalone host:port endpoints are user authority;
                # unlabelled references or file paths without target context are excluded.
                line = text.splitlines()[text[:match.start()].count("\n")].strip()
                standalone_bare = bool(match.group("bare")) and line.rstrip(".,;!?，。；！？”)}") == raw
                if not has_target_context and not standalone_bare:
                    continue
            try:
                target = parse_target(raw)
                if match.group("bare"):
                    if not 1 <= int(urlsplit(f"http://{raw}").port or 0) <= 65535:
                        continue
                elif match.group("bare_domain"):
                    tld = target.host.rsplit(".", 1)[-1].lower()
                    if not explicit_label and tld in _NON_DOMAIN_TLDS:
                        continue
                elif "://" not in raw and not include_subdomains:
                    ipaddress.ip_address(target.host)
                host = target.host.encode("idna").decode("ascii")
                if host in METADATA_HOSTS or any(c in host for c in "*?[/\\"):
                    continue
                if include_subdomains and host.count(".") == 0:
                    continue
            except (ValueError, UnicodeError, ScopeViolation):
                continue
            targets[host] = targets.get(host, False) or include_subdomains
    return list(targets.items())


def instruction_hosts(texts: Iterable[str]) -> list[str]:
    return [host for host, _sub in instruction_targets(texts)]


def scope_from_instructions(scope: ScopeSnapshot, texts: Iterable[str]) -> ScopeSnapshot:
    if scope.mode != "instruction":
        return scope
    rules = list(scope.rules)
    for host, include_subdomains in instruction_targets(texts):
        if host in scope.denied_metadata_hosts:
            continue
        existing_index = next(
            (
                idx
                for idx, rule in enumerate(rules)
                if rule.host == host and rule.scheme == "any" and rule.port is None
            ),
            None,
        )
        if existing_index is not None:
            if include_subdomains and not rules[existing_index].include_subdomains:
                rules[existing_index] = rules[existing_index].model_copy(
                    update={"include_subdomains": True}
                )
            continue
        rules.append(
            ScopeRule(
                scheme="any",
                host=host,
                include_subdomains=include_subdomains,
                notes="来自用户目标指令；允许该主机的协议与端口探索",
            )
        )
    updated = scope.model_copy(update={"rules": rules})
    validate_scope(updated)
    return updated


async def sync_instruction_scope(
    db: AsyncSession,
    *,
    session_id: UUID,
    run_id: UUID,
    content: str | None = None,
    control_changed: bool = False,
) -> ScopeSnapshot:
    task = (
        await db.execute(select(SessionRow).where(SessionRow.id == session_id).with_for_update())
    ).scalar_one()
    old = ScopeSnapshot.model_validate(task.scope_snapshot or {})
    if "mode" in (task.scope_snapshot or {}) and old.mode == "scoped":
        # 旧前端传 scope={}，曾被新版契约默认值存成 scoped，并非用户选择严格模式。
        origin = (
            await db.execute(
                select(RunRow)
                .where(RunRow.session_id == session_id)
                .order_by(RunRow.created_at)
                .limit(1)
            )
        ).scalar_one_or_none()
        config = origin.config_snapshot if origin is not None else {}
        explicit_update = (
            await db.execute(
                select(CommandRow.id)
                .where(
                    CommandRow.session_id == session_id,
                    CommandRow.kind == str(CommandKind.SCOPE_CHANGE),
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if (
            old.rules
            or config.get("scope_mode_explicit")
            or explicit_update is not None
            or not (
                config.get("created_from_session_create") or config.get("created_from") == "message"
            )
        ):
            return old
    # 兼容既有任务：只从用户目标和 message 指令恢复，绝不扫描 events / 工具工件。
    scope = old.model_copy(update={"mode": "instruction"})
    if content is not None:
        texts = [content]
    else:
        texts = list(
            (
                await db.execute(select(RunRow.objective).where(RunRow.session_id == session_id))
            ).scalars()
        )
        commands = (
            await db.execute(
                select(CommandRow).where(
                    CommandRow.session_id == session_id,
                    CommandRow.kind.in_([str(CommandKind.MESSAGE), str(CommandKind.RESUME)]),
                )
            )
        ).scalars()
        texts.extend(
            command.content
            if command.kind == str(CommandKind.MESSAGE)
            else str(command.payload.get("content") or "")
            for command in commands
        )
    updated = scope_from_instructions(scope, texts)
    if updated == old:
        return old
    updated = updated.model_copy(update={"revision": old.revision + 1})
    task.scope_snapshot = updated.model_dump(mode="json")
    task.revision = int(task.revision) + 1
    if control_changed:
        run = await db.get(RunRow, run_id)
        if run is None:
            raise RuntimeError("应用用户目标时运行记录不存在")
        version = int(run.control_version)
    else:
        version = await bump_control_version(db, run_id=run_id)
    await append_event(
        db,
        session_id=session_id,
        run_id=run_id,
        event_type=EventType.RUN_STATUS,
        payload={
            "event": "instruction_targets_applied",
            "mode": "instruction",
            "scope_revision": updated.revision,
            "control_version": version,
            "hosts": [rule.host for rule in updated.rules],
            "note": "用户指令中的目标已自动应用，无需手动设置 scope。",
        },
    )
    await db.flush()
    return updated
