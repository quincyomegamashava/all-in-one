import logging
import smtplib
from email.message import EmailMessage

from app.config import get_settings

log = logging.getLogger("app.mail")


def send_email(to: str, subject: str, body: str) -> str:
    settings = get_settings()
    if not settings.smtp_configured:
        return "disabled"
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_from or settings.smtp_user
    message["To"] = to
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
            if settings.smtp_tls:
                smtp.starttls()
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(message)
        return "sent"
    except Exception:
        log.warning("email send failed to %s", to)
        return "failed"
