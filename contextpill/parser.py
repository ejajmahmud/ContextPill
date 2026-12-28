from __future__ import annotations

from datetime import datetime
import re

from .models import ContextPill, Message


DATE_TIME = (
    r"^\[?(?P<date>\d{1,2}[/-]\d{1,2}[/-]\d{2,4})[, ]+"
    r"(?P<time>\d{1,2}:\d{2}(?:\s?[APap][Mm])?)"
)
NOTICE_STAMP = re.compile(DATE_TIME + r"(?:\]?\s*[-–]|\])\s*")
EXPORT_LINE = re.compile(
    DATE_TIME + r"\]?\s*[-–]\s*(?P<sender>[^:]{1,120}):\s?(?P<text>.*)$"
)
COMPACT_LINE = re.compile(
    r"^\[?(?P<time>\d{1,2}:\d{2}(?:\s?[APap][Mm])?)\]?\s+"
    r"(?P<sender>[^:]{1,120}):\s?(?P<text>.*)$"
)


def _normalize_timestamp(date: str | None, time: str) -> str:
    raw = f"{date or datetime.now().date().isoformat()} {time}".strip()
    for fmt in ("%d/%m/%Y %H:%M", "%m/%d/%Y %H:%M", "%d/%m/%y %H:%M",
                "%Y-%m-%d %H:%M", "%Y-%m-%d %I:%M %p", "%d/%m/%Y %I:%M %p",
                "%m/%d/%Y %I:%M %p"):
        try:
            return datetime.strptime(raw, fmt).astimezone().isoformat(timespec="minutes")
        except ValueError:
            continue
    return raw


def _system_notice(line: str) -> Message | None:
    """Keep the two recognized English notices available for review."""
    stamp = NOTICE_STAMP.match(line)
    text = (line[stamp.end():] if stamp else line).lstrip("\u200e\u200f").strip()
    if text != "Messages and calls are end-to-end encrypted.":
        # A continuation like "I added the logo" is ordinary message text.
        actor, added, member = text.partition(" added ")
        if not added or actor in {"I", "We"} or len(actor) > 120 or len(member) > 120:
            return None
        if not all(word.isalpha() and word.istitle() for word in actor.split() + member.split()):
            return None

    timestamp = _normalize_timestamp(stamp["date"], stamp["time"]) if stamp else ""
    return Message("System", timestamp, text, source="system", included=False, confidence=0.8)


def parse_chat_text(text: str, conversation: str = "Imported conversation") -> ContextPill:
    """Parse WhatsApp exports and a simple `[time] Sender: message` format."""
    messages: list[Message] = []
    current: Message | None = None
    for raw_line in text.replace("\r\n", "\n").split("\n"):
        line = raw_line.lstrip("\ufeff\u200e\u200f")
        match = EXPORT_LINE.match(line) or COMPACT_LINE.match(line)
        if match:
            data = match.groupdict()
            current = Message(
                sender=data["sender"].strip(),
                timestamp=_normalize_timestamp(data.get("date"), data["time"]),
                text=data["text"].strip(),
                source="import",
                confidence=0.98,
            )
            messages.append(current)
        elif notice := _system_notice(line):
            messages.append(notice)
            current = None
        elif current and line:
            current.text += "\n" + line
        elif line:
            current = Message("Unknown", "", line, source="import", confidence=0.45)
            messages.append(current)
    return ContextPill(title="Client amendments", conversation=conversation, messages=messages)

