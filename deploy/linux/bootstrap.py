"""Initialize a fresh Linux deployment without printing generated credentials.

Run as root after installing the Python environment. Existing configuration is
preserved. Application migrations and service activation remain explicit steps.
"""

# Linux-only provisioning script; Windows type checking lacks POSIX attributes.
# pyright: reportAttributeAccessIssue=false

from __future__ import annotations

import json
import os
import pwd
import secrets
import subprocess
from pathlib import Path

from psycopg import sql
from sqlalchemy.engine import URL

CONFIG = Path("/etc/rexak-agent")
DATA = Path("/var/lib/rexak-workbench")
ROOT = Path("/opt/rexak-agent")


def write_private(path: Path, text: str, *, service_owned: bool = False) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(text)
    path.chmod(0o600)
    if service_owned:
        user = pwd.getpwnam("rexak")
        os.chown(path, user.pw_uid, user.pw_gid)


def initialize() -> None:
    os.umask(0o077)
    env_path = CONFIG / "workbench.env"
    postgres_path = CONFIG / "postgres.env"
    compose_path = CONFIG / "compose.env"
    if env_path.exists() or postgres_path.exists() or compose_path.exists():
        raise FileExistsError("Existing deployment credentials preserved; bootstrap refused")
    admin_password, app_password = secrets.token_urlsafe(40), secrets.token_urlsafe(40)
    write_private(
        postgres_path,
        "POSTGRES_USER=rexak_admin\nPOSTGRES_DB=postgres\n"
        f"POSTGRES_PASSWORD={admin_password}\n",
    )
    dsn = URL.create(
        "postgresql+psycopg", username="rexak_app", password=app_password,
        host="127.0.0.1", port=55432, database="rexak_workbench",
    ).render_as_string(hide_password=False)
    values = {
        "WORKBENCH_DATABASE_URL": dsn,
        "WORKBENCH_DATA_ROOT": str(DATA),
        "WORKBENCH_SKILLS_ROOT": str(DATA / "skills/user"),
        "WORKBENCH_BACKUP_PATH": "/var/backups/rexak-agent",
        "WORKBENCH_SECRET_STORE_PATH": str(CONFIG / "secrets/secrets.json"),
        "WORKBENCH_API_HOST": "127.0.0.1",
        "WORKBENCH_API_PORT": "8770",
        "WORKBENCH_SESSION_SECRET": secrets.token_urlsafe(48),
        "WORKBENCH_ACCESS_TOKEN": secrets.token_urlsafe(48),
        "WORKBENCH_OWNER_ID": "local-owner",
        "WORKBENCH_ALLOWED_ORIGINS": "http://127.0.0.1:8770,http://localhost:8770",
    }
    write_private(env_path, "".join(f"{k}={v}\n" for k, v in values.items()))
    write_private(
        compose_path,
        "REXAK_POSTGRES_VOLUME=rexak-postgres-data\n"
        "REXAK_KALI_DATA_VOLUME=rexak-kali-data\n"
        "REXAK_KALI_HOSTKEYS_VOLUME=rexak-kali-hostkeys\n",
    )
    # A separate temporary bootstrap file is root-only and never enters a report.
    write_private(CONFIG / "bootstrap-role.json", json.dumps({"app_password": app_password}))
    source_data = ROOT / "data"
    if source_data.exists() or source_data.is_symlink():
        raise FileExistsError("Existing source data path preserved")
    source_data.symlink_to(DATA, target_is_directory=True)
    print("Generated independent database and management credentials in protected files")


def initialize_database_role() -> None:
    payload = json.loads((CONFIG / "bootstrap-role.json").read_text(encoding="utf-8"))
    statement = (
        sql.SQL("CREATE ROLE rexak_app LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE;")
        .format(sql.Literal(payload["app_password"]))
        .as_string()
        + "\nCREATE DATABASE rexak_workbench OWNER rexak_app;\n"
    )
    result = subprocess.run(
        ["docker", "exec", "-i", "rexak-postgres", "psql", "-X", "-v",
         "ON_ERROR_STOP=1", "-U", "rexak_admin", "-d", "postgres"],
        input=statement.encode("utf-8"), capture_output=True, check=False,
    )
    if result.returncode:
        raise RuntimeError("Database role initialization failed; credential files preserved")
    print("Created non-superuser application role and independent application database")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["config", "database"])
    args = parser.parse_args()
    if args.step == "config":
        initialize()
    else:
        initialize_database_role()
