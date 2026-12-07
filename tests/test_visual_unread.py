from PIL import Image, ImageDraw

from wechat_mcp import visual_unread


def test_visual_badge_matches_title_and_preview_without_opening_chat(monkeypatch):
    image = Image.new("RGB", (420, 300), "white")
    draw = ImageDraw.Draw(image)
    draw.ellipse((140, 94, 152, 106), fill=(240, 40, 40))
    draw.ellipse((100, 180, 144, 224), fill=(240, 40, 40))  # red avatar, not a badge
    monkeypatch.setattr(visual_unread, "_ocr_lines", lambda _image: [
        visual_unread.TextLine(156, 100, "测试会话"),
        visual_unread.TextLine(157, 128, "未读预览"),
        visual_unread.TextLine(156, 180, "其他会话"),
        visual_unread.TextLine(157, 208, "其他预览"),
    ])

    result = visual_unread._parse_visible_unread(image)

    assert result["count"] == 1
    assert result["sessions"]["测试会话"][0]["消息内容"] == "未读预览"
    assert result["preview_only"] is True


def test_red_avatar_detail_does_not_count_as_unread(monkeypatch):
    image = Image.new("RGB", (420, 300), "white")
    draw = ImageDraw.Draw(image)
    draw.ellipse((101, 104, 113, 116), fill=(240, 40, 40))
    monkeypatch.setattr(visual_unread, "_ocr_lines", lambda _image: [
        visual_unread.TextLine(156, 100, "测试会话"),
        visual_unread.TextLine(157, 128, "预览"),
        visual_unread.TextLine(156, 180, "其他会话"),
        visual_unread.TextLine(157, 208, "其他预览"),
    ])
    assert visual_unread._parse_visible_unread(image)["count"] == 0


def test_visible_sessions_only_include_rows_with_recognized_recent_time(monkeypatch):
    image = Image.new("RGB", (420, 300), "white")
    monkeypatch.setattr(visual_unread, "_ocr_lines", lambda _image: [
        visual_unread.TextLine(156, 100, "会话一"),
        visual_unread.TextLine(157, 128, "消息预览一"),
        visual_unread.TextLine(337, 101, "12:34"),
        visual_unread.TextLine(156, 180, "会话二"),
        visual_unread.TextLine(157, 208, "消息预览二"),
    ])

    result = visual_unread._parse_visible_sessions(image, "Today")

    assert result["count"] == 1
    assert result["sessions"] == [{"name": "会话一", "last_time": "12:34", "last_message": "消息预览一"}]
    assert result["preview_only"] is True
