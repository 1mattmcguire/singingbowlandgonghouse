"""
Resend-based email service for booking confirmations and admin notifications.

All public functions return True/False, log failures, and never raise to callers.
Booking saves must never depend on email success.
"""

from __future__ import annotations

import logging
import re
from threading import Thread

import resend
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.template.loader import render_to_string
from django.utils.html import strip_tags

logger = logging.getLogger(__name__)

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

CONFIRMATION_SUBJECT = "Booking Confirmation - Singing Bowl & Gong House"
NOTIFICATION_SUBJECT = "New Booking Received"
TEST_SUBJECT = "Test Email — Singing Bowl & Gong House"


def send_booking_confirmation(booking) -> bool:
    """Send HTML booking confirmation to the customer via Resend."""
    try:
        recipient = (getattr(booking, "email", None) or "").strip()
        if not _is_valid_recipient(recipient, context="customer confirmation"):
            return False

        context = _booking_context(booking)
        html_body = render_to_string("emails/booking_confirmation.html", context)
        text_body = _plain_text("emails/booking_confirmation.txt", context, html_body)

        ok = _send_resend(
            to_email=recipient,
            subject=CONFIRMATION_SUBJECT,
            html_body=html_body,
            text_body=text_body,
            kind="customer_confirmation",
            booking_id=getattr(booking, "pk", None),
        )
        if ok:
            logger.info(
                "Customer email sent. booking_id=%s recipient=%s",
                getattr(booking, "pk", None),
                recipient,
            )
        return ok
    except Exception:
        logger.exception(
            "Customer confirmation email failed. booking_id=%s",
            getattr(booking, "pk", None),
        )
        return False


def send_admin_booking_notification(booking) -> bool:
    """Send HTML admin notification via Resend."""
    try:
        admin_to = (
            (getattr(settings, "ADMIN_EMAIL", None) or "").strip()
            or "healing@singingbowlandgonghouse.com"
        )
        if not _is_valid_recipient(admin_to, context="admin notification"):
            return False

        context = _booking_context(booking)
        html_body = render_to_string(
            "emails/booking_admin_notification.html", context
        )
        text_body = _plain_text(
            "emails/booking_admin_notification.txt", context, html_body
        )

        ok = _send_resend(
            to_email=admin_to,
            subject=NOTIFICATION_SUBJECT,
            html_body=html_body,
            text_body=text_body,
            kind="admin_notification",
            booking_id=getattr(booking, "pk", None),
        )
        if ok:
            logger.info(
                "Admin email sent. booking_id=%s recipient=%s",
                getattr(booking, "pk", None),
                admin_to,
            )
        return ok
    except Exception:
        logger.exception(
            "Admin notification email failed. booking_id=%s",
            getattr(booking, "pk", None),
        )
        return False


def send_test_email(recipient: str) -> bool:
    """Send a simple HTML test email via Resend. Returns True/False."""
    try:
        to_email = (recipient or "").strip()
        if not _is_valid_recipient(to_email, context="test email"):
            return False

        html_body = (
            "<html><body>"
            "<h2>Resend Test Email</h2>"
            "<p>This message was sent through the Resend API from "
            "Singing Bowl &amp; Gong House.</p>"
            "<p>If you received this, transactional email is working.</p>"
            "</body></html>"
        )
        text_body = (
            "Resend Test Email\n\n"
            "This message was sent through the Resend API from "
            "Singing Bowl & Gong House.\n"
            "If you received this, transactional email is working.\n"
        )
        return _send_resend(
            to_email=to_email,
            subject=TEST_SUBJECT,
            html_body=html_body,
            text_body=text_body,
            kind="test_email",
        )
    except Exception:
        logger.exception("Test email failed. recipient=%s", recipient)
        return False


def send_booking_emails(booking) -> dict:
    """
    Send admin notification + customer confirmation.
    Returns {"admin": bool, "customer": bool}.
    """
    booking_id = getattr(booking, "pk", None)
    logger.info(
        "Booking created — starting dual-email send (Resend). booking_id=%s",
        booking_id,
    )

    admin_ok = send_admin_booking_notification(booking)
    customer_ok = send_booking_confirmation(booking)

    if admin_ok and customer_ok:
        logger.info("Booking emails complete. booking_id=%s", booking_id)
    else:
        logger.warning(
            "Booking emails incomplete. booking_id=%s admin=%s customer=%s",
            booking_id,
            admin_ok,
            customer_ok,
        )
    return {"admin": admin_ok, "customer": customer_ok}


def send_booking_emails_async(booking) -> None:
    """Fire-and-forget dual email via background thread (no Celery)."""
    Thread(
        target=_async_worker,
        args=(booking,),
        daemon=True,
        name=f"booking-email-{getattr(booking, 'pk', 'unknown')}",
    ).start()


# ---------------------------------------------------------------------------
# Internals
# ---------------------------------------------------------------------------


def _async_worker(booking) -> None:
    try:
        logger.info(
            "Email sending started (async/Resend). booking_id=%s",
            getattr(booking, "pk", None),
        )
        send_booking_emails(booking)
        logger.info(
            "Email sending finished (async/Resend). booking_id=%s",
            getattr(booking, "pk", None),
        )
    except Exception:
        logger.exception(
            "Async email worker failed. booking_id=%s",
            getattr(booking, "pk", None),
        )


def _api_key_configured() -> bool:
    key = (getattr(settings, "RESEND_API_KEY", None) or "").strip()
    if not key or key in {"", "your-resend-api-key", "re_xxxx"}:
        logger.error(
            "Email not sent — RESEND_API_KEY is missing or placeholder. from=%s",
            getattr(settings, "DEFAULT_FROM_EMAIL", None),
        )
        return False
    return True


def _from_address() -> str:
    from_email = (
        (getattr(settings, "DEFAULT_FROM_EMAIL", None) or "").strip()
        or "healing@singingbowlandgonghouse.com"
    )
    # Resend accepts "Name <email@domain>" or bare email.
    if "<" in from_email:
        return from_email
    return f"Singing Bowl & Gong House <{from_email}>"


def _send_resend(
    *,
    to_email: str,
    subject: str,
    html_body: str,
    text_body: str,
    kind: str,
    booking_id=None,
) -> bool:
    if not _api_key_configured():
        return False

    try:
        resend.api_key = settings.RESEND_API_KEY.strip()
        params = {
            "from": _from_address(),
            "to": [to_email],
            "subject": subject,
            "html": html_body,
            "text": text_body,
        }
        logger.info(
            "Sending %s via Resend from=%s to=%s subject=%s booking_id=%s",
            kind,
            params["from"],
            to_email,
            subject,
            booking_id,
        )
        result = resend.Emails.send(params)
        message_id = None
        if isinstance(result, dict):
            message_id = result.get("id")
        else:
            message_id = getattr(result, "id", None)
        logger.info(
            "Email sent successfully via Resend. kind=%s recipient=%s "
            "message_id=%s booking_id=%s",
            kind,
            to_email,
            message_id,
            booking_id,
        )
        return True
    except Exception:
        logger.exception(
            "Resend email failed. kind=%s recipient=%s booking_id=%s",
            kind,
            to_email,
            booking_id,
        )
        return False


def _plain_text(template_name: str, context: dict, html_fallback: str) -> str:
    try:
        return render_to_string(template_name, context)
    except Exception:
        return strip_tags(html_fallback)


def _display(value, fallback="Not provided"):
    if value is None:
        return fallback
    if isinstance(value, str) and not value.strip():
        return fallback
    return value


def _service_label(booking) -> str:
    raw = getattr(booking, "service", None)
    if not raw:
        return "Not provided"
    choices = dict(getattr(booking.__class__, "SERVICE_TYPE_CHOICES", []))
    return choices.get(raw, raw)


def _number_of_people(booking) -> str:
    session = (getattr(booking, "session_type", None) or "").strip()
    if session == "One to One":
        return "1 (One to One)"
    if session == "Group Session":
        return "Group (to be confirmed)"
    if session:
        return session
    return "Not specified"


def _booking_context(booking) -> dict:
    created = getattr(booking, "created_at", None)
    if created is not None:
        try:
            created_str = created.strftime("%Y-%m-%d %H:%M:%S %Z").strip() or (
                created.strftime("%Y-%m-%d %H:%M:%S")
            )
        except Exception:
            created_str = str(created)
    else:
        created_str = "Not available"

    booking_date = getattr(booking, "booking_date", None)
    booking_date_str = (
        booking_date.strftime("%Y-%m-%d") if booking_date else "Not provided"
    )

    business_email = (
        (getattr(settings, "DEFAULT_FROM_EMAIL", None) or "").strip()
        or (getattr(settings, "ADMIN_EMAIL", None) or "").strip()
        or "healing@singingbowlandgonghouse.com"
    )
    business_whatsapp = (
        getattr(settings, "ADMIN_WHATSAPP_NUMBER", "") or ""
    ).strip()

    return {
        "booking_id": getattr(booking, "pk", None) or "N/A",
        "customer_name": _display(getattr(booking, "name", None)),
        "customer_email": _display(getattr(booking, "email", None)),
        "customer_phone": _display(getattr(booking, "phone", None)),
        "booking_date": booking_date_str,
        "booking_time": "To be confirmed",
        "service": _service_label(booking),
        "session_type": _display(getattr(booking, "session_type", None)),
        "number_of_people": _number_of_people(booking),
        "course_selection": getattr(booking, "course_selection", None) or "",
        "notes": getattr(booking, "message", None) or "",
        "message": getattr(booking, "message", None) or "",
        "age": getattr(booking, "age", None) or "",
        "medical_condition": getattr(booking, "medical_condition", None) or "",
        "created_at": created_str,
        "business_email": business_email,
        "business_whatsapp": business_whatsapp,
    }


def _is_valid_recipient(email: str, context: str = "") -> bool:
    if not email:
        logger.warning(
            "Email not sent — recipient empty (%s).",
            context or "unknown",
        )
        return False
    if not _EMAIL_RE.match(email):
        logger.warning(
            "Email not sent — invalid email format (%s): %s",
            context or "unknown",
            email,
        )
        return False
    try:
        validate_email(email)
    except ValidationError:
        logger.warning(
            "Email not sent — failed Django email validation (%s): %s",
            context or "unknown",
            email,
        )
        return False
    return True


# Backward-compatible class facade used by older imports.
class EmailService:
    """Compatibility wrapper around module-level Resend helpers."""

    send_booking_confirmation = staticmethod(send_booking_confirmation)
    send_booking_notification = staticmethod(send_admin_booking_notification)
    send_admin_booking_notification = staticmethod(send_admin_booking_notification)
    send_test_email = staticmethod(send_test_email)
    send_booking_emails = staticmethod(send_booking_emails)
    send_booking_emails_async = staticmethod(send_booking_emails_async)
