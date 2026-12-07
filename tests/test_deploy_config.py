"""Installer configuration tests use only synthetic users and paths."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from deploy_config import TOOLS


@pytest.mark.parametrize("user,folder", [
    ("Alice", "C:/Tools/WeChat MCP"),
    ("王小明", "D:/便携程序/微信接口"),
])
def test_merge_preserves_other_settings_and_restores(user, folder, tmp_path):
    config = tmp_path / user / ".codex" / "config.toml"
    config.parent.mkdir(parents=True)
    original = ('model = "o3"\n'
                '[mcp_servers.other]\ncommand = "other.exe"\n'
                '[mcp_servers.wechat]\ncommand = "old.exe"\n'
                '[mcp_servers.wechat.env]\nMODE = "old"\n'
                '[plugins.sample]\nenabled = true\n')
    config.write_text(original, encoding="utf-8")
    state = tmp_path / user / "deployment" / "state"
    program = Path(__file__).resolve().parents[1] / "deploy_config.py"
    python_path = folder + "/.venv/Scripts/python.exe"
    cmd = [sys.executable, str(program)]
    def run(*args):
        subprocess.run(cmd + list(args), check=True, capture_output=True, text=True)
    run("install", "--config", str(config), "--state", str(state), "--python", python_path)
    run("verify", "--config", str(config), "--state", str(state), "--python", python_path)
    installed = config.read_text(encoding="utf-8")
    assert 'command = "other.exe"' in installed
    assert 'model = "o3"' in installed
    assert 'enabled = true' in installed
    assert all('"' + tool + '"' in installed for tool in TOOLS)
    assert 'wechat_send_message' not in installed
    assert 'MODE = "old"' not in installed
    assert (state / "config.before.toml").read_text(encoding="utf-8") == original
    run("uninstall", "--config", str(config), "--state", str(state))
    assert config.read_text(encoding="utf-8") == original


def test_new_config_and_user_edit_preserved(tmp_path):
    config = tmp_path / "new" / "config.toml"
    state = tmp_path / "state"
    program = Path(__file__).resolve().parents[1] / "deploy_config.py"
    cmd = [sys.executable, str(program)]
    subprocess.run(cmd + ["install", "--config", str(config), "--state", str(state),
                          "--python", "X:/apps/.venv/Scripts/python.exe"], check=True)
    config.write_text('model = "new"\n' + config.read_text(encoding="utf-8"), encoding="utf-8")
    subprocess.run(cmd + ["uninstall", "--config", str(config), "--state", str(state)], check=True)
    assert config.read_text(encoding="utf-8").strip() == 'model = "new"'
