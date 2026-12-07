"""Local, read-only OCR fallback for Weixin windows without an accessibility tree.

Only the currently visible conversation list is inspected. Screenshots are kept in
memory and never sent to a service or written to disk.
"""

from __future__ import annotations

import time
import re
from dataclasses import dataclass
from functools import lru_cache


class VisualReadError(RuntimeError):
    pass


@dataclass(frozen=True)
class TextLine:
    x: int
    y: int
    text: str


def _red_components(image):
    import numpy as np

    rgb = np.asarray(image.convert("RGB"), dtype=np.int16)
    red = (rgb[:, :, 0] > 170) & (rgb[:, :, 0] > rgb[:, :, 1] * 1.5) & (rgb[:, :, 0] > rgb[:, :, 2] * 1.3)
    red[:90] = False
    red[:, :90] = False
    red[:, min(150, red.shape[1]):] = False
    ys, xs = np.nonzero(red)
    seen = np.zeros(red.shape, dtype=bool)
    for x0, y0 in zip(xs, ys):
        if seen[y0, x0]:
            continue
        seen[y0, x0] = True
        stack = [(int(x0), int(y0))]
        points = []
        while stack:
            x, y = stack.pop()
            points.append((x, y))
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if 0 <= ny < red.shape[0] and 0 <= nx < red.shape[1] and red[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((nx, ny))
        if len(points) < 40:
            continue
        xx, yy = zip(*points)
        left, top, right, bottom = min(xx), min(yy), max(xx) + 1, max(yy) + 1
        area = (right - left) * (bottom - top)
        if 9 <= right - left <= 22 and 9 <= bottom - top <= 22 and 0.35 <= len(points) / area <= 0.9:
            yield (left, top, right, bottom)


@lru_cache(maxsize=1)
def _ocr_backend():
    from screen_ocr._winrt import WinRtBackend

    return WinRtBackend()


def _ocr_lines(image) -> list[TextLine]:
    from PIL import Image

    left = image.crop((0, 0, min(420, image.width), image.height))
    scale = 2
    enlarged = left.resize((left.width * scale, left.height * scale), Image.Resampling.LANCZOS)
    result = _ocr_backend().run_ocr(enlarged)
    lines = []
    for line in result.lines:
        if not line.words:
            continue
        words = sorted(line.words, key=lambda word: word.left)
        # WinRT often returns individual Chinese characters as separate words.
        text = "".join(word.text for word in words).strip()
        if text:
            lines.append(TextLine(round(min(w.left for w in words) / scale), round(min(w.top for w in words) / scale), text))
    return lines


def _parse_visible_unread(image) -> dict:
    lines = _ocr_lines(image)
    titles = [line for line in lines if 145 <= line.x <= 325 and line.y >= 90]
    if not titles:
        raise VisualReadError("OCR 未识别到会话列表；请确认微信停留在聊天页且窗口未被遮挡")
    paired_rows = sum(any(18 <= other.y - line.y <= 40 for other in titles) for line in titles)
    if paired_rows < 2:
        raise VisualReadError("OCR 无法确认当前为聊天会话列表")
    badges = list(_red_components(image))
    sessions = {}
    for left, top, right, bottom in badges:
        badge_y = (top + bottom) / 2
        # The badge can sit above or beside the title; the preview is lower.
        near = [line for line in titles if badge_y - 30 <= line.y <= badge_y + 5]
        if not near:
            continue
        title = min(near, key=lambda line: abs(line.y - badge_y))
        # A Weixin unread badge sits on the avatar's upper-right edge. Red
        # pixels inside an avatar can look like a circular badge as well.
        if left < title.x - 30 or right > title.x + 12 or top > title.y + 7:
            continue
        preview = next((line.text for line in titles if 18 <= line.y - title.y <= 40), "")
        if not preview:
            raise VisualReadError("检测到未读会话但 OCR 未识别到消息预览")
        if title.text in sessions:
            raise VisualReadError("OCR 识别到重复会话名称，无法可靠匹配未读消息")
        sessions[title.text] = [{"消息内容": preview, "消息类型": "可见预览", "来源": "本机OCR"}]
    return {"status": "success", "count": len(sessions), "sessions": sessions,
            "source": "visual_ocr", "preview_only": True,
            "scope": "当前屏幕可见的会话；未滚动、未打开聊天、不改变未读状态"}


def _parse_visible_sessions(image, recent: str = "Today", chat_only: bool = False) -> dict:
    """Read the visible conversation rows when Weixin exposes no UIA tree.

    Only rows with a recognizable time marker can be filtered by date. A missing
    or ambiguous marker is omitted rather than presented as a recent session.
    """
    from datetime import datetime, timedelta

    from .dates import parse_wechat_datetime

    lines = _ocr_lines(image)
    rows = [line for line in lines if 145 <= line.x <= 325 and line.y >= 90]
    titles = [line for line in rows if any(18 <= other.y - line.y <= 40 for other in rows)]
    if not titles:
        raise VisualReadError("OCR 未识别到会话列表")
    now = datetime.now()
    start = {
        "Today": now.date(),
        "Yesterday": now.date() - timedelta(days=1),
        "Week": now.date() - timedelta(days=now.weekday()),
        "Month": now.date().replace(day=1),
        "Year": now.date().replace(month=1, day=1),
    }[recent]
    end = now.date() if recent != "Yesterday" else start
    sessions = []
    for title in titles:
        preview = next((line.text for line in rows if 18 <= line.y - title.y <= 40), "")
        if chat_only and not preview:
            continue
        marker = next((line.text for line in lines if 330 <= line.x <= 410 and abs(line.y - title.y) <= 9), "")
        if not marker:
            continue
        # A time-only marker always denotes today's conversation in Weixin.
        when = now if re.fullmatch(r"\d{1,2}:\d{2}", marker) else parse_wechat_datetime(marker, now=now)
        if when is None or not start <= when.date() <= end:
            continue
        sessions.append({"name": title.text, "last_time": marker, "last_message": preview})
    return {"status": "success", "recent": recent, "count": len(sessions),
            "sessions": sessions, "source": "visual_ocr", "preview_only": True,
            "scope": "当前屏幕可见的会话；未滚动、未打开聊天；无可识别时间的会话未计入"}


def read_visible_unread() -> dict:
    return _read_visible(_parse_visible_unread)


def read_visible_sessions(recent: str = "Today", chat_only: bool = False) -> dict:
    return _read_visible(lambda image: _parse_visible_sessions(image, recent, chat_only))


def _read_visible(parser) -> dict:
    import win32con
    import win32gui
    from PIL import ImageGrab
    from pywinauto import Desktop

    hwnd = win32gui.FindWindow("Qt51514QWindowIcon", "微信") or win32gui.FindWindow("Qt51514QWindowIcon", "Weixin")
    if not hwnd:
        raise VisualReadError("未找到微信主窗口")
    win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
    Desktop(backend="win32").window(handle=hwnd).set_focus()
    time.sleep(0.25)
    if win32gui.GetForegroundWindow() != hwnd:
        raise VisualReadError("微信窗口未能置于前台，无法可靠截屏")
    rect = win32gui.GetWindowRect(hwnd)
    if rect[2] - rect[0] < 420 or rect[3] - rect[1] < 350:
        raise VisualReadError("微信窗口过小，无法可靠识别会话栏")
    image = ImageGrab.grab(bbox=rect, all_screens=True)
    return parser(image)
