"""Linux deployment command construction does not execute Docker on import."""

import runpy
from pathlib import Path

import pytest
import yaml


def test_linux_start_and_stop_keep_explicit_volume_configuration():
    module = runpy.run_path(str(Path(__file__).parents[2] / "deploy/linux/infrastructure.py"))
    build = module["build_command"]
    assert build("start")[-5:] == ["up", "-d", "--wait", "--wait-timeout", "180"]
    assert build("stop")[-1] == "stop"
    assert "/etc/rexak-agent/compose.env" in build("start")
    with pytest.raises(ValueError):
        build("destroy")


def test_linux_compose_retains_real_source_and_generic_persistent_mounts():
    root = Path(__file__).parents[2]
    directory = root / "deploy/linux"
    template = yaml.safe_load((directory / "compose.yaml").read_text(encoding="utf-8"))
    kali = template["services"]["kali"]
    assert (directory / kali["build"]["context"]).resolve() == root
    assert (directory / kali["extends"]["file"]).is_file()
    assert all(mount.startswith("/var/lib/rexak-workbench/kali-docker/") for mount in kali["volumes"])
    assert all("ctfy" not in str(value).lower() for value in template.values())
    assert all(":?" in volume["name"] for volume in template["volumes"].values())
