"""
Deprecated alias — use ``python manage.py test_email`` instead.

Kept so older deploy scripts that call send_test_email still work.
"""

from django.conf import settings
from django.core.management.base import BaseCommand

from services.email_service import send_test_email


class Command(BaseCommand):
    help = "Alias for test_email — send a Resend test message."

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
        self.stdout.write(
            self.style.WARNING(
                "Note: prefer `python manage.py test_email --to ...`"
            )
        )
        ok = send_test_email(to_email)
        if ok:
            self.stdout.write(self.style.SUCCESS(f"SUCCESS — sent to {to_email}"))
        else:
            self.stdout.write(self.style.ERROR(f"FAILURE — could not send to {to_email}"))
