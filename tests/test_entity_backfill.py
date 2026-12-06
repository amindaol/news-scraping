# Test backfill safety, batching, and resumability.

import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from entity_extraction import EXTRACTION_VERSION, make_extraction_record
from scripts.rss.backfill_entities import backfill


MODULE = "scripts.rss.backfill_entities"


class EntityBackfillTests(unittest.TestCase):
    def setUp(self):
        self.documents = {}
        self.collection = Mock()
        self.cursor = MagicMock()
        self.collection.find.return_value.sort.return_value.batch_size.return_value = self.cursor
        self.cursor.__enter__.return_value = self.cursor
        self.cursor.__iter__.side_effect = lambda: iter(deepcopy(list(self.documents.values())))
        self.collection.update_one.side_effect = self.update_snapshot

    def update_snapshot(self, query, update, **kwargs):
        article = self.documents[query["_id"]]
        exists = "entity_extraction" in article
        if exists != query["entity_extraction"]["$exists"]:
            return SimpleNamespace(matched_count=0)
        for comparison in query["$expr"]["$and"]:
            field, literal = comparison["$eq"]
            if article[field[1:]] != literal["$literal"]:
                return SimpleNamespace(matched_count=0)
        self.assertEqual(list(update), ["$set"])
        self.assertEqual(list(update["$set"]), ["entity_extraction"])
        self.assertEqual(kwargs, {"collation": {"locale": "simple"}})
        article.update(update["$set"])
        return SimpleNamespace(matched_count=1)

    def test_dry_run_counts_candidates_without_extracting_or_writing(self):
        self.documents = {
            1: {"_id": 1, "text": "first"},
            2: {"_id": 2, "text": "second", "entity_extraction": make_extraction_record([])},
            3: {"_id": 3, "text": "third", "entity_extraction": {"version": 0}},
            4: {"_id": 4, "text": " ", "entity_extraction": None},
            5: {
                "_id": 5,
                "text": "fifth",
                "entity_extraction": {"version": EXTRACTION_VERSION + 1, "mentions": []},
            },
        }
        with patch(f"{MODULE}.extract_mentions") as extract, self.assertLogs(MODULE):
            counts = backfill(self.collection, dry_run=True)
        extract.assert_not_called()
        self.collection.update_one.assert_not_called()
        self.assertEqual(counts["scanned"], 5)
        self.assertEqual(counts["candidates"], 3)
        self.assertEqual(counts["current"], 1)
        self.assertEqual(counts["unusable_text"], 1)
        self.assertEqual(counts["newer"], 1)

    def test_batch_and_pilot_limit_resume_without_reprocessing_successes(self):
        self.documents = {
            1: {"_id": 1, "text": "one", "title": "Keep me"},
            2: {"_id": 2, "text": "two", "entity_extraction": {"version": 0, "mentions": []}},
            3: {"_id": 3, "text": "three", "entity_extraction": make_extraction_record([("A", "PERSON")])},
        }
        seen_batches = []

        def extract(texts):
            batch = list(texts)
            seen_batches.append(batch)
            for text in batch:
                yield [(text, "ORG")] if text != "two" else []

        with patch(f"{MODULE}.extract_mentions", side_effect=extract), self.assertLogs(MODULE):
            pilot = backfill(self.collection, dry_run=False, batch_size=2, limit=2)
            full = backfill(self.collection, dry_run=False, batch_size=2)
            repeat = backfill(self.collection, dry_run=False, batch_size=2)
        self.assertEqual(seen_batches, [["one", "two"], ["three"]])
        self.assertEqual((pilot["updated"], full["updated"], repeat["updated"]), (2, 1, 0))
        self.assertEqual((full["current"], repeat["current"]), (2, 3))
        self.assertEqual(self.documents[1]["title"], "Keep me")
        self.assertEqual(self.documents[1]["text"], "one")
        self.assertEqual(self.documents[2]["entity_extraction"], make_extraction_record([]))
        self.assertEqual(self.documents[3]["entity_extraction"], make_extraction_record([("three", "ORG")]))

    def test_batch_failure_isolated_and_failed_articles_are_retried(self):
        self.documents = {
            1: {"_id": 1, "text": "good"},
            2: {"_id": 2, "text": "bad extraction"},
            3: {"_id": 3, "text": "bad update"},
        }

        def extract(texts):
            for text in texts:
                if text == "bad extraction":
                    raise ValueError("fixture failure")
                yield []

        def update(query, changes, **kwargs):
            if query["_id"] == 3:
                raise RuntimeError("fixture write failure")
            return self.update_snapshot(query, changes, **kwargs)

        self.collection.update_one.side_effect = update
        with patch(f"{MODULE}.extract_mentions", side_effect=extract), self.assertLogs(MODULE) as logs:
            first = backfill(self.collection, dry_run=False)
        self.assertEqual((first["updated"], first["failures"]), (1, 2))
        self.assertIn("Extraction failed for 2", "\n".join(logs.output))
        self.assertIn("Update failed for 3", "\n".join(logs.output))
        self.assertNotIn("entity_extraction", self.documents[2])
        self.assertNotIn("entity_extraction", self.documents[3])

        self.collection.update_one.side_effect = self.update_snapshot
        with patch(f"{MODULE}.extract_mentions", side_effect=lambda texts: ([] for _ in texts)):
            with self.assertLogs(MODULE):
                resumed = backfill(self.collection, dry_run=False)
        self.assertEqual((resumed["current"], resumed["updated"], resumed["failures"]), (1, 2, 0))

    def test_concurrent_text_and_extraction_changes_are_skipped(self):
        self.documents = {
            1: {"_id": 1, "text": "first"},
            2: {"_id": 2, "text": "second"},
            3: {"_id": 3, "text": "third", "entity_extraction": {"version": 0}},
        }
        concurrent = make_extraction_record([("Paris", "GPE")])

        def extract(texts):
            self.documents[1]["text"] = "changed"
            self.documents[2]["entity_extraction"] = concurrent
            self.documents[3]["entity_extraction"] = concurrent
            return ([] for _ in texts)

        with patch(f"{MODULE}.extract_mentions", side_effect=extract), self.assertLogs(MODULE):
            counts = backfill(self.collection, dry_run=False)
        self.assertEqual((counts["updated"], counts["changed"]), (0, 3))
        self.assertNotIn("entity_extraction", self.documents[1])
        self.assertEqual(self.documents[2]["entity_extraction"], concurrent)
        self.assertEqual(self.documents[3]["entity_extraction"], concurrent)
