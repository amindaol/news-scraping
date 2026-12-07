# Test stored mentions and dashboard extraction fallback.

import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from dashboard.entity_analysis import get_most_common_entities
from dashboard.temporal_analysis import count_entities_over_time
from dashboard.database import get_articles
from entity_extraction import EXTRACTION_VERSION, extract_mentions


def stored_extraction(mentions):
    return {
        "version": EXTRACTION_VERSION,
        "mentions": [{"text": name, "label": label} for name, label in mentions],
    }


class DashboardStoredMentionTests(unittest.TestCase):
    def test_article_query_projects_stored_mentions_and_keeps_text(self):
        article = {"text": "article", "entity_extraction": stored_extraction([])}
        with patch("dashboard.database.get_collection") as get_collection:
            collection = get_collection.return_value
            collection.find.return_value = iter([article])
            self.assertEqual(get_articles(), [article])
        collection.find.assert_called_once_with(
            {},
            {"_id": 0, "url": 1, "publication_date": 1, "text": 1, "entity_extraction": 1},
        )

    def test_stored_and_empty_mentions_never_load_or_call_spacy(self):
        subprocess.run(
            [
                sys.executable,
                "-B",
                "-c",
                """
import sys
from unittest.mock import patch
from dashboard.entity_analysis import get_most_common_entities
from dashboard.temporal_analysis import count_entities_over_time
from entity_extraction import EXTRACTION_VERSION

def article(mentions):
    return {
        "publication_date": "2026-11-02T10:00:00Z",
        "text": "Text that would otherwise be extracted",
        "entity_extraction": {"version": EXTRACTION_VERSION, "mentions": mentions},
    }

articles = [article([]), article([{"text": "Paris", "label": "GPE"}] * 2)]
with patch("dashboard.entity_analysis.extract_mentions") as fallback:
    assert get_most_common_entities(articles) == {"Paris": 2}
    frame, = count_entities_over_time(articles)
    assert frame["words"] == [
        {"text": "Paris", "value": 2, "previous_value": None, "attention": None, "entered": False}
    ]
    fallback.assert_not_called()
assert "spacy" not in sys.modules
""",
            ],
            cwd=Path(__file__).resolve().parents[1],
            check=True,
        )

    def test_mixed_records_batch_only_fallbacks_and_keep_tie_order(self):
        articles = [
            {"text": "missing"},
            {"text": "stored", "entity_extraction": stored_extraction([("Paris", "GPE")])},
            {"text": "old", "entity_extraction": {**stored_extraction([]), "version": 0}},
            {"text": "empty", "entity_extraction": stored_extraction([])},
            {
                "text": "invalid",
                "entity_extraction": stored_extraction([("London", "GPE"), ("A", "PERSON")]),
            },
            {"text": " "},
        ]
        with patch(
            "dashboard.entity_analysis.extract_mentions",
            return_value=iter([[("Rome", "GPE")], [("Berlin", "GPE")], [("Oslo", "GPE")]]),
        ) as fallback:
            result = get_most_common_entities(articles, limit=None)
        fallback.assert_called_once_with(["missing", "old", "invalid"])
        self.assertEqual(
            list(result.items()), [("Rome", 1), ("Paris", 1), ("Berlin", 1), ("Oslo", 1)]
        )

    def test_failed_fallback_is_isolated_without_repeating_the_batch_prefix(self):
        articles = [
            {"text": "first"},
            {"entity_extraction": stored_extraction([("Paris", "GPE")])},
            {"text": "bad"},
            {"text": "last"},
        ]
        for article in articles:
            article["publication_date"] = "2026-11-02T10:00:00Z"

        calls = []

        def extract(texts):
            calls.append(list(texts))
            for text in texts:
                if text == "bad":
                    raise ValueError("unusable article")
                yield [("Rome" if text == "first" else "Oslo", "GPE")]

        failed = Mock()
        with patch("dashboard.entity_analysis.extract_mentions", side_effect=extract):
            static = get_most_common_entities(articles, on_extraction_failure=failed)
            animated = count_entities_over_time(articles, on_extraction_failure=failed)

        expected = [("Rome", 1), ("Paris", 1), ("Oslo", 1)]
        self.assertEqual(list(static.items()), expected)
        frame, = animated
        self.assertEqual(frame["date"], "2026-11-02")
        self.assertEqual([(word["text"], word["value"]) for word in frame["words"]], expected)
        self.assertEqual(failed.call_count, 2)
        self.assertEqual(calls, [["first", "bad", "last"], ["bad"], ["last"]] * 2)

    def test_stored_spacy_output_matches_runtime_counts_and_animation(self):
        articles = [
            {"text": text, "publication_date": f"2026-11-0{day}T10:00:00Z"}
            for day, text in [
                (2, "Barack Obama discussed climate change in Paris. Obama returned to Paris."),
                (3, "Michelle Obama visited London. Obama discussed human rights."),
                (3, "Renewable Energy and climate change."),
                (4, "It rained."),
            ]
        ]
        runtime_counts = list(get_most_common_entities(articles, limit=None).items())
        runtime_animation = count_entities_over_time(articles)
        for article, mentions in zip(articles, extract_mentions(a["text"] for a in articles)):
            article["entity_extraction"] = stored_extraction(mentions)

        with patch("dashboard.entity_analysis.extract_mentions") as fallback:
            self.assertEqual(
                list(get_most_common_entities(articles, limit=None).items()), runtime_counts
            )
            self.assertEqual(count_entities_over_time(articles), runtime_animation)
        fallback.assert_not_called()
