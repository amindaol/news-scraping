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




def count_entities_over_time(articles, limit=40, *, on_extraction_failure=None):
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

    while current <= end_date:
        combined = Counter()

        for offset in range(7):
            day = current - timedelta(days=offset)
            combined.update(daily_counts.get(day, Counter()))

        if combined:
            results.append({
                "date": current.isoformat(),
                "words": [
                    {"text": name, "value": count}
                    for name, count in combined.most_common(limit)
                ],
            })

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

