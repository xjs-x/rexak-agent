"""Start or stop generic local Linux infrastructure without changing volumes."""

import argparse
import subprocess
from pathlib import Path


def build_command(action: str) -> list[str]:
    if action not in {"start", "stop"}:
        raise ValueError("Expected start or stop")
    return [
        "docker", "compose", "--env-file", "/etc/rexak-agent/compose.env",
        "-f", str(Path(__file__).with_name("compose.yaml")),
        *(["up", "-d", "--wait", "--wait-timeout", "180"] if action == "start" else ["stop"]),
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["start", "stop"])
    raise SystemExit(subprocess.call(build_command(parser.parse_args().action)))
