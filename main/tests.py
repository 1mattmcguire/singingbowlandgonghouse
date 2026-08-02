import importlib.util
from pathlib import Path
import uuid
from unittest import mock

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

SETTINGS_PATH = Path(__file__).resolve().parent.parent / "SingingBallAndGongHouse" / "settings.py"


def load_settings_module(env):
    module_name = f"settings_under_test_{uuid.uuid4().hex}"
    spec = importlib.util.spec_from_file_location(module_name, SETTINGS_PATH)
    module = importlib.util.module_from_spec(spec)

    if spec.loader is None:
        raise AssertionError("Could not load settings module for testing.")

    with mock.patch.dict("os.environ", env, clear=True), mock.patch(
        "dotenv.load_dotenv",
        return_value=False,
    ):
        spec.loader.exec_module(module)

    return module


class BookingViewTests(TestCase):
    """Regression tests for the public booking view."""

    def test_booking_get_returns_200(self):
        """GET /booking/ must render the form and not 500.

        Previously the view fell off the end of the function for GET requests
        and returned None, which Django converts into a 500 ValueError. The
        URL is also listed in sitemap.xml, so search engine crawlers were
        hitting the same crash.
        """
        response = self.client.get(reverse("main:booking"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "main/booking.html")
        self.assertIn("form", response.context)

    def test_booking_post_invalid_returns_200(self):
        """POST with an invalid (empty) payload must re-render the form, not 500."""
        response = self.client.post(reverse("main:booking"), data={})
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "main/booking.html")


class SettingsSafetyTests(SimpleTestCase):
    """Regression tests for production-safe settings bootstrapping."""

    def test_debug_mode_keeps_local_sqlite_fallback(self):
        settings_module = load_settings_module({"DEBUG": "1"})

        self.assertEqual(
            settings_module.DATABASES["default"]["ENGINE"],
            "django.db.backends.sqlite3",
        )
        self.assertEqual(
            settings_module.DATABASES["default"]["NAME"],
            SETTINGS_PATH.parent.parent / "db.sqlite3",
        )
        self.assertEqual(settings_module.ALLOWED_HOSTS, ["127.0.0.1", "localhost"])

    def test_production_requires_database_url(self):
        with self.assertRaisesMessage(
            ImproperlyConfigured,
            "DATABASE_URL is required when DEBUG=False",
        ):
            load_settings_module(
                {
                    "DEBUG": "0",
                    "SECRET_KEY": "test-secret",
                    "ALLOWED_HOSTS": "example.com",
                    "RESEND_API_KEY": "re_test_key",
                }
            )

    def test_production_requires_allowed_hosts(self):
        with self.assertRaisesMessage(
            ImproperlyConfigured,
            "ALLOWED_HOSTS is required when DEBUG=False",
        ):
            load_settings_module(
                {
                    "DEBUG": "0",
                    "SECRET_KEY": "test-secret",
                    "RESEND_API_KEY": "re_test_key",
                    "DATABASE_URL": "sqlite:////tmp/production-check.sqlite3",
                }
            )

    def test_production_parses_database_url_and_proxy_header(self):
        settings_module = load_settings_module(
            {
                "DEBUG": "0",
                "SECRET_KEY": "test-secret",
                "ALLOWED_HOSTS": "example.com,www.example.com",
                "RESEND_API_KEY": "re_test_key",
                "DATABASE_URL": "sqlite:////tmp/production-check.sqlite3",
            }
        )

        self.assertEqual(
            settings_module.DATABASES["default"]["ENGINE"],
            "django.db.backends.sqlite3",
        )
        self.assertEqual(
            settings_module.DATABASES["default"]["NAME"],
            "/tmp/production-check.sqlite3",
        )
        self.assertEqual(
            settings_module.SECURE_PROXY_SSL_HEADER,
            ("HTTP_X_FORWARDED_PROTO", "https"),
        )
        self.assertTrue(settings_module.SECURE_SSL_REDIRECT)
