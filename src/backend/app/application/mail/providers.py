"""Outbound email + inbound sync ports for the Mail bounded context.

Kairos still owns the mail metadata (Subject, From, To, Body, Folder)
the same way it always has — the providers here are *connectors*, not
replacements. When a user "sends" a mail we persist it to the local
``sent`` folder **and**, if an ``EmailProvider`` is configured,
hand it to SMTP. On inbound, the IMAP adapter polls a remote mailbox
and writes new messages into ``inbox``.

Two adapters ship:

* :class:`SmtpEmailProvider` — uses ``aiosmtplib`` for async submission.
  Works against any SMTP server (Gmail, Fastmail, Postfix, Mailtrap).
* :class:`ImapInboxSync` — stdlib ``imaplib`` run on a worker thread.
  Good enough for "fetch the last N unread messages on a timer"; heavy
  IDLE/incremental sync would be a follow-up.

Both are *optional*: the existing local-only mail flow is unchanged
when providers aren't configured.
"""

from __future__ import annotations

import asyncio
import email
import email.mime.text
import imaplib
import logging
from dataclasses import dataclass
from datetime import datetime
from email.message import Message as EmailMessage
from typing import Protocol

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OutboundEmail:
    sender: str
    recipient: str
    subject: str
    body: str


@dataclass(frozen=True)
class InboundEmail:
    remote_uid: str
    sender: str
    recipient: str
    subject: str
    body: str
    sent_at: datetime


class EmailProvider(Protocol):
    """Port for anything that can deliver an outbound email."""

    async def send(self, message: OutboundEmail) -> None: ...


class InboundMailSync(Protocol):
    """Port for anything that can fetch unread inbound mail."""

    async def fetch_recent(self, limit: int = 50) -> list[InboundEmail]: ...


# ── Concrete adapters ───────────────────────────────────────────────


@dataclass(frozen=True)
class SmtpSettings:
    host: str
    port: int = 587
    username: str | None = None
    password: str | None = None
    use_tls: bool = True
    use_starttls: bool = True


class SmtpEmailProvider(EmailProvider):
    """Asynchronous SMTP submission via aiosmtplib.

    Reasonable defaults for Gmail/FastMail/Postfix/Mailtrap: STARTTLS on
    port 587, plain auth. Flip ``use_starttls=False`` and ``port=465``
    for implicit TLS.
    """

    def __init__(self, settings: SmtpSettings) -> None:
        self._settings = settings

    async def send(self, message: OutboundEmail) -> None:
        try:
            import aiosmtplib
        except ImportError as err:  # pragma: no cover
            raise RuntimeError(
                "SmtpEmailProvider requires the ``aiosmtplib`` package."
            ) from err

        msg = email.mime.text.MIMEText(message.body, "plain", "utf-8")
        msg["Subject"] = message.subject
        msg["From"] = message.sender
        msg["To"] = message.recipient

        s = self._settings
        await aiosmtplib.send(
            msg,
            hostname=s.host,
            port=s.port,
            username=s.username,
            password=s.password,
            use_tls=s.use_tls and not s.use_starttls,
            start_tls=s.use_starttls,
        )
        logger.info(
            "mail.smtp.sent",
            extra={
                "host": s.host,
                "recipient": message.recipient,
                "subject": message.subject,
            },
        )


@dataclass(frozen=True)
class ImapSettings:
    host: str
    port: int = 993
    username: str = ""
    password: str = ""
    mailbox: str = "INBOX"
    use_ssl: bool = True


def _parse_email(raw: bytes) -> InboundEmail:
    msg: EmailMessage = email.message_from_bytes(raw)
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                payload = part.get_payload(decode=True)
                if isinstance(payload, bytes):
                    body = payload.decode("utf-8", errors="replace")
                    break
    else:
        payload = msg.get_payload(decode=True)
        if isinstance(payload, bytes):
            body = payload.decode("utf-8", errors="replace")

    try:
        sent_at = email.utils.parsedate_to_datetime(msg.get("Date", "") or "")
    except (TypeError, ValueError):
        sent_at = datetime.utcnow()

    return InboundEmail(
        remote_uid=msg.get("Message-ID", "") or "",
        sender=msg.get("From", "") or "",
        recipient=msg.get("To", "") or "",
        subject=msg.get("Subject", "") or "(no subject)",
        body=body,
        sent_at=sent_at,
    )


class ImapInboxSync(InboundMailSync):
    """Blocking ``imaplib`` driven from a worker thread.

    Not a high-throughput sync engine — it's the minimum viable
    connector that lets the user see their inbox without leaving
    Kairos. For production-grade IMAP (IDLE, thread-safe long polling,
    incremental cursors) a dedicated worker is the right move; the
    port above is the seam.
    """

    def __init__(self, settings: ImapSettings) -> None:
        self._settings = settings

    async def fetch_recent(self, limit: int = 50) -> list[InboundEmail]:
        return await asyncio.to_thread(self._fetch_recent_blocking, limit)

    def _fetch_recent_blocking(self, limit: int) -> list[InboundEmail]:
        s = self._settings
        conn = imaplib.IMAP4_SSL(s.host, s.port) if s.use_ssl else imaplib.IMAP4(s.host, s.port)
        try:
            conn.login(s.username, s.password)
            conn.select(s.mailbox, readonly=True)
            typ, data = conn.search(None, "ALL")
            if typ != "OK" or not data or not data[0]:
                return []
            ids = data[0].split()[-limit:]
            out: list[InboundEmail] = []
            for mid in ids:
                typ, msg_data = conn.fetch(mid, "(RFC822)")
                if typ != "OK" or not msg_data:
                    continue
                raw = msg_data[0]
                if isinstance(raw, tuple) and isinstance(raw[1], bytes):
                    out.append(_parse_email(raw[1]))
            return out
        finally:
            try:
                conn.logout()
            except Exception:  # noqa: BLE001
                pass


class NullEmailProvider(EmailProvider):
    """No-op provider — the existing local-only behaviour."""

    async def send(self, message: OutboundEmail) -> None:
        logger.info("mail.null_provider.skipped", extra={"recipient": message.recipient})
