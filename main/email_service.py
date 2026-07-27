"""
Compatibility shim.

Canonical Resend email service lives in ``services.email_service``.
This module re-exports the same API so existing ``main.email_service``
imports keep working.
"""

from services.email_service import (  # noqa: F401
    EmailService,
    send_admin_booking_notification,
    send_booking_confirmation,
    send_booking_emails,
    send_booking_emails_async,
    send_test_email,
)

__all__ = [
    "EmailService",
    "send_admin_booking_notification",
    "send_booking_confirmation",
    "send_booking_emails",
    "send_booking_emails_async",
    "send_test_email",
]
