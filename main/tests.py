import io

from django.core.management.base import OutputWrapper
from django.test import TestCase
from django.urls import reverse

from .management.commands.sync_handpan_gallery import Command
from .models import Instrument, InstrumentCategory, InstrumentSubcategory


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


class SyncHandpanGallerySelectionTests(TestCase):
    def setUp(self):
        self.stderr = io.StringIO()
        self.command = Command()
        self.command.stderr = OutputWrapper(self.stderr)

        self.handpan_category = InstrumentCategory.objects.create(
            name="Handpans",
            slug="handpans",
        )
        self.handpan_subcategory = InstrumentSubcategory.objects.create(
            category=self.handpan_category,
            name="Handpans",
            slug="handpans",
        )
        self.other_category = InstrumentCategory.objects.create(
            name="Accessories",
            slug="accessories",
        )
        self.other_subcategory = InstrumentSubcategory.objects.create(
            category=self.other_category,
            name="Accessories",
            slug="accessories",
        )

    def make_instrument(self, name, subcategory):
        return Instrument.objects.create(
            subcategory=subcategory,
            name=name,
            description=f"{name} description",
            image="",
        )

    def test_ignores_non_handpan_subcategories_even_if_name_matches(self):
        self.make_instrument("Handpan Travel Case", self.other_subcategory)
        expected = self.make_instrument("Handpan", self.handpan_subcategory)

        selected = self.command._get_target_instrument()

        self.assertEqual(selected, expected)

    def test_prefers_canonical_seed_name_when_multiple_handpans_exist(self):
        self.make_instrument("Custom Handpan", self.handpan_subcategory)
        expected = self.make_instrument(
            "Handpan - Harmonic Series",
            self.handpan_subcategory,
        )

        selected = self.command._get_target_instrument()

        self.assertEqual(selected, expected)

    def test_refuses_ambiguous_handpan_selection_without_explicit_id(self):
        self.make_instrument("Custom Handpan A", self.handpan_subcategory)
        self.make_instrument("Custom Handpan B", self.handpan_subcategory)

        selected = self.command._get_target_instrument()

        self.assertIsNone(selected)
        self.assertIn(
            "Multiple Handpan instruments found",
            self.stderr.getvalue(),
        )
