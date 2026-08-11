import json
import shutil
import tempfile
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from main.management.commands import sync_handpan_gallery as sync_gallery_module
from main.models import (
    Instrument,
    InstrumentCategory,
    InstrumentImage,
    InstrumentSubcategory,
)
from main.templatetags.main_extras import instrument_json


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

    def create_instrument(self, **kwargs):
        category = InstrumentCategory.objects.create(name="Sound Healing", slug="sound-healing")
        subcategory = InstrumentSubcategory.objects.create(
            category=category,
            name="Handpans",
            slug="handpans",
        )
        defaults = {
            "subcategory": subcategory,
            "name": "Handpan",
            "description": "Default description",
            "image": _uploaded_image("primary.jpg"),
            "material": "Steel",
            "size": "22 inches",
            "weight": "4 kg",
            "note": "D minor",
        }
        defaults.update(kwargs)
        return Instrument.objects.create(**defaults)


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


class ProductModalPayloadTests(TemporaryMediaRootMixin, TestCase):
    def test_instrument_json_includes_html_safe_modal_fields(self):
        instrument = self.create_instrument(
            name="Handpan <Deluxe> & Co.",
            description="Description <b>unsafe</b>",
            material="<img src=x onerror=alert(1)>",
            size='22" <wide>',
            weight="<svg onload=alert(1)>",
            note="<script>alert(1)</script>",
        )

        payload = json.loads(str(instrument_json(instrument)))

        self.assertEqual(payload["name"], "Handpan <Deluxe> & Co.")
        self.assertEqual(payload["safeName"], "Handpan &lt;Deluxe&gt; &amp; Co.")
        self.assertEqual(payload["safeDescription"], "Description &lt;b&gt;unsafe&lt;/b&gt;")
        self.assertEqual(
            payload["safeMaterial"],
            "&lt;img src=x onerror=alert(1)&gt;",
        )
        self.assertEqual(payload["safeSize"], '22&quot; &lt;wide&gt;')
        self.assertEqual(payload["safeWeight"], "&lt;svg onload=alert(1)&gt;")
        self.assertEqual(payload["safeNote"], "&lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertEqual(payload["galleryImages"][0]["safeAlt"], payload["safeName"])


class SyncHandpanGalleryTests(TemporaryMediaRootMixin, TestCase):
    def test_sync_preserves_existing_custom_gallery_rows(self):
        instrument = self.create_instrument(name="Handpan")
        custom_row = InstrumentImage.objects.create(
            instrument=instrument,
            image=_uploaded_image("custom-first.jpg", b"custom-gallery"),
        )
        custom_name = Path(custom_row.image.name).name

        source_dir = Path(self._temp_media_root) / "sync-source"
        source_dir.mkdir()
        (source_dir / "main.jpg").write_bytes(b"main-image")
        (source_dir / "gallery.jpg").write_bytes(b"gallery-image")

        with patch.object(sync_gallery_module, "SOURCE_DIR", source_dir), patch.object(
            sync_gallery_module,
            "MAIN_IMAGE",
            "main.jpg",
        ), patch.object(sync_gallery_module, "GALLERY_IMAGES", ["gallery.jpg"]):
            call_command(
                "sync_handpan_gallery",
                stdout=StringIO(),
                stderr=StringIO(),
            )

        instrument.refresh_from_db()
        gallery_names = {
            Path(name).name for name in instrument.images.values_list("image", flat=True)
        }

        self.assertEqual(Path(instrument.image.name).name, "main.jpg")
        self.assertIn(custom_name, gallery_names)
        self.assertIn("gallery.jpg", gallery_names)
