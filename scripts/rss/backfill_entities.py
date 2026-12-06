# Backfill versioned entity mentions in MongoDB.

import argparse
import logging
import sys
from collections import Counter
from pathlib import Path

from pymongo import MongoClient

project_root = str(Path(__file__).resolve().parents[2])
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from entity_extraction import (
    EXTRACTION_VERSION,
    extract_mentions,
    make_extraction_record,
    read_stored_mentions,
)
from mongo_settings import COLLECTION_NAME, DATABASE_NAME, MONGO_URI


LOGGER = logging.getLogger(__name__)


def _update_article(collection, article, mentions):
    """Write only if the stored text and extraction still match the read."""
    query = {"_id": article["_id"]}
    comparisons = [{"$eq": ["$text", {"$literal": article["text"]}]}]
    if "entity_extraction" in article:
        query["entity_extraction"] = {"$exists": True}
        comparisons.append(
            {"$eq": ["$entity_extraction", {"$literal": article["entity_extraction"]}]}
        )
    else:
        query["entity_extraction"] = {"$exists": False}
    query["$expr"] = {"$and": comparisons}
    result = collection.update_one(
        query,
        {"$set": {"entity_extraction": make_extraction_record(mentions)}},
        collation={"locale": "simple"},
    )
    return result.matched_count == 1


def _extract_batch(articles):
    try:
        results = list(extract_mentions(article["text"] for article in articles))
    except Exception as error:
        LOGGER.warning("Batch extraction failed. Retrying articles individually: %s", error)
        for article in articles:
            try:
                mentions = next(extract_mentions([article["text"]]))
            except Exception:
                LOGGER.exception("Extraction failed for %s", article["_id"])
                mentions = None
            yield article, mentions
    else:
        yield from zip(articles, results, strict=True)


def _write_batch(collection, articles, counts):
    for article, mentions in _extract_batch(articles):
        if mentions is None:
            counts["failures"] += 1
            continue
        try:
            if _update_article(collection, article, mentions):
                counts["updated"] += 1
            else:
                counts["changed"] += 1
                LOGGER.info("Skipped %s because it changed after the read", article["_id"])
        except Exception:
            counts["failures"] += 1
            LOGGER.exception("Update failed for %s", article["_id"])
    LOGGER.info(
        "Progress: scanned=%d candidates=%d updated=%d changed=%d failures=%d",
        counts["scanned"], counts["candidates"], counts["updated"],
        counts["changed"], counts["failures"],
    )


def backfill(collection, *, dry_run=True, batch_size=100, limit=None):
    counts = Counter()
    batch = []
    projection = {"_id": 1, "text": 1, "entity_extraction": 1}
    with collection.find({}, projection).sort("_id", 1).batch_size(batch_size) as cursor:
        for article in cursor:
            counts["scanned"] += 1
            extraction = article.get("entity_extraction")
            if read_stored_mentions(extraction) is not None:
                counts["current"] += 1
                continue
            version = extraction.get("version") if isinstance(extraction, dict) else None
            if isinstance(version, int) and version > EXTRACTION_VERSION:
                counts["newer"] += 1
                continue

            counts["candidates"] += 1
            text = article.get("text")
            if not isinstance(text, str) or not text.strip():
                counts["unusable_text"] += 1
                LOGGER.warning("Skipped %s because it has no usable text", article["_id"])
            elif not dry_run:
                batch.append(article)
                if len(batch) == batch_size:
                    _write_batch(collection, batch, counts)
                    batch.clear()

            if limit is not None and counts["candidates"] >= limit:
                break

        if batch:
            _write_batch(collection, batch, counts)

    LOGGER.info(
        "%s summary: scanned=%d candidates=%d current=%d newer=%d "
        "unusable_text=%d updated=%d changed=%d failures=%d",
        "Dry run" if dry_run else "Backfill",
        counts["scanned"], counts["candidates"], counts["current"], counts["newer"],
        counts["unusable_text"], counts["updated"], counts["changed"], counts["failures"],
    )
    return counts


def _positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number


def main():
    parser = argparse.ArgumentParser(
        description="Backfill versioned entity mentions from article text already in MongoDB."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="report candidates (the default)")
    mode.add_argument("--apply", action="store_true", help="write extraction records")
    parser.add_argument("--batch-size", type=_positive_int, default=100)
    parser.add_argument("--limit", type=_positive_int, help="maximum eligible articles to inspect")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    with MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000) as client:
        counts = backfill(
            client[DATABASE_NAME][COLLECTION_NAME],
            dry_run=not args.apply,
            batch_size=args.batch_size,
            limit=args.limit,
        )
    return 1 if counts["failures"] else 0


if __name__ == "__main__":
    sys.exit(main())
