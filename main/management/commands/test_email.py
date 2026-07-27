"""
Send a test email through the Resend API.

Usage:
  python manage.py test_email --to someone@example.com
  python manage.py test_email
"""

from django.conf import settings
from django.core.management.base import BaseCommand

from services.email_service import send_test_email


class Command(BaseCommand):
    help = "Send a test email through Resend. Prints SUCCESS or FAILURE."

    def add_arguments(self, parser):
        parser.add_argument(
            "--to",
            dest="to_email",
            default="",
            help="Recipient address (defaults to ADMIN_EMAIL).",
        )

    def handle(self, *args, **options):
        to_email = (
            (options.get("to_email") or "").strip()
            or (getattr(settings, "ADMIN_EMAIL", "") or "").strip()
            or "healing@singingbowlandgonghouse.com"
        )

        self.stdout.write("Email configuration (Resend):")
        self.stdout.write(
            f"  RESEND_API_KEY set = "
            f"{bool((getattr(settings, 'RESEND_API_KEY', '') or '').strip())}"
        )
        self.stdout.write(f"  DEFAULT_FROM_EMAIL = {settings.DEFAULT_FROM_EMAIL}")
        self.stdout.write(f"  ADMIN_EMAIL        = {settings.ADMIN_EMAIL}")
        self.stdout.write(f"  Recipient          = {to_email}")
        self.stdout.write("")

        ok = send_test_email(to_email)
        if ok:
            self.stdout.write(self.style.SUCCESS(f"SUCCESS — Test email sent to {to_email}"))
        else:
            self.stdout.write(
                self.style.ERROR(
                    f"FAILURE — Could not send test email to {to_email}. "
                    "Check RESEND_API_KEY and server logs."
                )
            )
