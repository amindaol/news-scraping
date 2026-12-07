# Build rolling entity data for the animated cloud and WordStream.

from collections import Counter
from datetime import datetime, timedelta, timezone

from dashboard.article_analysis import parse_publication_date
from dashboard.entity_analysis import get_most_common_entities


def _attention_change(count, article_count, previous_count, previous_article_count):
    if previous_count is None or not article_count or not previous_article_count:
        return None
    # Compare exact rates before rounding them for display.
    difference = count * previous_article_count - previous_count * article_count
    if 100 * abs(difference) <= 5 * previous_count * article_count:
        return "same"
    return "more" if difference > 0 else "less"


def _articles_by_publication_period(articles, period_for=datetime.date):
    grouped = {}

    for article in articles:
        published = parse_publication_date(article.get("publication_date"))
        if published is None:
            continue

        period = period_for(published)
        if period is not None:
            grouped.setdefault(period, []).append(article)

    return grouped


def _mentions_by_period(grouped, on_extraction_failure):
    return {
        period: Counter(get_most_common_entities(
            articles, limit=None, on_extraction_failure=on_extraction_failure
        ))
        for period, articles in grouped.items()
    }


def _rolling_mentions(articles_by_day, daily_counts, start_date, end_date):
    current = start_date
    while current <= end_date:
        combined = Counter()
        article_count = 0

        for offset in range(7):
            day = current - timedelta(days=offset)
            combined.update(daily_counts.get(day, Counter()))
            article_count += len(articles_by_day.get(day, ()))

        yield current, combined, article_count
        current += timedelta(days=1)


def count_entities_over_time(articles, limit=25, *, on_extraction_failure=None):
    articles_by_day = _articles_by_publication_period(articles)
    if not articles_by_day:
        return []
    daily_counts = _mentions_by_period(articles_by_day, on_extraction_failure)
    start_date = max(min(articles_by_day), datetime(2026, 11, 2).date())
    end_date = max(articles_by_day)
    results = []
    previous_counts = None
    previous_article_count = 0
    previous_top = []

    for current, combined, article_count in _rolling_mentions(
        articles_by_day, daily_counts, start_date, end_date
    ):
        top = combined.most_common(limit)
        top_names = {name for name, _ in top}
        previous_names = {name for name, _ in previous_top}

        def describe(name, count):
            previous_count = previous_counts[name] if previous_counts is not None else None
            return {
                "text": name,
                "value": count,
                "previous_value": previous_count,
                "attention": _attention_change(
                    count, article_count, previous_count, previous_article_count
                ),
            }

        results.append({
            "date": current.isoformat(),
            "start_date": (current - timedelta(days=6)).isoformat(),
            "article_count": article_count,
            "words": [
                {
                    **describe(name, count),
                    "entered": previous_counts is not None and name not in previous_names,
                }
                for name, count in top
            ],
            "dropped": [
                describe(name, combined[name])
                for name, _ in previous_top
                if name not in top_names
            ],
        })
        previous_counts = combined
        previous_article_count = article_count
        previous_top = top

    return results


def _wordstream_buckets(articles, hours, minutes, now, on_extraction_failure):
    start = now - timedelta(hours=hours)
    step = timedelta(minutes=minutes)

    def floor(published):
        minute = published.hour * 60 + published.minute
        midnight = published.replace(hour=0, minute=0, second=0, microsecond=0)
        return midnight + timedelta(minutes=minute - minute % minutes)

    def bucket_for(published):
        stamp = (
            published.replace(tzinfo=timezone.utc)
            if published.tzinfo is None
            else published.astimezone(timezone.utc)
        )
        return floor(stamp) if start <= stamp <= now else None

    grouped = _articles_by_publication_period(articles, bucket_for)
    if not grouped:
        return []
    counts_by_bucket = _mentions_by_period(grouped, on_extraction_failure)

    periods = []
    bucket = floor(start)
    while bucket < now or bucket in grouped:
        periods.append({
            "date": max(bucket, start).isoformat(),
            "end_date": min(bucket + step, now).isoformat(),
            "article_count": len(grouped.get(bucket, ())),
            "counts": counts_by_bucket.get(bucket, Counter()),
        })
        bucket += step
    return periods


def build_wordstream(articles, limit=8, *, hours=None, now=None, on_extraction_failure=None):
    if now is None:
        now = datetime.now(timezone.utc)
    if hours is None:
        interval = "rolling"
        grouped = _articles_by_publication_period(articles)
        if not grouped:
            return {"interval": interval, "names": [], "periods": []}
        daily_counts = _mentions_by_period(grouped, on_extraction_failure)
        start = max(min(grouped) + timedelta(days=6), datetime(2026, 11, 2).date())
        end = min(max(grouped), now.date() - timedelta(days=1))
        periods = [
            {
                "start_date": (day - timedelta(days=6)).isoformat(),
                "date": day.isoformat(),
                "article_count": article_count,
                "counts": counts,
            }
            for day, counts, article_count in _rolling_mentions(grouped, daily_counts, start, end)
        ]
    else:
        interval, minutes = {168: ("daily", 1440), 24: ("hourly", 60), 1: ("ten_minutes", 10)}[hours]
        periods = _wordstream_buckets(articles, hours, minutes, now, on_extraction_failure)

    peaks = Counter()
    totals = Counter()
    for period in periods:
        totals.update(period["counts"])
        for name, count in period["counts"].items():
            peaks[name] = max(peaks[name], count)
    names = sorted(peaks, key=lambda name: (-peaks[name], -totals[name], name))[:limit]

    if names:
        first_visible = next(
            index for index, period in enumerate(periods)
            if any(period["counts"][name] for name in names)
        )
        periods = periods[first_visible:]
    for period in periods:
        period["counts"] = [period["counts"][name] for name in names]
    return {"interval": interval, "names": names, "periods": periods}
