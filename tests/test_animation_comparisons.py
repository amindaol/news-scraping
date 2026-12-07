# Test animated tag cloud comparisons and interface text.

import unittest
from unittest.mock import patch

from dashboard.temporal_analysis import _attention_change, count_entities_over_time
from dashboard.animated_tagcloud import display_animated_tagcloud
from entity_extraction import make_extraction_record


def article(date, counts):
    mentions = [(name, "ORG") for name, count in counts.items() for _ in range(count)]
    return {"publication_date": date, "entity_extraction": make_extraction_record(mentions)}


class AnimationComparisonTests(unittest.TestCase):
    def test_animation_uses_short_visible_copy_and_keeps_comparison_details(self):
        periods = count_entities_over_time([article("2026-11-02T10:00:00Z", {"Paris": 4})])
        with patch("dashboard.animated_tagcloud.components.html") as component:
            display_animated_tagcloud(periods)
        markup = component.call_args.args[0]
        for text in (
            "<h1>Animated tag cloud</h1>",
            ">Dropped out</h2>",
            ">New entries</h2>",
            " Rising</li>",
            " Falling</li>",
            " Stable</li>",
            "Size = mentions · Colour = change in mentions per 100 articles",
            'aria-label="Timeline"',
            "within 5% of the previous rate",
        ):
            with self.subTest(text=text):
                self.assertIn(text, markup)
        self.assertNotIn("Choose a period", markup)
        self.assertNotIn("How to read this chart", markup)

    def test_exact_counts_for_entrants_and_departures_outside_top_40(self):
        first_counts = {"Outgoing": 7, **{f"Old {i:02}": 3 for i in range(41)}, "Incoming": 2}
        last_counts = {"Incoming": 9, **{f"New {i:02}": 3 for i in range(41)}, "Outgoing": 1}
        weeks = count_entities_over_time([
            article("2026-11-02T10:00:00Z", first_counts),
            article("2026-11-09T10:00:00Z", last_counts),
        ])

        first, unchanged, latest = weeks[0], weeks[-2], weeks[-1]
        self.assertEqual((first["start_date"], first["date"]), ("2026-10-27", "2026-11-02"))
        self.assertEqual(first["dropped"], [])
        self.assertTrue(all(word["previous_value"] is None for word in first["words"]))
        self.assertTrue(all(not word["entered"] for word in first["words"]))

        self.assertEqual(unchanged["dropped"], [])
        self.assertTrue(all(word["value"] == word["previous_value"] for word in unchanged["words"]))
        self.assertTrue(all(not word["entered"] for word in unchanged["words"]))

        self.assertEqual((latest["start_date"], latest["date"]), ("2026-11-03", "2026-11-09"))
        self.assertEqual(len(latest["words"]), 25)
        self.assertEqual(
            latest["words"][0],
            {"text": "Incoming", "value": 9, "previous_value": 2, "attention": "more", "entered": True},
        )
        self.assertEqual(
            latest["dropped"][0],
            {"text": "Outgoing", "value": 1, "previous_value": 7, "attention": "less"},
        )
        self.assertEqual([word["text"] for word in latest["words"][1:]], [
            f"New {i:02}" for i in range(24)
        ])

    def test_timeline_keeps_empty_days_and_compares_with_the_previous_day(self):
        first = article("2026-12-24T10:00:00Z", {"Paris": 4})
        second = article("2027-01-03T10:00:00Z", {"Paris": 4, "Berlin": 1})
        frames = count_entities_over_time([first, second])
        previous, current = frames[-2:]
        self.assertEqual([frame["date"] for frame in frames[6:]], [
            "2026-12-30", "2026-12-31", "2027-01-01", "2027-01-02", "2027-01-03"
        ])
        self.assertEqual(previous["article_count"], 0)
        self.assertEqual(previous["words"], [])
        self.assertEqual(frames[7]["dropped"], [
            {"text": "Paris", "value": 0, "previous_value": 4, "attention": None}
        ])
        self.assertEqual((current["start_date"], current["date"]), ("2026-12-28", "2027-01-03"))
        self.assertEqual(current["words"], [
            {"text": "Paris", "value": 4, "previous_value": 0, "attention": None, "entered": True},
            {"text": "Berlin", "value": 1, "previous_value": 0, "attention": None, "entered": True},
        ])

    def test_period_with_articles_but_no_mentions_has_a_valid_zero_rate(self):
        empty = article("2026-11-02T10:00:00Z", {})
        mentioned = article("2026-11-03T10:00:00Z", {"Paris": 1})
        first, second = count_entities_over_time([empty, mentioned])
        self.assertEqual((first["article_count"], first["words"]), (1, []))
        self.assertEqual((second["article_count"], second["words"]), (2, [
            {"text": "Paris", "value": 1, "previous_value": 0, "attention": "more", "entered": True}
        ]))

    def test_colours_use_article_volume_and_rankings_use_raw_counts(self):
        articles = [
            article("2026-11-02T10:00:00Z", {"Paris": 4, "London": 2, "Berlin": 1}),
            article("2026-11-09T10:00:00Z", {"Paris": 6, "London": 4, "Berlin": 3}),
            article("2026-11-09T11:00:00Z", {}),
        ]
        previous, current = count_entities_over_time(articles)[-2:]
        self.assertEqual((previous["article_count"], current["article_count"]), (1, 2))
        self.assertEqual(
            [(word["text"], word["value"], word["attention"]) for word in current["words"]],
            [("Paris", 6, "less"), ("London", 4, "same"), ("Berlin", 3, "more")],
        )
        self.assertTrue(all(not word["entered"] for word in current["words"]))
        self.assertEqual(current["dropped"], [])

    def test_attention_comparison_skips_a_missing_or_empty_period(self):
        self.assertIsNone(_attention_change(1, 1, None, 0))
        self.assertIsNone(_attention_change(1, 1, 0, 0))
        self.assertIsNone(_attention_change(0, 0, 1, 1))

    def test_neutral_band_includes_both_five_percent_boundaries(self):
        for count, expected in [(94, "less"), (95, "same"), (100, "same"),
                                (105, "same"), (106, "more")]:
            with self.subTest(count=count):
                self.assertEqual(_attention_change(count, 2, 200, 4), expected)
        self.assertEqual(_attention_change(1, 100000, 1, 100001), "same")

    def test_zero_previous_rate_with_articles(self):
        self.assertEqual(_attention_change(0, 3, 0, 2), "same")
        self.assertEqual(_attention_change(1, 3, 0, 2), "more")
        self.assertEqual(_attention_change(0, 3, 1, 2), "less")
