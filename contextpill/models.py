from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
import hashlib
import json


def local_timezone() -> str:
    """Return the local system timezone label at creation/export time."""
    local = datetime.now().astimezone()
    return local.tzname() or str(local.tzinfo)


@dataclass(slots=True)
class Attachment:
    path: str
    kind: str = "image"
    caption: str = ""
    acquisition: str = "manual"

    @property
    def exists(self) -> bool:
        return Path(self.path).is_file()


@dataclass(slots=True)
class Message:
    sender: str
    timestamp: str
    text: str = ""
    direction: str = "incoming"
    attachments: list[Attachment] = field(default_factory=list)
    included: bool = True
    confidence: float = 1.0
    source: str = "manual"

    @property
    def identity(self) -> str:
        raw = "\x1f".join((self.sender, self.timestamp, self.text.strip()))
        return hashlib.sha256(raw.encode("utf-8", errors="replace")).hexdigest()[:16]


@dataclass(slots=True)
class ContextPill:
    title: str
    conversation: str
    messages: list[Message] = field(default_factory=list)
    project: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().astimezone().isoformat(timespec="seconds"))
    timezone: str = field(default_factory=local_timezone)
    notes: str = ""
    source_app: str = "WhatsApp Desktop"

    def included_messages(self) -> list[Message]:
        return [message for message in self.messages if message.included]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

