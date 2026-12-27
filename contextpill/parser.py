from __future__ import annotations

from datetime import datetime
import re

from .models import ContextPill, Message


EXPORT_LINE = re.compile(
    r"^\[?(?P<date>\d{1,2}[/-]\d{1,2}[/-]\d{2,4})[, ]+"
    r"(?P<time>\d{1,2}:\d{2}(?:\s?[APap][Mm])?)\]?\s*[-–]\s*"
    r"(?P<sender>[^:]{1,120}):\s?(?P<text>.*)$"
)
# iPhone exports look like `[10/12/2026, 10:14:32 AM] Sender: message`.
IPHONE_LINE = re.compile(
    r"^\[(?P<date>\d{1,2}[/-]\d{1,2}[/-]\d{2,4})[, ]+"
    r"(?P<time>\d{1,2}:\d{2}(?::\d{2})?(?:\s?[APap][Mm])?)\]\s*"
    r"(?P<sender>[^:]{1,120}):\s?(?P<text>.*)$"
)
COMPACT_LINE = re.compile(
    r"^\[?(?P<time>\d{1,2}:\d{2}(?:\s?[APap][Mm])?)\]?\s+"
    r"(?P<sender>[^:]{1,120}):\s?(?P<text>.*)$"
)
# Day-first dates are tried before month-first ones, so 10/12 means 10 December.
DATE_FORMATS = ("%d/%m/%Y", "%m/%d/%Y", "%d/%m/%y", "%m/%d/%y", "%Y-%m-%d")
TIME_FORMATS = ("%H:%M", "%I:%M %p", "%H:%M:%S", "%I:%M:%S %p")


def _normalize_timestamp(date: str | None, time: str) -> str:
    raw = f"{date or datetime.now().date().isoformat()} {time}".strip()
    for fmt in (f"{d} {t}" for d in DATE_FORMATS for t in TIME_FORMATS):
        try:
            return datetime.strptime(raw, fmt).astimezone().isoformat(timespec="minutes")
        except ValueError:
            continue
    return raw


def parse_chat_text(text: str, conversation: str = "Imported conversation") -> ContextPill:
    """Parse WhatsApp exports and a simple `[time] Sender: message` format."""
    messages: list[Message] = []
    current: Message | None = None
    for raw_line in text.replace("\r\n", "\n").split("\n"):
        line = raw_line.lstrip("\ufeff\u200e\u200f")
        match = EXPORT_LINE.match(line) or IPHONE_LINE.match(line) or COMPACT_LINE.match(line)
        if match:
            data = match.groupdict()
            current = Message(
                sender=data["sender"].strip(),
                timestamp=_normalize_timestamp(data.get("date"), data["time"]),
                text=data["text"].lstrip("\u200e\u200f").strip(),
                source="import",
                confidence=0.98,
            )
            messages.append(current)
        elif current and line:
            current.text += "\n" + line
        elif line:
            current = Message("Unknown", "", line, source="import", confidence=0.45)
            messages.append(current)
    return ContextPill(title="Client amendments", conversation=conversation, messages=messages)

