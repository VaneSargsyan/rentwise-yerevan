import json

from pathlib import Path
from collections import Counter
from urllib.parse import urlsplit

from .wse_staging import _read_run
from ..ingestion.wse_catalog import detail_id

CARDS = (
    Path(__file__).resolve().parents[3]
    / "data/processed/wse_public_cards.json"
)


def safe_image_url(value):

    if not isinstance(value, str):
        return False

    try:
        url = urlsplit(value)

        return (
            url.scheme == "https"
            and bool(url.hostname)
            and (
                url.hostname == "wse.am"
                or url.hostname.endswith(".wse.am")
            )
            and url.username is None
            and url.password is None
            and url.port in (None, 443)
        )

    except ValueError:
        return False


def get_listing_media(context, dataset):

    rows, quarantine, receipt = _read_run(
        context["stage"],
        context["run_id"],
        "real_data"
    )

    if receipt != dataset["dataset_sha256"]:
        raise ValueError("Dataset mismatch")

    counts = Counter(str(row["source_id"]) for row in rows)

    source_rows = {
        str(row["source_id"]): row
        for row in rows
        if counts[str(row["source_id"])] == 1
        and row["source_id"] not in quarantine
    }

    cards = json.loads(CARDS.read_text()) if CARDS.is_file() else []

    old_counts = Counter(
        detail_id(card.get("source_url") or "")
        for card in cards
    )

    old_cards = {
        str(detail_id(card.get("source_url") or "")): card
        for card in cards
        if detail_id(card.get("source_url") or "") is not None
        and old_counts[detail_id(card.get("source_url") or "")] == 1
    }

    result = {}

    for listing in dataset["listings"]:

        sid = str(listing["listing_id"])
        row = source_rows.get(sid)

        if row is None:
            continue

        source_url = row["source_url"]

        if str(detail_id(source_url)) != sid:
            continue

        media = {
            "source_url": source_url,
            "preview_image_url": None,
            "image_urls": [],
            "media_origin": None
        }

        old = old_cards.get(sid)

        if (
            old
            and old.get("source_url") == source_url
            and old.get("district") == listing["district"]
            and float(old["area_sqm"]) == float(listing["area_sqm"])
            and int(old["rooms"]) == int(listing["rooms"])
            and int(old["floor"]) == int(listing["floor"])
            and int(old["total_floors"]) == int(listing["total_floors"])
        ):

            urls = [
                old.get("preview_image_url"),
                *(old.get("image_urls") or [])
            ]

            photos = list(dict.fromkeys(
                url for url in urls
                if safe_image_url(url)
            ))

            if photos:
                media.update({
                    "preview_image_url": photos[0],
                    "image_urls": photos,
                    "media_origin": "historical_wse_snapshot"
                })

        result[sid] = media

    return result
