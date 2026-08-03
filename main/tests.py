import shutil
import tempfile
from pathlib import Path

from django.core.files.base import ContentFile
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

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


class SyncHandpanGalleryCommandTests(TestCase):
    def test_sync_restores_missing_gallery_files_without_creating_duplicates(self):
        with tempfile.TemporaryDirectory() as media_root:
            with self.settings(MEDIA_ROOT=media_root):
                category = InstrumentCategory.objects.create(
                    name="Handpans",
                    slug="handpans",
                    description="",
                )
                subcategory = InstrumentSubcategory.objects.create(
                    category=category,
                    name="Handpans",
                    slug="handpans",
                    description="",
                )
                instrument = Instrument.objects.create(
                    subcategory=subcategory,
                    name="Handpan - Harmonic Series",
                    description="Handpan test instrument",
                    image=ContentFile(b"placeholder", name="placeholder.jpg"),
                )

                call_command("sync_handpan_gallery", verbosity=0)

                instrument.refresh_from_db()
                self.assertEqual(instrument.images.count(), 10)

                initial_paths = [
                    Path(instrument.image.path),
                    *(Path(image.image.path) for image in instrument.images.order_by("id")),
                ]
                for path in initial_paths:
                    self.assertTrue(path.exists(), f"expected initial file to exist: {path}")

                shutil.rmtree(Path(instrument.image.storage.location) / "instruments")

                call_command("sync_handpan_gallery", verbosity=0)

                instrument.refresh_from_db()
                self.assertEqual(instrument.images.count(), 10)
                restored_paths = [
                    Path(instrument.image.path),
                    *(Path(image.image.path) for image in instrument.images.order_by("id")),
                ]
                for path in restored_paths:
                    self.assertTrue(
                        path.exists(),
                        f"sync_handpan_gallery should restore missing file: {path.name}",
                    )
