import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from dashboard.analysis import count_entities_over_time, get_most_common_entities
from entity_extraction import extract_mentions, make_extraction_record, read_stored_mentions


class EntityExtractionTests(unittest.TestCase):
    def test_import_and_empty_selection_do_not_load_spacy(self):
        subprocess.run(
            [
                sys.executable,
                "-B",
                "-c",
                "import sys; from dashboard.analysis import get_most_common_entities; "
                "assert get_most_common_entities([{}, {'text': '  '}]) == {}; "
                "assert 'spacy' not in sys.modules",
            ],
            cwd=Path(__file__).resolve().parents[1],
            check=True,
        )

    def test_model_preserves_entity_then_topic_order_and_repetitions(self):
        texts = [
            "CLIMATE CHANGE concerns Barack Obama in Paris. "
            "Barack Obama discussed climate change in Paris.",
            "Renewable Energy and HUMAN RIGHTS.",
            "It rained.",
        ]
        extracted = list(extract_mentions(texts))
        self.assertEqual(
            extracted,
            [
                [
                    ("Barack Obama", "PERSON"),
                    ("Paris", "GPE"),
                    ("Barack Obama", "PERSON"),
                    ("Paris", "GPE"),
                    ("climate change", "TOPIC"),
                    ("climate change", "TOPIC"),
                ],
                [("renewable energy", "TOPIC"), ("human rights", "TOPIC")],
                [],
            ],
        )
        for mentions in extracted:
            self.assertEqual(read_stored_mentions(make_extraction_record(mentions)), mentions)

    def test_validation_rejects_mentions_the_extractor_cannot_emit(self):
        for mention in [
            ("A", "PERSON"),
            (" Paris", "GPE"),
            ("Paris ", "GPE"),
            ("Paris", "LOCATION"),
            ("Climate Change", "TOPIC"),
            ("climate  change", "TOPIC"),
            ("unknown topic", "TOPIC"),
        ]:
            with self.subTest(mention=mention):
                record = make_extraction_record([("Paris", "GPE"), mention])
                self.assertIsNone(read_stored_mentions(record))

    def test_aggregation_preserves_surname_rules_and_tie_order(self):
        mentions = [
            ("Paris", "GPE"),
            ("climate change", "TOPIC"),
            ("Jane Smith", "PERSON"),
            ("Jane Smith", "PERSON"),
            ("Jane Smith", "PERSON"),
            ("John Smith", "PERSON"),
            ("Smith", "PERSON"),
            ("Alice Jones", "PERSON"),
            ("Bob Jones", "PERSON"),
            ("Jones", "PERSON"),
            ("Alice Brown", "PERSON"),
            ("Brown", "ORG"),
        ]
        with patch("dashboard.analysis.extract_mentions", return_value=[mentions]) as extract:
            result = get_most_common_entities(
                [{"text": "article"}, {}, {"text": " "}, {"text": None}],
                limit=None,
            )
        extract.assert_called_once_with(["article"])
        self.assertEqual(
            list(result.items()),
            [
                ("Jane Smith", 4),
                ("Alice Brown", 2),
                ("Paris", 1),
                ("climate change", 1),
                ("John Smith", 1),
                ("Alice Jones", 1),
                ("Bob Jones", 1),
                ("Jones", 1),
            ],
        )

    def test_animation_merges_surnames_per_day_before_combining_counts(self):
        articles = [
            {"text": "first", "publication_date": "2026-11-02T10:00:00Z"},
            {"text": "second", "publication_date": "2026-11-03T10:00:00Z"},
        ]
        with patch(
            "dashboard.analysis.extract_mentions",
            side_effect=[
                [[("Jane Smith", "PERSON"), ("Smith", "PERSON")]],
                [[("John Smith", "PERSON"), ("Smith", "PERSON")]],
            ],
        ):
            result = count_entities_over_time(articles, limit=2)
        self.assertEqual(
            result,
            [
                {"date": "2026-11-02", "words": [{"text": "Jane Smith", "value": 2}]},
                {
                    "date": "2026-11-03",
                    "words": [
                        {"text": "John Smith", "value": 2},
                        {"text": "Jane Smith", "value": 2},
                    ],
                },
            ],
        )
