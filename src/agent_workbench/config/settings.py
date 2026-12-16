"""控制端进程设置。

全部字段可通过 `WORKBENCH_` 前缀的环境变量覆盖。
本模块只读取环境与版本化默认值；数据库层用户设置由上层合并覆盖。
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


def settings_for_run(settings: Settings, snapshot: dict) -> Settings:
    """实验呈现模式只取新建 Run 的快照；不将环境开关热应用到旧 Run。"""
    mode = snapshot.get("decision_memory_mode", "current")
    if mode not in {"current", "blackboard_v1"}:
        raise ValueError("Run 的 decision_memory_mode 无效")
    assistance = snapshot.get("history_assistance_mode", "off")
    if assistance == "passive":
        assistance = "memory"  # historical snapshot: retain memory, retire detector
    if assistance not in {"off", "memory"}:
        raise ValueError("Run 的 history_assistance_mode 无效")
    updates: dict[str, object] = {
        "decision_memory_mode": mode,
        "history_assistance_mode": assistance,
        "task_planning_enabled": bool(snapshot.get("task_planning_enabled", True)),
        "graph_per_round_sync": bool(snapshot.get("graph_per_round_sync", True)),
    }
    if "task_planning_enabled" in snapshot and not isinstance(snapshot["task_planning_enabled"], bool):
        raise ValueError("Run 的 task_planning_enabled 无效")
    if "graph_per_round_sync" in snapshot and not isinstance(snapshot["graph_per_round_sync"], bool):
        raise ValueError("Run 的 graph_per_round_sync 无效")
    if assistance != "off":
        updates["decision_memory_mode"] = "current"
    if settings.history_assistance_force_off:
        # 运维回退可覆盖已固定的 Run；不改 checkpoint、证据或原请求身份。
        updates.update(history_assistance_mode="off", decision_memory_mode="current")
    return settings.model_copy(update=updates)


class Settings(BaseSettings):
    """控制端设置。Runner 与 API 共用同一份设置。"""

    model_config = SettingsConfigDict(
        env_prefix="WORKBENCH_",
        env_file=(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    attachment_max_bytes: int = Field(default=20 * 1024 * 1024, ge=1, le=100 * 1024 * 1024)
    attachment_max_per_message: int = Field(default=5, ge=1, le=20)
    attachment_max_per_session: int = Field(default=100, ge=1, le=1000)
    attachment_ttl_hours: int = Field(default=24, ge=1)
    attachment_parse_seconds: float = Field(default=15, ge=1, le=60)
    attachment_parse_memory_mb: int = Field(default=256, ge=128, le=1024)
    attachment_parse_chars: int = Field(default=2_000_000, ge=1000, le=8_000_000)
    attachment_max_pages: int = Field(default=200, ge=1, le=1000)
    attachment_read_chars: int = Field(default=12000, ge=256, le=32000)
    binary_attachment_max_bytes: int = Field(default=64 * 1024 * 1024, ge=1, le=128 * 1024 * 1024)
    binary_analysis_seconds: float = Field(default=30, ge=1, le=120)
    binary_analysis_memory_mb: int = Field(default=512, ge=128, le=2048)
    binary_analysis_output_bytes: int = Field(default=16 * 1024 * 1024, ge=16384, le=32 * 1024 * 1024)
    binary_analysis_concurrency: int = Field(default=2, ge=1, le=4)
    binary_analysis_max_strings: int = Field(default=100000, ge=100, le=300000)

    # Session 记忆开关用于公平对照；盲测默认不读取跨任务经验。
    session_graph_enabled: bool = True
    graph_attack_enabled: bool = True
    graph_sync_interval: int = Field(default=5, ge=1)
    #: 新 Run 默认不在每轮模型调用前自动执行图同步（按需通过 get_graph 读取）；历史 Run 快照缺省时保留兼容回退。
    graph_per_round_sync: bool = False
    #: 新 Run 默认不向模型注入 update_plan 计划协议；历史 Run 快照缺省时保留兼容回退。
    task_planning_enabled: bool = False
    #: 是否允许宿主为维护图状态强制一个"只允许图工具"的模型轮次。
    #: 默认关闭：图是工作资料，读取与更新由模型按需决定，不消耗独立决策轮次。
    graph_bounded_review: bool = False
    graph_inject_every_round: bool = False
    graph_context_chars: int = Field(default=24000, ge=1000)
    # 仅新 Run 快照采用；缺少快照的旧 Run 固定走 current。
    decision_memory_mode: Literal["current", "blackboard_v1"] = "current"
    # 新建 Run 固定保存；不改变工具集合或执行授权。旧研究开关只兼容旧 Run。
    history_assistance_mode: Literal["off", "memory"] = "off"
    history_assistance_force_off: bool = False
    history_assistance_memory_limit: int = Field(default=3, ge=1, le=8)
    history_assistance_input_bytes: int = Field(default=16 * 1024, ge=2048, le=128 * 1024)
    history_assistance_retrieval_seconds: float = Field(default=0.5, gt=0, le=5)
    blind_test: bool = True

    # Ultra 地址和凭据只由运维设置；模型不能指定。Standard 不连接 Worker。
    ultra_worker_url: str = "http://127.0.0.1:8795"
    ultra_worker_token: str = Field(default="", repr=False)
    ultra_request_seconds: float = Field(default=10, gt=0, le=60)
    ultra_worker_execution_enabled: bool = True
    # ---------- Work Item（共享任务市场的最小持久资源边界）----------
    #: Mission 内同时存在的执行尝试上限；认领/启动在同一行锁下核对，避免重复承诺。
    mission_work_item_slots: int = Field(default=2, ge=1, le=8)
    #: 单个 Work Item 可用的 Executor 操作次数上限（按真实执行操作计数）。
    #: Token 用量仍只能事后汇总；未上报即为 unknown，不冒充预算精确性。
    work_item_max_operations: int = Field(default=64, ge=1, le=512)
    #: 明确的启动失败最多重新安排几次；结果不明不自动重试。
    work_item_max_attempts: int = Field(default=2, ge=1, le=5)
    #: 认领租期；过期后其它 Worker 可认领，但旧尝试的 Operation 身份不变。
    work_item_claim_seconds: int = Field(default=900, ge=60, le=86400)
    #: Mission 级共享操作额度（真实可计数的 Executor 操作总次数）。
    #: None 表示未配置全局上限：此时只有每项执行限制与并发槽位，不虚构预算精确性。
    mission_operations_budget: int | None = Field(default=None, ge=1, le=100000)

    # ---------- 数据库 ----------
    database_url: str = "postgresql+psycopg://workbench:workbench@127.0.0.1:55432/workbench"
    checkpoint_schema: str = "agent_checkpoint"
    memory_schema: str = "agent_memory"
    app_schema: str = "app"
    db_pool_min: int = 4
    db_pool_max: int = 8
    db_connect_timeout_seconds: int = Field(default=10, gt=0)

    # ---------- 控制端服务 ----------
    api_host: str = "127.0.0.1"
    api_port: int = 8770
    session_secret: str = "change-me-local-session-secret"
    access_token: str = "change-me-local-access-token"
    allowed_origins: str = "http://127.0.0.1:5173,http://localhost:5173"
    owner_id: str = "local-owner"
    # 项目事实与 owner 级方法经验同时隔离；None 保留日常命名空间。
    memory_read_branch: str | None = None
    memory_write_branch: str | None = None
    experiment_trial_id: str | None = None
    experiment_group: str | None = None

    # ---------- 数据根目录 ----------
    data_root: Path = REPO_ROOT / "data"
    remote_data_root: str = "~/rexak-agent-data"
    skills_root: Path | None = None
    skill_catalog_tokens: int = Field(default=2000, ge=256, le=10000)
    skill_context_tokens: int = Field(default=12000, ge=512, le=100000)

    # ---------- 模型 ----------
    default_provider: str = "xiaomi"
    secret_store_path: Path = Path("~/.workbench/secrets.json")

    # ---------- 上下文与并发（可调资源初值）----------
    context_trigger_ratio: float = 0.7
    # 兼容旧配置文件；内置模型的请求预算以官方版本化档案为准，不再读取这两个旧字段。
    output_reserve_tokens: int | None = Field(default=None, exclude=True)
    #: 兼容旧环境变量；请求与恢复输出额度均以模型官方档案为准。
    recovery_output_limit_tokens: int | None = Field(default=None, gt=0)
    #: 单次逻辑模型决策允许的自动恢复次数（初次请求之外），不是任务尝试总数限制。
    max_response_recoveries: int = Field(default=2, ge=0, le=8)
    model_auto_reconnect: bool = True
    model_reconnect_initial_seconds: float = Field(default=2, gt=0, le=60)
    model_reconnect_max_seconds: float = Field(default=30, gt=0, le=300)
    tool_max_concurrent: int = 4
    origin_max_concurrent: int = 2
    browser_write_max_concurrent: int = 1

    # ---------- Executor ----------
    executor_id: str = "kali-01"
    executor_host: str = ""
    executor_port: int = 22
    executor_user: str = "kali"
    executor_ssh_key: Path = Path("~/.ssh/id_ed25519")
    executor_known_hosts: Path = Path("~/.ssh/known_hosts")
    executor_install_root: str = "~/rexak-agent-executor"
    executor_python: str = "python3"
    executor_pip_index_url: str = ""
    executor_remote_port: int = 8791
    executor_local_port: int = 0
    executor_token: str = "change-me-executor-token"
    executor_grace_seconds: int = 300

    # ---------- 任务生命周期 ----------
    tool_interactive_threshold_seconds: int = 20
    single_operation_timeout_seconds: int = 120
    #: 连续无有效流式分片的等待上限；思考分片也算有效活动。
    model_request_timeout_seconds: int = Field(default=300, gt=0)
    #: 单次模型调用的墙钟保护，不是任务总时长限制。
    model_request_max_seconds: int = Field(default=1800, gt=0)
    run_lease_seconds: int = 60
    lease_heartbeat_seconds: int = 15
    segment_step_threshold: int = 40
    segment_decision_rounds: int = Field(default=12, ge=1, le=20)
    #: 后台任务唤醒巡检间隔。等待期间**不调用模型**，只按这个间隔核对远端状态。
    #: 这是资源初值，不是任务总时长限制。
    job_wakeup_interval_seconds: float = 3.0
    runner_max_concurrent_runs: int = Field(default=2, ge=1, le=16)

    # ---------- 保留与上限 ----------
    event_retention_days: int = 30
    inline_output_limit_bytes: int = 65536
    job_output_limit_bytes: int = 10 * 1024 * 1024
    backup_path: Path = REPO_ROOT / "backups"

    # ---------- 供应商凭据（secret_ref 解析来源之一）----------
    xiaomi_api_key: str | None = Field(default=None, alias="XIAOMI_API_KEY", repr=False)
    xiaomi_base_url: str = Field(default="https://api.xiaomimimo.com/v1", alias="XIAOMI_BASE_URL")
    xiaomi_model: str = Field(default="mimo-v2.6-pro", alias="XIAOMI_MODEL")
    dashscope_api_key: str | None = Field(default=None, alias="DASHSCOPE_API_KEY", repr=False)
    dashscope_base_url: str = Field(default="", alias="DASHSCOPE_BASE_URL")
    dashscope_model: str = Field(default="deepseek-v4.1-flash", alias="DASHSCOPE_MODEL")
    # 兼容旧部署变量，内置百炼模型已改用官方档案，不再读取此保守初值。
    dashscope_context_limit: int | None = Field(
        default=None, alias="DASHSCOPE_CONTEXT_LIMIT", gt=0, exclude=True
    )

    def model_for_provider(self, provider_id: str | None = None) -> str:
        provider = provider_id or self.default_provider
        if provider == "xiaomi":
            return self.xiaomi_model
        if provider == "bailian":
            return self.dashscope_model
        raise ValueError(f"未配置的供应商：{provider}")

    @field_validator(
        "data_root",
        "backup_path",
        "secret_store_path",
        "executor_ssh_key",
        "executor_known_hosts",
        mode="after",
    )
    @classmethod
    def _expand(cls, value: Path) -> Path:
        return Path(str(value)).expanduser()

    @property
    def allowed_origin_list(self) -> list[str]:
        return [item.strip() for item in self.allowed_origins.split(",") if item.strip()]

    # ---------- 派生路径 ----------
    @property
    def projects_root(self) -> Path:
        """按 项目/任务/工件 组织的控制端数据根。"""
        return self.data_root / "projects"

    @property
    def artifact_root(self) -> Path:
        return self.data_root / "artifacts"

    @property
    def tmp_root(self) -> Path:
        return self.data_root / "tmp"

    @property
    def log_root(self) -> Path:
        return self.data_root / "logs"

    @property
    def run_root(self) -> Path:
        return self.data_root / "runs"

    def ensure_directories(self) -> None:
        for path in (
            self.data_root,
            self.projects_root,
            self.artifact_root,
            self.tmp_root,
            self.log_root,
            self.run_root,
        ):
            path.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """进程内单例。测试中可用 `get_settings.cache_clear()` 重置。"""
    return Settings()
