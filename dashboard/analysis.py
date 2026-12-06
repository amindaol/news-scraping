from collections import Counter
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from entity_extraction import extract_mentions, read_stored_mentions


SOURCE_NAMES = {
    "bbc.com": "BBC",
    "bbc.co.uk": "BBC",
    "theguardian.com": "The Guardian",
    "dw.com": "DW",
    "euronews.com": "Euronews",
    "france24.com": "France 24",
    "aljazeera.com": "Al Jazeera",
    "npr.org": "NPR",
}


def get_source_name(url):
    """Return the news source name based on the article URL."""
    hostname = urlparse(url).hostname or ""
    hostname = hostname.lower().removeprefix("www.")
    return SOURCE_NAMES.get(hostname, hostname or "Unknown")


def count_articles_by_source(urls):
    """Count articles grouped by news source."""
    return dict(Counter(get_source_name(url) for url in urls))


def filter_articles_by_time(articles, hours=None, *, now=None):
    """Filter articles published within the last N hours."""
    if hours is None:
        return articles

    if now is None:
        now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=hours)
    filtered = []

    for article in articles:
        date_str = article.get("publication_date")
        if not date_str:
            continue

        try:
            published = datetime.fromisoformat(
                date_str.replace("Z", "+00:00")
            )

            if published.tzinfo is None:
                published = published.replace(tzinfo=timezone.utc)

            if cutoff <= published <= now:
                filtered.append(article)

        except (ValueError, TypeError, AttributeError):
            continue

    return filtered


def _fallback_mentions(texts, on_extraction_failure):
    completed = 0
    try:
        for mentions in extract_mentions(texts):
            completed += 1
            yield mentions
    except Exception:
        # Keep the yielded prefix and isolate failures in the remaining texts.
        for text in texts[completed:]:
            try:
                mentions = next(extract_mentions([text]))
            except Exception:
                if on_extraction_failure is not None:
                    on_extraction_failure()
                mentions = []
            yield mentions


def _article_mentions(articles, on_extraction_failure):
    mentions_by_article = []
    missing_texts = []
    for article in articles:
        mentions = read_stored_mentions(article.get("entity_extraction"))
        if mentions is not None:
            mentions_by_article.append(mentions)
        else:
            text = article.get("text")
            if isinstance(text, str) and text.strip():
                missing_texts.append(text)
                mentions_by_article.append(None)

    # Batch the fallback and consume its results in the original article order.
    fallback = _fallback_mentions(missing_texts, on_extraction_failure)
    for mentions in mentions_by_article:
        yield next(fallback) if mentions is None else mentions


def get_most_common_entities(articles, limit=20, *, on_extraction_failure=None):
    """Count entities and topics, merging unambiguous person names."""
    counts = Counter()
    full_names = set()

    for mentions in _article_mentions(articles, on_extraction_failure):
        for name, label in mentions:
            counts[name] += 1
            if label == "PERSON" and len(name.split()) >= 2:
                full_names.add(name)

    surname_matches = {}

    for full_name in full_names:
        surname = full_name.split()[-1]
        surname_matches.setdefault(surname, set()).add(full_name)

    
    for surname, matches in surname_matches.items():
        if surname not in counts:
            continue

        ranked_names = sorted(
            matches,
            key=lambda name: counts[name],
            reverse=True
        )

        best_name = ranked_names[0]

        if len(ranked_names) == 1 or (
            counts[best_name] >= 3 * counts[ranked_names[1]]
        ):
            counts[best_name] += counts.pop(surname)

    return dict(counts.most_common(limit))

def count_articles_over_time(articles):
    """Count articles per source and publication date."""
    counts = Counter()

    for article in articles:
        date_str = article.get("publication_date")
        url = article.get("url")

        if not date_str or not url:
            continue

        try:
            published = datetime.fromisoformat(
                date_str.replace("Z", "+00:00")
            )
        except (ValueError, TypeError, AttributeError):
            continue

        source = get_source_name(url)
        day = published.date().isoformat()

        counts[(day, source)] += 1

    return [
        {"Date": day, "Source": source, "Articles": count}
        for (day, source), count in sorted(counts.items())
    ]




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
        date_str = article.get("publication_date")
        if not date_str:
            continue

        try:
            published = datetime.fromisoformat(
                date_str.replace("Z", "+00:00")
            )
        except (ValueError, TypeError, AttributeError):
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
    """Yield seven-day mention counts and article totals for each calendar date."""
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
    """Build rolling 7-day tag-cloud data with frames starting no earlier than Nov 2, 2026."""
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
    """Return exact counts in intervals suited to the selected time filter."""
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


def count_topic_over_time(articles, keyword):
    """Count articles mentioning a keyword per day and source, including zeros."""
    keyword = keyword.strip().casefold()
    if not keyword:
        return []

    counts = Counter()
    dates = set()
    sources = set()

    for article in articles:
        date_str = article.get("publication_date")
        url = article.get("url")

        if not date_str or not url:
            continue

        try:
            published = datetime.fromisoformat(
                date_str.replace("Z", "+00:00")
            )
        except (ValueError, TypeError, AttributeError):
            continue

        day = published.date().isoformat()
        source = get_source_name(url)

        dates.add(day)
        sources.add(source)

        text = article.get("text", "")
        if isinstance(text, str) and keyword in text.casefold():
            counts[(day, source)] += 1

    if not dates:
        return []

    matching_dates = [
        day for (day, source), count in counts.items()
        if count > 0
    ]

    if not matching_dates:
        return []

    start = datetime.fromisoformat(min(matching_dates)).date()
    end = datetime.fromisoformat(max(dates)).date()

    results = []
    current = start

    while current <= end:
        day = current.isoformat()

        for source in sorted(sources):
            results.append({
                "Date": day,
                "Source": source,
                "Articles": counts[(day, source)],
            })

        current += timedelta(days=1)

    return results

