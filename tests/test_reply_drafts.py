"""Sending gates: a rejected or failed confirmation must never retry a send."""

import time

import pytest

from wechat_mcp import reply_drafts


def _pending(draft_id="test-draft"):
    reply_drafts._drafts.clear()
    reply_drafts._drafts[draft_id] = {
        "username": "wxid_target", "to_user": "Target", "message": "Hello",
        "created": time.time(), "state": "pending",
    }
    return draft_id


def test_confirmation_phrase_required_before_sender_is_called():
    draft_id = _pending()
    calls = []
    with pytest.raises(ValueError, match="明确确认"):
        reply_drafts.confirm(draft_id, "yes", lambda *args: calls.append(args))
    assert calls == []
    assert reply_drafts._drafts[draft_id]["state"] == "pending"


def test_failed_send_consumes_draft_and_cannot_retry(monkeypatch):
    draft_id = _pending()

    class DB:
        def get_messages(self, _user, limit):
            return []

    monkeypatch.setattr(reply_drafts, "WeChatDB", DB)
    calls = []

    def fail(*args):
        calls.append(args)
        raise RuntimeError("UI unavailable")

    with pytest.raises(RuntimeError, match="UI unavailable"):
        reply_drafts.confirm(draft_id, "确认发送", fail)
    with pytest.raises(ValueError, match="已使用"):
        reply_drafts.confirm(draft_id, "确认发送", fail)
    assert len(calls) == 1
