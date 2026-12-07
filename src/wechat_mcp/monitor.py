"""In-process periodic, read-only unread-message monitor."""

from __future__ import annotations

import threading
from datetime import datetime

from .vendor_db import WeChatDB


class MessageMonitor:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._interval = 60
        self._snapshot: dict[str, tuple[int, str]] = {}
        self._events: list[dict] = []
        self._last_check: str | None = None
        self._error: str | None = None

    @staticmethod
    def _read() -> tuple[dict[str, tuple[int, str]], dict[str, str]]:
        db = WeChatDB()
        items = db.get_sessions(limit=2000)
        snapshot = {s["username"]: (int(s.get("unread") or 0), str(s.get("summary") or ""))
                    for s in items}
        names = {s["username"]: db.get_nickname(s["username"]) or s["username"] for s in items}
        return snapshot, names

    def start(self, interval_seconds: int = 60) -> dict:
        interval = int(interval_seconds)
        if not 5 <= interval <= 86400:
            raise ValueError("interval_seconds 必须在 5 到 86400 之间")
        baseline, _ = self._read()
        with self._lock:
            if self._thread and self._thread.is_alive():
                return self.status()
            self._interval = interval
            self._snapshot = baseline
            self._events = []
            self._error = None
            self._last_check = datetime.now().isoformat()
            self._stop.clear()
            self._thread = threading.Thread(target=self._loop, name="wechat-read-monitor", daemon=True)
            self._thread.start()
            return self.status()

    def _loop(self) -> None:
        while not self._stop.wait(self._interval):
            try:
                current, names = self._read()
                now = datetime.now().isoformat()
                with self._lock:
                    for user, (unread, summary) in current.items():
                        prev_unread, prev_summary = self._snapshot.get(user, (0, ""))
                        if unread > 0 and (unread > prev_unread or (summary != prev_summary and unread >= prev_unread)):
                            self._events.append({"chat": names[user], "username": user,
                                                 "unread": unread, "summary": summary, "checked_at": now})
                    self._events = self._events[-200:]
                    self._snapshot = current
                    self._last_check = now
                    self._error = None
            except Exception as exc:
                with self._lock:
                    self._error = str(exc)

    def status(self, clear_events: bool = False) -> dict:
        with self._lock:
            events = list(self._events)
            if clear_events:
                self._events.clear()
            return {"status": "success", "running": bool(self._thread and self._thread.is_alive()),
                    "interval_seconds": self._interval, "last_check": self._last_check,
                    "event_count": len(events), "events": events,
                    "last_error": self._error, "source": "local_db",
                    "scope": "仅 MCP 服务器进程存活期间运行；首次扫描建立基线，不补报旧未读"}

    def stop(self) -> dict:
        with self._lock:
            self._stop.set()
            thread = self._thread
        if thread:
            thread.join(timeout=3)
        return self.status()


monitor = MessageMonitor()
