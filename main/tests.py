import json
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from main.models import (
    Instrument,
    InstrumentCategory,
    InstrumentImage,
    InstrumentSubcategory,
)
from main.templatetags.main_extras import instrument_gallery_images, instrument_json


def _uploaded_image(name, content=b"filecontent"):
    return SimpleUploadedFile(name, content, content_type="image/jpeg")


class TemporaryMediaRootMixin:
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._temp_media_root = tempfile.mkdtemp()
        cls._media_override = override_settings(MEDIA_ROOT=cls._temp_media_root)
        cls._media_override.enable()

    @classmethod
    def tearDownClass(cls):
        cls._media_override.disable()
        shutil.rmtree(cls._temp_media_root, ignore_errors=True)
        super().tearDownClass()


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


class ProductImageFallbackTests(TemporaryMediaRootMixin, TestCase):
    def setUp(self):
        self.category = InstrumentCategory.objects.create(
            name="Sound Healing",
            slug="sound-healing",
        )
        self.subcategory = InstrumentSubcategory.objects.create(
            category=self.category,
            name="Handpans",
            slug="handpans",
        )

    def create_instrument(self, **overrides):
        defaults = {
            "subcategory": self.subcategory,
            "name": "Handpan - Harmonic Series",
            "description": "A handcrafted instrument",
            "image": _uploaded_image("primary.jpg"),
            "material": "Steel",
            "size": "22 inches",
            "weight": "4 kg",
            "note": "D minor",
        }
        defaults.update(overrides)
        return Instrument.objects.create(**defaults)

    def test_instrument_json_falls_back_to_existing_gallery_image(self):
        instrument = self.create_instrument()
        gallery_image = InstrumentImage.objects.create(
            instrument=instrument,
            image=_uploaded_image("gallery.jpg"),
        )
        instrument.image.storage.delete(instrument.image.name)

        gallery = instrument_gallery_images(instrument)
        payload = json.loads(instrument_json(instrument))

        self.assertEqual(len(gallery), 1)
        self.assertTrue(gallery[0]["url"].endswith(gallery_image.image.name))
        self.assertEqual(payload["image"], gallery[0]["url"])

    def test_products_page_uses_existing_gallery_image_when_primary_missing(self):
        instrument = self.create_instrument(name="Fallback Handpan")
        gallery_image = InstrumentImage.objects.create(
            instrument=instrument,
            image=_uploaded_image("gallery-card.jpg"),
        )
        primary_url = instrument.image.url
        gallery_url = gallery_image.image.url
        instrument.image.storage.delete(instrument.image.name)

        response = self.client.get(reverse("main:products"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'src="{gallery_url}"')
        self.assertNotContains(response, primary_url)
