# Count stored and fallback entity mentions and merge surnames.

from collections import Counter

from entity_extraction import extract_mentions, read_stored_mentions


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
