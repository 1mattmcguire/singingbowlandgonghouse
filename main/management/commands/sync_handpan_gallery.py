"""
Sync Handpan product card + modal gallery images from tracked static files.

Product gallery images live in media/ (gitignored) and the DB, so a git push
alone does not deploy them. This command copies source files from
main/static/main/images/instruments/ into MEDIA_ROOT and creates/updates
InstrumentImage rows so production matches after deploy.

Run: python manage.py sync_handpan_gallery
"""
import re
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand

from main.models import Instrument, InstrumentImage

# Source folder (committed with the repo)
SOURCE_DIR = (
    Path(settings.BASE_DIR) / "main" / "static" / "main" / "images" / "instruments"
)

# Primary product image (Instrument.image) — card, modal hero, JSON-LD
MAIN_IMAGE = "handpan_main.jpg"

# Additional gallery images (InstrumentImage rows)
GALLERY_IMAGES = [
    "DSC02090.jpg",
    "DSC02088.jpg",
    "DSC02093.jpg",
    "DSC02099.jpg",
    "DSC02260.jpg",
    "DSC02160.jpg",
    "DSC02141.jpg",
    "DSC02138.jpg",
    "DSC02119.jpg",
]


class Command(BaseCommand):
    help = "Sync Handpan main + gallery images from static into media/DB"

    def handle(self, *args, **options):
        instrument = (
            Instrument.objects.filter(name__iexact="Handpan").first()
            or Instrument.objects.filter(name__icontains="Handpan").first()
        )
        if not instrument:
            self.stderr.write(self.style.ERROR("Handpan instrument not found"))
            return

        if not SOURCE_DIR.is_dir():
            self.stderr.write(self.style.ERROR(f"Source folder missing: {SOURCE_DIR}"))
            return

        self.stdout.write(f"Syncing gallery for: {instrument.name} (id={instrument.id})")

        main_path = SOURCE_DIR / MAIN_IMAGE
        if main_path.is_file():
            self._set_main_image(instrument, main_path)
            self._ensure_first_gallery_image(instrument, main_path)
        else:
            self.stderr.write(self.style.WARNING(f"Missing main image: {main_path.name}"))

        added = 0
        restored = 0
        for filename in GALLERY_IMAGES:
            src = SOURCE_DIR / filename
            if not src.is_file():
                self.stderr.write(self.style.WARNING(f"Missing: {filename}"))
                continue

            existing = self._find_matching_gallery_image(instrument, filename)
            if existing and self._image_exists(existing.image):
                self.stdout.write(f"  skip (exists): {filename}")
                continue

            if existing:
                self._replace_gallery_image(existing, src)
                restored += 1
                continue

            self._add_gallery_image(instrument, src)
            added += 1

        self.stdout.write(
            self.style.SUCCESS(
                "Done. "
                f"Added {added} image(s), restored {restored} image(s). "
                f"Gallery count: {instrument.images.count()}"
            )
        )

    def _set_main_image(self, instrument, src: Path):
        current = instrument.image.name if instrument.image else ""
        if self._logical_name_matches(current, src.name) and self._image_exists(
            instrument.image
        ):
            self.stdout.write(f"  main image ok: {src.name}")
            return
        with src.open("rb") as f:
            instrument.image.save(src.name, File(f), save=True)
        self.stdout.write(self.style.SUCCESS(f"  updated main image: {src.name}"))

    def _ensure_first_gallery_image(self, instrument, src: Path):
        """Keep a matching InstrumentImage row for the primary photo (optional mirror).

        Cards/modals prefer Instrument.image; gallery helpers skip this row when
        it duplicates the primary file so it is not shown twice.
        """
        first = instrument.images.order_by("id").first()
        if (
            first
            and first.image
            and self._logical_name_matches(first.image.name, src.name)
            and self._image_exists(first.image)
        ):
            self.stdout.write(f"  first gallery ok: {src.name}")
            return

        if first:
            self._replace_gallery_image(first, src, message_prefix="updated first gallery image")
            return

        self._add_gallery_image(instrument, src)

    def _add_gallery_image(self, instrument, src: Path):
        with src.open("rb") as f:
            img = InstrumentImage(instrument=instrument)
            img.image.save(src.name, File(f), save=True)
        self.stdout.write(self.style.SUCCESS(f"  added gallery: {src.name} (id={img.id})"))

    def _replace_gallery_image(self, image_obj, src: Path, message_prefix="restored gallery"):
        with src.open("rb") as f:
            image_obj.image.save(src.name, File(f), save=True)
        self.stdout.write(self.style.SUCCESS(f"  {message_prefix}: {src.name} (id={image_obj.id})"))

    def _find_matching_gallery_image(self, instrument, filename):
        for image_obj in instrument.images.order_by("id"):
            if image_obj.image and self._logical_name_matches(image_obj.image.name, filename):
                return image_obj
        return None

    def _image_exists(self, image_field):
        return bool(
            image_field
            and getattr(image_field, "name", "")
            and image_field.storage.exists(image_field.name)
        )

    def _logical_name_matches(self, actual_name, expected_name):
        actual = Path(actual_name).name
        expected = Path(expected_name)
        pattern = (
            rf"^{re.escape(expected.stem)}"
            rf"(?:_[A-Za-z0-9]{{7}})?"
            rf"{re.escape(expected.suffix)}$"
        )
        return re.match(pattern, actual, re.IGNORECASE) is not None
