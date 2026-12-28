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


def test_system_notices_are_separate_and_excluded_by_default():
    pill = parse_chat_text(
        "10/12/2026, 10:14 - Rahim: Make the header blue\r\n"
        "\u200eRahim added Sara\r\n"
        "Messages and calls are end-to-end encrypted.\r\n"
        "10/12/2026, 10:15 - Sara: Looks good"
    )
    assert [m.text for m in pill.included_messages()] == ["Make the header blue", "Looks good"]
    assert [m.text for m in pill.messages if m.source == "system"] == [
        "Rahim added Sara", "Messages and calls are end-to-end encrypted."
    ]


def test_leading_notice_keeps_its_own_timestamp():
    pill = parse_chat_text(
        "[10/12/2026, 10:14 AM] \u200eMessages and calls are end-to-end encrypted.\n"
        "[10:15 AM] Sara: Hello"
    )
    notice, reply = pill.messages
    assert notice.timestamp.startswith("2026-12-10T10:14")
    assert notice.source == "system"
    assert pill.included_messages() == [reply]


def test_notice_ends_the_previous_multiline_message():
    pill = parse_chat_text(
        "[10:14] Rahim: Make the header blue\n"
        "and the footer green\n"
        "10/12/2026, 10:15 - Rahim added Sara\n"
        "Unattributed text"
    )
    before, notice, after = pill.messages
    assert before.text == "Make the header blue\nand the footer green"
    assert notice.source == "system"
    assert notice.timestamp.startswith("2026-12-10T10:15")
    assert notice.text == "Rahim added Sara"
    assert after.sender == "Unknown"
    assert after.included and after.text == "Unattributed text"


def test_sender_text_and_ordinary_continuations_are_not_notices():
    pill = parse_chat_text(
        "[10:14] Me: Rahim added Sara\n"
        "I added Sara\n"
        "Rahim added the logo\n"
        "[10:15] Sara: Messages and calls are end-to-end encrypted."
    )
    assert [m.text for m in pill.included_messages()] == [
        "Rahim added Sara\nI added Sara\nRahim added the logo",
        "Messages and calls are end-to-end encrypted.",
    ]


def test_accessibility_message_preserves_attachment_type():
    message = _message_from_accessible_name("Rahim: Please review this Document 10:42 AM", 500)
    assert message is not None
    assert message.attachments[0].kind == "document"

