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


class RssEntityExtractionTests(unittest.TestCase):
    def run_rss(self, extractor, *, text=" Article text. ", html="", stored=False):
        collection = Mock()
        collection.find_one.return_value = {"url": ARTICLE_URL} if stored else None
        collection.update_one.return_value.upserted_id = "new-article"
        database = {"articles": collection}
        client = Mock()
        client.__getitem__ = Mock(return_value=database)
        browser = Mock(page_source=html)
        article = Mock(text=text)
        entry = {"link": ARTICLE_URL, "title": "Article"}
        stderr = io.StringIO()

        with tempfile.TemporaryDirectory() as directory:
            feeds = Path(directory) / "scripts/rss/rss_feeds.csv"
            feeds.parent.mkdir(parents=True)
            feeds.write_text("url\nhttps://example.com/feed\n", encoding="utf-8")
            previous_directory = Path.cwd()
            try:
                os.chdir(directory)
                with (
                    patch("pymongo.MongoClient", return_value=client),
                    patch("feedparser.parse", return_value=SimpleNamespace(entries=[entry])),
                    patch("selenium.webdriver.Chrome", return_value=browser),
                    patch("newspaper.Article", return_value=article),
                    patch("entity_extraction.extract_mentions", extractor),
                    redirect_stdout(io.StringIO()),
                    redirect_stderr(stderr),
                ):
                    runpy.run_path(str(RSS_SCRIPT), run_name="__main__")
            finally:
                os.chdir(previous_directory)

        return collection, browser, stderr.getvalue()

    def test_saves_ordered_mentions_in_existing_upsert(self):
        mentions = [("Paris", "GPE"), ("Paris", "GPE"), ("inflation", "TOPIC")]
        extractor = Mock(return_value=iter([mentions]))
        collection, _, stderr = self.run_rss(extractor)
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
        self.assertEqual(stderr, "")

    def test_saves_empty_mentions_as_successful_extraction(self):
        collection, _, _ = self.run_rss(Mock(return_value=iter([[]])))
        document = collection.update_one.call_args.args[1]["$setOnInsert"]
        self.assertEqual(
            document["entity_extraction"], {"version": EXTRACTION_VERSION, "mentions": []}
        )

    def test_logs_extraction_failure_and_saves_article_for_retry(self):
        def failing_extractor():
            yield from ()
            raise RuntimeError("model unavailable")

        collection, _, stderr = self.run_rss(Mock(return_value=failing_extractor()))
        collection.update_one.assert_called_once()
        document = collection.update_one.call_args.args[1]["$setOnInsert"]
        self.assertEqual(document["text"], "Article text.")
        self.assertNotIn("entity_extraction", document)
        self.assertIn(f"Entity extraction failed for {ARTICLE_URL}: model unavailable", stderr)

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
                collection, browser, _ = self.run_rss(extractor, **options)
                extractor.assert_not_called()
                collection.update_one.assert_not_called()
                if options.get("stored"):
                    browser.get.assert_not_called()
