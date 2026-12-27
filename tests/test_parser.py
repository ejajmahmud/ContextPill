import pytest

from contextpill.parser import parse_chat_text
from contextpill.capture import _message_from_accessible_name


def test_parses_export_and_multiline():
    pill = parse_chat_text("10/12/2026, 10:14 - Rahim: Change the title\nAnd reduce spacing\n10/12/2026, 10:15 - Me: Okay")
    assert len(pill.messages) == 2
    assert pill.messages[0].sender == "Rahim"
    assert "reduce spacing" in pill.messages[0].text


def test_parses_compact_format():
    pill = parse_chat_text("[10:14 AM] Sarah: Replace the CTA")
    assert pill.messages[0].sender == "Sarah"
    assert pill.messages[0].text == "Replace the CTA"


def test_accessibility_message_preserves_attachment_type():
    message = _message_from_accessible_name("Rahim: Please review this Document 10:42 AM", 500)
    assert message is not None
    assert message.attachments[0].kind == "document"


@pytest.mark.parametrize(
    ("stamp", "expected"),
    [
        ("10/12/2026, 9:14:32 AM", "2026-12-10T09:14"),
        ("10/12/2026, 9:14:32\u202fPM", "2026-12-10T21:14"),
        ("10/12/2026, 21:14:32", "2026-12-10T21:14"),
        ("10/12/26, 9:14:32 PM", "2026-12-10T21:14"),
        ("10/12/26, 21:14:32", "2026-12-10T21:14"),
        ("12/25/26, 9:14:32 PM", "2026-12-25T21:14"),
    ],
)
def test_parses_iphone_export_dates(stamp, expected):
    pill = parse_chat_text(f"[{stamp}] Rahim: Make the header blue")
    assert len(pill.messages) == 1
    message = pill.messages[0]
    assert message.sender == "Rahim"
    assert message.text == "Make the header blue"
    assert message.timestamp.startswith(expected)


def test_iphone_export_keeps_messages_separate_and_multiline():
    pill = parse_chat_text(
        "[10/12/2026, 10:14:32 AM] Rahim: Change these:\r\n"
        "- title: bigger\r\n"
        "- see https://example.com\r\n"
        "\u200e[10/12/2026, 10:15:01 AM] Me: \u200eimage omitted\r\n"
    )
    assert [message.sender for message in pill.messages] == ["Rahim", "Me"]
    assert pill.messages[0].text == "Change these:\n- title: bigger\n- see https://example.com"
    assert pill.messages[1].text == "image omitted"


def test_parses_android_short_year_with_am_pm():
    pill = parse_chat_text("10/12/26, 9:14 pm - Rahim: Make the header blue")
    assert pill.messages[0].sender == "Rahim"
    assert pill.messages[0].timestamp.startswith("2026-12-10T21:14")
