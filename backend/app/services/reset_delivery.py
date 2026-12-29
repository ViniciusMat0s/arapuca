"""STARTTLS email delivery for password-reset links; never logs bearer tokens."""

import asyncio
import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import Settings
from app.services.authentication import PasswordResetDelivery


class SmtpPasswordResetDelivery(PasswordResetDelivery):
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def send_reset(self, email: str, token: str) -> None:
        await asyncio.to_thread(self._send, email, token)

    def _send(self, email: str, token: str) -> None:
        settings = self._settings
        if (
            settings.password_reset_public_url is None
            or settings.smtp_host is None
            or settings.smtp_from_address is None
        ):
            raise RuntimeError("Password reset delivery is not configured")
        link = f"{str(settings.password_reset_public_url).rstrip('#')}#token={token}"
        message = EmailMessage()
        message["Subject"] = "Distributed AuthLab access recovery"
        message["From"] = settings.smtp_from_address
        message["To"] = email
        message.set_content(
            "A password recovery was requested for this account.\n\n"
            f"Use this one-time link within 20 minutes: {link}\n\n"
            "If you did not request this, ignore this message."
        )
        context = ssl.create_default_context()
        with smtplib.SMTP(
            settings.smtp_host, settings.smtp_port, timeout=settings.smtp_timeout_seconds
        ) as client:
            client.ehlo()
            client.starttls(context=context)
            client.ehlo()
            if settings.smtp_username is not None and settings.smtp_password is not None:
                client.login(
                    settings.smtp_username.get_secret_value(),
                    settings.smtp_password.get_secret_value(),
                )
            client.send_message(message)
