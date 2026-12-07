"""Privacy-safe local environment and MCP smoke checks."""
import argparse
import asyncio
import importlib.util
import json
import sys


def environment():
    if sys.platform != "win32":
        raise RuntimeError("仅支持 Windows")
    for name in ("mcp", "pyweixin", "psutil", "cryptography", "zstandard", "screen_ocr"):
        if importlib.util.find_spec(name) is None:
            raise RuntimeError(f"缺少依赖: {name}")
    from wechat_mcp.local_db import connection_status
    status = connection_status()
    print("微信运行:", bool(status.get("running")))
    print("微信版本:", status.get("version") or "无法读取")
    print("账号登录:", status.get("logged_in"))
    # Never print account IDs, data paths, errors potentially containing private paths.
    if not status.get("running") or status.get("logged_in") is not True:
        raise RuntimeError("微信未运行或未确认登录；请打开桌面微信并登录后重试")


async def protocol():
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    from deploy_config import TOOLS
    params = StdioServerParameters(command=sys.executable, args=["-m", "wechat_mcp"])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            catalog = await session.list_tools()
            names = {tool.name for tool in catalog.tools}
            if not set(TOOLS) <= names:
                raise RuntimeError("MCP 工具清单缺少白名单工具")
            result = await session.call_tool("wechat_get_weixin_info", {})
            if getattr(result, "isError", getattr(result, "is_error", False)):
                raise RuntimeError("MCP 微信状态调用失败")
            print("MCP 握手与 14 个白名单工具: 通过")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--brief", action="store_true")
    args = parser.parse_args()
    try:
        environment()
        if not args.brief:
            asyncio.run(protocol())
    except Exception as exc:
        # Third-party exceptions can contain account names or local data paths.
        print(f"检查失败（{type(exc).__name__}）；请检查微信登录和依赖。", file=sys.stderr)
        sys.exit(1)
