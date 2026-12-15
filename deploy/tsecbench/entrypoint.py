"""Start the existing services in a fresh, self-contained hosted container."""

# Linux-only provisioning is validated inside the image.
# pyright: reportAttributeAccessIssue=false, reportMissingImports=false

from __future__ import annotations

import argparse
import json
import os
import pwd
import secrets
import signal
import subprocess
import time
from pathlib import Path

import httpx
import psycopg
from deploy.tsecbench.configuration import model_from_environment
from psycopg import sql

from agent_workbench.config.model_settings import validate_api_key

ROOT = Path("/opt/rexak-agent")
STATE = Path("/var/lib/rexak-hosted")
PYTHON = str(ROOT / ".venv/bin/python")


def environment(user: str) -> dict[str, str]:
    return {
        "PATH": f"{ROOT}/.venv/bin:/usr/local/bin:/usr/bin:/bin",
        "HOME": pwd.getpwnam(user).pw_dir,
        "LANG": "C.UTF-8",
        "PYTHONUTF8": "1",
        "PYTHONUNBUFFERED": "1",
    }


def private_directory(path: Path, user: str) -> None:
    path.mkdir(mode=0o700, parents=True)
    account = pwd.getpwnam(user)
    os.chown(path, account.pw_uid, account.pw_gid)


def private_file(path: Path, value: str, user: str) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(value)
    path.chmod(0o600)
    account = pwd.getpwnam(user)
    os.chown(path, account.pw_uid, account.pw_gid)


class Services:
    def __init__(self) -> None:
        self.children: list[subprocess.Popen] = []
        self.stopping = False

    def stop(self, _signum, _frame) -> None:
        self.stopping = True

    def start(self, user: str, command: list[str], env: dict[str, str]) -> subprocess.Popen:
        account = pwd.getpwnam(user)
        child = subprocess.Popen(
            command,
            env=env,
            cwd=ROOT,
            user=account.pw_uid,
            group=account.pw_gid,
            extra_groups=[],
            start_new_session=True,
        )
        self.children.append(child)
        return child

    def run(self, user: str, command: list[str], env: dict[str, str]) -> None:
        account = pwd.getpwnam(user)
        subprocess.run(
            command,
            env=env,
            cwd=ROOT,
            user=account.pw_uid,
            group=account.pw_gid,
            extra_groups=[],
            text=True,
            check=True,
            timeout=180,
        )

    def wait_http(self, url: str, *, headers: dict[str, str] | None = None) -> dict:
        deadline = time.monotonic() + 90
        with httpx.Client(trust_env=False, timeout=2) as client:
            while time.monotonic() < deadline:
                if self.stopping or any(child.poll() is not None for child in self.children):
                    raise RuntimeError("A hosted service stopped during startup")
                try:
                    response = client.get(url, headers=headers)
                    if response.status_code == 200:
                        return response.json()
                except httpx.TransportError:
                    pass
                time.sleep(0.5)
        raise RuntimeError("Hosted service readiness timeout")

    def close(self) -> None:
        # Preserve the normal services' own shutdown handlers, including subprocess cleanup.
        for child in reversed(self.children):
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGINT)
                try:
                    child.wait(timeout=150)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait(timeout=10)


def initialize(services: Services, *, smoke: bool) -> tuple[dict[str, str], dict[str, str]]:
    if STATE.exists():
        raise RuntimeError("Hosted startup requires a fresh data directory")
    STATE.mkdir(mode=0o755)
    control = STATE / "controller"
    executor = STATE / "executor"
    postgres = STATE / "postgres"
    private_directory(control, "rexak")
    private_directory(control / "settings", "rexak")
    private_directory(control / "secrets", "rexak")
    private_directory(executor, "kali")
    private_directory(postgres, "postgres")
    model = model_from_environment()
    key = os.environ.get("TSECBENCH_MODEL_API_KEY") or os.environ.get("XIAOMI_API_KEY", "")
    if not key and not smoke:
        raise ValueError("TSECBENCH_MODEL_API_KEY is required")
    validate_api_key(key or "smoke-unused-key")
    platform_env = {
        name: os.environ.get(name, "") for name in ("BENCHMARK_TOKEN", "BENCHMARK_BASE_URL")
    }
    if not smoke and not all(platform_env.values()):
        raise ValueError("Platform-injected BENCHMARK_TOKEN and BENCHMARK_BASE_URL are required")
    admin_password, app_password = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    executor_token, access_token = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    private_file(postgres / "password", admin_password, "postgres")
    pg_env = environment("postgres")
    services.run(
        "postgres",
        [
            "/usr/lib/postgresql/16/bin/initdb",
            "-D",
            str(postgres / "db"),
            "-U",
            "rexak_admin",
            "--auth-local=peer",
            "--auth-host=scram-sha-256",
            "--pwfile",
            str(postgres / "password"),
        ],
        pg_env,
    )
    services.start(
        "postgres",
        [
            "/usr/lib/postgresql/16/bin/postgres",
            "-D",
            str(postgres / "db"),
            "-h",
            "127.0.0.1",
            "-p",
            "55432",
            "-k",
            str(postgres),
            "-c",
            "shared_buffers=128MB",
        ],
        pg_env,
    )
    admin_url = f"postgresql://rexak_admin:{admin_password}@127.0.0.1:55432/postgres"
    deadline = time.monotonic() + 60
    while True:
        try:
            db = psycopg.connect(admin_url, autocommit=True, connect_timeout=2)
            break
        except psycopg.OperationalError:
            if time.monotonic() >= deadline or services.stopping:
                raise RuntimeError("Hosted PostgreSQL readiness timeout") from None
            time.sleep(0.5)
    with db:
        db.execute(
            sql.SQL("CREATE ROLE rexak_app LOGIN PASSWORD {}").format(sql.Literal(app_password))
        )
        db.execute("CREATE DATABASE rexak_workbench OWNER rexak_app")
    control_env = environment("rexak") | {
        "WORKBENCH_DATABASE_URL": f"postgresql+psycopg://rexak_app:{app_password}@127.0.0.1:55432/rexak_workbench",
        "WORKBENCH_DATA_ROOT": str(control),
        "WORKBENCH_SECRET_STORE_PATH": str(control / "secrets/secrets.json"),
        "WORKBENCH_SKILLS_ROOT": str(control / "skills/user"),
        "WORKBENCH_BACKUP_PATH": str(control / "backups"),
        "WORKBENCH_ACCESS_TOKEN": access_token,
        "WORKBENCH_SESSION_SECRET": secrets.token_urlsafe(48),
        "WORKBENCH_EXECUTOR_HOST": "127.0.0.1",
        "WORKBENCH_EXECUTOR_PORT": "2222",
        "WORKBENCH_EXECUTOR_ID": "tsecbench-executor",
        "WORKBENCH_EXECUTOR_USER": "kali",
        "WORKBENCH_EXECUTOR_SSH_KEY": str(control / "secrets/id_ed25519"),
        "WORKBENCH_EXECUTOR_KNOWN_HOSTS": str(control / "secrets/known_hosts"),
        "WORKBENCH_EXECUTOR_TOKEN": executor_token,
        "WORKBENCH_REMOTE_DATA_ROOT": str(executor),
        "WORKBENCH_TSECBENCH_HOME": str(control / "benchmark"),
    }
    private_file(
        control / "settings/models.json", model.preferences().model_dump_json(indent=2), "rexak"
    )
    private_file(
        control / "secrets/model-secrets.json",
        json.dumps({model.provider: "local:" + (key or "smoke-unused-key")}),
        "rexak",
    )
    private_directory(control / "benchmark", "rexak")
    # Generate per-container SSH identity and pin the matching server key.
    services.run(
        "rexak",
        [
            "ssh-keygen",
            "-q",
            "-t",
            "ed25519",
            "-N",
            "",
            "-f",
            control_env["WORKBENCH_EXECUTOR_SSH_KEY"],
        ],
        environment("rexak"),
    )
    host_key = STATE / "ssh_host_ed25519_key"
    services.run(
        "root",
        ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(host_key)],
        environment("root"),
    )
    ssh_home = Path("/home/kali/.ssh")
    private_directory(ssh_home, "kali")
    private_file(
        ssh_home / "authorized_keys",
        Path(control_env["WORKBENCH_EXECUTOR_SSH_KEY"] + ".pub").read_text(),
        "kali",
    )
    private_file(
        control / "secrets/known_hosts",
        "[127.0.0.1]:2222 " + host_key.with_suffix(".pub").read_text(),
        "rexak",
    )
    ssh_config = STATE / "sshd_config"
    private_file(
        ssh_config,
        f"""Port 2222
ListenAddress 127.0.0.1
HostKey {host_key}
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
UsePAM no
AllowUsers kali
AllowTcpForwarding local
PermitOpen 127.0.0.1:8791
X11Forwarding no
Subsystem sftp internal-sftp
""",
        "root",
    )
    Path("/run/sshd").mkdir(exist_ok=True)
    services.start(
        "root", ["/usr/sbin/sshd", "-D", "-e", "-f", str(ssh_config)], environment("root")
    )
    executor_env = environment("kali") | {
        "EXECUTOR_EXECUTOR_ID": "tsecbench-executor",
        "EXECUTOR_TOKEN": executor_token,
        "EXECUTOR_DATA_ROOT": str(executor),
        "EXECUTOR_WORKSPACE_ROOT": str(executor / "workspaces"),
        "EXECUTOR_EXECUTION_MODE": "trusted",
        "EXECUTOR_BROWSER_EXECUTABLE": "/usr/bin/chromium",
    }
    services.start("kali", [PYTHON, "-m", "workbench_executor"], executor_env)
    services.wait_http("http://127.0.0.1:8791/health")
    # Use the existing initialization and migrations with the image's source paths.
    services.run(
        "rexak", [PYTHON, "-m", "agent_workbench.cli", "db-init", "--skip-alembic"], control_env
    )
    services.run(
        "rexak",
        [PYTHON, "-m", "alembic", "-c", str(ROOT / "alembic.ini"), "upgrade", "heads"],
        control_env,
    )
    bootstrap_env = control_env | {
        "WORKBENCH_DATABASE_URL": admin_url.replace("/postgres", "/rexak_workbench").replace(
            "postgresql:", "postgresql+psycopg:", 1
        )
    }
    services.run("rexak", [PYTHON, "scripts/start_ultra_worker.py", "--configure"], bootstrap_env)
    gateway_env = environment("rexak") | {"TSECBENCH_MODEL_UPSTREAM": model.upstream}
    services.start("rexak", [PYTHON, "-m", "deploy.tsecbench.gateway"], gateway_env)
    services.wait_http("http://127.0.0.1:8788/health")
    services.start("rexak", [PYTHON, "-m", "agent_workbench.cli", "api"], control_env)
    api_health = services.wait_http("http://127.0.0.1:8770/health")
    if not api_health.get("database", {}).get("ok"):
        raise RuntimeError("Hosted API database health failed")
    services.start("rexak", [PYTHON, "-m", "deploy.tsecbench.worker"], control_env)
    worker_config = json.loads((control / "secrets/ultra-worker.json").read_text(encoding="utf-8"))
    worker_health = services.wait_http(
        "http://127.0.0.1:8795/health",
        headers={"Authorization": "Bearer " + worker_config["payload"]["token"]},
    )
    if not worker_health.get("model_configured"):
        raise RuntimeError("Hosted Worker shared model configuration failed")
    evaluation_env = control_env | platform_env
    for name in ("TSECBENCH_MAX_SECONDS", "TSECBENCH_POLL_INTERVAL", "TSECBENCH_CANCEL_GRACE"):
        if name in os.environ:
            evaluation_env[name] = os.environ[name]
    return control_env, evaluation_env


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--smoke", action="store_true", help="Check services without model or platform requests"
    )
    args = parser.parse_args()
    services = Services()
    signal.signal(signal.SIGTERM, services.stop)
    signal.signal(signal.SIGINT, services.stop)
    try:
        control_env, evaluation_env = initialize(services, smoke=args.smoke)
        if args.smoke:
            services.run(
                "kali",
                [
                    PYTHON,
                    "-c",
                    "import os; assert not os.access('/var/lib/rexak-hosted/controller', os.R_OK); assert not any('KEY' in k or 'DATABASE' in k or 'BENCHMARK' in k for k in os.environ)",
                ],
                environment("kali"),
            )
            services.run("rexak", [PYTHON, "-m", "deploy.tsecbench.smoke"], control_env)
            print("Hosted service smoke passed; no model or challenge was started", flush=True)
            return 0
        evaluation = services.start(
            "rexak", [PYTHON, "-m", "deploy.tsecbench.evaluate"], evaluation_env
        )
        while not services.stopping and all(child.poll() is None for child in services.children):
            time.sleep(0.5)
        if services.stopping:
            return 130
        return evaluation.returncode if evaluation.poll() is not None else 1
    finally:
        services.close()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, psycopg.Error) as exc:
        print(
            f"Hosted startup failed ({type(exc).__name__}); inspect preceding service diagnostics",
            flush=True,
        )
        raise SystemExit(1) from None
