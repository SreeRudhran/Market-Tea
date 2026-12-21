"""Messaging senders for the Market Tea daily digest.

- TelegramSender: real Bot API sender via `httpx` when TELEGRAM_BOT_TOKEN and
  TELEGRAM_CHAT_ID are configured.
- WhatsAppSenderStub: interface implementation with clear TODOs and setup notes
  (does NOT fake a working WhatsApp integration).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import httpx

from backend.app.config import settings


@dataclass
class SendResult:
    channel: str
    sent: bool
    detail: str


class DigestSender(ABC):
    """Abstract interface for outbound digest channels."""

    channel: str = "base"

    @abstractmethod
    def send(self, text: str) -> SendResult:
        """Send a plain-text daily digest message."""


class TelegramSender(DigestSender):
    """Send plain-text digest via the Telegram Bot API."""

    channel = "telegram"

    def __init__(
        self,
        bot_token: str | None = None,
        chat_id: str | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.bot_token = bot_token if bot_token is not None else settings.telegram_bot_token
        self.chat_id = chat_id if chat_id is not None else settings.telegram_chat_id
        self._http_client = http_client

    @property
    def is_configured(self) -> bool:
        return bool(self.bot_token and self.chat_id)

    def send(self, text: str) -> SendResult:
        if not self.is_configured:
            return SendResult(
                channel=self.channel,
                sent=False,
                detail="Telegram not configured (set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID).",
            )
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "disable_web_page_preview": True,
        }
        try:
            if self._http_client is not None:
                resp = self._http_client.post(url, json=payload)
            else:
                with httpx.Client(timeout=10.0) as client:
                    resp = client.post(url, json=payload)
            resp.raise_for_status()
            return SendResult(channel=self.channel, sent=True, detail="Digest sent to Telegram.")
        except Exception as exc:
            return SendResult(
                channel=self.channel,
                sent=False,
                detail=f"Telegram send failed: {type(exc).__name__}",
            )


class WhatsAppSenderStub(DigestSender):
    """Placeholder for WhatsApp delivery — intentionally NOT faked.

    TODO to implement for production:
      1. Choose a provider: Meta WhatsApp Cloud API or Twilio WhatsApp Business API.
      2. Add env vars: WHATSAPP_API_TOKEN, WHATSAPP_PHONE_NUMBER_ID, WHATSAPP_RECIPIENT.
      3. POST template/text payload to the Graph API endpoint:
         `https://graph.facebook.com/v21.0/{phone_number_id}/messages`
      4. Respect 24-hour customer service window rules for free-form text messages.
    """

    channel = "whatsapp"

    def send(self, text: str) -> SendResult:
        return SendResult(
            channel=self.channel,
            sent=False,
            detail=(
                "WhatsApp sender is a stub (not implemented). "
                "Copy the digest from the dashboard or configure Telegram instead."
            ),
        )
