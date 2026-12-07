# Filter articles and compute source statistics and keyword trends.

from collections import Counter
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse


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
    hostname = urlparse(url).hostname or ""
    hostname = hostname.lower().removeprefix("www.")
    return SOURCE_NAMES.get(hostname, hostname or "Unknown")


def count_articles_by_source(urls):
    return dict(Counter(get_source_name(url) for url in urls))


def parse_publication_date(date_str):
    if not date_str:
        return None
    try:
        return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
    except (ValueError, TypeError, AttributeError):
        return None


def filter_articles_by_time(articles, hours=None, *, now=None):
    if hours is None:
        return articles

    if now is None:
        now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=hours)
    filtered = []

    for article in articles:
        published = parse_publication_date(article.get("publication_date"))
        if published is None:
            continue

        try:
            if published.tzinfo is None:
                published = published.replace(tzinfo=timezone.utc)

            if cutoff <= published <= now:
                filtered.append(article)

        except (ValueError, TypeError, AttributeError):
            continue

    return filtered


def count_articles_over_time(articles):
    counts = Counter()

    for article in articles:
        url = article.get("url")

        if not url:
            continue

        published = parse_publication_date(article.get("publication_date"))
        if published is None:
            continue

        source = get_source_name(url)
        day = published.date().isoformat()

        counts[(day, source)] += 1

    return [
        {"Date": day, "Source": source, "Articles": count}
        for (day, source), count in sorted(counts.items())
    ]


def count_topic_over_time(articles, keyword):
    keyword = keyword.strip().casefold()
    if not keyword:
        return []

    counts = Counter()
    dates = set()
    sources = set()

    for article in articles:
        url = article.get("url")

        if not url:
            continue

        published = parse_publication_date(article.get("publication_date"))
        if published is None:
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


def summarize_keyword_activity(rows, article_count):
    mentions = 0
    sources = set()
    for row in rows:
        count = row["Articles"]
        mentions += count
        if count > 0:
            sources.add(row["Source"])

    percentage = mentions / article_count * 100 if article_count else 0
    return mentions, len(sources), percentage
