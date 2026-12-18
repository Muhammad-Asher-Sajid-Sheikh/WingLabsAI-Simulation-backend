import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


def send_password_reset_email(email: str, token: str) -> bool:
    reset_link = f"{settings.PASSWORD_RESET_URL}?token={token}"

    if not settings.SMTP_HOST:
        logger.warning("SMTP_HOST is not configured. Password reset link for %s: %s", email, reset_link)
        return True

    message = EmailMessage()
    message["Subject"] = "Reset your WingLabs AI LMS password"
    message["From"] = settings.EMAIL_FROM or settings.SMTP_USERNAME or "no-reply@localhost"
    message["To"] = email
    message.set_content(
        "A password reset was requested for your WingLabs account.\n\n"
        f"Reset your password: {reset_link}\n\n"
        "If you did not request this, you can ignore this email."
    )

    try:
        if settings.SMTP_PORT == 465:
            with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT) as smtp:
                if settings.SMTP_USERNAME:
                    smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                smtp.send_message(message)
        else:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as smtp:
                smtp.starttls()
                if settings.SMTP_USERNAME:
                    smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                smtp.send_message(message)
        return True
    except (smtplib.SMTPException, OSError) as exc:
        logger.error("Could not send password reset email to %s: %s", email, exc)
        return False
