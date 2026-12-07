"""Local, deterministic work-message digest and draft daily report."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Sequence

from .dates import parse_target_date
from .local_db import _display, _resolve_user
from .vendor_db import WeChatDB

_WORK = re.compile(r"项目|工作|客户|需求|会议|报告|日报|周报|合同|交付|开发|测试|上线|工单|bug|review|deadline|todo", re.I)
_TODO = re.compile(r"请|麻烦|需要|记得|跟进|确认|提交|完成|处理|安排|截止|明天|今天|尽快|待办|todo|asap|deadline", re.I)


def work_digest(target_date: str = "今天", chats: Sequence[str] | None = None,
                max_per_chat: int = 300) -> dict:
    target = parse_target_date(target_date)
    db = WeChatDB()
    if chats:
        users = list(dict.fromkeys(_resolve_user(db, name) for name in chats))
        explicit = True
    else:
        users = [s["username"] for s in db.get_sessions(limit=2000)
                 if s.get("last_time") and datetime.fromtimestamp(s["last_time"]).date() == target]
        explicit = False
    sections = []
    todos = []
    scanned = 0
    truncated = False
    for user in users:
        rows = db.get_messages(user, limit=max_per_chat)
        scanned += len(rows)
        if len(rows) == max_per_chat and datetime.fromtimestamp(rows[-1]["create_time"]).date() >= target:
            truncated = True
        daily = [r for r in rows if datetime.fromtimestamp(r["create_time"]).date() == target]
        relevant = [r for r in daily if explicit or _WORK.search(str(r.get("content") or ""))]
        if not relevant:
            continue
        name = _display(db, user)
        sections.append({"chat": name, "username": user, "message_count": len(relevant),
                         "topics": [str(r.get("content") or "")[:160] for r in relevant[:5]]})
        for r in relevant:
            content = str(r.get("content") or "")
            if _TODO.search(content):
                todos.append({"chat": name, "username": user,
                              "time": datetime.fromtimestamp(r["create_time"]).isoformat(),
                              "candidate": content[:300]})
    return {"status": "success", "target_date": target.isoformat(),
            "chat_count": len(sections), "message_count": sum(s["message_count"] for s in sections),
            "chats": sections, "todo_candidates": todos[:100],
            "todo_count": len(todos), "scanned_messages": scanned,
            "complete": not truncated, "source": "local_db",
            "scope": "指定会话全部按关键词处理；未指定时仅筛选今日活跃会话中带工作词的消息。每会话最多读取最近 max_per_chat 条。待办为规则提取候选，需要人工核对。"}


def daily_report(target_date: str = "今天", chats: Sequence[str] | None = None,
                 max_per_chat: int = 300) -> dict:
    digest = work_digest(target_date, chats, max_per_chat)
    lines = [f"工作日报草稿（{digest['target_date']}）", "", "今日沟通："]
    if digest["chats"]:
        for chat in digest["chats"]:
            lines.append(f"- {chat['chat']}：涉及 {chat['message_count']} 条相关消息。")
    else:
        lines.append("- 未检出相关消息；请指定工作会话后重试。")
    lines.extend(["", "待核对事项："])
    if digest["todo_candidates"]:
        for item in digest["todo_candidates"][:15]:
            lines.append(f"- [{item['chat']}] {item['candidate']}")
    else:
        lines.append("- 无规则匹配的待办候选。")
    lines.extend(["", "完成情况：请根据实际工作补充，聊天记录本身不能证明任务已完成。"])
    return {"status": "success", "target_date": digest["target_date"],
            "draft": "\n".join(lines), "digest": digest,
            "source": "local_db", "requires_review": True}
