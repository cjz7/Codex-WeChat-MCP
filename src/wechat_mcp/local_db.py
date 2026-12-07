"""Read-only WeChat 4.x database adapter for clients without a UIA tree.

The SQLCipher reader is vendored from wechatauto-replica. Database and key
caches stay on this Windows computer in the upstream reader's temp directory.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from .dates import parse_target_date
from .vendor_db import WeChatDB


def _display(db: WeChatDB, user: str) -> str:
    return db.get_nickname(user) or user


def _date_bounds(recent: str) -> tuple[Any, Any]:
    today = datetime.now().date()
    start = {
        "Today": today,
        "Yesterday": today - timedelta(days=1),
        "Week": today - timedelta(days=today.weekday()),
        "Month": today.replace(day=1),
        "Year": today.replace(month=1, day=1),
    }[recent]
    return start, start if recent == "Yesterday" else today


def _message_record(db: WeChatDB, item: dict, index: int) -> dict:
    when = datetime.fromtimestamp(item["create_time"])
    sender_id = item.get("sender_username") or ""
    return {
        "index": index,
        "发送者": _display(db, sender_id) if sender_id else "",
        "时间": when.strftime("%Y-%m-%d %H:%M:%S"),
        "时间ISO": when.isoformat(),
        "消息": item.get("content", ""),
        "类型": item.get("type", ""),
    }


def _resolve_user(db: WeChatDB, name: str) -> str:
    name = name.strip()
    if not name:
        raise ValueError("会话名称不能为空")
    # Stable username takes precedence. Display names can collide, so never
    # silently pick the first contact when a draft might later be sent.
    sessions = db.get_sessions(limit=2000)
    if any(s["username"] == name for s in sessions):
        return name
    matches = [c["username"] for c in db.search_contact(name)
               if name in (c.get("nick_name"), c.get("remark"))]
    matches = list(dict.fromkeys(matches))
    if len(matches) > 1:
        raise LookupError(f"会话名称不唯一：{name}；请使用 username")
    if matches:
        return matches[0]
    for s in sessions:
        user = s["username"]
        if name == user or name == _display(db, user):
            return user
    for group in db.get_groups():
        if name == group.get("name") or name == group.get("username"):
            return group["username"]
    raise LookupError(f"未找到精确匹配的会话：{name}")


def connection_status() -> dict:
    import psutil

    processes = [p for p in psutil.process_iter(["name", "exe"])
                 if (p.info.get("name") or "").lower() == "weixin.exe"]
    if not processes:
        return {"status": "success", "running": False, "logged_in": False,
                "source": "local_db"}
    exe = processes[0].info.get("exe") or ""
    version = None
    if exe:
        try:
            import win32api
            parts = win32api.GetFileVersionInfo(exe, "\\")["FileVersionMS"], win32api.GetFileVersionInfo(exe, "\\")["FileVersionLS"]
            version = ".".join(str(n) for half in parts for n in (half >> 16, half & 0xffff))
        except Exception:
            pass
    try:
        db = WeChatDB()
        account = db.get_self_info()
        logged_in = bool(account.get("username") and db.get_sessions(limit=1) is not None)
        return {"status": "success", "running": True, "logged_in": logged_in,
                "account": account, "source": "local_db",
                "version": version, "exe_path": exe,
                "about": {"版本": version, "wxid": account.get("username"),
                          "exe路径": exe, "wxid目录": db.account_dir},
                "process_count": len(processes)}
    except Exception as exc:
        return {"status": "success", "running": True, "logged_in": None,
                "login_check_error": str(exc), "source": "local_db",
                "version": version, "exe_path": exe,
                "process_count": len(processes)}


def recent_sessions(recent: str, chat_only: bool = False) -> dict:
    db = WeChatDB()
    start, end = _date_bounds(recent)
    rows = []
    for item in db.get_sessions(limit=2000):
        if not item.get("last_time"):
            continue
        when = datetime.fromtimestamp(item["last_time"])
        if not start <= when.date() <= end:
            continue
        if chat_only and not item.get("summary"):
            continue
        rows.append({"name": _display(db, item["username"]),
                     "username": item["username"],
                     "last_time": when.isoformat(),
                     "last_message": item.get("summary") or "",
                     "unread": item.get("unread") or 0})
    return {"status": "success", "recent": recent, "count": len(rows),
            "sessions": rows, "source": "local_db", "scope": "本机会话数据库"}


def unread_messages() -> dict:
    db = WeChatDB()
    sessions = {}
    for item in db.get_sessions(limit=2000):
        count = int(item.get("unread") or 0)
        if count <= 0:
            continue
        user = item["username"]
        name = _display(db, user)
        key = name if name not in sessions else f"{name} ({user})"
        sessions[key] = [{"消息内容": item.get("summary") or "",
                          "消息类型": "最近消息摘要", "未读数": count,
                          "username": user, "来源": "本机数据库"}]
    return {"status": "success", "count": len(sessions), "sessions": sessions,
            "source": "local_db", "preview_only": True,
            "scope": "本机所有未隐藏会话；摘要不是完整聊天记录"}


def chat_history(name: str, target_date: Any, max_messages: int) -> dict:
    target = parse_target_date(target_date)
    db = WeChatDB()
    user = _resolve_user(db, name)
    messages = db.get_messages(user, limit=max_messages)
    picked = [m for m in messages if datetime.fromtimestamp(m["create_time"]).date() == target]
    picked.reverse()
    records = [_message_record(db, m, i) for i, m in enumerate(picked)]
    oldest = datetime.fromtimestamp(messages[-1]["create_time"]).date() if messages else None
    complete = oldest is None or oldest < target or len(messages) < max_messages
    return {"status": "success", "to_user": name, "username": user,
            "target_date": target.isoformat(), "count": len(records),
            "scanned_messages": len(messages), "records": records,
            "complete": complete, "source": "local_db",
            "note": None if complete else "达到 max_messages 上限，当日记录可能不完整"}


def group_members(name: str) -> dict:
    db = WeChatDB()
    user = _resolve_user(db, name)
    if not user.endswith("@chatroom"):
        raise ValueError(f"{name} 不是群聊")
    members = db.get_group_members(user)
    return {"status": "success", "group": name, "username": user,
            "count": len(members), "members": members, "source": "local_db"}


def contacts(kind: str, detail: bool = False, limit: int | None = None) -> dict:
    db = WeChatDB()
    if kind == "groups":
        groups = db.get_groups()
        data = groups if detail else [g.get("name") or g["username"] for g in groups]
    elif kind == "friends":
        conn = db._contact_conn()
        if conn is None:
            raise RuntimeError("无法打开联系人数据库")
        try:
            rows = conn.execute("SELECT username, nick_name, remark FROM contact "
                                "WHERE username NOT LIKE '%@chatroom' AND verify_flag=0 "
                                "AND local_type=3 AND delete_flag=0 "
                                "ORDER BY COALESCE(NULLIF(remark,''), nick_name)").fetchall()
            data = [dict(r) for r in rows] if detail else [r["remark"] or r["nick_name"] or r["username"] for r in rows]
        finally:
            conn.close()
    else:
        raise ValueError(f"本机数据库暂不支持联系人类别：{kind}")
    if limit is not None:
        data = data[:limit]
    return {"status": "success", "kind": kind, "detail": detail,
            "count": len(data), "data": data, "source": "local_db"}


def search_history(keyword: str, number: int | None = None, with_content: bool = False) -> dict:
    if not keyword.strip():
        raise ValueError("keyword 不能为空")
    db = WeChatDB()
    cap = number or 100
    hits = []
    chats = db.list_message_chats()
    scanned = 0
    scanned_chats = 0
    truncated = False
    for chat in chats:
        scanned_chats += 1
        # Bound each conversation so global searches cannot indefinitely scan
        # years of data. The response explicitly reports this coverage limit.
        max_per_chat = 2000
        messages = db.get_messages(chat["username"], limit=max_per_chat)
        scanned += len(messages)
        truncated |= chat.get("message_count", 0) > len(messages)
        for m in messages:
            content = m.get("content") or ""
            if keyword.casefold() not in str(content).casefold():
                continue
            hit = {"chat": chat["name"], "username": chat["username"],
                   "time": datetime.fromtimestamp(m["create_time"]).isoformat(),
                   "type": m.get("type")}
            if with_content:
                hit["content"] = content
            hits.append(hit)
            if len(hits) >= cap:
                break
        if len(hits) >= cap:
            break
    return {"status": "success", "keyword": keyword,
            "with_content": with_content, "count": len(hits), "data": hits,
            "scanned_messages": scanned, "scanned_chats": scanned_chats,
            "complete": not truncated and len(hits) < cap,
            "scope": "每会话最多检索最近 2000 条消息；命中达到数量上限即停止",
            "source": "local_db"}
