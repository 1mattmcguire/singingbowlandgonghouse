import json
from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter
def instrument_gallery_images(instrument):
    """Return gallery images: Instrument.image first, then InstrumentImage entries."""
    return _get_gallery_images(instrument)


def _get_gallery_images(instrument):
    """Return [{url, alt}] with Instrument.image first, then unique InstrumentImage rows.

    Instrument.image is the primary product image. InstrumentImage entries are
    additional gallery images. Duplicates of the primary image are skipped.
    """
    result = []
    alt = getattr(instrument, "name", "")
    primary_name = None

    if getattr(instrument, "image", None) and instrument.image:
        primary_name = instrument.image.name
        result.append({"url": instrument.image.url, "alt": alt})

    images_rel = getattr(instrument, "images", None)
    if images_rel is not None and hasattr(images_rel, "all"):
        for related in images_rel.all():
            if not (related and getattr(related, "image", None) and related.image):
                continue
            # Skip gallery rows that are the same file as Instrument.image
            if primary_name and related.image.name == primary_name:
                continue
            result.append({"url": related.image.url, "alt": alt})

    return result


def _modal_safe_text(value):
    """Escape text that will later be concatenated into modal HTML."""
    return str(escape(value or ""))


def _serialized_gallery_images(gallery):
    serialized = []
    for image in gallery:
        url = image.get("url", "") or ""
        alt = image.get("alt", "") or ""
        serialized.append(
            {
                "url": url,
                "safeUrl": _modal_safe_text(url),
                "alt": alt,
                "safeAlt": _modal_safe_text(alt),
            }
        )
    return serialized


OLD_SINGING_BOWLS_ORDER = [
    "Old Jam Bowl",
    "Old Ulta Bowl",
    "Old Thado Bowl",
    "Old Buddha/Cham Bowl",
    "Old Kopre Bowl",
    "Old Stand Bowl",
    "Old Manipuree Bowl",
]


@register.filter
def ordered_instruments(subcategory):
    """Return instruments for a subcategory.

    For the "Old Singing Bowls" subcategory, the order is fixed to match the
    curated display order. All other subcategories keep their default order.
    """
    instruments = list(subcategory.instruments.all())
    slug = getattr(subcategory, "slug", "") or ""
    name = getattr(subcategory, "name", "") or ""
    is_old_singing_bowls = slug == "old-singing-bowls" or name.strip().lower() == "old singing bowls"

    if not is_old_singing_bowls:
        return instruments

    order_index = {n: i for i, n in enumerate(OLD_SINGING_BOWLS_ORDER)}
    fallback = len(OLD_SINGING_BOWLS_ORDER)
    return sorted(
        instruments,
        key=lambda inst: (order_index.get(inst.name, fallback), inst.id),
    )


@register.filter
def instrument_json(instrument):
    """Serialize one instrument for modal rendering with instrument-scoped gallery images."""
    gallery = _serialized_gallery_images(_get_gallery_images(instrument))
    main_image = gallery[0]["url"] if gallery else ""
    safe_main_image = gallery[0]["safeUrl"] if gallery else ""
    description = instrument.description or ""
    material = (instrument.material or "").strip() or "-"
    weight = (instrument.weight or "").strip() or "-"
    size = (instrument.size or "").strip() or "-"
    note = (instrument.note or "").strip() or "-"
    data = {
        "id": instrument.id,
        "name": instrument.name,
        "safeName": _modal_safe_text(instrument.name),
        "image": main_image,
        "safeImage": safe_main_image,
        "description": description,
        "safeDescription": _modal_safe_text(description),
        "material": material,
        "safeMaterial": _modal_safe_text(material),
        "weight": weight,
        "safeWeight": _modal_safe_text(weight),
        "size": size,
        "safeSize": _modal_safe_text(size),
        "note": note,
        "safeNote": _modal_safe_text(note),
        "galleryImages": gallery,
    }
    serialized = json.dumps(data).replace("'", "&#39;")
    return mark_safe(serialized)
