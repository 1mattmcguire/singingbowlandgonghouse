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

# The command is auto-run on deploy, so target resolution must be deterministic.
HANDPAN_SUBCATEGORY_SLUG = "handpans"
CANONICAL_HANDPAN_NAME = "Handpan - Harmonic Series"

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

    def add_arguments(self, parser):
        parser.add_argument(
            "--instrument-id",
            type=int,
            help="Explicit Instrument id to sync when multiple Handpan rows exist.",
        )

    def handle(self, *args, **options):
        instrument = self._get_target_instrument(options.get("instrument_id"))
        if not instrument:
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

    def _get_target_instrument(self, instrument_id=None):
        if instrument_id is not None:
            instrument = Instrument.objects.filter(pk=instrument_id).first()
            if not instrument:
                self.stderr.write(
                    self.style.ERROR(f"Instrument id={instrument_id} not found")
                )
            return instrument

        handpans = list(
            Instrument.objects.select_related("subcategory")
            .filter(subcategory__slug=HANDPAN_SUBCATEGORY_SLUG)
            .order_by("id")
        )
        if not handpans:
            self.stderr.write(
                self.style.ERROR(
                    "Handpan instrument not found in subcategory "
                    f"'{HANDPAN_SUBCATEGORY_SLUG}'"
                )
            )
            return None

        if len(handpans) == 1:
            return handpans[0]

        canonical_matches = [
            instrument
            for instrument in handpans
            if instrument.name.strip().lower() == CANONICAL_HANDPAN_NAME.lower()
        ]
        if len(canonical_matches) == 1:
            return canonical_matches[0]

        self.stderr.write(
            self.style.ERROR(
                "Multiple Handpan instruments found; rerun with --instrument-id "
                "to avoid overwriting the wrong product."
            )
        )
        return None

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
