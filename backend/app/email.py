"""
Outgoing email. Two backends, chosen by EMAIL_BACKEND:
  console - development only: the message is logged (and kept in `sent` for tests).
  smtp    - any SMTP server; free options: Gmail with an App Password, Brevo SMTP.
Production config refuses 'console' (see config.py), so codes are never exposed there.
"""
import logging
import smtplib
import ssl
from collections import deque
from email.message import EmailMessage

from .config import settings

log = logging.getLogger("campusconnect.email")
sent: deque[EmailMessage] = deque(maxlen=50)  # console backend only


def _build(to: str, subject: str, body: str) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = settings.email_from or "CampusConnect <no-reply@localhost>"
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    return msg


def _send_smtp(msg: EmailMessage) -> None:
    ctx = ssl.create_default_context()
    if settings.smtp_port == 465:
        with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, context=ctx, timeout=15) as s:
            s.login(settings.smtp_user, settings.smtp_password)
            s.send_message(msg)
    else:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as s:
            s.starttls(context=ctx)
            s.login(settings.smtp_user, settings.smtp_password)
            s.send_message(msg)


def send(to: str, subject: str, body: str) -> None:
    """Send one email. Errors are logged, never raised: callers run this in a background task."""
    msg = _build(to, subject, body)
    if settings.email_backend == "console":
        sent.append(msg)
        log.warning("[console email] to=%s subject=%s\n%s", to, subject, body)
        return
    try:
        _send_smtp(msg)
        log.info("Email sent to %s (%s)", to, subject)
    except Exception:  # noqa: BLE001 - the user can press "resend"; don't crash the worker
        log.exception("Failed to send email to %s", to)


def send_verification(to: str, code: str) -> None:
    minutes = settings.verify_code_ttl_minutes
    send(to, f"Your CampusConnect code: {code}",
         f"Your CampusConnect verification code is {code}\n\n"
         f"It expires in {minutes} minutes. If you didn't sign up, ignore this email.\n")
