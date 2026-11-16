from collections import Counter
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

import spacy
from spacy.matcher import PhraseMatcher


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

ENTITY_TYPES = {"PERSON", "ORG", "GPE"}

TOPIC_PHRASES = [
    "climate change",
    "global warming",
    "artificial intelligence",
    "machine learning",
    "inflation",
    "interest rates",
    "stock market",
    "economic growth",
    "renewable energy",
    "immigration",
    "unemployment",
    "trade war",
    "human rights",
]

NER_MODEL = spacy.load("en_core_web_sm")

TOPIC_MATCHER = PhraseMatcher(NER_MODEL.vocab, attr="LOWER")
TOPIC_MATCHER.add(
    "TOPICS",
    [NER_MODEL.make_doc(phrase) for phrase in TOPIC_PHRASES],
)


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

def get_most_common_entities(articles, limit=20):
    """Count entities and topics, merging unambiguous person names."""
    texts = [
        article["text"]
        for article in articles
        if isinstance(article.get("text"), str)
        and article["text"].strip()
    ]

    counts = Counter()
    full_names = set()

    for doc in NER_MODEL.pipe(texts, batch_size=20):
        for ent in doc.ents:
            name = ent.text.strip()

            if ent.label_ not in ENTITY_TYPES or len(name) < 3:
                continue

            counts[name] += 1

            if ent.label_ == "PERSON" and len(name.split()) >= 2:
                full_names.add(name)

        for _, start, end in TOPIC_MATCHER(doc):
            topic = doc[start:end].text.lower()
            counts[topic] += 1

    # Match surnames to full names across all selected articles.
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
