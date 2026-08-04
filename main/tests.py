import os
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest import mock

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, TestCase
from django.urls import reverse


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


class SettingsDatabaseConfigTests(SimpleTestCase):
    """Regression coverage for production database configuration."""

    def _load_settings_module(self, relative_path: str, **env):
        settings_path = Path(__file__).resolve().parents[1] / relative_path
        spec = spec_from_file_location(f"test_{settings_path.stem}", settings_path)
        module = module_from_spec(spec)

        with (
            mock.patch("dotenv.load_dotenv", return_value=False),
            mock.patch.dict(os.environ, env, clear=True),
        ):
            assert spec.loader is not None
            spec.loader.exec_module(module)

        return module

    def test_debug_settings_default_to_sqlite(self):
        module = self._load_settings_module(
            "SingingBallAndGongHouse/settings.py",
            DEBUG="1",
        )

        self.assertEqual(
            module.DATABASES["default"]["ENGINE"],
            "django.db.backends.sqlite3",
        )
        self.assertEqual(
            Path(module.DATABASES["default"]["NAME"]).name,
            "db.sqlite3",
        )

    def test_production_settings_require_database_url(self):
        with self.assertRaisesMessage(
            ImproperlyConfigured,
            "DATABASE_URL is required when DEBUG=False",
        ):
            self._load_settings_module(
                "SingingBallAndGongHouse/settings.py",
                DEBUG="0",
                SECRET_KEY="test-secret",
                RESEND_API_KEY="re_test_key",
            )

    def test_production_settings_use_database_url(self):
        module = self._load_settings_module(
            "SingingBallAndGongHouse/settings.py",
            DEBUG="0",
            SECRET_KEY="test-secret",
            RESEND_API_KEY="re_test_key",
            ALLOWED_HOSTS="example.com",
            DATABASE_URL="postgres://dbuser:dbpass@db.example.com:5432/singing",
        )

        self.assertEqual(
            module.DATABASES["default"]["ENGINE"],
            "django.db.backends.postgresql",
        )
        self.assertEqual(module.DATABASES["default"]["NAME"], "singing")
        self.assertEqual(module.DATABASES["default"]["HOST"], "db.example.com")

    def test_settings_production_requires_database_url(self):
        with self.assertRaisesMessage(
            ImproperlyConfigured,
            "DATABASE_URL is required for production settings.",
        ):
            self._load_settings_module(
                "SingingBallAndGongHouse/settings_production.py",
                SECRET_KEY="test-secret",
                RESEND_API_KEY="re_test_key",
                ALLOWED_HOSTS="example.com",
            )
