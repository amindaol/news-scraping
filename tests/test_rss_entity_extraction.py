# Test RSS ingestion and feed failure handling.

import io
import os
import runpy
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from entity_extraction import EXTRACTION_VERSION


RSS_SCRIPT = Path(__file__).resolve().parents[1] / "scripts/rss/read_rss.py"
ARTICLE_URL = "https://example.com/news/article"
METADATA_BEFORE = "previous metadata\n"


class RssEntityExtractionTests(unittest.TestCase):
    def run_rss(self, extractor, *, text=" Article text. ", html="", stored=False, feed_responses=None):
        collection = Mock()
        collection.find_one.return_value = {"url": ARTICLE_URL} if stored else None
        collection.update_one.return_value.upserted_id = "new-article"
        database = {"articles": collection}
        client = Mock()
        client.__getitem__ = Mock(return_value=database)
        browser = Mock(page_source=html)
        article = Mock(text=text)
        entry = {"link": ARTICLE_URL, "title": "Article"}
        if feed_responses is None:
            feed_responses = [{"version": "rss20", "entries": [entry]}]
        stdout = io.StringIO()
        stderr = io.StringIO()
        exit_code = 0

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            feeds = root / "scripts/rss/rss_feeds.csv"
            feeds.parent.mkdir(parents=True)
            feeds.write_text(
                "url\n" + "".join(f"https://example.com/feed/{i}\n" for i in range(len(feed_responses))),
                encoding="utf-8",
            )
            metadata = root / "data/rss/rss_metadata.csv"
            metadata.parent.mkdir(parents=True)
            metadata.write_text(METADATA_BEFORE, encoding="utf-8")
            previous_directory = Path.cwd()
            try:
                os.chdir(directory)
                with (
                    patch("pymongo.MongoClient", return_value=client) as mongo,
                    patch("feedparser.parse", side_effect=feed_responses),
                    patch("selenium.webdriver.Chrome", return_value=browser) as chrome,
                    patch("newspaper.Article", return_value=article),
                    patch("entity_extraction.extract_mentions", extractor),
                    redirect_stdout(stdout),
                    redirect_stderr(stderr),
                ):
                    try:
                        runpy.run_path(str(RSS_SCRIPT), run_name="__main__")
                    except SystemExit as error:
                        exit_code = error.code
            finally:
                os.chdir(previous_directory)

            metadata_text = metadata.read_text(encoding="utf-8")

        return SimpleNamespace(
            collection=collection, chrome=chrome, mongo=mongo,
            stdout=stdout.getvalue(), stderr=stderr.getvalue(), exit_code=exit_code,
            metadata=metadata_text,
        )

    def test_saves_ordered_mentions_in_existing_upsert(self):
        mentions = [("Paris", "GPE"), ("Paris", "GPE"), ("inflation", "TOPIC")]
        extractor = Mock(return_value=iter([mentions]))
        run = self.run_rss(extractor)
        collection = run.collection
        extractor.assert_called_once_with(["Article text."])
        collection.find_one.assert_called_once_with({"url": ARTICLE_URL})
        collection.update_one.assert_called_once()
        query, operation = collection.update_one.call_args.args
        self.assertEqual(query, {"url": ARTICLE_URL})
        self.assertEqual(collection.update_one.call_args.kwargs, {"upsert": True})
        self.assertEqual(set(operation), {"$setOnInsert"})
        document = operation["$setOnInsert"]
        self.assertEqual(document["text"], "Article text.")
        self.assertEqual(
            document["entity_extraction"],
            {
                "version": EXTRACTION_VERSION,
                "mentions": [
                    {"text": "Paris", "label": "GPE"},
                    {"text": "Paris", "label": "GPE"},
                    {"text": "inflation", "label": "TOPIC"},
                ],
            },
        )
        self.assertEqual(run.stderr, "")

    def test_saves_empty_mentions_as_successful_extraction(self):
        run = self.run_rss(Mock(return_value=iter([[]])))
        document = run.collection.update_one.call_args.args[1]["$setOnInsert"]
        self.assertEqual(
            document["entity_extraction"], {"version": EXTRACTION_VERSION, "mentions": []}
        )

    def test_logs_extraction_failure_and_saves_article_for_retry(self):
        def failing_extractor():
            yield from ()
            raise RuntimeError("model unavailable")

        run = self.run_rss(Mock(return_value=failing_extractor()))
        collection = run.collection
        collection.update_one.assert_called_once()
        document = collection.update_one.call_args.args[1]["$setOnInsert"]
        self.assertEqual(document["text"], "Article text.")
        self.assertNotIn("entity_extraction", document)
        self.assertIn(f"Entity extraction failed for {ARTICLE_URL}: model unavailable", run.stderr)

    def test_skips_existing_video_and_empty_articles_before_extraction(self):
        cases = {
            "stored URL": {"stored": True},
            "structured video": {
                "html": '<script type="application/ld+json">{"@type":"VideoObject"}</script>'
            },
            "fallback video": {"text": "Video by: Reporter. Click the video player."},
            "empty text": {"text": "  "},
        }
        for name, options in cases.items():
            with self.subTest(name=name):
                extractor = Mock()
                run = self.run_rss(extractor, **options)
                extractor.assert_not_called()
                run.collection.update_one.assert_not_called()
                if options.get("stored"):
                    run.chrome.assert_not_called()

    def test_all_failed_feeds_preserve_metadata_and_exit_before_chrome(self):
        run = self.run_rss(Mock(), feed_responses=[
            ConnectionResetError("connection reset"),
            {"status": 503, "entries": []},
            {"bozo": True, "bozo_exception": ValueError("malformed XML"), "entries": []},
            {"status": 200, "entries": []},
        ])
        self.assertEqual(run.exit_code, 1)
        self.assertEqual(run.metadata, METADATA_BEFORE)
        run.chrome.assert_not_called()
        run.mongo.assert_not_called()
        problems = ["connection reset", "HTTP 503", "malformed XML", "response is not a recognised feed"]
        for index, problem in enumerate(problems):
            self.assertIn(f"https://example.com/feed/{index}: {problem}", run.stderr)

    def test_valid_empty_feed_is_a_success_and_does_not_open_chrome(self):
        run = self.run_rss(Mock(), feed_responses=[
            {"status": 503, "entries": []},
            {"status": 200, "version": "rss20", "entries": []},
        ])
        self.assertEqual(run.exit_code, 0)
        self.assertIn("RSS feed returned no entries: https://example.com/feed/1", run.stdout)
        self.assertEqual(len(run.metadata.splitlines()), 1)
        run.chrome.assert_not_called()
        run.mongo.assert_not_called()

    def test_usable_entries_are_collected_even_when_other_feeds_fail(self):
        run = self.run_rss(Mock(return_value=iter([[]])), feed_responses=[
            {"bozo": True, "bozo_exception": OSError("network unavailable"), "entries": []},
            {"version": "rss20", "bozo": True, "bozo_exception": ValueError("trailing XML"),
             "entries": [{"link": ARTICLE_URL, "title": "Article"}]},
        ])
        self.assertEqual(run.exit_code, 0)
        self.assertIn("https://example.com/feed/0: network unavailable", run.stderr)
        self.assertIn("https://example.com/feed/1: trailing XML", run.stderr)
        self.assertIn(ARTICLE_URL, run.metadata)
        run.chrome.assert_called_once()
        run.collection.update_one.assert_called_once()
