"""Lossless, scoped Codex TOML registration. No third-party parser required."""
import argparse
import json
import re
from pathlib import Path

import tomllib

TOOLS = [
    "wechat_get_weixin_info", "wechat_get_recent_sessions",
    "wechat_check_new_messages", "wechat_get_chat_history",
    "wechat_search_chat_history", "wechat_get_contacts",
    "wechat_get_group_members", "wechat_summarize_work_messages",
    "wechat_generate_daily_report", "wechat_prepare_reply",
    "wechat_cancel_reply", "wechat_start_message_monitor",
    "wechat_get_message_monitor", "wechat_stop_message_monitor",
]
HEADER = re.compile(r"(?m)^[ \t]*\[\[?[^\r\n]+?\]\]?[ \t]*(?:#.*)?\r?$")
WECHAT = re.compile(r"^[ \t]*\[mcp_servers\.wechat\][ \t]*(?:#.*)?\r?$")


def section_span(text):
    headers = list(HEADER.finditer(text))
    hits = [i for i, match in enumerate(headers) if WECHAT.fullmatch(match.group())]
    if len(hits) > 1:
        raise ValueError("Codex 配置含多个 wechat 服务段，请先手动处理")
    if not hits:
        if any("mcp_servers.wechat." in match.group() for match in headers):
            raise ValueError("检测到孤立的微信服务子段，请先手动检查 Codex 配置")
        return None
    i = hits[0]
    end_i = i + 1
    while end_i < len(headers) and "mcp_servers.wechat." in headers[end_i].group():
        end_i += 1
    if any("mcp_servers.wechat." in match.group() for match in headers[end_i:]):
        raise ValueError("微信服务子段不连续，请先手动检查 Codex 配置")
    return headers[i].start(), headers[end_i].start() if end_i < len(headers) else len(text)


def registration(python):
    return ("[mcp_servers.wechat]\n"
            "enabled = true\n"
            "command = " + json.dumps(str(python), ensure_ascii=False) + "\n"
            "args = [\"-m\", \"wechat_mcp\"]\n"
            "default_tools_approval_mode = \"auto\"\n"
            "enabled_tools = " + json.dumps(TOOLS, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["install", "uninstall", "verify"])
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--python", type=Path)
    args = parser.parse_args()
    config, state_dir = args.config, args.state
    if args.action == "verify":
        data = tomllib.loads(config.read_text(encoding="utf-8-sig"))
        entry = data.get("mcp_servers", {}).get("wechat", {})
        if entry.get("enabled_tools") != TOOLS or entry.get("command") != str(args.python):
            raise ValueError("Codex 微信服务注册不匹配")
        print("Codex 配置及 14 个白名单工具已验证")
        return
    if args.action == "install":
        if state_dir.exists():
            raise ValueError("已有安装状态；请先运行 uninstall.ps1，避免覆盖旧备份")
        original = config.read_bytes() if config.exists() else b""
        text = original.decode("utf-8-sig")
        if text.strip():
            tomllib.loads(text)
        span = section_span(text)
        previous = text[slice(*span)] if span else None
        new = registration(args.python)
        if "\r\n" in text:
            new = new.replace("\n", "\r\n")
        if span:
            updated = text[:span[0]] + new + text[span[1]:]
        else:
            updated = text + ("\n" if text and not text.endswith("\n") else "") + "\n" + new
        tomllib.loads(updated)
        state_dir.mkdir(parents=True)
        (state_dir / "config.before.toml").write_bytes(original)
        state = {"config": str(config.resolve()), "existed": config.exists(),
                 "previous_wechat": previous, "installed_wechat": new}
        (state_dir / "state.json").write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text(updated, encoding="utf-8", newline="")
        print("已备份并合并 Codex 配置：", config)
        return
    state = json.loads((state_dir / "state.json").read_text(encoding="utf-8"))
    if str(config.resolve()) != state["config"]:
        raise ValueError("配置路径与安装记录不一致")
    current = config.read_bytes().decode("utf-8-sig")
    span = section_span(current)
    if span is None or current[slice(*span)].replace("\r\n", "\n") != state["installed_wechat"].replace("\r\n", "\n"):
        raise ValueError("微信服务段已被修改；为保护用户改动，停止自动卸载。备份保存在 .deploy-state")
    restored = current[:span[0]] + (state["previous_wechat"] or "") + current[span[1]:]
    if restored.strip():
        tomllib.loads(restored)
    if not state["existed"] and not restored.strip():
        config.unlink()
    else:
        # Preserve any other changes made since installation. Exact original bytes
        # are retained separately in config.before.toml for manual recovery.
        config.write_text(restored, encoding="utf-8", newline="")
    print("已恢复安装前的微信服务段；其他 Codex 配置保留")


if __name__ == "__main__":
    main()
