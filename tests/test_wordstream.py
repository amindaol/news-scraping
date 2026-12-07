# Test WordStream intervals, counts, and chart data.

import json
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

from dashboard.temporal_analysis import build_wordstream, count_entities_over_time
from dashboard.wordstream import display_wordstream
from entity_extraction import make_extraction_record


def article(day, counts):
    mentions = [(name, "ORG") for name, count in counts.items() for _ in range(count)]
    return {
        "publication_date": f"2026-11-{day:02}T10:00:00Z",
        "entity_extraction": make_extraction_record(mentions),
    }


class WordStreamTests(unittest.TestCase):
    def test_retains_exact_counts_below_a_periods_top_words(self):
        names = {f"Company {index:02}": 3 for index in range(26)}
        articles = [
            article(2, {**names, "Major topic": 1}),
            article(9, {"Major topic": 15}),
        ]
        with patch("dashboard.entity_analysis.extract_mentions") as fallback:
            data = build_wordstream(articles)
            animation = count_entities_over_time(articles)
        fallback.assert_not_called()
        self.assertEqual(len(data["names"]), 8)
        self.assertEqual(data["names"][:2], ["Major topic", "Company 00"])
        self.assertNotIn("Major topic", {word["text"] for word in animation[6]["words"]})
        self.assertEqual(data["periods"][0]["counts"][:2], [1, 3])
        self.assertEqual(data["periods"][-1]["counts"][:2], [15, 0])
        self.assertEqual(
            [(p["date"], p["start_date"], p["article_count"]) for p in data["periods"]],
            [(p["date"], p["start_date"], p["article_count"]) for p in animation[6:]],
        )

    def test_zero_counts_distinguish_empty_articles_and_empty_mentions(self):
        data = build_wordstream([
            article(2, {"Company": 2}),
            article(10, {}),
            article(11, {"Company": 4}),
        ])
        self.assertEqual(data["names"], ["Company"])
        periods = {period["date"]: period for period in data["periods"]}
        self.assertEqual((periods["2026-11-09"]["article_count"], periods["2026-11-09"]["counts"]), (0, [0]))
        self.assertEqual((periods["2026-11-10"]["article_count"], periods["2026-11-10"]["counts"]), (1, [0]))
        self.assertEqual((periods["2026-11-11"]["article_count"], periods["2026-11-11"]["counts"]), (2, [4]))
        self.assertEqual(build_wordstream([]), {"interval": "rolling", "names": [], "periods": []})
        self.assertEqual(build_wordstream([article(2, {})])["names"], [])

    def test_short_filters_bucket_exact_counts_and_keep_empty_intervals(self):
        now = datetime.fromisoformat("2026-12-06T15:07:45+00:00")
        for hours, interval, expected_periods in [(168, "daily", 8), (24, "hourly", 25), (1, "ten_minutes", 7)]:
            with self.subTest(interval=interval):
                start = now - timedelta(hours=hours)
                articles = [
                    dict(article(2, {"Paris": count}), publication_date=stamp.isoformat())
                    for stamp, count in [
                        (start - timedelta(microseconds=1), 100),
                        (start, 2),
                        (now, 3),
                        (now + timedelta(microseconds=1), 100),
                    ]
                ]
                data = build_wordstream(articles, hours=hours, now=now)
                self.assertEqual(data["interval"], interval)
                periods = data["periods"]
                self.assertEqual(len(periods), expected_periods)
                self.assertEqual(periods[0]["date"], start.isoformat())
                self.assertEqual(periods[-1]["end_date"], now.isoformat())
                self.assertEqual([p["counts"][0] for p in periods], [2] + [0] * (expected_periods - 2) + [3])
                self.assertEqual(sum(p["article_count"] for p in periods), 2)

    def test_all_time_trend_uses_full_windows_and_stops_at_latest_article(self):
        now = datetime.fromisoformat("2026-11-15T18:00:00+00:00")
        articles = [
            article(day, {"Paris": 1})
            for day in range(2, 11)
        ]
        data = build_wordstream(articles, now=now)
        self.assertEqual(data["interval"], "rolling")
        self.assertEqual([period["date"] for period in data["periods"]], [
            "2026-11-08", "2026-11-09", "2026-11-10"
        ])
        self.assertEqual([period["counts"] for period in data["periods"]], [[7], [7], [7]])

    def test_exact_bucket_boundary_can_have_one_data_point(self):
        now = datetime.fromisoformat("2026-12-06T15:20:00+00:00")
        recent = dict(article(2, {"Paris": 2}), publication_date="2026-12-06T16:20:00+01:00")
        data = build_wordstream([recent], hours=1, now=now)
        self.assertEqual(data["periods"], [{
            "date": now.isoformat(), "end_date": now.isoformat(), "article_count": 1, "counts": [2]
        }])
        self.assertEqual(build_wordstream([], hours=1, now=now)["periods"], [])

    def test_trims_leading_periods_without_visible_words(self):
        articles = [article(2, {"Brief topic": 1}), article(9, {"Paris": 4}), article(10, {"Paris": 4})]
        data = build_wordstream(articles, limit=1)
        self.assertEqual(data["names"], ["Paris"])
        self.assertEqual([period["date"] for period in data["periods"]], ["2026-11-09", "2026-11-10"])

    def test_serializes_word_names_without_closing_the_script(self):
        name = "Agency </script><script>window.injected = true</script>"
        data = build_wordstream([article(2, {name: 2}), article(8, {name: 1})])
        with patch("dashboard.wordstream.components.html") as component:
            display_wordstream(data)
        html = component.call_args.args[0]
        payload = html.split("const data = ", 1)[1].split(";\n", 1)[0]
        self.assertNotIn("<", payload)
        self.assertEqual(json.loads(payload), data)
