"""Deployment configuration must preserve VM credentials and pin container identity."""

import pytest
from scripts import kali_docker


def test_configure_retains_existing_credentials(tmp_path, monkeypatch):
    monkeypatch.setattr(kali_docker, "STATE", tmp_path)
    kali_docker.configure()
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    kali_docker.configure()
    assert before == {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    assert "WORKBENCH" not in (tmp_path / "executor.env").read_text()


def test_activate_rejects_changed_host_identity(tmp_path, monkeypatch):
    monkeypatch.setattr(kali_docker, "STATE", tmp_path)
    kali_docker.configure()
    (tmp_path / "known_hosts").write_text("existing identity\n")
    (tmp_path / "host_ed25519.pub").write_text("ssh-ed25519 replacement\n")
    monkeypatch.setattr(kali_docker.subprocess, "run", lambda *_a, **_kw: None)
    with pytest.raises(RuntimeError, match="identity changed"):
        kali_docker.activate(start=False)
    assert (tmp_path / "known_hosts").read_text() == "existing identity\n"


def test_old_vpn_profile_does_not_change_compose_command(tmp_path, monkeypatch):
    monkeypatch.setattr(kali_docker, "STATE", tmp_path)
    profile = tmp_path / "ctfy" / "wg0.conf"
    profile.parent.mkdir()
    profile.write_text("historical private profile", encoding="utf-8")
    assert kali_docker.compose_command() == kali_docker.COMPOSE
    assert all("vpn" not in part for part in kali_docker.compose_command())
    assert profile.read_text(encoding="utf-8") == "historical private profile"


def test_alternate_ssh_port_preserves_existing_host_key_pin(tmp_path, monkeypatch):
    monkeypatch.setattr(kali_docker.os, "environ", dict(kali_docker.os.environ))
    monkeypatch.setattr(kali_docker, "STATE", tmp_path)
    monkeypatch.setenv("REXAK_KALI_SSH_PORT", "22222")
    kali_docker.configure()
    original = "[127.0.0.1]:2222 ssh-ed25519 fixture\n"
    (tmp_path / "known_hosts").write_text(original, encoding="utf-8")
    (tmp_path / "host_ed25519.pub").write_text("ssh-ed25519 fixture\n", encoding="utf-8")
    monkeypatch.setattr(kali_docker.subprocess, "run", lambda *_a, **_kw: None)
    kali_docker.activate(start=False)
    assert (tmp_path / "known_hosts").read_text(encoding="utf-8") == original
    assert (tmp_path / "known_hosts-22222").read_text(encoding="utf-8") == "[127.0.0.1]:22222 ssh-ed25519 fixture\n"
    assert kali_docker.os.environ["WORKBENCH_EXECUTOR_PORT"] == "22222"


@pytest.mark.parametrize("value", ["0", "65536", "invalid"])
def test_invalid_local_ssh_port_is_rejected(monkeypatch, value):
    monkeypatch.setenv("REXAK_KALI_SSH_PORT", value)
    with pytest.raises(RuntimeError, match="REXAK_KALI_SSH_PORT"):
        kali_docker.ssh_port()
