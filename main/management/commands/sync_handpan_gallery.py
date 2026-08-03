"""
Sync Handpan product card + modal gallery images from tracked static files.

Product gallery images live in media/ (gitignored) and the DB, so a git push
alone does not deploy them. This command copies source files from
main/static/main/images/instruments/ into MEDIA_ROOT and creates/updates
InstrumentImage rows so production matches after deploy.

Run: python manage.py sync_handpan_gallery
"""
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

        existing_names = {
            Path(img.image.name).name.lower()
            for img in instrument.images.all()
            if img.image
        }

        added = 0
        for filename in GALLERY_IMAGES:
            src = SOURCE_DIR / filename
            if not src.is_file():
                self.stderr.write(self.style.WARNING(f"Missing: {filename}"))
                continue
            if filename.lower() in existing_names:
                self.stdout.write(f"  skip (exists): {filename}")
                continue
            self._add_gallery_image(instrument, src)
            existing_names.add(filename.lower())
            added += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Done. Added {added} image(s). Gallery count: {instrument.images.count()}"
            )
        )

    def _set_main_image(self, instrument, src: Path):
        current = Path(instrument.image.name).name.lower() if instrument.image else ""
        if current == src.name.lower():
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
        if first and first.image and Path(first.image.name).name.lower() == src.name.lower():
            self.stdout.write(f"  first gallery ok: {src.name}")
            return

        if first:
            with src.open("rb") as f:
                first.image.save(src.name, File(f), save=True)
            self.stdout.write(
                self.style.SUCCESS(f"  updated first gallery image: {src.name}")
            )
            return

        self._add_gallery_image(instrument, src)

    def _add_gallery_image(self, instrument, src: Path):
        with src.open("rb") as f:
            img = InstrumentImage(instrument=instrument)
            img.image.save(src.name, File(f), save=True)
        self.stdout.write(self.style.SUCCESS(f"  added gallery: {src.name} (id={img.id})"))
