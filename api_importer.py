"""
api_importer.py
---------------
Public stand-in for the private Lazada importer. It has the same interface and
the same job (merge new reviews into per-product files, no duplicates), but it
reads reviews from a local JSON file instead of calling the marketplace API.

REVIEWS_FILE defaults to reviews.json next to the product_schema directory.
See sample/reviews.json for the format.
"""

import json
import logging
import os
from datetime import datetime
from pathlib import Path

log = logging.getLogger(__name__)


def to_schema(raw):
    review = {
        "@type": "Review",
        "OnlineStore": "Lazada",
        "lazada_review_id": str(raw["id"]),
        "author": raw.get("buyer_name") or "Lazada Customer",
        "date": raw["date"],
        "reviewRating": int(raw["rating"]),
    }
    if raw.get("review_content"):
        review["notes"] = raw["review_content"]
    return review


def run_import(schema_dir, dry_run=False, since_date=None, product_id=None):
    """Return {"processed": int, "new_reviews": int, "skipped": [product ids]}."""
    schema_dir = Path(schema_dir)
    source = Path(os.environ.get("REVIEWS_FILE", schema_dir.parent / "reviews.json"))
    by_product = {}
    for raw in json.loads(source.read_text(encoding="utf-8")):
        if since_date and datetime.strptime(raw["date"], "%Y-%m-%d") < since_date:
            continue
        if product_id and raw["product_id"] != product_id:
            continue
        by_product.setdefault(raw["product_id"], []).append(raw)

    result = {"processed": 0, "new_reviews": 0, "skipped": []}
    for pid, raws in by_product.items():
        path = schema_dir / f"{pid}.json"
        if not path.exists():
            result["skipped"].append(pid)
            continue
        product = json.loads(path.read_text(encoding="utf-8"))
        reviews = product.setdefault("reviews", [])
        seen = {r.get("lazada_review_id") for r in reviews}
        added = 0
        for raw in raws:
            if str(raw["id"]) not in seen:
                seen.add(str(raw["id"]))
                reviews.append(to_schema(raw))
                added += 1
        if added and not dry_run:
            path.write_text(json.dumps(product, ensure_ascii=False, indent=4), encoding="utf-8")
        result["processed"] += 1
        result["new_reviews"] += added
        log.info(f"  +{added} new reviews → {path.name}")
    return result
