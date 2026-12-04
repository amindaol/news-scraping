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


def filter_articles_by_time(articles, hours=None):
    """Filter articles published within the last N hours."""
    if hours is None:
        return articles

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


def count_entities_over_time(articles, limit=25, *, on_extraction_failure=None):
    """Build rolling 7-day tag-cloud data with frames starting no earlier than Nov 2, 2026."""
    articles_by_day = {}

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

        day = published.date()
        articles_by_day.setdefault(day, []).append(article)

    if not articles_by_day:
        return []

    daily_counts = {
        day: Counter(get_most_common_entities(
            day_articles, limit=None, on_extraction_failure=on_extraction_failure
        ))
        for day, day_articles in articles_by_day.items()
    }

    start_date = max(
        min(articles_by_day),
        datetime(2026, 11, 2).date()
    )
    end_date = max(articles_by_day)

    results = []
    current = start_date
    previous_counts = None
    previous_article_count = 0
    previous_top = []

    while current <= end_date:
        combined = Counter()
        article_count = 0

        for offset in range(7):
            day = current - timedelta(days=offset)
            combined.update(daily_counts.get(day, Counter()))
            article_count += len(articles_by_day.get(day, ()))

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

        current += timedelta(days=1)

    return results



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

