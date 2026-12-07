"""One-time reply drafts. Sending requires a separate explicit confirmation call."""

from __future__ import annotations

import secrets
import threading
import time

from .local_db import _display, _resolve_user
from .vendor_db import WeChatDB

_lock = threading.RLock()
_drafts: dict[str, dict] = {}
_TTL_SECONDS = 1800


def prepare(to_user: str, message: str = "") -> dict:
    db = WeChatDB()
    user = _resolve_user(db, to_user)
    latest = db.get_messages(user, limit=1)
    context = str(latest[0].get("content") or "") if latest else ""
    if not message.strip():
        message = ("我看到你的问题了，先核实一下，稍后回复你。"
                   if "?" in context or "？" in context else
                   "收到，我先确认一下具体情况，稍后回复你。")
    draft_id = secrets.token_urlsafe(24)
    entry = {"username": user, "to_user": _display(db, user),
             "message": message.strip(), "created": time.time(), "state": "pending"}
    with _lock:
        _drafts[draft_id] = entry
    return {"status": "success", "draft_id": draft_id, "to_user": entry["to_user"],
            "username": user, "message": entry["message"],
            "expires_in_seconds": _TTL_SECONDS, "state": "pending_confirmation",
            "sent": False, "source": "local_db"}


def cancel(draft_id: str) -> dict:
    with _lock:
        existed = _drafts.pop(draft_id, None) is not None
    return {"status": "success", "cancelled": existed, "sent": False}


def confirm(draft_id: str, confirmation: str, sender) -> dict:
    if confirmation != "确认发送":
        raise ValueError("需要用户明确确认：confirmation 必须为“确认发送”")
    with _lock:
        entry = _drafts.get(draft_id)
        if not entry or entry["state"] != "pending":
            raise ValueError("草稿不存在或已使用")
        if time.time() - entry["created"] > _TTL_SECONDS:
            del _drafts[draft_id]
            raise ValueError("草稿已过期，请重新生成")
        # Consume before attempting the outward action. Any uncertain result
        # requires a new draft, never an automatic retry.
        entry["state"] = "consumed"
    db = WeChatDB()
    before = db.get_messages(entry["username"], limit=1)
    watermark = before[0].get("sort_seq", 0) if before else 0
    sender(entry["to_user"], [entry["message"]])
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        for row in db.get_messages(entry["username"], limit=20):
            if row.get("sort_seq", 0) > watermark and row.get("content") == entry["message"]:
                return {"status": "success", "sent": True, "verified": True,
                        "to_user": entry["to_user"]}
        time.sleep(0.5)
    return {"status": "error", "sent": None, "verified": False,
            "message": "发送结果无法从本机数据库确认；为避免重复发送，草稿已失效"}
