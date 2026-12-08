from unittest import mock

from app import email as mail
from app.config import settings


def test_console_backend_records_message():
    mail.send_verification("a@demo.edu", "123456")
    msg = mail.sent[-1]
    assert msg["To"] == "a@demo.edu" and "123456" in msg.get_content()


def test_smtp_backend_uses_starttls_and_login(monkeypatch):
    monkeypatch.setattr(settings, "email_backend", "smtp")
    monkeypatch.setattr(settings, "smtp_user", "me@gmail.com")
    monkeypatch.setattr(settings, "smtp_password", "app-pass")
    monkeypatch.setattr(settings, "email_from", "me@gmail.com")
    with mock.patch("smtplib.SMTP") as smtp:
        mail.send_verification("student@demo.edu", "654321")
    server = smtp.return_value.__enter__.return_value
    server.starttls.assert_called_once()
    server.login.assert_called_once_with("me@gmail.com", "app-pass")
    sent_msg = server.send_message.call_args.args[0]
    assert sent_msg["To"] == "student@demo.edu" and "654321" in sent_msg.get_content()


def test_smtp_failure_is_logged_not_raised(monkeypatch, caplog):
    monkeypatch.setattr(settings, "email_backend", "smtp")
    with mock.patch("smtplib.SMTP", side_effect=OSError("network down")):
        mail.send("x@demo.edu", "s", "b")  # must not raise
    assert "Failed to send email" in caplog.text
