"""Přijaté zprávy."""

import datetime
from dataclasses import dataclass, field

from bs4 import BeautifulSoup

import api


def get_messages_download(days=31, unread_only=False, now=None):
    """Zprávy za posledních ``days`` dní, nejnovější první."""
    now = now or datetime.datetime.now()
    return api.get(
        "messages/received",
        {
            "DateFrom": api.api_date(now - datetime.timedelta(days=days)),
            "DateTo": api.api_date(now),
            "MessageReadStatus": "notRead" if unread_only else None,
        },
    )


@dataclass
class Message:
    message_id: str = ""
    sent: datetime.datetime = None
    read: bool = True
    sender: str = ""
    involve: str = ""
    title: str = ""
    text: str = ""
    attachments: list = field(default_factory=list)

    @property
    def send_date(self):
        return f"{self.sent.day}. {self.sent.month}. {self.sent.year}" if self.sent else ""

    @property
    def plain_text(self):
        """Tělo zprávy bez HTML, odstavce oddělené jedním prázdným řádkem."""
        soup = BeautifulSoup(self.text or "", "html.parser")
        lines = [line.strip() for line in soup.get_text("\n").splitlines()]
        out = []
        for line in lines:
            if line or (out and out[-1]):
                out.append(line)
        return "\n".join(out).strip()


def message_parser(data):
    messages = []
    for raw in data.get("messages") or []:
        messages.append(
            Message(
                message_id=raw.get("id") or "",
                sent=api.parse_date(raw.get("sentDate")),
                read=bool(raw.get("read")),
                sender=(raw.get("sender") or {}).get("name") or "",
                involve=raw.get("involve") or "",
                title=raw.get("title") or "",
                text=raw.get("text") or "",
                attachments=[
                    a.get("nameUser") or a.get("name") or "?"
                    for a in raw.get("attachments") or []
                ],
            )
        )
    return messages
